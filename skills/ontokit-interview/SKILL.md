---
name: ontokit-interview
description: Interview the person about gaps in an OntoKit process map and fill them in, or build a new map from scratch through conversation.
argument-hint: "[file or topic]"
disable-model-invocation: true
license: MIT
---

# Interview to fill an OntoKit map

Follow the `ontokit` skill: its rules and its write loop.

Focus on the file or topic the person gave, if any.

1. **Find the target file**, or create one as the `ontokit` skill describes. For a new map, start with the goal, the scope and the main steps from start to finish.
2. **List the gaps** and work on the most useful ones first:
   - open questions, and elements with `status: unknown`
   - steps with no performer, or no `next` step and no outcome
   - decisions with no conditions
   - details the report ranks by: goals with numbers, volumes, handling times, `automation` and `rule_based` on steps, `access` on systems, and `sensitivity` on data
   - pain points
   - Skip what the person can't know, and note in the open question who could answer it.
3. **Ask one or two questions at a time** in plain language, never in schema terms. For example, ask "Who checks stock, and how?" rather than "Which actor performs check-stock?"
4. **Batch the answers.** After every few answers, run the write loop. Facts the person tells you directly, and then approves in the summary, can be marked `confirmed`. Remove open questions once they're answered.
5. **Stop** when the person wants to, or when the main gaps are filled. Then say what's still open.
