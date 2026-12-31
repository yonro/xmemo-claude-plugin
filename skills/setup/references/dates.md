# Dates and order

`recall`, `search_memory`, and `recall_context` accept `since`, `until`,
`time_order`, and `query_mode`.

- Turn "yesterday" or "since Monday" into timestamps with the user's time-zone
  offset, starting at local midnight. If the zone is unknown, state your assumption.
- The window includes `since` and excludes `until`. "Last week" is the previous
  calendar week, Monday to Monday; "the past 7 days" is a rolling window.
- One query covers at most 90 days. Split longer ranges.
- Use `time_order` `desc` for latest first and `asc` for a timeline. "Latest" alone
  does not need a date range.
- Keep the default topic search when the question names a subject. Use
  `query_mode` `activity_log`, with both dates, only for "what happened" questions.
- Drop results that are not about the named subject. When the count reaches the
  limit, more may exist: split the window or say so.
- Tell the user the dates you searched.

```json
{"tool":"search_memory","arguments":{"query":"Atlas release decisions","since":"2026-11-02T00:00:00+01:00","until":"2026-11-09T00:00:00+01:00","time_order":"desc","limit":10}}
```
