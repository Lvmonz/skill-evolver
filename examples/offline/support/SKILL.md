---
name: support-inbox
description: Assign support topics to teams. Ignore requests for other operations.
---

Only process requests matching the declared scope. For other scopes, return null without activating. Apply the listed normalization operations in order to the input key and look it up in the mapping. Return null for an unknown key.

```json
{
  "scope": "ticket",
  "normalize": [],
  "mapping": {
    "refund": "billing",
    "leak": "maintenance",
    "repair": "field",
    "parcel": "shipping",
    "login": "accounts",
    "sale": "commercial"
  }
}
```
