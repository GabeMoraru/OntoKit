# OntoKit Format (v0.1)

> Source of truth for the format. [`schema.json`](schema.json) must stay in step with this file. [`examples/`](examples/) holds two current and future pairs for one online store.

## File shape

```yaml
# yaml-language-server: $schema=../../schema.json
ontology: 0.1                    # format version (required)
name: Order fulfillment          # required
state: current                   # required: current, future, or a label such as future-option-b
description: How online orders get from checkout to delivery.
author: Ops team
based_on: { file: current.onto.yaml, hash: 53f3dec5ef6d }   # future files only

goals:
  - text: Ship orders faster
    metric: hours from checkout to dispatch
    baseline: 30
    target: 8
    source: Ops review 2026-03

rules:                           # rules, assumptions and open_questions share one shape
  - text: Refunds over $500 need manager approval
    applies_to: [approve-refund]
    source: Finance policy manual
assumptions:
  - text: Order volume stays flat this year
  - text: "Out of scope: returns and refunds"
  - text: "Planned: carrier labels move to the new shipping tool in March"
open_questions:
  - text: Who maintains the stock spreadsheet?
    applies_to: [stock-sheet]

elements:                        # everything in the map, keyed by id
  pick-order:
    type: step                   # required, one of the element types
    name: Pick order             # required
    description: Staff pick items using a printed list.
    kind: task
    parent: fulfillment          # id of a grouping element
    status: confirmed            # confirmed, assumed or unknown; missing means assumed
    source: Interview with warehouse lead
    tags: [warehouse]
    properties:                  # free-form; see the conventions below
      automation: manual
      human_role: decide
    pain_points:
      - "Printed lists go out of date within the hour"
    opportunities:
      - "Push pick lists to handheld scanners"

links:
  - { from: picker, to: pick-order, type: performs, properties: { raci: responsible } }
  - { from: check-stock, to: pick-order, type: next, condition: in stock }
```

**Required fields:** `ontology`, `name`, `state` and `elements`. Each element needs `type` and `name`. Each link needs `from`, `to` and `type`. Notes (rules, assumptions and open questions) need `text`, and goals need `text`; both can also have `source`. Everything else is optional, including `updated`, which tools don't rely on because git keeps the history.

**Files** use the `.onto.yaml` extension. **Scope:** one file covers one process area, such as purchase-to-pay or support, in one state. It can hold several related processes as `kind: process` steps, so shared actors and systems are written once. Keep a file small enough for an LLM to read and edit in one pass: one process area is typically 50 to 100 elements and 10,000 to 15,000 tokens.

**Several areas** of one organization get one file each, such as `procurement/current.onto.yaml` and `inbound-freight/current.onto.yaml`. Files of the same state in one folder share ids: an id means the same thing in all of them. A file repeats each shared actor, system, data or item it uses, with the same id, type and name, and the area that owns it holds its full description. A handoff between areas is a shared item or data, such as a purchase order that one area `produces` and the next `consumes`. Each file still defines every id it refers to, so it stands alone. `ontokit validate <folder>` reports a shared id with different types as an error and different names as a warning, and `ontokit view <folder>` shows one state's files as one read-only map and opens each file to edit, checked against the others.

## Fields on elements

| Field | Meaning |
|---|---|
| `type` | One of the element types below |
| `name`, `description` | Display name and plain-language detail |
| `kind` | Free-text subtype. See the conventions below. |
| `parent` | Id of the element this one belongs to, for processes, swimlanes, teams and parts |
| `status` | `confirmed` (accepted as fact), `assumed` (still to be checked) or `unknown` (exists but isn't described yet). A missing status means `assumed`. |
| `source` | Where the information came from, naming the document or meeting rather than a person. Join several sources with `; `. |
| `tags` | A list of free-text labels |
| `properties` | A free-form map. Use the conventions below where they fit. |
| `pain_points`, `opportunities` | Lists of strings |
| `replaces` | In future files only: ids of current elements this one replaces, for renames and splits |

Links have `from`, `to` and `type`, plus optional `label`, `condition`, `status`, `source`, `properties`, `pain_points` and `opportunities`. Conventions such as `method` or `raci` go under `properties`, as they do on elements.

## Element types

| Type | What it is | Examples |
|---|---|---|
| `actor` | A person, team, role or outside party | picker, finance team, customer, supplier |
| `step` | An activity, decision, trigger, outcome or a whole process | receive order, approve refund, order shipped |
| `system` | Software, a channel, an automation or an AI agent | ERP, CRM, email, phone line, triage agent |
| `data` | A specific store of information | orders table, stock spreadsheet, shared folder |
| `asset` | Physical equipment or machinery | forklift, CNC machine, patient monitor |
| `item` | The unit of work that moves through the process | order, ticket, legal matter, grant application |
| `location` | A place where things happen or are kept | warehouse, ward, office, cloud region |

## Link types

Read each link as "from *type* to".

| Type | From → To | Meaning |
|---|---|---|
| `performs` | actor or system → step | Does the step. A system performs a step when it is automated. |
| `next` | step → step | Comes after. See branches below. |
| `uses` | step, actor or system → system or asset | Works with |
| `reads` | step, system or asset → data | Takes information from |
| `writes` | step, system or asset → data | Stores information in |
| `consumes` | step → item | The item is an input to the step. It isn't used up. |
| `produces` | step → item | The item is an output of the step |
| `feeds` | system, data or asset → system or data | Sends information automatically (an integration or sync) |
| `owns` | actor → system, data or asset | Is responsible for it |
| `located_at` | any → location | Is at |
| `related` | any → any | Anything else. Needs a `label`. |

**Branches:** several `next` links leaving one step with a `condition` each mean one path is taken. Several without conditions mean the paths run in parallel.

## Modeling guide

- An application is a `system`. A specific file, table or folder inside it is `data`, with `parent` set to the system. If you only know the app, link the step to it with `uses` and skip the data element.
- The unit of work is an `item`. A person is always an `actor`, even when they move through the process, as a patient does.
- Channels such as phone, chat and email are systems.
- An AI agent, bot or automation is a `system` with a matching `kind` that `performs` the step. Put the human's part in the step's `human_role`.
- Group steps under a step with `kind: process`, using `parent`.
- Mark an area that isn't mapped yet with a placeholder step, such as "Handle returns", with `status: unknown`.
- Record ownership with an `owns` link, never with a property.
- Name actors by role, such as `ap-clerk`, not by person. Maps get shared, so add people's names only when asked.
- A request and its approval are two steps, each with its own performer. A rule check that a system does is performed by that system.
- Put a pain point or opportunity on the most specific element it's about. If it spans several steps, put it on their process.
- If the order of steps is unclear, link them in the most likely order and add an open question about it.
- A rule records the written policy. Steps, conditions and properties record what people actually do. Where the two differ, keep both and add a pain point or an open question.
- Record what the person puts out of scope as an assumption that starts with "Out of scope:", so later sessions don't bring it back.
- Record a decision that hasn't taken effect yet as an assumption that starts with "Planned:" and gives its date. The current file keeps describing today, and the change itself goes in the future file.
- A goal is a measurable outcome, with `metric`, `baseline` and `target` where known, such as hours from checkout to dispatch going from 30 to 8. A proposed solution, such as "add a triage bot", is an opportunity on the element it would change, not a goal.

## Conventions

These names and values are recommended, not enforced. `kind` is a field; everything else goes under `properties`. Leave a property out rather than guessing, and add an open question if the answer matters. Never use yes or no as values: YAML parsers disagree on them.

| On | Name | Values |
|---|---|---|
| actor | `kind` | `person`, `role`, `team`, `organization` |
| system | `kind` | `app`, `channel`, `ai-agent`, `bot`, `rpa`, `script`, `integration` |
| step | `kind` | `process`, `task`, `decision`, `trigger`, `outcome` |
| step | `automation` | `manual`, `partial`, `automated` |
| step | `rule_based` | `full`, `partial`, `none` |
| step | `human_role` | `none`, `review`, `approve`, `decide` |
| step | `input_structure` | `structured`, `semi`, `unstructured` |
| step | `volume`, `frequency`, `handling_time`, `wait_time`, `error_rate`, `exception_rate`, `sla` | free text with units, such as `400/day` or `2h` |
| system | `access` | `api`, `db`, `file`, `ui_only`, `none` |
| system | `auth` | `sso`, `oauth`, `api_key`, `basic`, `none` |
| system | `deployment` | `saas`, `on_prem`, `legacy` |
| system | `sandbox` | `true`, `false` |
| data | `sensitivity` | `public`, `internal`, `confidential`, `restricted` |
| data | `pii` | `true`, `false` |
| data | `regulated_by` | a list, such as `[GDPR, HIPAA]` |
| data | `quality` | `good`, `mixed`, `poor` |
| data | `structured` | `structured`, `semi`, `unstructured` |
| data | `format`, `retention`, `refresh` | free text |
| item | `states` | lifecycle states in order, such as `[new, open, solved]` |
| actor, system | `boundary` | `internal`, `external` |
| actor | `headcount` | a number |
| asset | `capacity`, `utilization` | free text |
| feeds, reads, writes | `method` | `api`, `db`, `file`, `email`, `manual`, `rpa` |
| feeds, reads, writes | `mode` | `realtime`, `batch`, `manual` |
| feeds, reads, writes | `frequency` | free text |
| performs | `raci` | `responsible`, `accountable`, `consulted`, `informed` |

## Rules

- **Ids** match `^[a-z][a-z0-9-]{0,62}$`, are unique across elements, and never change once set. Something that is replaced gets a new id and lists the old one in `replaces`.
- **References**: `from`, `to`, `parent` and `applies_to` must be element ids, `parent` can't form a cycle, and each link's ends must have the types in the link table. JSON Schema can't check this, so `ontokit validate` does.
- **Link identity** is from, to, type and label. Two flows between the same pair need different labels.
- **Extensions**: top-level keys starting with `x-` are allowed and ignored by tools. Elements and links use `properties` instead.
- **Versioning**: the format version, `ontology: 0.1`, is separate from the version of the `ontokit` tools. Minor versions only add optional fields. `schema.json` rejects unknown keys so typos get caught. Renderers and other tools should ignore unknown keys rather than fail.
- **YAML parsing**: `ontology` can be a number or a string. Tools convert YAML dates to `YYYY-MM-DD` strings before validating. A key that appears twice in one map, such as two elements with the same id, is an error. Quote any value that contains a comma, `: ` or `#`, especially inside `{ }`, such as `condition: "over $10,000"`.
- **Layout**: diagram positions don't go in the ontology. A renderer keeps them in a separate file next to it, such as `current.layout.yaml`.
- **Editor support**: put `# yaml-language-server: $schema=<path or URL to schema.json>` on the first line to get autocomplete in editors such as VS Code.

## Current and future states

1. Refine and review the current file first.
2. Make a future file by editing a copy of it, never from scratch, so ids stay the same. Set `based_on` to the current file's name and the `hash` that `ontokit validate` prints for it. The hash ignores formatting, comments, `updated` and every `status`, so confirming facts in the current file doesn't change it.
3. If the current file's hash no longer matches `based_on`, the future file may be stale.

Compare files by id:
- An id only in the current file was removed, unless a future element lists it in `replaces`.
- An id only in the future file was added.
- An id in both files with different fields was changed. `status` doesn't count, so a future file can keep the status of what it doesn't change.
- Links are compared by from, to, type and label.
- `goals`, `rules`, `assumptions` and `open_questions` are each reported as changed when their lists differ.

## Validating

```sh
ontokit validate path/to/*.onto.yaml
ontokit diff current.onto.yaml future.onto.yaml
```

`validate` checks each file against `schema.json`, then checks references, `parent` cycles, link end types and duplicate links, and prints the file's hash and its counts of elements, links and open questions. For a file with `based_on`, it also compares it with that file. It lists the elements added, replaced, removed and changed (with the changed fields), the links added, removed and changed, and the top-level sections that changed. It warns about a `based_on` file that is missing or has errors, a `replaces` that names an id the current file doesn't have and a stale or missing `based_on.hash`. It exits with 1 if any file has errors.
