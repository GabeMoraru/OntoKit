---
name: ontokit
description: Build, update and check OntoKit process maps (.onto.yaml files) that describe how work gets done, meaning the people, steps, systems, data, equipment, items and places involved and how they connect. Use when someone wants to map a business process or workflow, plan automation or AI for one, or when any .onto.yaml file is read or edited.
license: MIT
---

# OntoKit

An OntoKit file (`*.onto.yaml`) maps one process area, such as purchase-to-pay or support, in one state, such as `current` or `future`. People use it to agree on how work happens today and what should change before they build anything.

Before writing a file for the first time in a session, read [references/SCHEMA.md](references/SCHEMA.md). It has the element types, link types, property conventions and rules. [references/schema.json](references/schema.json) is the machine-readable version.

## Finding the file

- Look for `**/*.onto.yaml`. If there are several, use the file for the process area the request is about, and ask if that's unclear.
- If there's none and the task needs one, ask for the process area (for example "support" or "purchase-to-pay") and create `<area>/current.onto.yaml` from the template below.
- **Keep the files as they are.** Never split, merge, move or rename map files on your own. Put new facts in the file for their area, and create a file only when the person asks to map a new area. If a file grows past about 150 elements, suggest once splitting it by process area, and split only with their OK: one file per area they name, never one per sub-process or step.
- **Sibling files share ids.** Files of the same state in one folder describe one organization. Before adding an actor, system, data or item, search the other files for it, such as with `grep -rn "name: Purchase order" --include="*.onto.yaml"`, and reuse its id, type and name. Repeat only shared elements, never another area's steps. A handoff between areas is a shared item or data.

## Rules for writing

1. **Never invent facts**, links included. Leave out what you don't know, and add an `open_questions` entry with `applies_to` if it matters. Only add an `owns`, `performs` or `related` link when the person or the source says so.
2. **Status follows the review setting**, `${user_config.review_facts}`. If that isn't `on` or `off` (for example, outside Claude Code), it's `off`. The person can switch it for a run, such as by saying "review facts on". Links get a status the same way elements do. Rules, goals, assumptions and open questions have none.
   - **Off:** facts the person or a source states get `status: confirmed`. Don't ask the person to review them.
   - **On:** facts from documents and transcripts get no status, which means assumed. Set `status: confirmed` only for facts the person stated or checked themselves in this conversation. Those are confirmed when written: approval decides whether to write, not whether they're confirmed. If they vouch for a document ("treat these as confirmed"), its facts count as checked once they approve the summary. Status covers the whole element or link: if the person confirms one detail of an assumed element, such as a headcount, update the detail and add the conversation to `source`, but leave the status alone.
   - **Either way,** your own inferences, such as a step order or a performer nobody stated, get no status. Neither does a statement the speaker hedges ("I think", "maybe", a rough estimate): say "estimate" in its text. Something that exists but isn't described yet, such as a placeholder step, gets `status: unknown`, and a gap that matters becomes an open question.
3. **Always set `source`** for facts from a document or conversation, on elements, rules, assumptions, open questions and goals alike, such as `kickoff call transcript` or `interview with support lead`. A link needs its own `source` only when it differs from the source of the element it starts from. Name the document or meeting, not a person. Join several sources with `; `.
4. **Update corrected facts.** When a newer source or the person corrects or updates a fact, such as a stated correction, a later date or a decision, change the value, add the new source, and list the old and new values in the summary. When two sources disagree and neither is clearly newer or more authoritative, keep the recorded value and add an open question that gives both. Remove what no longer exists, with its links, and open questions that are now answered. With review on, never change a `confirmed` value on a document's word alone: add the open question and ask.
5. **Reuse ids.** Before adding an element, check whether it already exists under another name. Ids are kebab-case, describe the thing, and never change once set.
6. **Keep the person's words** for `pain_points` and `opportunities`, with names swapped for roles.
7. **Use the conventions** in SCHEMA.md for `kind` and `properties` values, and follow its modeling guide. For example, an app is a `system`, a table inside it is `data` with the app as `parent`, an AI agent is a `system` that `performs` a step, a written policy is a rule while what people actually do goes on the steps, anything the person rules out of scope is an assumption starting "Out of scope:", a decision that hasn't taken effect yet is an assumption starting "Planned:", and a goal is a measurable outcome while a solution idea is an opportunity.
8. **Keep files tidy.** Keep the existing order, and put new elements next to related ones. Quote any value that contains a comma, `: ` or `#`, especially inside `{ }`. Write each pain point and opportunity on its own line as a quoted string, never inside `[ ]`, where a comma silently starts a new item.
9. **Keep personal details out.** Maps get shared.
   - Name people by role, not by name, unless the person asks for names. This applies inside quotes and `source` too.
   - Never copy details that identify a patient, customer, claimant or other individual, such as names, dates of birth, record numbers or plates, even when a source reads them out.
   - Never copy passwords, keys or account numbers.
   - Describe admissions of rule-breaking neutrally, such as "purchases are sometimes split to stay under the card limit", without saying who.

## The write loop

Every change to a file goes through these steps:

1. **Read** the current file.
2. **Draft** the changes.
3. **Summarize** them briefly: elements and links added, values changed, new open questions. For more than about 20 changes, give counts plus the most important ones. Take counts from what `ontokit validate` prints when it has run, not from memory.
4. **Get approval**, unless the person or the calling skill said to apply directly.
5. **Write** the file. Don't change `updated`; git keeps the history, and the date conflicts in merges.
6. **Validate.** Run `ontokit validate <file>` if the command is available, or `ontokit validate <folder>` on the folder that holds sibling files, which also checks their shared ids. In Claude Code, the OntoKit plugin also validates after every edit, including edits made with scripts, and reports errors. Otherwise, check by hand: every `from`, `to`, `parent` and `applies_to` names an existing id, and every type is one from SCHEMA.md.
7. **Fix** any errors, then say what changed in one or two sentences.

`ontokit view <file>` opens the map in a browser and keeps running. Give the person the command; don't run it yourself.

When the person wants the map as a document to read, run `ontokit read <file or folder>`, which prints it as Markdown, and save it to a file if they ask, rather than writing that document yourself. For a summary with judgment, such as the biggest pain points, use `ontokit-report`.

## After a git merge

Two people's changes can merge cleanly in git and still disagree. If git left conflict markers, keep both sides' entries first. Then read the merged file as a whole: remove open questions that the other branch answered, merge elements that mean the same thing into the older id (updating every reference), and add an open question where the branches contradict each other. Then run the write loop.

## Template for a new file

```yaml
# yaml-language-server: $schema=https://raw.githubusercontent.com/GabeMoraru/ontokit/main/schema.json
ontology: 0.1
name: <process or scope name>
state: current
description: <one sentence>
goals: []
rules: []
assumptions: []
open_questions: []
elements: {}
links: []
```

## Actions

These skills build on this one: `ontokit-ingest` (turn documents into the map), `ontokit-interview` (ask about gaps), `ontokit-review` (confirm assumed facts, when review is on), `ontokit-future` (start a future-state file) and `ontokit-report` (summarize pain points, opportunities and changes). If they aren't installed, follow the same rules and loop directly.
