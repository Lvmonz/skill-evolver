---
name: table-headers
description: Normalize tabular column names. Ignore requests for other operations.
---

Only process requests matching the declared scope. For other scopes, return null without activating. Apply the listed normalization operations in order to the input key and look it up in the mapping. Return null for an unknown key.

```json
{
  "scope": "column",
  "normalize": [],
  "mapping": {
    "email": "email_address",
    "owner": "owner_id",
    "zip": "postal_code",
    "country": "country_code",
    "qty": "quantity",
    "tax": "tax_amount"
  }
}
```
