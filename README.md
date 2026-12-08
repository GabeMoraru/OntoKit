# OntoKit

A small, plain-text format for mapping how work actually gets done: the people, steps, systems, data, equipment, items and places involved, and how they connect. Teams use it to agree on the current process and the planned one before building automation or AI on top of it.

![The support triage example in the OntoKit viewer: the process runs across the top, and the people, systems, data and items it relies on sit in bands below, every link labelled](https://github.com/GabeMoraru/ontokit/raw/main/docs/viewer.png)

An ontology is a YAML file (`*.onto.yaml`) that an LLM can write from a conversation and that people can read, review and edit. Each file holds one state, such as `current` or `future`, and comparing two files shows what changes.

```yaml
ontology: 0.1
name: Support ticket triage
state: future
elements:
  triage:       { type: step, name: Triage ticket, kind: decision }
  triage-agent: { type: system, name: Triage agent, kind: ai-agent }
links:
  - { from: triage-agent, to: triage, type: performs }
```

It isn't an OWL or RDF ontology: it's a planning map, closer to a process diagram that also records where each fact came from and whether anyone has confirmed it. BPMN is built for running processes and is too heavy for an LLM to write from a conversation; a Mermaid diagram draws the flow but can't hold status, sources or data flow.

Everything runs on your machine. Nothing is uploaded, apart from what your AI agent sends to its own provider.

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

   **Any chatbot:** paste [`skills/ontokit/SKILL.md`](https://github.com/GabeMoraru/ontokit/blob/main/skills/ontokit/SKILL.md) and [`SCHEMA.md`](https://github.com/GabeMoraru/ontokit/blob/main/SCHEMA.md) into the chat, then say "Interview me about our refund process and write the map", or paste a transcript and say "Turn this into a map". Save the reply as `current.onto.yaml` and run `ontokit validate` on it.

## Use it

**Start here:** build a map by talking, or from a transcript, notes or an SOP. In Claude Code:

```
/ontokit:ontokit-interview our refund process
/ontokit:ontokit-ingest notes/kickoff-call.md
```

In other agents, ask for the skill by name, such as "Use the ontokit-interview skill on our refund process". Use your agent's most capable model: small ones miss goals and rules.

| Skill | What it does |
|---|---|
| `ontokit-ingest <file> [propose\|apply]` | Turns a transcript, notes or an SOP into the map |
| `ontokit-interview` | Asks about gaps, or builds a map from scratch |
| `ontokit-review` | Walks through assumed facts so you can confirm them |
| `ontokit-future` | Starts a future-state file from the current one |
| `ontokit-report` | Summarizes pain points, automation candidates, risks and changes |

Facts go in as confirmed, and real gaps stay as unknowns or open questions. There are two settings:

- **`review_facts`** is `off` by default. Turn it `on` for work with a team or stakeholders, and new facts go in as *assumed* until someone confirms them with `ontokit-review`.
- **Ingest mode** is `propose` by default: it shows the changes and waits for approval before writing. `apply` writes first, then shows what changed.

In Claude Code, both are plugin settings under `/config`, and the plugin needs Claude Code 2.1.271 or later. In other agents, say it in the request, such as "review facts on".

The skills run `ontokit validate` after each change. In Claude Code, the plugin also checks every edit automatically, using `python3`; where that command isn't on the PATH, as on some Windows setups, the skills' own check still runs.

Keep one map per process area, such as purchase-to-pay or support. Maps in one folder share ids, so the buyer or the ERP is the same element in procurement and inbound freight, and the skills never split or reorganize maps unless you ask. Give each map one owner who merges others' changes, and run `ontokit-review` after a merge, because two branches can merge cleanly in git and still contradict each other.

**Sensitive sources.** Skills keep personal details of patients, customers and staff out of maps, but the transcripts you ingest still contain them. Keep those source files out of shared repositories, and check that your agreement with your AI provider covers the data before you ingest it.

## Command line

```sh
ontokit validate "maps/*.onto.yaml"
ontokit diff current.onto.yaml future.onto.yaml
ontokit read maps/ > maps.md
ontokit view current.onto.yaml
ontokit view maps/
```

To try the viewer without writing a map, download an example and open it:

```sh
curl -LO https://raw.githubusercontent.com/GabeMoraru/ontokit/main/examples/support-triage/current.onto.yaml
ontokit view current.onto.yaml
```

`validate` expands patterns like `*.onto.yaml` itself, so they work in PowerShell too. Given a folder or several files, it also checks that an id the maps share has the same type and name in each. `view` on a folder shows all its current maps as one read-only map, so you can follow a handoff from one area to the next. Switch to the future maps, or open one map to edit, from the menu on the map's name. The viewer's Read tab shows the same text as `read`.

`read` prints a file or folder as a plain-language Markdown document, for anyone who would rather read the map than look at it: each process step by step, then every actor, system, data store and item with what it connects to, the notes, what isn't confirmed yet, and what a future file changes. It uses fixed templates, not an LLM, so the same map always gives the same text.

`view` opens a local page that draws the map as a left-to-right flow. The key filters by type and status and highlights pain points, the Review tab lists every unconfirmed fact with a Confirm button, and Edit mode adds, links and deletes elements, with undo for every change. A future file marks what it adds and changes against its `based_on` file, and a second `view` takes the next free port, so the current and future maps can be open side by side. Saving changes only the edited lines of the same file, keeps its comments, and keeps node positions in `<name>.layout.yaml` next to it. If the file changes on disk, for example because Claude edited it, the page reloads it, and it refuses to save over those changes.

## Contents

- [SCHEMA.md](https://github.com/GabeMoraru/ontokit/blob/main/SCHEMA.md): the format, element and link types, conventions and rules
- [schema.json](https://github.com/GabeMoraru/ontokit/blob/main/schema.json): JSON Schema for validation and editor autocomplete
- [examples/](https://github.com/GabeMoraru/ontokit/blob/main/examples): current and future pairs for one online store's order fulfillment and support triage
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
