---
name: ontokit-report
description: Summarize an OntoKit bundle for stakeholders, covering pain points, automation candidates, integration and data risks, open questions, and the changes each future state makes.
argument-hint: "[bundle]"
disable-model-invocation: true
license: MIT
---

# Report on an OntoKit bundle

Follow the `ontokit` skill. This skill only reads files and never changes them.

Use the bundle the person gave, if any. `ontokit read <bundle>` prints the whole bundle as plain text to work from.

Write a report of about one page in Markdown with these sections, leaving out any that are empty. List at most 5 items in a section and count the rest:

1. **Scope:** what the bundle covers, its metrics, and its counts by type.
2. **Pain points:** grouped by process, quoting the bundle.
3. **Automation candidates:** steps that are `manual` or `partial`, with `rule_based` of `full` or `partial`, ranked by volume and handling time. If few steps have these details, list the manual steps that have volumes or pain points, say the ranking is your judgment, and name the missing details that would firm it up.
4. **Integration gaps:** `ui_only` systems, and links whose `method` or `mode` is `manual`.
5. **Data risks:** objects marked `pii: true`, with `sensitivity` of `confidential` or `restricted`, or with `quality: poor`.
6. **Confidence:** the open questions and `unknown` concepts and steps, and the share of facts that are confirmed if some are still assumed.
7. **Futures:** for each future, what it adds, replaces, removes and changes, including links, from `ontokit diff <bundle> <future>` if it's available, plus how the metric targets change.

Give the report in the chat. Save it to a file only if asked. If it will go outside the organization, such as to a vendor, offer a shorter version without staff quotes or internal figures.
