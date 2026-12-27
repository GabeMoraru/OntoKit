---
name: ontokit
description: Build, update, check and use OntoKit bundles, folders of Markdown files that map how a business works, meaning its processes and steps, roles, systems, business objects with their fields and actions, rules, metrics, places and equipment. Use when someone wants to map a business process, plan automation or AI for one, or build software for one, or when an OntoKit bundle (a folder whose index.md declares the ontokit format) is read or edited.
license: MIT
---

# OntoKit

An OntoKit bundle is a folder of Markdown files that maps one business area, such as inbound supply or support. Each concept (a process, role, system, object, rule, metric, location or asset) is one file, with YAML front matter for the facts and a body for longer text. People use the bundle to agree on how work happens today and what should change; coding agents read it to learn the business's words, records and rules before they build.

Before writing a bundle for the first time in a session, read [references/SCHEMA.md](references/SCHEMA.md). It has the concept types, link types, property conventions and rules. [references/schema.json](references/schema.json) is the machine-readable version.

## Finding the bundle

- Look for `**/index.md` files with `ontokit: 2` in their front matter. If there are several, use the bundle for the area the request is about, and ask if that's unclear.
- If there's none and the task needs one, ask for the business area and create `<area>/index.md` from the template below. An old `.onto.yaml` map turns into a bundle with `ontokit migrate <file or folder> <new folder>`; suggest it rather than editing the old file.
- **Keep the bundle as the person set it up.** Never split, merge, move or rename bundles on your own, and never rename a concept file: its name is its id. Put new facts in the existing bundle, and create a bundle only when the person asks to map a new area.
- **Find before adding.** Before adding a concept, search the bundle for it by meaning, such as with `ontokit search <bundle> purchase order` or `grep -rli "purchase order" <bundle>`, and reuse its id.

## Rules for writing

1. **Never invent facts**, links included. Leave out what you don't know, and add an `open_questions` entry to `index.md` with `applies_to` if it matters. Only add an `owns`, `performs` or `related` link when the person or the source says so.
2. **Status follows the review setting**, `${user_config.review_facts}`. If that isn't `on` or `off` (for example, outside Claude Code), it's `off`. The person can switch it for a run, such as by saying "review facts on". A link with no status has the status of what it's written on, so give a link its own status only when it differs. Assumptions and open questions have none.
   - **Off:** facts the person or a source states get `status: confirmed`. Don't ask the person to review them.
   - **On:** facts from documents and transcripts get no status, which means assumed. Set `status: confirmed` only for facts the person stated or checked themselves in this conversation. Those are confirmed when written: approval decides whether to write, not whether they're confirmed. If they vouch for a document ("treat these as confirmed"), its facts count as checked once they approve the summary. Status covers the whole concept, step or link: if the person confirms one detail of an assumed one, update the detail and add the conversation to `source`, but leave the status alone.
   - **Either way,** your own inferences, such as a step order or a performer nobody stated, get `status: assumed`. So does a statement the speaker hedges ("I think", "maybe", a rough estimate): say "estimate" in its text. Something that exists but isn't described yet, such as a placeholder step, gets `status: unknown`, and a gap that matters becomes an open question.
3. **Always set `source`** for facts from a document or conversation, on concepts, steps, assumptions and open questions alike, such as `kickoff call transcript` or `interview with receiving lead`. A link needs its own `source` only when it differs from the source of what it's written on. Name the document or meeting, not a person. Join several sources with `; `.
4. **Update corrected facts.** When a newer source or the person corrects or updates a fact, such as a stated correction, a later date or a decision, change the value, add the new source, and list the old and new values in the summary. When two sources disagree and neither is clearly newer or more authoritative, keep the recorded value and add an open question that gives both. Remove what no longer exists, with the links that name it, and open questions that are now answered. With review on, never change a `confirmed` value on a document's word alone: add the open question and ask.
5. **Ids are file names.** Ids are kebab-case, describe the thing, and never change once set. A new concept is a new file in the folder for its type, such as `objects/goods-receipt.md`. A step goes inside its process's `steps`.
6. **Write each link once**, on the end a reader would look at: who performs a step, what it uses, reads and writes, and what comes next, go on the step. Never write the same link on both ends.
7. **Capture the business's words and records.** For each object, record its `synonyms`, the words to `avoid` and why (in the body), its `states`, the `fields` people mention, and the `actions` people take on it with who may do them and which rules apply. Quote each rule's words in `quote` and put the full policy in the body. These are what coding agents need most.
8. **Keep the person's words** for `pain_points` and `opportunities`, with names swapped for roles.
9. **Use the conventions** in SCHEMA.md for `kind` and `properties` values, and follow its modeling guide. For example, an app is a `system`, the business record it keeps is an `object` with a `stored_in` link, an AI agent is a `system` that `performs` a step, a written policy is a rule while what people actually do goes on the steps, anything the person rules out of scope is an assumption starting "Out of scope:", a decision that hasn't taken effect yet is an assumption starting "Planned:", and a metric is a measurable outcome while a solution idea is an opportunity.
10. **Keep files tidy.** Keep the existing order, write links as `- { to: id, type: ... }` on one line each, and put new steps next to related ones. Quote any value that contains a comma, `: ` or `#`, especially inside `{ }`. Write each pain point and opportunity on its own line as a quoted string.
11. **Keep personal details out.** Bundles get shared.
    - Name people by role, not by name, unless the person asks for names. This applies inside quotes and `source` too.
    - Never copy details that identify a patient, customer, claimant or other individual, such as names, dates of birth, record numbers or plates, even when a source reads them out.
    - Never copy passwords, keys or account numbers.
    - Describe admissions of rule-breaking neutrally, such as "purchases are sometimes split to stay under the card limit", without saying who.

## The write loop

Every change to a bundle goes through these steps:

1. **Read** the files you'll change, and `ontokit context <bundle> <id>` for what they connect to.
2. **Draft** the changes.
3. **Summarize** them briefly: concepts, steps and links added, values changed, new open questions. For more than about 20 changes, give counts plus the most important ones. Take counts from what `ontokit validate` prints when it has run, not from memory.
4. **Get approval**, unless the person or the calling skill said to apply directly.
5. **Write** the files.
6. **Validate.** Run `ontokit validate <bundle>` if the command is available. In Claude Code, the OntoKit plugin also validates after every edit, including edits made with scripts, and reports errors. Otherwise, check by hand: every link end, `parent`, `applies_to` and action reference names an existing id, and every type is one from SCHEMA.md.
7. **Fix** any errors, then say what changed in one or two sentences.

`ontokit view <bundle>` opens the map in a browser and keeps running. Give the person the command; don't run it yourself.

When the person wants the bundle as a document to read, run `ontokit read <bundle>`, which prints it as Markdown, and save it to a file if they ask, rather than writing that document yourself. For a summary with judgment, such as the biggest pain points, use `ontokit-report`.

## When you build software for the business

When a bundle covers the area you're coding in, read it before you design or name anything:

- `ontokit search <bundle> <words>` finds the concepts a task is about, and `ontokit context <bundle> <id or words>` prints them in full with their rules, metrics, open questions and neighbours. Read that rather than the whole bundle.
- Before you change how the code treats an object, rule or system, `ontokit impact <bundle> <id>` lists what depends on it and why.
- To build a future, start from `ontokit spec <bundle> <future>`: ask its questions first, then turn its cases into tests. `ontokit types <bundle>` gives the objects as JSON Schema.
- Name code after the bundle's objects, fields and states, and never use an object's `avoid` words for it.
- Treat each object action as a requirement: who may do it, the states it moves between, the approval it needs and the rules it must enforce. Rules quote their policy; implement the quote, and cite the rule's id in a code comment or test name.
- A step's performer, what it reads and writes, and its `next` links say what the code must do and in what order. A future under `futures/` describes the change you may be building: `ontokit context <bundle> <id> --future <name>`.
- Where the bundle is assumed, unknown or has an open question about what you need, say so and ask, rather than guessing. When the code teaches you a fact the bundle lacks, such as the table an object is stored in, propose adding it through the write loop, or with the OntoKit MCP server's `propose` tool if it's connected, which drafts it on the git branch `ontokit/proposals` for a person to merge. Tell the person what you proposed.
- When the person asks whether the bundle helps, write questions with verified answers in `evals/` (see SCHEMA.md) from facts they confirmed, and give them `ontokit eval <bundle>` to run: it calls their agent several times per question.

## After a git merge

Two people's changes can merge cleanly in git and still disagree. If git left conflict markers, keep both sides' entries first. Then read the merged files as a whole: remove open questions that the other branch answered, merge concepts that mean the same thing into the older id (updating every reference), and add an open question where the branches contradict each other. Then run the write loop.

## Template for a new bundle

`<area>/index.md`:

```markdown
---
ontokit: 2
name: <area name>
description: <one sentence>
assumptions: []
open_questions: []
---
```

Then one file per concept, such as `<area>/processes/<id>.md` with `type: process`, `name` and `steps`, and `<area>/roles/<id>.md` with `type: role` and `name`.

## Actions

These skills build on this one: `ontokit-ingest` (turn documents into the bundle), `ontokit-interview` (ask about gaps), `ontokit-review` (confirm assumed facts), `ontokit-future` (plan a future state) and `ontokit-report` (summarize pain points, opportunities and changes). If they aren't installed, follow the same rules and loop directly.
