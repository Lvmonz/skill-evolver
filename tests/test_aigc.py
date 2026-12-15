"""Offline regression checks for the optional legacy AIGC workflow."""
from contextlib import ExitStack, redirect_stdout, redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import evo_evidence
import evo_protocol
import multimodal_blind_arena as arena
import skill_vcs as vcs


class AIGCTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(redirect_stdout(StringIO()))
        stack.enter_context(patch("subprocess.run", side_effect=AssertionError("unexpected subprocess")))
        stack.enter_context(patch("subprocess.Popen", side_effect=AssertionError("unexpected subprocess")))

    def cli_error(self, *args):
        log = StringIO()
        with patch.object(sys, "argv", ["arena", *args]), redirect_stderr(log), self.assertRaises(SystemExit) as ctx:
            arena.main()
        self.assertEqual(ctx.exception.code, 2)
        return log.getvalue()

    def test_invalid_turing_arguments_fail_before_io(self):
        for kw in ({"rounds": 0}, {"rounds": -1}, {"real_per_round": 0}, {"real_per_round": 26}, {"timeout_sec": 0}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                arena.run_corpus_odd_one_out_pure_ear_turing(self.root, self.root, "trial", self.root, **kw)
        args = ["odd-one-out-turing", "--corpus-dir", ".", "--cand", ".", "--challenge-id", "x", "--out-dir", "."]
        self.assertIn("--rounds", self.cli_error(*args, "--rounds", "0"))
        self.assertIn("--allow-codex", self.cli_error(*args))

    def turing(self, caught, fail_fast=False):
        corpus = self.root / "real"
        corpus.mkdir(exist_ok=True)
        for name in ["one", "two"]:
            (corpus / (name + ".mp3")).write_text("real")
        candidate = self.root / "candidate.mp3"
        candidate.write_text("candidate")
        outcomes = iter(caught)

        def judge(cmd, cwd, **kwargs):
            room = Path(cwd)
            tracks = list(room.glob("*.mp3"))
            target = "candidate" if next(outcomes) else "real"
            selected = next(track.stem for track in tracks if track.read_text() == target)
            answer = {
                "suspected_ai_impostor": selected, "confidence_0_to_1": 0.9,
                "decisive_exposure_reasons": [], "workflow_camouflage_prescriptions": [],
            }
            for track in tracks:
                answer[track.stem + "_review_complete"] = True
                answer[track.stem + "_musical_listening_notes"] = "ok"
            (room / "answer.json").write_text(json.dumps(answer))
            proc = MagicMock()
            proc.__enter__.return_value.wait.return_value = 0
            return proc

        with patch.object(arena, "measure_lufs_and_true_peak", return_value=(-14, -1)), \
             patch.object(arena, "normalize_audio_specimen", side_effect=lambda a, b, gain: shutil.copyfile(a, b)), \
             patch.object(arena, "export_audition_mp3", side_effect=shutil.copyfile), \
             patch.object(subprocess, "Popen", side_effect=judge):
            return arena.run_corpus_odd_one_out_pure_ear_turing(
                corpus, candidate, "trial", self.root / "result", rounds=len(caught), fail_fast=fail_fast)

    def test_only_five_successes_pass_five_round_challenge(self):
        for count in (1, 3, 5, 6):
            with self.subTest(count=count):
                result = self.turing([False] * count)
                self.assertTrue(result["turing_streak_passed"])
                self.assertEqual(result["turing_5_streak_passed"], count == 5)

    def test_turing_resets_streak_after_a_loss(self):
        result = self.turing([False, False, False, True, False])
        self.assertFalse(result["turing_streak_passed"])
        self.assertFalse(result["turing_5_streak_passed"])
        self.assertEqual(result["consecutive_rounds_survived"], 1)
        self.assertEqual(result["longest_streak"], 3)
        self.assertEqual(result["total_rounds_survived"], 4)
        fast = self.turing([False, True, False], fail_fast=True)
        self.assertEqual(fast["total_rounds_run"], 2)
        self.assertEqual(fast["consecutive_rounds_survived"], 0)

    def test_no_champion_from_split_or_failed(self):
        def verdict(gsb, passed):
            return {
                "final_passed": passed,
                "pre_arena_hard_spec_veto": {"passed": True},
                "gate1_hard_veto": {"passed": True},
                "gate2_swap_debiased_gsb": {
                    "debiased_overall_gsb": gsb, "candidate_weighted_score_1_to_5": 5,
                    "candidate_5axis_scores": {"one": 5},
                },
                "why_candidate_was_detected": [], "creator_optimization_prescriptions": [],
            }

        ledger = self.root / "ledger.json"
        disputed = [verdict("SPLIT", True), verdict("ORIGINAL_BETTER", False)]
        for include_pass in (False, True):
            rows = disputed + ([verdict("TIE", True)] if include_pass else [])
            with patch.object(arena, "run_blind_arena", side_effect=rows):
                result = arena.run_multi_blind_tournament(
                    "music", self.root, [(str(i), self.root) for i in range(len(rows))],
                    "test", self.root / "arena", ledger)
            self.assertEqual(len(result["exploration_only"]), 2)
            self.assertEqual(len(result["surviving_promoted"]), int(include_pass))
            statuses = {r["model_code"]: r["status"] for r in json.loads(ledger.read_text())["candidate_pool"]}
            self.assertEqual(statuses["0"], "EXPLORER_ONLY")
            self.assertEqual(statuses["1"], "EXPLORER_ONLY")
            if include_pass:
                self.assertEqual(statuses["2"], "ACTIVE_CHAMPION")

    def test_legacy_hot_reload_disabled_and_verify_only(self):
        self.assertIn("evoctl.py", self.cli_error("meta-skill-evolve", "--round-id", "r1"))
        for command in (["meta-skill-evolve"], ["creator-step", "--prompt", "x"]):
            self.assertIn("joint-init", self.cli_error(*command, "--round-id", "r1",
                                                      "--legacy-hot-reload", "--allow-codex"))
        with self.assertRaisesRegex(ValueError, "joint-init"):
            arena.run_meta_skill_evolution("r1", self.root, legacy_hot_reload=True)
        with self.assertRaisesRegex(ValueError, "joint-init"):
            arena.run_creator_persistent_step("r1", self.root, "x", legacy_hot_reload=True)
        self.assertIn("--allow-codex", self.cli_error("creator-step", "--round-id", "r1", "--prompt", "x"))
        with self.assertRaisesRegex(ValueError, "evoctl.py"):
            arena.run_meta_skill_evolution("r1", self.root)
        with self.assertRaisesRegex(ValueError, "Unverified"):
            arena.run_blind_arena("music", self.root, self.root, "test", self.root, verify_only=True)

    def test_creator_ignores_legacy_feedback_and_scopes_sessions_to_skill_contents(self):
        checkout = self.root / ".skill_worktrees" / vcs.SKILL_NAME
        checkout.mkdir(parents=True)
        skill = checkout / "SKILL.md"
        skill.write_text("clean")
        rsi = self.root / "workspace/rsi"
        rsi.mkdir(parents=True)
        (rsi / "hot_reload_skill_delta_latest.md").write_text("- deleted-private-text\nraw-review")
        (rsi / "persistent_sessions.json").write_text(json.dumps({"creator_session_id": "old-session"}))
        info = {"worktree_path": str(checkout), "branch_name": "rsi/test"}
        success = subprocess.CompletedProcess([], 0, "session id: 3e5b3ed4-1526-4476-b9a3-41b348eea940", "")
        with patch.object(arena, "resolve_or_bootstrap_worktree", return_value=info), \
             patch.object(arena, "require_clean_task_branch"), \
             patch.object(subprocess, "run", return_value=success) as run:
            for label, content, resumed in (("r1", "clean", False), ("r2", "clean", True), ("r3", "updated", False)):
                skill.write_text(content)
                result = arena.run_creator_persistent_step(label, self.root, "compose")
                cmd = run.call_args.args[0]
                self.assertEqual("resume" in cmd, resumed)
                self.assertFalse(result["hot_skill_injected"])
                for token in ("old-session", "raw-review", "deleted-private-text", "--add-dir"):
                    self.assertNotIn(token, " ".join(cmd))

    def test_model_override_and_sandbox_for_new_and_resumed_sessions(self):
        session = "3e5b3ed4-1526-4476-b9a3-41b348eea940"
        success = subprocess.CompletedProcess([], 0, "session id: " + session, "")
        with patch.multiple(arena, CODEX_BIN="stub-codex", MODEL="local-model", EFFORT="low"), \
             patch.object(subprocess, "run", return_value=success) as run:
            judge = arena._isolated_judge_codex_cmd(self.root, [], self.root, self.root, "judge", "music")
            self.assertIn("read-only", judge)
            self.assertIn("local-model", judge)
            for resumed in (False, True):
                arena._run_persistent_codex("creator", self.root, "prompt", self.root / "message")
                cmd = run.call_args.args[0]
                self.assertEqual("resume" in cmd, resumed)
                self.assertIn("workspace-write", cmd)
                self.assertIn("mcp_servers.rhTV.enabled=false", cmd)
                self.assertIn('model_reasoning_effort="low"', cmd)
                self.assertIn("local-model", cmd)
                self.assertEqual(cmd[0], "stub-codex")
                self.assertFalse(any("bypass" in arg for arg in cmd))

    def test_skill_router_and_adapter_checks(self):
        for rel, tokens in arena.REQUIRED_SKILL_INVARIANTS.items():
            path = self.root / rel
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(" ".join(tokens))
        self.assertEqual(arena.validate_skill_directory(self.root), [])
        adapter = self.root / "references/aigc-workflow.md"
        adapter.write_text(adapter.read_text().replace("canvas_media_upload", ""))
        self.assertTrue(any("canvas_media_upload" in error for error in arena.validate_skill_directory(self.root)))
        (self.root / "SKILL.md").write_text("evoctl.py")
        self.assertTrue(any("aigc-workflow.md" in error for error in arena.validate_skill_directory(self.root)))

    def test_round_commit_stays_local_and_main_blocked(self):
        with patch.object(vcs, "_git") as git:
            git.return_value.stdout = "rsi/xyz"
            result = vcs.commit_worktree_round(self.root, "r1", "candidate")
            self.assertTrue(result["committed"])
            self.assertFalse(result["pushed_to_github"])
            self.assertNotIn("push", [call.args[1] for call in git.call_args_list])
            git.return_value.stdout = "main"
            with self.assertRaisesRegex(RuntimeError, "rsi/"):
                vcs.commit_worktree_round(self.root, "r2", "candidate")

    def test_publication_requires_confirmation_and_safe_remote(self):
        self.assertIn("--confirm-publish", self.cli_error("skill-vcs", "submit-pr", "--title", "t", "--rationale", "r"))
        args = (self.root, lambda *_: [], "title", "rationale")
        with self.assertRaisesRegex(RuntimeError, "--confirm-publish"):
            vcs.submit_pull_request(*args)
        for option in ("submit-pr", "submit-mr"):
            error = self.cli_error("skill-vcs", option, "--title", "t", "--rationale", "r",
                                   "--confirm-publish", vcs.GITHUB_REPO_SLUG)
            self.assertIn("requires --experiment", error)
        for experiment in (None, Path("relative"), self.root / "missing"):
            with self.assertRaisesRegex(ValueError, "--experiment"):
                vcs.submit_pull_request(*args, confirm_publish=vcs.GITHUB_REPO_SLUG, experiment=experiment)
        (self.root / ".skill_worktrees" / vcs.SKILL_NAME / ".git").mkdir(parents=True)
        with patch.object(vcs, "_git") as git, patch.object(shutil, "which", return_value="gh"):
            git.side_effect = lambda _, cmd, *args, **kw: subprocess.CompletedProcess(
                [], 0, {"branch": "rsi/test", "status": "", "rev-list": "1"}.get(cmd, "uncertain"), "")
            preview = vcs.submit_pull_request(*args, dry_run=True)
            self.assertTrue(preview["dry_run"])
            self.assertFalse(preview["promotion_verified"])
            with self.assertRaisesRegex(RuntimeError, "remote"):
                vcs.submit_pull_request(*args, confirm_publish=vcs.GITHUB_REPO_SLUG, experiment=self.root)
            self.assertFalse({"fetch", "push", "commit"} & {c.args[1] for c in git.call_args_list})

    def test_bootstrap_and_pr_lookup_are_local_by_default(self):
        main = self.root / "main"
        (main / ".git").mkdir(parents=True)
        with patch.multiple(vcs, MAIN_CHECKOUT=main, PR_ROOT=self.root / "prs"), \
             patch.object(vcs, "_git") as git, patch.object(vcs, "install_client_git_hooks"):
            git.return_value.stdout = "abcd"
            info = vcs.bootstrap_worktree(self.root)
            self.assertFalse(info["main_sync"]["network_synced"])
            self.assertFalse({"fetch", "push", "pull"} & {c.args[1] for c in git.call_args_list})
            self.assertIn("--local", git.call_args_list[0].args)
            self.assertEqual(vcs.list_pull_requests()["github_pull_requests"], [])


class PublicationTest(unittest.TestCase):
    """使用临时 Git 对象库验证真实树。所有远程 Git 和 gh 调用均为离线替身。"""

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.repo = self.root / ".skill_worktrees" / vcs.SKILL_NAME
        self.repo.mkdir(parents=True)
        self.experiment = self.root / "experiment"
        self.experiment.mkdir()
        stack.enter_context(patch.dict(os.environ, {
            "HOME": str(self.root), "PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_ALLOW_PROTOCOL": "",
        }, clear=True))
        stack.enter_context(patch.multiple(vcs, GH_BIN="fake-gh", PR_ROOT=self.root / "prs"))
        stack.enter_context(patch.object(shutil, "which", return_value="fake-gh"))
        self.local_run = subprocess.run
        stack.enter_context(patch.object(subprocess, "run", side_effect=self.dispatch))
        self.verify_real = evo_evidence.verify_promotion
        self.verify = stack.enter_context(patch.object(evo_evidence, "verify_promotion", return_value={"verified_cases": 5}))
        self.events = []
        self.open_prs = []
        self.git("init", "--template=", "-b", "rsi/example")
        self.git("remote", "add", "origin", vcs.GITHUB_REMOTE_URL)
        (self.repo / "SKILL.md").write_text("baseline\n")
        (self.repo / "runner").write_bytes(b"\xff\x00")
        (self.repo / "runner").chmod(0o755)
        self.main = self.snapshot()
        self.remote = self.main
        self.remote_head = None
        self.git("update-ref", "refs/remotes/origin/main", self.main)
        (self.repo / "SKILL.md").write_text("candidate\n")
        self.head = self.snapshot(self.main)

    def git(self, *args):
        return vcs._git(self.repo, *args).stdout.strip()

    def snapshot(self, parent=None):
        self.git("add", "-f", ".")
        tree = self.git("write-tree")
        obj = self.git("commit-tree", tree, "-m", "fixture", *(["-p", parent] if parent else []))
        self.git("update-ref", "HEAD", obj)
        return obj

    def dispatch(self, cmd, **kwargs):
        if cmd[0] == "/usr/bin/git":
            if cmd[1] not in ("push", "fetch", "ls-remote"):
                return self.local_run(cmd, **kwargs)
            self.events.append(cmd[1])
            if cmd[1] == "push":
                self.assertTrue(self.verify.called)
                self.assertEqual(cmd[-1], f"{self.head}:refs/heads/rsi/example")
                self.assertNotIn("--force", cmd)
                self.remote_head = self.head
            output = f"{self.remote}\trefs/heads/main\n" if cmd[1] == "ls-remote" else ""
            if cmd[1] == "ls-remote" and self.remote_head:
                output += f"{self.remote_head}\trefs/heads/rsi/example\n"
        else:
            self.assertEqual(cmd[:2], ["fake-gh", "pr"])
            self.assertIn(cmd[2], ("list", "edit", "create"))
            self.events.append(cmd[2])
            output = json.dumps(self.open_prs) if cmd[2] == "list" else "https://github.com/example/pr/pull/42"
        return subprocess.CompletedProcess(cmd, 0, output, "")

    def publish(self, validate=lambda *_: []):
        return vcs.submit_pull_request(
            self.root, validate, "title", "rationale", experiment=self.experiment, confirm_publish=vcs.GITHUB_REPO_SLUG,
        )

    def test_verifies_immutable_trees_before_pushing_exact_sha(self):
        def verify(experiment, baseline, candidate):
            self.assertEqual(self.events, ["fetch"])
            self.assertEqual(experiment, self.experiment)
            self.assertNotEqual(candidate, self.repo)
            self.assertEqual((baseline / "SKILL.md").read_text(), "baseline\n")
            self.assertEqual((candidate / "SKILL.md").read_text(), "candidate\n")
            for tree in (baseline, candidate):
                self.assertEqual((tree / "runner").read_bytes(), b"\xff\x00")
                self.assertTrue((tree / "runner").stat().st_mode & 0o111)
                self.assertFalse((tree / "SKILL.md").stat().st_mode & 0o111)
                self.assertFalse((tree / ".git").exists())
            return {"verified_cases": 5}

        self.verify.side_effect = verify
        result = self.publish()
        self.assertEqual(self.events, ["fetch", "list", "ls-remote", "push", "ls-remote", "create"])
        self.assertTrue(result["manifest"]["promotion_verified"])
        self.assertEqual(result["manifest"]["empirical_evidence"], {"verified_cases": 5})
        self.assertEqual(result["manifest"]["head_commit"], self.head)
        self.assertEqual(result["manifest"]["base_main_commit"], self.main)
        self.assertFalse(self.verify.call_args.args[2].exists())

    def test_offline_preview_and_failed_evidence_never_push(self):
        preview = vcs.submit_pull_request(self.root, lambda *_: [], "title", "why", dry_run=True)
        self.assertFalse(preview["promotion_verified"])
        self.assertEqual(self.events, [])
        self.verify.assert_not_called()
        with self.assertRaisesRegex(ValueError, "validate-skill failed"):
            self.publish(lambda *_: ["static failure"])
        self.verify.assert_not_called()
        self.verify.side_effect = ValueError("experiment does not match Git tree")
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.publish()
        self.assertEqual(self.events, ["fetch", "fetch"])
        self.assertFalse(self.verify.call_args.args[2].exists())

    def test_real_gate_rejects_simulation_even_with_a_passing_summary(self):
        ctx = {"controller": evo_protocol.controller_hash(),
               "plan": {"kind": "meta", "execution": {"evidence_mode": "simulation"}}}
        evo_protocol.write(self.experiment / "context.json", ctx)
        evo_protocol.write(self.experiment / "lock.json", {"sha256": evo_protocol.digest(ctx)})
        evo_protocol.write(self.experiment / "status.json", {"status": "review_candidate", "promotable": True})
        self.verify.side_effect = self.verify_real
        with self.assertRaisesRegex(ValueError, "measured"):
            self.publish()
        self.assertEqual(self.events, ["fetch"])

    def test_stale_baseline_and_moving_main_block_publication(self):
        self.remote = "0" * 40
        with self.assertRaisesRegex(RuntimeError, "changed during verification"):
            self.publish()
        self.verify.reset_mock()
        self.git("update-ref", "refs/remotes/origin/main", self.snapshot(self.main))
        # 与候选不同的兄弟提交，即使无合并冲突也要求重新评测。
        (self.repo / "SKILL.md").write_text("new candidate")
        self.snapshot(self.main)
        with self.assertRaisesRegex(ValueError, "behind origin/main"):
            self.publish()
        self.verify.assert_not_called()
        self.assertNotIn("push", self.events)

    def test_branch_movement_and_existing_auto_merge_block_publication(self):
        self.open_prs = [{"baseRefName": "main", "autoMergeRequest": {"enabled": True}, "isCrossRepository": False}]
        with self.assertRaisesRegex(RuntimeError, "manual-review"):
            self.publish()
        self.open_prs = []

        def change_candidate(*_):
            (self.repo / "SKILL.md").write_text("post-review revision")
            self.snapshot(self.main)
            return {"verified_cases": 5}

        self.verify.side_effect = change_candidate
        with self.assertRaisesRegex(RuntimeError, "changed during verification"):
            self.publish()
        self.assertNotIn("push", self.events)

    def test_unpublished_history_blocked_but_existing_pr_can_be_updated(self):
        (self.repo / "SKILL.md").write_text("next candidate")
        previous = self.head
        self.head = self.snapshot(previous)
        with self.assertRaisesRegex(ValueError, "one new candidate"):
            self.publish()
        self.assertNotIn("push", self.events)
        self.remote_head = previous
        self.open_prs = [{"baseRefName": "main", "isCrossRepository": False, "autoMergeRequest": None,
                          "number": 2, "url": "https://github.com/example/repo/pull/2"}]
        self.assertTrue(self.publish()["manifest"]["pushed_to_github"])
        self.assertFalse(self.publish()["manifest"]["pushed_to_github"])
        self.assertEqual(self.events.count("push"), 1)
        self.assertEqual(self.events.count("edit"), 2)

    def test_rejects_unscored_files_archive_tricks_and_symlinks(self):
        for name, content, expected in (
            ("link", None, "symlink"), ("logs/unscored", "log", "omitted"),
            (".gitattributes", "runner export-ignore\n", "omitted"),
            ("scripts/skill_vcs.py", "override", "own publisher"),
        ):
            with self.subTest(name=name):
                path = self.repo / name
                path.parent.mkdir(exist_ok=True)
                if content is None:
                    path.symlink_to("../outside")
                else:
                    path.write_text(content)
                self.snapshot(self.main)
                with self.assertRaisesRegex(ValueError, expected):
                    self.publish()
                path.unlink()
        self.verify.assert_not_called()
        self.assertNotIn("push", self.events)


if __name__ == "__main__":
    unittest.main()
