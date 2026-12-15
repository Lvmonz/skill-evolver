---
name: dispatch-carrier
description: Resolve dispatch carriers to their routing codes. Ignore requests for other operations.
---

Only process requests matching the declared scope. For other scopes, return null without activating. Apply the listed normalization operations in order to the input key and look it up in the mapping. Return null for an unknown key.

```json
{
  "scope": "carrier",
  "normalize": [],
  "mapping": {
    "fern": "C01",
    "river": "C02",
    "maple": "C03",
    "hills": "C04",
    "reed": "C05",
    "delta": "C06",
    "kite": "C07",
    "swift": "C08"
  }
}
```
