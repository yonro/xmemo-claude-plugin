# Managing saved workflows

## List and slots

```json
{"tool":"recall_cloud_skill","arguments":{"list":"active"}}
{"tool":"recall_cloud_skill","arguments":{"list":"archived"}}
```

Send only `list`, an optional `limit` from 1 to 5, and `cursor` for the next page.
Continue until `next_cursor` is empty, or say the list is partial.

`readable: false` on an active workflow means that its steps cannot be opened through
this connection. It still uses a slot and can be archived. Archived workflows always
show `false`.

Slots come only from the returned `quota`: `used`, `limit`, and `remaining`. An
empty `limit` means the service did not say. Never estimate slots from a search or
from the length of a list.

## Archive and restore

Archiving frees a slot and keeps the text; it still counts toward storage size, and
the workflow stops being found in every AI tool. Restoring needs a free slot.

1. List the workflows and find the exact one. The user chooses; never pick for them.
2. Name it, say what will change, and get a yes.
3. Send its ID and current version with a new `idempotency_key`.
4. Confirm the returned status, then list again and report the real slots.

```json
{"tool":"save_cloud_skill","arguments":{"action":"archive","skill_id":"skill-example","expected_version":2,"idempotency_key":"archive-weekly-report-1"}}
{"tool":"save_cloud_skill","arguments":{"action":"restore","skill_id":"skill-example","expected_version":3,"idempotency_key":"restore-weekly-report-1"}}
```

There is no delete here; offer to archive instead.

## Tell these apart

| Result | Meaning | Next step |
| --- | --- | --- |
| Success with an empty list, or no match and not in the `active` list | Nothing there | Say so |
| Unknown parameter or no such tool | This connection does not support it | Say which feature; use no substitute |
| Permission error | `memory:read` or `memory:write` is missing | Ask the user to reconnect and allow it |
| `inventory_capacity_exceeded` or `quota_exhausted` | No free slot | Keep the draft, offer the active list to archive one, then save once |
| `skill_archived` | It exists but is archived | Offer to restore it |
| `conflict` | A newer version exists | Read it, show the difference, ask again |
| `conflict`, and the list shows `readable: false` | It cannot be read or replaced here | Say so and offer to save under another name |
| Timeout or `skill_storage_unavailable` | Unknown outcome | List or look it up before trying again with the same `idempotency_key` |
