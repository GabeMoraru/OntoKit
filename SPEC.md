# OntoKit: Spec

> Source of truth for the project. When a decision changes, edit this file in place and delete what is stale. Don't keep a history here; git does that.

## Problem

Software and AI projects get built on top of existing processes, systems and records, which are often undocumented and messy. Teams start building before they agree on how the work happens today, what the business's words mean, where its records live and which rules apply. Coding agents make this worse: they build fast, and they guess the domain from code. A shared map of the business, which stakeholders can review and agents can read, fixes both.

## What it is

Four layers. Each one only depends on the layers above it, and anyone can replace the tools with their own.

1. **Format.** A bundle: a folder of Markdown files with YAML front matter, one per concept, that an LLM can write from a conversation, people can review in a pull request, and agents can read a file at a time. See [SCHEMA.md](SCHEMA.md) and [schema.json](schema.json).
2. **CLI.** A small Python package, `ontokit`: `validate`, `diff`, `read`, `view` and `review` for people, `search`, `context` and `impact` for agents, `spec`, `types` and `eval` for developers, `mcp` to serve a bundle to agents over MCP, and `migrate` from version 1.
3. **Skills and plugin.** Agent skills that build and maintain bundles with a person and tell coding agents how to use them, packaged as a Claude Code plugin. The skills use the open [Agent Skills](https://agentskills.io) format, so other agents can use them too.
4. **Viewer.** `ontokit view` serves a local page that draws the bundle as a process map, asks each role to sign off its facts, and saves edits back to the files. Nothing is hosted.

## Who it's for

- **Business stakeholders** see their processes as a diagram or a plain-language read-out, confirm or correct what an AI wrote, and compare today with a planned future.
- **Developers and coding agents** get the business's vocabulary, records, actions and rules as small files they can search, so the code uses the right words, enforces the right rules and asks where the map is unsure.

## Repo layout

```
.claude-plugin/           Claude Code plugin.json, which also holds the validation hooks, and marketplace.json (the repo is its own marketplace)
plugin.json               Agent Plugins manifest, for Codex, GitHub Copilot, VS Code, Kiro and Cursor (now Grok Build)
gemini-extension.json     Gemini CLI extension manifest
skills/ontokit/           core skill; references/ holds copies of SCHEMA.md and schema.json
skills/ontokit-<action>/  ingest, interview, review, future, report
scripts/check_onto.py     the hook's script: validates the bundle around a changed file, after edits and at the end of each turn
SCHEMA.md, schema.json    the format: its guide and its JSON Schema
examples/inbound-supply/  a fictional distributor's inbound supply, with one future
docs/                     the README's screenshot
src/ontokit/              core.py (load, check, compare), read.py (read-out, search, context), facts.py (facts as sentences, changes per role), migrate.py, impact.py, propose.py, mcp.py, spec.py (specs and types), evals.py, cli.py, viewer/
tests/                    pytest suite, and the example's read-out that a test compares against
```

## How the skills work

- **`ontokit` (core)** holds the format rules, the write loop and how to use a bundle while coding. Claude loads it whenever a bundle is involved.
- **Actions** run only when a person calls them: `ontokit-ingest` (turn a transcript, notes or an SOP into the bundle), `ontokit-interview` (ask about gaps), `ontokit-review` (confirm assumed facts), `ontokit-future` (plan a future state) and `ontokit-report` (summarize pain points, opportunities and changes). Ingest and interview create the bundle if there isn't one.
- **Every write follows one loop:** propose the change, show a short summary, get approval, save, validate, fix.
- **Facts** go in as `confirmed` by default, with `source` set. With the `review_facts` setting on, they go in as `assumed` until a person confirms them. Either way, the agent's own inferences and hedged statements are assumed, real gaps become `unknown` concepts or open questions, a newer source that corrects a fact updates it, and a real disagreement becomes an open question. With review on, a confirmed fact changes only on the person's say.
- **Bundles stay as the person set them up.** Skills never split, merge, move or rename bundles or concept files on their own.
- **History** lives in git and in `source` fields, not in the files.
- **Personal details** of patients, customers or other individuals never go into a bundle, and names of staff appear only as roles.

## Principles

- **The format comes first.** The files are the product, and tools only consume them.
- **One fact, one place.** Each concept is one file and each link is written once, so edits are small and merges rarely conflict.
- **Keep it small.** A short list of core types covers most businesses. Resist adding more.
- **Make it easy for LLMs.** Plain Markdown and YAML, readable ids that are file names, few required fields.
- **Keep it generic.** It should work for any industry, team size or process.
- **Keep the code simple.** Use the fewest files and dependencies that work.

## Decisions

| Topic | Decision | Why |
|---|---|---|
| File format | A folder of Markdown files with YAML front matter, one concept per file, the file name as its id; `index.md` with `ontokit: 2` marks the bundle. Validated by a JSON Schema per kind of file. | Agents read and edit one small file instead of a whole map, which keeps their context small and their edits safe. Markdown bodies hold the long text (policies, definitions) that YAML handles badly. Each file shows up on its own in a pull request, so stakeholders review facts where they changed. Version 1's single YAML file grew past what an agent edits reliably. |
| Concept types | Eight: process (holding its steps), role, system, object, rule, metric, location, asset, plus a free-text `kind`, `tags` and `properties` | A fixed set means any tool can understand any bundle. Version 1's `actor`, `data` and `item` became `role` and `object`: a business object is both the record a system keeps and the thing that moves through the work, and splitting them confused every map. Rules and metrics became concepts, so they have ids, owners and links. |
| Objects | Objects hold `synonyms`, `avoid`, `states`, `fields` and `actions` (who may do what, between which states, with which approval and rules) | This is the domain knowledge coding agents lack: the business's words, its records and what may change them. It stays descriptive: an action says who may do it and what it needs, not how. |
| Link types stay at 10 | performs, next, uses, reads, writes, feeds, stored_in, owns, located_at, related. A link is written on one end, and has that end's status unless it says otherwise. | The direction data flows is the main input for scoping integrations. `stored_in` with `ref` ties an object to the table or sheet that holds it. One home per link keeps facts from disagreeing; inherited status keeps confirmed files short. |
| Uncertainty | `status` and `source` on concepts, steps, links, fields and actions; a missing status means assumed. Skills mark stated facts `confirmed` unless the person turns `review_facts` on, and then only a person confirms. `assumptions` and `open_questions` in `index.md` point at the ids they concern. | LLM-written maps have gaps. Guesses must never look like facts, to a stakeholder or to a coding agent, and the next session must see what's unfinished. |
| Automation | Systems (including `kind: ai-agent`) can `perform` steps | Future states need non-human performers. |
| Futures | `futures/<name>/` holds an `index.md` (`future:`, `removes`, notes) and whole copies of only the concept files that change, overlaid by id on the current files when loaded. A future's notes add to the bundle's, and the bundle's notes about what it removes are dropped. | A future can't go stale: it always applies to today's files, so no hash is needed. Its folder shows exactly what changes, and a bundle can have several alternative futures. |
| Scope and size | One bundle per business area. Concept files stay small; a bundle typically holds 40 to 120 concepts and steps. | `search` and `context` let an agent read the part it needs, so a bundle can be larger than a version 1 file, while each edit stays one small file. |
| Agent commands | `ontokit search <bundle> <words>` ranks concepts and steps by whole-word matches on id, name, synonyms and text. `ontokit context <bundle> <ids or words>` prints each concept in full with the rules and metrics that apply to it, its open questions, and a list of what is within `--depth` links. Both work on a future with `--future`. | An agent needs a small, complete slice of the business before it builds, not the whole map. Plain text from the CLI works with every agent. |
| Impact | `ontokit impact <bundle> <ids or words>` follows dependencies in one direction: what reads, writes, follows, is stored in, is governed by or refers to the thing, two steps out by default, with the reason for each and the roles to tell. | Before changing a rule or an object, an agent needs what the change could break, not everything nearby. |
| MCP server | `ontokit mcp [folder]` serves the bundles under a folder over stdio with five tools: `search`, `get`, `context`, `impact` and `propose`. It uses the official Python SDK, installed only with the `mcp` extra. | It reaches agents that have no shell. The SDK keeps up with the protocol, which changed its handshake in 2026, and people who only use the CLI don't install its dependencies. |
| Proposals | `propose` merges an agent's change into the concept's file and commits it to the git branch `ontokit/proposals`, in a temporary checkout, so the working files don't change. Everything it adds or changes is `assumed` with its `source`, whatever the agent asks for, and a proposal that would make the bundle invalid is refused. It can also add an open question. It never deletes. | An agent learns facts while it codes, and a person decides what is true. Merging the branch accepts the draft into the bundle, and `ontokit-review` confirms it. |
| Build specs | `ontokit spec <bundle> <future>` prints what changes, what to ask first, the assumptions, the systems and objects it connects to, Given/when/then cases for each changed step and for each action on the objects it writes, the rules quoted with their sources, and those actions as MCP tool definitions. Fixed templates, no LLM. | The spec is as sure as the bundle and no surer: what isn't confirmed is a question at the top. It is Markdown, so it works as input to any coding agent or spec tool. |
| Types | `ontokit types <bundle>` prints JSON Schema (draft 7) with a definition per object. A field that refers to another object holds its key, `state` lists the states, and `x-actions` holds the allowed transitions. | Every language has a generator from JSON Schema, so OntoKit needs none of its own. |
| Evals | `evals/*.yaml` holds questions with verified answers. `ontokit eval <bundle>` runs any agent command (`claude -p` by default) on each question in an empty folder and in one with the bundle, without its answers, then has the same command grade both. | It shows whether a bundle earns its keep. An LLM grades because answers are sentences; the agent the person already has does it, so there's no key to set up. |
| Settings | Two plugin `userConfig` options: `ingest_mode`, `propose` (default) or `apply`, and `review_facts`, `off` (default) or `on`. A single run can override either, and agents without `userConfig` use the defaults. | `userConfig` is Claude Code's built-in way to ask for and store plugin settings. |
| Commands | Skills only, no `commands/` folder | Claude Code has merged commands into skills. |
| Other agents | Three manifests over one `skills/` folder: `.claude-plugin/` for Claude Code, a root `plugin.json` in the [Agent Plugins](https://agent-plugins.org) format for Codex, GitHub Copilot, VS Code, Kiro and Cursor (now Grok Build), and `gemini-extension.json` for Gemini CLI. Copilot CLI and Codex install through `.claude-plugin/marketplace.json`. Any other agent installs the skills with `npx skills add`. The validation hook is Claude Code only, so it is written inside `.claude-plugin/plugin.json`; elsewhere the write loop runs `ontokit validate`. A test keeps the manifest versions equal to the package version. | Each agent installs from the same repo with its own command, and the skills stay in one place. Hooks have no portable format. |
| Skill names and arguments | Action skills are named `ontokit-<action>`, and skill text never uses `$ARGUMENTS`. | Other agents use the bare skill name, so short names like `review` would clash. |
| Validation hook | After a write or edit to a `.md` file, the hook validates the bundle it is in. When Claude finishes a turn (`Stop`), it validates the bundles holding `.md` files changed in the last 10 minutes, because agents often edit with scripts. On errors it exits with code 2 so Claude sees and fixes them, once per turn; at the end of a turn the message tells Claude to fix only files it changed. It imports the validator if this Python can, and otherwise runs the `ontokit` command. With neither, it says so once a day. | Errors get fixed in the same turn, and a missing dependency never blocks editing or goes unnoticed. |
| Schema copies | SCHEMA.md and schema.json at the root are the source of truth. The core skill holds copies, and a test fails if they differ. | Skills must work on their own when copied into other agents. |
| Viewer | Local server from Python's standard library, one HTML page, Cytoscape.js and dagre bundled. The server compiles the bundle into one graph for the page, with rules and metrics shown beside the map rather than on it. A save takes the page's whole graph and writes each change back to the file it belongs in: an existing link stays in the file it's written in, a new one goes on its `from` end (or on the step, for `performs`), a new concept gets a file in its type's folder, a deleted one loses its file, and a process takes its steps with it. Positions go to `.layout.yaml`. A future opens read-only (`?future=` or `--future`) and marks what it adds, replaces and changes against the current state, using `changes()` from `core.py`; the menu on the bundle's name moves between states. The link rules come from the server, so the page and `ontokit validate` agree. A Read tab shows the read-out. | No build step, no hosting, and the files stay the single source of truth. A future is edited in its files, where its overlay rules are visible. |
| Views for people who weren't in the room | **Review** says each unconfirmed fact as one sentence, one concept at a time, and asks the role that answers for it (its owner, else who does the step, else who owns what the rule is about) to confirm or correct it. A correction becomes an open question, because the page can't know which field it changes. **Objects** draws an object's states as a line, with its actions as the moves between them and a note on any state nobody said how to reach. **Changes** lists, for a future, what goes away, what is new and what changes for each role. `ontokit review --owner buyer` opens the first; `#review=`, `#objects=` and `#changes=` links open each one. The sentences are fixed templates in `facts.py`, not an LLM. | People can confirm a sentence about their own work; few can confirm a diagram. |
| Sign-off | `verified` lists who confirmed something and when; `stale_after` is the day to ask again. Both sit beside `status`. Something past its day is asked again in Review and counted by `validate`, but stays confirmed. | A bundle has to say who stands behind a fact and when that runs out. The names follow OKF. |
| Viewer layout | Each process has a view of its own; the view of all of them shows the steps only. A single process with over 40 elements opens that way too. The steps form a spine, left to right along `next` links (dagre), or top to bottom with the orientation toggle, each process in its own frame. Everything the process relies on sits below the spine in bands, nearest first: roles, systems, objects, then assets and places. Each element sits in the gap between the step columns nearest the middle of what it links to. Spacing follows density. Lines run at right angles, each in its own lane, and carry their verbs. Arrowheads mean information moves (reads, writes, feeds); relationships (performs, uses, owns, stored in, located at) are plain lines. | People read the flow first, then look down from a step to see who does it and what it uses. |
| Viewer saves | A save changes only the lines that were edited in each file, keeping comments and flow-style links. A save is refused if any Markdown file in the bundle changed on disk since it was loaded, if the edited graph has errors, or if a file's new text wouldn't read back as exactly what was meant; with no unsaved edits, the page reloads by itself. Until then, every edit can be undone, one step at a time. | Small diffs, no merge conflicts from rewrites, and the viewer never overwrites an agent's edits. |
| Read-out | `ontokit read <bundle>` prints the bundle as Markdown, built from fixed sentence templates with no LLM, so the same files always give the same text: metrics, a section per process with its steps in flow order, then objects with their fields, states and actions, roles, systems, equipment, places, rules, notes, what isn't confirmed yet, and what each future changes. A test compares the example's read-out with a checked-in copy. | People and agents that would rather read than look at a diagram get the whole bundle as text. Template prose doesn't summarize or rank; `ontokit-report` does that. |
| Migration | `ontokit migrate <map or folder> <new folder>` turns version 1 maps into a bundle: actors become roles, data and items become objects (data with a parent gets a `stored_in` link), process-kind steps become processes, consumes and produces become reads and writes, rules and goals become rule and metric files. Each non-current state becomes a future holding what changed. It refuses a folder that isn't empty, and validates the result. | Existing maps keep working, and the conversion is one command anyone can check. |
| YAML library | `ruamel.yaml` only: its safe loader for reading, its round-trip mode for viewer saves and migration. Files are always read and written as UTF-8. | One dependency. Duplicate keys are an error, viewer saves keep comments and key order, and Windows reads files the same way as macOS. |
| Plain chatbots | Paste the core `SKILL.md` and `SCHEMA.md` into the chat | A separate prompt file would drift from the skill. |
| No `bin/` folder | Scripts live in `scripts/` and run through `${CLAUDE_PLUGIN_ROOT}` | claude.ai and Cowork don't install plugins that have a `bin/` folder. |

## Status

2.0 replaces the single-file format with bundles, adds objects with fields, states and actions, rules and metrics as concepts, futures as overlays, the agent commands `search`, `context` and `impact`, an MCP server with proposals, build specs, types and evals for developers, and `migrate`. Live data connections, running processes and permissions are out of scope.

## Deferred

Left out for now. Add one only when real use shows it's needed.

| Item | Why it's deferred |
|---|---|
| Drift checks against code or databases (`stored_in` refs that no longer exist) | Needs a connector per kind of system. |
| Exports to RDF, OWL or BPMN | Nobody has asked yet. |
| Imports across bundles | They need a resolver, and validate, diff and saves would all span bundles. |
| Numeric confidence scores | LLMs produce arbitrary numbers. `status` is more honest. |
| BPMN gateways and event subtypes | `kind: decision` plus `condition` on `next` links covers real cases. |
| Diagram positions in concept files | They add noise to diffs and mean nothing to an LLM. |
| User-defined concept types | They break interoperability between tools. `kind` and `properties` give the flexibility instead. |
