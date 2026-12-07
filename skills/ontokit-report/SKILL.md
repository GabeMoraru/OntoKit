---
name: ontokit-report
description: Summarize an OntoKit process map for stakeholders, covering pain points, automation candidates, integration and data risks, open questions, and the changes between the current and future states.
argument-hint: "[file or folder]"
disable-model-invocation: true
license: MIT
---

# Report on an OntoKit map

Follow the `ontokit` skill. This skill only reads files and never changes them.

Use the file or folder the person gave, if any.

Write a report of about one page in Markdown with these sections, leaving out any that are empty. List at most 5 items in a section and count the rest:

1. **Scope:** what the file covers, its goals, and its counts by element type.
2. **Pain points:** grouped by process, quoting the file.
3. **Automation candidates:** steps that are `manual` or `partial`, with `rule_based` of `full` or `partial`, ranked by volume and handling time. If few steps have these details, list the manual steps that have volumes or pain points, say the ranking is your judgment, and name the missing details that would firm it up.
4. **Integration gaps:** `ui_only` systems, and links whose `method` or `mode` is `manual`.
5. **Data risks:** data marked `pii: true`, with `sensitivity` of `confidential` or `restricted`, or with `quality: poor`.
6. **Confidence:** the open questions and `unknown` elements, and the share of facts that are confirmed if some are still assumed.
7. **Current vs future:** if a future file exists, list what's added, replaced, removed and changed, including links, using `ontokit diff` if it's available, plus how the goals change.

Give the report in the chat. Save it to a file only if asked. If it will go outside the organization, such as to a vendor, offer a shorter version without staff quotes or internal figures.
