PYTHON ?= python3
.PHONY: bootstrap dev test check

bootstrap:
	$(PYTHON) -B -c 'import sys, fcntl; assert sys.version_info >= (3, 11)'
	git --version

dev: bootstrap
	$(PYTHON) -B scripts/evoctl.py --help

test: bootstrap
	$(PYTHON) -B -m unittest discover -s tests -v

check: test
	$(PYTHON) -B scripts/multimodal_blind_arena.py validate-skill --skill-dir .
