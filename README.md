# OntoKit

A plain-text map of how a business works: its processes and steps, the roles and systems involved, the business objects they create and change, and the rules and measures that govern them. Stakeholders see it as a process diagram and confirm what's true; coding agents read it to learn the business's words, records and rules before they build.

![The inbound supply example in the OntoKit viewer: the steps for receiving goods run left to right in their frame, and the roles, systems and objects they rely on sit in bands below, every link labelled](https://github.com/GabeMoraru/ontokit/raw/main/docs/viewer.png)

A map is a **bundle**: a folder of Markdown files, one per concept, with the facts in YAML front matter and longer text in the body. An LLM can write it from a conversation, people review it in a pull request, and an agent reads only the files it needs.

```markdown
---
type: object
name: Purchase order
synonyms: [PO]
avoid: [order]
states: [draft, approved, sent, confirmed, received, closed, cancelled]
actions:
  approve: { name: Approve PO, by: [buyer], from: [draft], to: approved, approval: procurement-lead, rules: [po-approval-limits] }
links:
  - { to: erp, type: stored_in, ref: purchase order header and lines }
status: confirmed
source: Buyer walkthrough
---
In this business "order" means a customer order, so a purchase order is always "PO".
```

Every fact records where it came from and whether anyone has confirmed it, so a guess never looks like a fact, to a stakeholder or to an agent. A future state is a folder of only the files that change, so comparing it with today shows exactly what a project would change.

It isn't an OWL or RDF ontology: it's a working map, closer to a process diagram plus a glossary and a rulebook. Everything runs on your machine. Nothing is uploaded, apart from what your AI agent sends to its own provider.

## Install

1. **The command line tool.** It needs Python 3.10 or later. [uv](https://docs.astral.sh/uv/) installs Python for you if it's missing; `pipx install` works the same way.

   ```sh
   uv tool install git+https://github.com/GabeMoraru/ontokit
   ```

2. **The skills, for your AI agent.** Every agent gets the same skills from [`skills/`](https://github.com/GabeMoraru/ontokit/blob/main/skills).

   | Agent | Install |
   |---|---|
   | Claude Code | `/plugin marketplace add GabeMoraru/ontokit`, then `/plugin install ontokit@ontokit` |
   | GitHub Copilot CLI | `copilot plugin marketplace add GabeMoraru/ontokit`, then `copilot plugin install ontokit@ontokit` |
   | Codex | `codex plugin marketplace add GabeMoraru/ontokit`, then `codex plugin add ontokit@ontokit` |
   | Gemini CLI | `gemini extensions install https://github.com/GabeMoraru/ontokit` |
   | VS Code | Run **Chat: Install Plugin from Source** from the Command Palette and enter `https://github.com/GabeMoraru/ontokit` |
   | Cursor (now Grok Build), OpenCode, Windsurf and others | `npx skills add GabeMoraru/ontokit` |

   **Any chatbot:** paste [`skills/ontokit/SKILL.md`](https://github.com/GabeMoraru/ontokit/blob/main/skills/ontokit/SKILL.md) and [`SCHEMA.md`](https://github.com/GabeMoraru/ontokit/blob/main/SCHEMA.md) into the chat, then say "Interview me about how we receive goods and write the bundle".

## Map a business area

Build a bundle by talking, or from a transcript, notes or an SOP. In Claude Code:

```
/ontokit:ontokit-interview how we receive goods
/ontokit:ontokit-ingest notes/kickoff-call.md
```

In other agents, ask for the skill by name, such as "Use the ontokit-interview skill on how we receive goods". Use your agent's most capable model: small ones miss rules and metrics.

| Skill | What it does |
|---|---|
| `ontokit-ingest <file> [propose\|apply]` | Turns a transcript, notes or an SOP into the bundle |
| `ontokit-interview` | Asks about gaps, or builds a bundle from scratch |
| `ontokit-review` | Walks through assumed facts so you can confirm them |
| `ontokit-future` | Plans a future state: what gets automated, replaced or removed |
| `ontokit-report` | Summarizes pain points, automation candidates, risks and changes |

Facts go in as confirmed, and real gaps stay as unknowns or open questions. There are two settings:

- **`review_facts`** is `off` by default. Turn it `on` for work with a team or stakeholders, and new facts go in as *assumed* until someone confirms them with `ontokit-review`.
- **Ingest mode** is `propose` by default: it shows the changes and waits for approval before writing. `apply` writes first, then shows what changed.

In Claude Code, both are plugin settings under `/config`. In other agents, say it in the request, such as "review facts on". The skills run `ontokit validate` after each change, and in Claude Code the plugin also checks every edit automatically, using `python3`.

Give each bundle one owner who merges others' changes, and run `ontokit-review` after a merge, because two branches can merge cleanly in git and still contradict each other.

**Sensitive sources.** Skills keep personal details of patients, customers and staff out of bundles, but the transcripts you ingest still contain them. Keep those source files out of shared repositories, and check that your agreement with your AI provider covers the data before you ingest it.

## Build software with it

Keep the bundle in the repository it describes, and coding agents with the skills installed read it before they design or name anything. They can also be told to:

```sh
ontokit search inbound-supply "ship notice"       # which concepts a task is about
ontokit context inbound-supply purchase-order     # one concept in full, its rules and metrics, open questions, and what's next to it
ontokit context inbound-supply flag-late-po --future exception-agent
```

`context` prints a small, complete slice: the concept's fields, states and actions, the rules that apply with their quoted text, the metrics, the open questions and the concepts one link away. Agents name code after the bundle's objects, enforce its actions and rules, and ask where it is assumed or unknown instead of guessing. For an agent without the skills, put this in the repository's `AGENTS.md` or `CLAUDE.md`:

```markdown
Before you design or name anything in the business's domain, run `ontokit search <bundle> <words>` and `ontokit context <bundle> <ids>`.
Use the bundle's words, enforce its actions and rules, and ask about anything assumed, unknown or listed as an open question.
When the code and the bundle disagree, say so and propose a change to the bundle.
```

More for developers:

```sh
ontokit impact inbound-supply three-way-match     # what depends on a rule, object or system, why, and who to tell
ontokit spec inbound-supply exception-agent       # a build spec for a future: questions to ask first, acceptance cases, rules, tool definitions
ontokit types inbound-supply > types.schema.json  # JSON Schema for each object, with its states and allowed transitions
ontokit eval inbound-supply                       # ask an agent the questions in evals/ with and without the bundle, and compare
```

`eval` runs `claude -p` unless you give another command with `--agent`, four times per question, so it uses your agent's own plan or key. The command reads a prompt on stdin and prints its answer.

### MCP server

`ontokit mcp` serves the bundles under a folder to any MCP client, on your machine, over stdio. It needs one extra package:

```sh
uv tool install --force "ontokit[mcp] @ git+https://github.com/GabeMoraru/ontokit"
claude mcp add ontokit -- ontokit mcp path/to/repository
```

Its tools are `search`, `get`, `context`, `impact` and `propose`. With `propose`, an agent drafts a fact it learned or a question the bundle leaves open. The draft is a commit on the git branch `ontokit/proposals`, always marked assumed and with its source, and your files don't change. Review the branch like any other, merge what's right, and confirm it with `ontokit-review`.

## Command line

```sh
ontokit validate examples/inbound-supply
ontokit diff examples/inbound-supply exception-agent
ontokit read examples/inbound-supply > inbound-supply.md
ontokit view examples/inbound-supply
ontokit review examples/inbound-supply --owner buyer
ontokit migrate old-maps/ inbound-supply/
```

`validate` checks every file, every reference and each future, and lists what each future changes. Given a folder, it checks every bundle under it.

`read` prints the bundle as a plain-language Markdown document, for anyone who would rather read it than look at it: the metrics, each process step by step, then every object, role, system, piece of equipment and place with what it connects to, the rules, the notes, what isn't confirmed yet, and what each future changes. It uses fixed templates, not an LLM, so the same bundle always gives the same text.

`view` opens a local page that draws the bundle as a map: each process left to right in its own frame, with what it relies on below. Each process also has a view of its own. The key filters by type and status and shows where the pain points are, the Objects tab draws each object's states and the actions that move it between them, and Edit mode adds, links and deletes, with undo for every change. Saving writes each change to the file it belongs in, changing only the edited lines, and keeps node positions in `.layout.yaml`. The menu on the bundle's name opens a future, read-only, with what it adds and changes marked, and a Changes tab that says what is different for each role. If a file changes on disk, for example because an agent edited it, the page reloads, and it refuses to save over those changes.

`review` opens the same page on the facts that still need someone's word, written as plain sentences. Each role gets its own, confirms or corrects them, and can set a date to be asked again. The file records who confirmed what and when. `--owner` takes a role's id, and leaving it out shows everyone's.

`migrate` turns version 1 maps (`.onto.yaml`) into a bundle, with each future file as a future, and validates the result.

## Contents

- [SCHEMA.md](https://github.com/GabeMoraru/ontokit/blob/main/SCHEMA.md): the format, concept and link types, conventions and rules
- [schema.json](https://github.com/GabeMoraru/ontokit/blob/main/schema.json): JSON Schema for validation
- [examples/inbound-supply/](https://github.com/GabeMoraru/ontokit/blob/main/examples/inbound-supply): a fictional distributor's inbound supply, with a future where an AI agent chases late POs
- [SPEC.md](https://github.com/GabeMoraru/ontokit/blob/main/SPEC.md): design and decisions

## Development

OntoKit is maintained by its author and isn't accepting contributions.

```sh
pip install -e ".[test]"
pytest
```

The skill keeps its own copy of `SCHEMA.md` and `schema.json` in `skills/ontokit/references/`. After changing either file, copy it there. A test fails if the copies differ.

## License

[MIT](LICENSE). The viewer bundles [Cytoscape.js](https://js.cytoscape.org) and [dagre](https://github.com/dagrejs/dagre), both MIT.
