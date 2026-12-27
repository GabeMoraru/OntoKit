---
name: ontokit-future
description: Start or update a future state of an OntoKit bundle, and work out with the person what changes, such as what gets automated, replaced or removed.
argument-hint: "[bundle] [name]"
disable-model-invocation: true
license: MIT
---

# Plan a future state

Follow the `ontokit` skill: its rules and its write loop.

Use the bundle and future name the person gave, if any.

1. **Check the current state.** If it has many open questions, or many assumed facts, say so, and suggest running `ontokit-review` first. Continue if the person wants to.
2. **Make the future's folder**, `futures/<name>/` in the bundle, with kebab-case `<name>` such as `exception-agent`, and an `index.md` with `future:` (its name in words) and `description`. A future holds only what changes; everything else comes from the current files.
3. **Work out the changes** with the person: which steps get automated or removed, what new systems or AI agents perform which steps, which `human_role` stays, which systems get replaced, and how metric targets move.
   - To change a concept, copy its whole file into the future's folder, at the same path, and edit the copy. Never edit the current file for a future change. A changed step means copying its process's file.
   - Something that replaces a concept or step gets a new id and lists the old id in `replaces`. Ids the future takes away with no replacement go in `removes` in its `index.md`.
   - Keep `status` on what you don't change. Anything you add or change gets a status as the core skill's review setting says.
   - Notes in the future's `index.md` add to the bundle's: record what the future assumes and leaves open there.
4. **Run the write loop.** `ontokit validate <bundle>` reports what the future adds, replaces, removes and changes. Explain any removals that have no `replaces`.
