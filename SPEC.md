# OntoKit: Spec

> Source of truth for the project. When a decision changes, edit this file in place and delete what is stale. Don't keep a history here; git does that.

## Problem

AI and automation projects get built on top of existing processes, systems and data, which are often undocumented and messy. Teams start building before they agree on how the work happens today, where the data lives, and what should change. An ontology is a map of the things in a process and how they connect. Agreeing on one before you build makes scoping easier and avoids rework.

## What it is

Four layers. Each one only depends on the layers above it, and anyone can replace the tools with their own.

1. **Format.** A plain-text YAML file (`*.onto.yaml`) that an LLM can write from a conversation and that people can read and review. See [SCHEMA.md](SCHEMA.md) and [schema.json](schema.json).
2. **CLI.** A small Python package, `ontokit`, with `validate`, `diff`, `read` and `view`. Each works on a file; `validate`, `read` and `view` also work on a folder of related files.
3. **Skills and plugin.** Agent skills that build and maintain files with a person, packaged as a Claude Code plugin. The skills use the open [Agent Skills](https://agentskills.io) format, so other agents can use them too.
4. **Viewer.** `ontokit view` serves a local page that draws the map and saves edits back to the same file. Nothing is hosted.

## Repo layout

```
.claude-plugin/           Claude Code plugin.json, which also holds the validation hooks, and marketplace.json (the repo is its own marketplace)
plugin.json               Agent Plugins manifest, for Codex, GitHub Copilot, VS Code, Kiro and Cursor (now Grok Build)
gemini-extension.json     Gemini CLI extension manifest
skills/ontokit/           core skill; references/ holds copies of SCHEMA.md and schema.json
skills/ontokit-<action>/  ingest, interview, review, future, report
scripts/check_onto.py     the hook's script: validates .onto.yaml files after edits and at the end of each turn
SCHEMA.md, schema.json    the format: its guide and its JSON Schema
examples/                 two current and future pairs, for two areas of one online store
docs/                     the README's screenshot
src/ontokit/              the CLI package, the read-out and the viewer
tests/                    pytest suite, and the examples' read-out that a test compares against
```

## How the skills work

- **`ontokit` (core)** holds the format rules and the write loop. Claude loads it whenever an `.onto.yaml` file is involved.
- **Actions** run only when a person calls them: `ontokit-ingest` (turn a transcript, notes or an SOP into the map), `ontokit-interview` (ask about gaps), `ontokit-review` (confirm assumed facts), `ontokit-future` (start a future file from the current one) and `ontokit-report` (summarize pain points, opportunities and changes). Ingest and interview create the file if there isn't one.
- **Every write follows one loop:** propose the change, show a short summary, get approval, save, validate, fix.
- **Facts** go in as `confirmed` by default, with `source` set. With the `review_facts` setting on, they go in as `assumed` until a person confirms them. Either way, guesses and hedged statements get no status, real gaps become `unknown` elements or open questions, a newer source that corrects a fact updates it, and a real disagreement becomes an open question. With review on, a confirmed fact changes only on the person's say.
- **Files stay as the person set them up.** Skills never split, merge, move or rename maps on their own. New facts go into the file for their area, and a new file is made only when the person asks to map a new area. Past about 150 elements a skill suggests splitting by process area once, and splits only with the person's OK, one file per area they name.
- **History** lives in git and in `source` fields, not in the file. Skills don't bump `updated`, because it conflicts on every parallel edit.
- **Personal details** of patients, customers or other individuals never go into a map, and names of staff appear only as roles.

## Principles

- **The format comes first.** The schema is the product, and tools only consume it.
- **Keep it small.** A short list of core types covers most processes. Resist adding more.
- **Make it easy for LLMs.** Use a flat structure and readable ids, and keep the required fields to a minimum.
- **Keep it generic.** It should work for any industry, team size or process.
- **Keep the code simple.** Use the fewest files and dependencies that work.

## Decisions

| Topic | Decision | Why |
|---|---|---|
| File format | YAML, validated by a JSON Schema | LLMs write YAML reliably. It reads well in diffs and reviews, and it supports comments. JSON Schema works in any language and editor. |
| Element types | A fixed core set, plus a free-text `kind`, `tags` and `properties` | A fixed set means any tool can understand any file. The free-text fields add detail without breaking that. |
| Current vs future | One complete file per state (for example `current.onto.yaml` and `future.onto.yaml`), using the same ids | Each file stands alone and can be rendered alone. Matching ids show what changed. This also allows more than one future option. |
| Element types stay at 7 | New needs go into fields, `kind`, property conventions or top-level sections | More types make files harder for LLMs to write and for tools to support. |
| Link types stay at 11 | Keep `reads` and `writes` separate from `uses` | The direction data flows is the main input for scoping integrations. |
| Uncertainty | `status` and `source` on elements and links, and `source` on notes and goals; a missing status means assumed. Skills mark stated facts `confirmed` unless the person turns `review_facts` on, and then only a person confirms. Top-level `assumptions` and `open_questions` point at the elements they concern. | LLM-written maps have gaps. Guesses must never look like facts, and the next session must see what's unfinished. Most people want a clean map, so reviewing every fact is opt-in, for team and stakeholder work. |
| Automation | Systems (including `kind: ai-agent`) can `perform` steps | The format exists to plan AI and automation, so future states need non-human performers. |
| File scope | One file per process area per state; future files record `based_on` with a content hash | A process area is about 10,000 to 15,000 tokens, which an LLM can read and edit in one pass; a whole business is not. A hash catches any change to the current file, even on the same day, and doesn't conflict in merges. It ignores `status`, so confirming facts in the current file doesn't make its future files look stale. |
| Several areas | Files of the same state in one folder share ids, as current and future files do. Each file repeats the shared elements it uses, so it stands alone. `validate` on a folder checks that a shared id has one type (error) and one name (warning); `view` on a folder combines one state's files into a read-only map, taking each shared element from the file that describes it most fully, and from there opens any one file to edit. A file opened that way can't be saved with an id whose type another file of its state gives differently, and the page says where a shared element's name or status differs. | Areas share actors, systems, data and items, which are about half of every map. Shared ids keep those from drifting and make handoffs visible, with no new syntax, no resolver and no edits that span files. Skills, not the format, stop splitting at process areas, because agents left free to reorganize keep making files smaller. |
| Settings | Two plugin `userConfig` options: `ingest_mode`, `propose` (default) or `apply`, and `review_facts`, `off` (default) or `on`. A single run can override either, and agents without `userConfig` use the defaults. No settings file of our own. | `userConfig` is Claude Code's built-in way to ask for and store plugin settings. Files are found by their extension, so nothing per project is needed. |
| Commands | Skills only, no `commands/` folder | Claude Code has merged commands into skills. |
| Other agents | Three manifests over one `skills/` folder: `.claude-plugin/` for Claude Code, a root `plugin.json` in the [Agent Plugins](https://agent-plugins.org) format for Codex, GitHub Copilot, VS Code, Kiro and Cursor (now Grok Build), and `gemini-extension.json` for Gemini CLI. Copilot CLI and Codex install through `.claude-plugin/marketplace.json`, which they read too. Any other agent installs the skills with `npx skills add`. The validation hook is Claude Code only, so it is written inside `.claude-plugin/plugin.json` and there is no `hooks/hooks.json`; elsewhere the write loop runs `ontokit validate`. A test keeps the manifest versions equal to the package version. | Each agent installs from the same repo with its own command, and the skills stay in one place. Hooks have no portable format, so they aren't worth one file per agent. Gemini CLI and Codex both load `hooks/hooks.json` from a plugin, and Gemini warns about Claude Code's event names at every start. |
| Skill names and arguments | Action skills are named `ontokit-<action>`, and skill text never uses `$ARGUMENTS`. | Other agents use the bare skill name, so short names like `review` would clash. Claude Code appends the arguments itself when a skill has no placeholder, and other agents never fill one in. |
| Validation hook | After a write or edit, the hook validates that `.onto.yaml` file. When Claude finishes a turn (`Stop`), it validates `.onto.yaml` files changed in the last 10 minutes, because agents often edit with scripts. On errors it exits with code 2 so Claude sees and fixes them, once per turn. At the end of a turn the message tells Claude to fix only files it changed and to report the others, such as a pulled map with a merge conflict. It imports the validator if this Python has ruamel.yaml and jsonschema, and otherwise runs the `ontokit` command, because pipx and uv keep their packages to themselves. With neither, it says so once a day and otherwise does nothing. | Errors get fixed in the same turn, a missing dependency never blocks editing or goes unnoticed, and a Bash call doesn't pay for a scan of the whole tree. The scan skips dot folders and build output. |
| Schema copies | SCHEMA.md and schema.json at the root are the source of truth. The core skill holds copies, and a test fails if they differ. | Skills must work on their own when copied into other agents. |
| Viewer | Local server from Python's standard library, one HTML page, Cytoscape.js and dagre bundled. Positions are saved to `<name>.layout.yaml`. A file with `based_on` shows what it adds, replaces, changes and removes against that file, using `changes()` from `core.py`. The link rules come from the server, so the page and `ontokit validate` agree. On a folder, one server shows each state's combined map and every file, and the menu on the map's name moves between them; area chips show and hide each file's elements, and a ring marks an element several files share. A Read tab shows the read-out of what is on screen, unsaved edits included. | No build step, no hosting, and the YAML file stays the single source of truth. Editing stays one file at a time, so no save spans files. |
| Viewer layout | The steps form a spine, left to right along `next` links (dagre), or top to bottom with the orientation toggle. Everything the process relies on sits below the spine in bands, nearest first: actors, systems, data, items, then assets and places. Each element sits in the gap between the step columns nearest the middle of what it links to. Spacing follows density: the room between step columns grows with the lanes the busiest supporting element needs beside it, and the gap above each band grows with the lines that run in it, so sparse maps stay compact. Each band sits on a light ground titled with its type. Every link is drawn and no two lines share a stretch: lines run at right angles, each leaves a step from its own point along the step's edge, runs in its own lane in the gap above the band it enters, and enters the element at its own point. Lines from a step with another step below it go round that step. Arrowheads mean information or an item moves (reads, writes, consumes, produces, feeds); relationships (performs, uses, owns, located at) are plain lines. Every line carries its verb, placed clear of elements and other verbs, and the key can turn the verbs off. The side panel collapses. A map opens with all of it in view; one too big for that opens at a readable size, at the start of the flow. Maps over 40 elements open showing steps only. | People read the flow first, then look down from a step to see who does it and what it uses. Keeping every supporting element on one side keeps their links to each other short. |
| Viewer saves | A save changes only the lines that were edited. Saving with no content changes writes only the layout file. The viewer never changes `updated`. A save is refused if the file changed on disk since it was loaded, or if the new text wouldn't read back as exactly what the page sent; with no unsaved edits, the page reloads the file by itself. Until then, every edit can be undone, one step at a time. | Small diffs, no merge conflicts from rewrites, and the viewer never overwrites Claude's edits. |
| Read-out | `ontokit read <file or folder>` prints the map as Markdown, built from fixed sentence templates with no LLM, so the same files always give the same text. It has a section per process with its steps in flow order, then each element by type with every link in both directions, the notes, what isn't confirmed yet, what a future file changes against its `based_on` file, and, for a folder, the ids its files share and the handoffs between them. Steps follow `next` links depth first from each step nothing leads into, so a branch reads as one run; everything else keeps file order. Properties print as key and value. A test compares the examples' read-out with a checked-in copy. | People and agents that would rather read than look at a diagram get the whole map as text. Template prose doesn't summarize or rank; `ontokit-report` does that. |
| YAML library | `ruamel.yaml` only: its safe loader for reading, its round-trip mode for viewer saves. Files are always read and written as UTF-8. | One dependency. Duplicate keys are an error instead of a silently dropped element, viewer saves keep comments, flow-style links and key order, and Windows reads files the same way as macOS. |
| Plain chatbots | Paste the core `SKILL.md` and `SCHEMA.md` into the chat | A separate prompt file would drift from the skill. |
| No `bin/` folder | Scripts live in `scripts/` and run through `${CLAUDE_PLUGIN_ROOT}` | claude.ai and Cowork don't install plugins that have a `bin/` folder. |

## Status

Complete at 1.3.0. 1.1 added folders of related files, 1.2 the plain-language read-out, and 1.3 both in the viewer. No other features are planned. Live data connections, running processes and permissions are out of scope.

## Deferred

Left out of the format for now. Add one only when real use shows it's needed.

| Item | Why it's deferred |
|---|---|
| Actions (named operations that change elements) | They make the format executable rather than descriptive. That belongs to a platform, not a planning map. |
| Imports and `file:id` references across files | They need a resolver, and validate, diff, saves and `based_on` hashes would all span files. Shared ids cover the need. |
| Numeric confidence scores | LLMs produce arbitrary numbers. `status` is more honest. |
| Cost and benefit estimates | They belong in a business case. `goals` hold the targets. |
| BPMN gateways and event subtypes | `kind: decision` plus `condition` on `next` links covers real cases. |
| Diagram positions in the file | They add noise to diffs and mean nothing to an LLM. Renderers use a separate layout file. |
| Process-mining event logs and column-level lineage | Too detailed for a map built from interviews. |
| User-defined element types | They break interoperability between tools. `kind` and `properties` give the flexibility instead. |
