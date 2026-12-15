---
name: dispatch-depot
description: Resolve dispatch depots to their routing codes. Ignore requests for other operations.
---

Only process requests matching the declared scope. For other scopes, return null without activating. Apply the listed normalization operations in order to the input key and look it up in the mapping. Return null for an unknown key.

```json
{
  "scope": "depot",
  "normalize": [],
  "mapping": {
    "north": "D01",
    "south": "D02",
    "east": "D03",
    "west": "D04",
    "central": "D05",
    "station": "D06",
    "airport": "D07",
    "harbor": "D08"
  }
}
```
