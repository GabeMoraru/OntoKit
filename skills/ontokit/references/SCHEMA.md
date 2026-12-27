# OntoKit Format (2)

> Source of truth for the format. [`schema.json`](schema.json) must stay in step with this file. [`examples/inbound-supply/`](examples/inbound-supply/) is a complete bundle with one future.

## A bundle

A bundle is a folder of Markdown files with YAML front matter. It maps one business area, such as inbound supply, so that people can review it and coding agents can read it.

```
inbound-supply/
  index.md                   the bundle: name, description, assumptions, open questions
  processes/receive.md       one concept per file; the file name is its id
  roles/buyer.md
  systems/erp.md
  objects/purchase-order.md
  rules/three-way-match.md
  metrics/otif.md
  locations/main-dc.md
  assets/handheld-scanner.md
  futures/exception-agent/   a future state: only what it changes
  evals/questions.yaml       questions with verified answers, for `ontokit eval`
  .layout.yaml               diagram positions, written by the viewer
```

`index.md` holds `ontokit: 2` (required), `name` (required), `description`, `assumptions` and `open_questions`. Its body is free text about the bundle.

Every other `.md` file is one **concept**. Its id is the file name without `.md`, and its front matter needs `type` and `name`. The body is free Markdown: longer description, the full text of a rule, examples. The folder names above are the convention, not a rule: a concept's `type` says what it is, and files can be grouped in any folders. Dot folders, `README.md` and the files under `futures/` aren't concepts of the bundle.

```markdown
---
type: process
name: Receive goods
status: confirmed
source: Receiving walkthrough
links:
  - { to: main-dc, type: located_at }
steps:
  count-goods:
    name: Count and check goods against the PO
    kind: decision
    status: confirmed
    properties: { automation: manual, handling_time: 25m }
    links:
      - { from: receiving-clerk, type: performs }
      - { to: purchase-order, type: reads }
      - { to: post-receipt, type: next, condition: matches }
    pain_points:
      - "We write counts on paper, then key them into the WMS"
---
```

**Size:** keep a bundle to one business area, typically a few processes and 40 to 120 concepts and steps. A concept file is small, so an agent reads only what it needs: `ontokit context` gives it one concept and its neighbours.

## Concept types

| Type | What it is | Examples |
|---|---|---|
| `process` | An end-to-end piece of work. Its `steps` are written inside it, in order. | replenish stock, receive goods, pay supplier |
| `role` | A person's role, a team or an outside party | buyer, receiving clerk, AP team, supplier |
| `system` | Software, a channel, a spreadsheet, an automation or an AI agent | ERP, WMS, email, planning sheet, exception agent |
| `object` | A business object the work creates or changes, with its fields, states and actions | purchase order, ship notice, invoice, SKU |
| `rule` | A policy or constraint. `quote` holds its words as written; the body holds the full text. | approval limits, three-way match tolerance |
| `metric` | A measure the business tracks or a goal it aims for, with `measure`, `baseline` and `target` | on time in full, receipt lag |
| `location` | A place where work happens or things are kept | distribution center, dock, office |
| `asset` | Physical equipment | forklift, handheld scanner, CNC machine |

A **step** is an activity, decision, trigger or outcome. Steps live inside their process, keyed by id, and ids are unique across the bundle. A process can have a `parent` process.

## Fields

Every concept and step can have:

| Field | Meaning |
|---|---|
| `name`, `description` | Display name and one line of detail. Longer text goes in the body. |
| `kind` | Free-text subtype. See the conventions below. |
| `status` | `confirmed` (accepted as fact), `assumed` (still to be checked) or `unknown` (exists but isn't described yet). A missing status means `assumed`. |
| `verified` | Who confirmed it and when, newest last: `[{ by: "human:buyer", at: 2026-12-27 }]`. `by` is `human:` and a role id, or a name if the person gives one. Only add it on a person's say. |
| `stale_after` | The date it needs confirming again, such as `2027-06-30`. After it, reviews ask again. |
| `source` | Where the information came from, naming the document or meeting rather than a person. Join several with `; `. |
| `tags` | A list of free-text labels |
| `properties` | A free-form map. Use the conventions below where they fit. |
| `pain_points`, `opportunities` | Lists of strings, in the speaker's words |
| `links` | Links to other concepts and steps, below |
| `replaces` | In a future only: ids this one replaces, for renames and splits |

Roles, systems, objects, locations and assets can have a `parent`: what they are part of, such as a team inside a department or a dock at a site. All of them, and metrics, can have `synonyms`: other names people use. An object can also have:

| Field | Meaning |
|---|---|
| `avoid` | Words not to use for it, because they mean something else here, such as "order" when that means a customer order |
| `states` | Its lifecycle states, in order |
| `fields` | Its fields, keyed by name: `type` (text, number, date, money...), `description`, `key: true` for what identifies it, `object` and `many` when it refers to other objects, `owner` (the role or system that sets it) |
| `actions` | The changes people or systems may make to it, keyed by id: `name`, `description`, `by` (roles or systems), `from` (states it must be in), `to` (the state it leaves), `approval` (the role that must approve), `rules` |

Fields and actions can also have `status`, `verified`, `stale_after` and `source`.

Rules and metrics have `applies_to`: the ids of the concepts and steps they govern or measure.

## Links

A link is written once, on one of its ends, as `{ to: other, type: ... }` when this concept or step is the `from` end, or `{ from: other, type: ... }` when it is the `to` end. Write a link where a reader of that file would look for it: who performs a step, and what it reads and writes, go on the step. A link, field or action with no `status` has the status of what it is written on, and whoever confirmed that confirmed it too.

Links can also have `label`, `condition`, `ref`, `status`, `verified`, `stale_after`, `source`, `properties`, `pain_points` and `opportunities`. Read each link as "from *type* to".

| Type | From → To | Meaning |
|---|---|---|
| `performs` | role or system → step | Does the step. A system performs a step when it is automated. |
| `next` | step → step | Comes after. See branches below. |
| `uses` | step, role or system → system or asset | Works with |
| `reads` | step, system or asset → object | Takes information from |
| `writes` | step, system or asset → object | Creates or changes it |
| `feeds` | system, object or asset → system or object | Sends information automatically (an integration or sync) |
| `stored_in` | object → system, asset or location | Where its records live. `ref` names the table, sheet or endpoint. |
| `owns` | role → process, system, object, asset, rule or metric | Is responsible for it |
| `located_at` | any → location | Is at |
| `related` | any → any | Anything else. Needs a `label`. |

**Branches:** several `next` links leaving one step with a `condition` each mean one path is taken. Several without conditions mean the paths run in parallel.

## Notes

`assumptions` and `open_questions` in `index.md` are lists of notes: `text` (required), `applies_to` (ids) and `source`. Start an assumption with "Out of scope:" for what the person rules out, and with "Planned:" and a date for a decision that hasn't taken effect yet.

## Modeling guide

- An application is a `system`. The business record it holds, such as a purchase order, is an `object` with a `stored_in` link to the system, and `ref` naming the table or sheet.
- Name objects in the business's words, and record the words people mustn't confuse in `avoid`, with the reason in the body. This is the glossary coding agents need most.
- A change people make to an object, such as approving a PO, is an action on the object with who may do it, the states it moves between and the rules that apply. The step that does it in the process `writes` the object.
- A person is always a `role`, named by role, such as `ap-clerk`, not by person. Bundles get shared, so add people's names only when asked.
- Channels such as phone, chat and email are systems. An AI agent, bot or automation is a `system` with a matching `kind` that `performs` the step. Put the human's part in the step's `human_role`.
- A request and its approval are two steps, each with its own performer. A rule check that a system does is performed by that system.
- Mark an area that isn't mapped yet with a placeholder step, such as "Handle returns", with `status: unknown`.
- Record ownership with an `owns` link, never with a property.
- Put a pain point or opportunity on the most specific concept or step it's about. If it spans several steps, put it on their process.
- If the order of steps is unclear, link them in the most likely order and add an open question about it.
- A rule records the written policy, quoted. Steps, conditions and properties record what people actually do. Where the two differ, keep both and add a pain point or an open question.
- A metric is a measurable outcome, with `measure`, `baseline` and `target` where known. A proposed solution, such as "add a triage bot", is an opportunity on what it would change, not a metric.

## Conventions

These names and values are recommended, not enforced. `kind` is a field; everything else goes under `properties`. Leave a property out rather than guessing, and add an open question if the answer matters. Never use yes or no as values: YAML parsers disagree on them.

| On | Name | Values |
|---|---|---|
| role | `kind` | `person`, `role`, `team`, `organization` |
| system | `kind` | `app`, `channel`, `spreadsheet`, `ai-agent`, `bot`, `rpa`, `script`, `integration` |
| step | `kind` | `task`, `decision`, `trigger`, `outcome` |
| step | `automation` | `manual`, `partial`, `automated` |
| step | `rule_based` | `full`, `partial`, `none` |
| step | `human_role` | `none`, `review`, `approve`, `decide` |
| step | `input_structure` | `structured`, `semi`, `unstructured` |
| step | `volume`, `frequency`, `handling_time`, `wait_time`, `error_rate`, `exception_rate`, `sla` | free text with units, such as `400/day` or `2h` |
| system | `access` | `api`, `db`, `file`, `ui_only`, `none` |
| system | `auth` | `sso`, `oauth`, `api_key`, `basic`, `none` |
| system | `deployment` | `saas`, `on_prem`, `legacy` |
| system | `sandbox` | `true`, `false` |
| object | `sensitivity` | `public`, `internal`, `confidential`, `restricted` |
| object | `pii` | `true`, `false` |
| object | `regulated_by` | a list, such as `[GDPR, SOX]` |
| object | `quality` | `good`, `mixed`, `poor` |
| object | `volume`, `retention` | free text |
| role, system | `boundary` | `internal`, `external` |
| role | `headcount` | a number |
| asset | `capacity`, `utilization` | free text |
| feeds, reads, writes | `method` | `api`, `db`, `file`, `edi`, `email`, `manual`, `rpa` |
| feeds, reads, writes | `mode` | `realtime`, `batch`, `manual` |
| feeds, reads, writes | `frequency` | free text |
| performs | `raci` | `responsible`, `accountable`, `consulted`, `informed` |

## Rules

- **Ids** match `^[a-z][a-z0-9-]{0,62}$`, are unique across the bundle's concepts and steps, and never change once set. Something that is replaced gets a new id and lists the old one in `replaces`.
- **References**: link ends, `parent`, `applies_to`, field `object` and `owner`, and action `by`, `approval` and `rules` must name ids of the right type. Action `from` and `to` must be states of the object. A step's process must be a process, and `parent` can't form a cycle. JSON Schema can't check this, so `ontokit validate` does.
- **Link identity** is from, to, type and label. Two flows between the same pair need different labels.
- **Versioning**: `ontokit: 2` is the format version, separate from the version of the `ontokit` tools. Minor versions only add optional fields. `schema.json` rejects unknown keys so typos get caught. Other tools should ignore unknown keys rather than fail.
- **YAML parsing**: tools convert YAML dates to `YYYY-MM-DD` strings before validating. A key that appears twice in one map is an error. Quote any value that contains a comma, `: ` or `#`, especially inside `{ }`, such as `condition: "short, over or damaged"`.
- **Layout**: diagram positions don't go in concept files. The viewer keeps them in `.layout.yaml` at the bundle's root.
- **Version 1** maps (`.onto.yaml`) turn into a bundle with `ontokit migrate`.

## Futures

A future is a folder under `futures/` with an `index.md` that holds `future:` (its name, required), `description`, `removes` (ids of concepts and steps it takes away), `assumptions` and `open_questions`. Beside it go the concept files that change, each a whole file with the same id as the one it replaces, in any folder. A future's notes add to the bundle's, and the bundle's notes about what it removes no longer apply.

1. Map and review the current state first.
2. Copy only the files that change into the future's folder and edit them there, so ids stay the same. Add new concepts there too.
3. A future reads the current files at the time, so it never goes stale; `ontokit validate` reports what each future changes.

Compare by id:
- An id only in the current state was removed, unless something in the future lists it in `replaces`.
- An id only in the future was added.
- An id in both with different fields was changed. `status`, `verified` and `stale_after` don't count, so a future can keep the status of what it doesn't change.
- Links are compared by from, to, type and label.
- `assumptions` and `open_questions` are each reported as changed when their lists differ.

## Evals

`evals/` holds any number of `.yaml` files, each a list of questions with verified answers. They measure whether the bundle makes an agent more accurate, and aren't part of the map.

```yaml
- question: A purchase order for $30,000 is in draft. Who approves it?
  answer: The procurement lead, because it is over $25,000.
```

Write questions that someone new would get wrong by guessing: a word that means something else here, a limit, who may do something, or something nobody knows yet. Put in the answer only what the question asks for. `ontokit eval` runs an agent on each question with and without the bundle.

## Validating

```sh
ontokit validate path/to/bundle      # or a folder of bundles
ontokit diff path/to/bundle exception-agent
```

`validate` checks each file against `schema.json`, then checks references, step and parent rules, link end types and duplicate links, and prints the bundle's counts. For each future it lists the concepts and steps added, replaced, removed and changed (with the changed fields), the links added, removed and changed, and the sections that changed. It warns about a `replaces` that names an id the current state doesn't have. It exits with 1 if anything has errors.
