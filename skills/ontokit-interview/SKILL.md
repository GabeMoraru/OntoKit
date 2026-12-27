---
name: ontokit-interview
description: Interview the person about gaps in an OntoKit bundle and fill them in, or build a new bundle from scratch through conversation.
argument-hint: "[bundle or topic]"
disable-model-invocation: true
license: MIT
---

# Interview to fill an OntoKit bundle

Follow the `ontokit` skill: its rules and its write loop.

Focus on the bundle or topic the person gave, if any.

1. **Find the bundle**, or create one as the `ontokit` skill describes. For a new one, start with the goal, the scope and the main steps from start to finish.
2. **List the gaps** and work on the most useful ones first:
   - open questions, and concepts or steps with `status: unknown`
   - steps with no performer, or no `next` step and no outcome
   - decisions with no conditions
   - objects with no states, no key field, or no actions, and actions with no `by`
   - details the report ranks by: metrics with numbers, volumes, handling times, `automation` and `rule_based` on steps, `access` on systems, and `sensitivity` on objects
   - pain points
   - Skip what the person can't know, and note in the open question who could answer it.
3. **Ask one or two questions at a time** in plain language, never in schema terms. For example, ask "Who checks the delivery, and how?" rather than "Which role performs count-goods?"
4. **Batch the answers.** After every few answers, run the write loop. Facts the person tells you directly, and then approves in the summary, can be marked `confirmed`. Remove open questions once they're answered.
5. **Stop** when the person wants to, or when the main gaps are filled. Then say what's still open.
