---
name: ontokit-ingest
description: Turn a transcript, meeting notes, SOP or other document into an OntoKit bundle, adding to an existing one or creating one.
argument-hint: "<file or pasted text> [propose|apply]"
disable-model-invocation: true
license: MIT
---

# Ingest a source into an OntoKit bundle

Follow the `ontokit` skill: its rules and its write loop.

Use the file or pasted text the person gave.

**Mode.** If the input ends with `propose` or `apply`, use that. Otherwise use `${user_config.ingest_mode}`. If that isn't `propose` or `apply` (for example, outside Claude Code), use `propose`.
- `propose`: show the summary and wait for approval before writing.
- `apply`: write, validate, then show the summary.

## Steps

1. **Read the source** completely. If the tool truncates a long file, such as a meeting export, read the rest in parts before extracting. Name it in a short form for `source` fields, such as `ops-sync-2026-03-02 transcript`.
2. **Find the bundle.** If the source covers an area that has no bundle yet, ask before creating one, in either mode. If there's none at all, propose a business area based on the source. In `propose` mode, ask about it in the same message as the summary of what you'd write. In `apply` mode, pick it yourself and say what you chose.
3. **Extract** everything the source supports:
   - processes and their steps (in order, with decisions and their conditions), roles, systems, objects, locations and assets
   - the links between them
   - for objects: other names, words to avoid, states, fields, and the actions people take on them with who may do them
   - rules, quoted, and metrics (measurable outcomes, such as hours from arrival to receipt, with baseline and target when stated). A proposed fix or solution, such as "add a triage bot", is an opportunity, not a metric.
   - pain points and opportunities, in the speaker's words
   - details the report uses when the source states them, such as volumes, handling times, `access: ui_only` for a system people can only use through its screens, and `pii: true` and `sensitivity` on objects that hold personal or payment details
   - never personal details of individuals; see the core skill's rules
4. **Match against the bundle** by meaning, not just by name, with `ontokit search`, and reuse ids. Every new fact gets a `source` and a status as the core skill's rules say.
5. **Handle conflicts** as the core skill's rule 4 says: a source that corrects or updates the bundle changes the value, and a real disagreement becomes an open question. For contradictions or gaps in the source itself, add open questions too. If the order of steps is unclear, link them in the most likely order, mark those links assumed, and ask about it.
6. **Run the write loop** in the chosen mode. Start the summary with the main flow in 5 to 10 lines, then the counts, any values you changed, and the most important open questions.
7. **Finish** with the number of open questions, plus assumed facts when review is on. Suggest `ontokit-interview` to fill gaps, and `ontokit-review` to confirm facts when review is on.
