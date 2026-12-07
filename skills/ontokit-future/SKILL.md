---
name: ontokit-future
description: Start or update a future-state OntoKit file from the current one, and work out with the person what changes, such as what gets automated, replaced or removed.
argument-hint: "[current file] [label]"
disable-model-invocation: true
license: MIT
---

# Plan a future state

Follow the `ontokit` skill: its rules and its write loop.

Use the current file and label the person gave, if any.

1. **Check the current file.** If it has many open questions, or many assumed facts, say so, and suggest running `ontokit-review` first. Continue if the person wants to.
2. **Copy it**, never write from scratch, to `future.onto.yaml` next to it, or `future-<label>.onto.yaml` for alternatives.
   - Set `state`, and set `based_on` to the current file's name and the `hash` that `ontokit validate` prints for it. Leave `hash` out if the command isn't available.
   - Keep `status` on elements and links you don't change. Anything you add or change gets a status as the core skill's review setting says.
3. **Work out the changes** with the person: which steps get automated or removed, what new systems or AI agents perform which steps, which `human_role` stays, and which systems or data get replaced.
   - Something that replaces an element gets a new id and lists the old id in `replaces`.
   - Update the `automation`, `human_role` and integration properties, and the goal targets. Goals stay measurable outcomes; the changes that reach them go on steps and as opportunities.
4. **Run the write loop.** Validation compares the future file with the current one. Explain any removals that have no `replaces`.
