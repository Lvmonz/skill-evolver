---
name: inventory-labels
description: Expand stock labels into storage zones. Ignore requests for other operations.
---

Only process requests matching the declared scope. For other scopes, return null without activating. Apply the listed normalization operations in order to the input key and look it up in the mapping. Return null for an unknown key.

```json
{
  "scope": "stock",
  "normalize": [],
  "mapping": {
    "milk": "chilled",
    "lamp": "fragile",
    "peas": "frozen",
    "pen": "office",
    "bolt": "hardware",
    "cup": "kitchen"
  }
}
```
