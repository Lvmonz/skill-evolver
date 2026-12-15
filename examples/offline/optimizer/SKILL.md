---
name: lookup-optimizer
description: Improve a lookup Skill or this optimizer in the offline normalization lab.
---

For lookup errors, test the enabled diagnostics against training traces and keep only transformations that fix a failed lookup. Preserve the activation scope and the original mapping. For optimizer revisions, try the next unused extension if the observed inner gains leave headroom. Verify on new cases before adopting.

```json
{
  "diagnostics": [
    "strip"
  ],
  "extensions": [
    "casefold"
  ]
}
```
