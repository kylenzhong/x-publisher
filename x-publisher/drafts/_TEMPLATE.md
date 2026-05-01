---
slug: example-draft
created: 2026-04-28
status: draft              # draft | needs-review | approved | scheduled | published | failed | killed
publish_at: null           # ISO8601 — required if you want the scheduler to pick it up
direct: false              # if true, skip needs-review (still requires --live to actually post)
thread: false              # if true, body sections separated by `\n---\n` become a thread
media: null                # list of { path, alt } — paths relative to this file
in_reply_to: null          # X post URL or ID
tags: []
---

# Example draft

Single-tweet body here. Keep under 280 chars (4,000 if you have X Premium and that's
configured). Frontmatter `slug` is what every CLI command takes; the filename is just
date-prefixed for sorting.

For a thread, set `thread: true` and use `\n---\n` between segments:

---

This is the second tweet in the thread.

---

This is the third. Each one must fit X's per-tweet character limit.
