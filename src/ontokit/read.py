"""Plain-language read-out of a map, or of a folder of maps, as Markdown. The same files always give the same text."""
from collections import defaultdict
from pathlib import Path

from .core import _link_key, changes, check, content_hash, load

# How each link type reads from its `from` end and from its `to` end.
VERBS = {"performs": ("Performs", "Done by"), "next": ("Is followed by", "Follows"), "uses": ("Uses", "Used by"),
         "reads": ("Reads", "Read by"), "writes": ("Writes", "Written by"), "consumes": ("Takes in", "Taken in by"),
         "produces": ("Produces", "Produced by"), "feeds": ("Feeds", "Fed by"), "owns": ("Owns", "Owned by"),
         "located_at": ("Located at", "Here:"), "related": ("Related to", "Related to")}
TYPES = {"actor": "People and teams", "system": "Systems", "data": "Data", "item": "Items",
         "asset": "Equipment", "location": "Places"}
NOTES = {"rules": "Rules", "assumptions": "Assumptions", "open_questions": "Open questions"}


def value(v):
    return ", ".join(map(value, v)) if isinstance(v, list) else str(v).lower() if isinstance(v, bool) else str(v)


def props(p):
    return ", ".join(f"{k.replace('_', ' ')}: {value(v)}" for k, v in p.items())


def join(names):
    names = list(names)
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def sentence(text):
    text = str(text).strip()
    return text if text[-1:] in ".?!" else text + "."


def flow_order(els, links):
    """Steps in reading order: a depth-first walk along `next` links from each step nothing leads into, in file order,
    so each branch reads as one run. Branches keep file order, and a link back to an earlier step is not followed."""
    nxt, led_into = defaultdict(list), set()
    for l in links:
        if l["type"] == "next":
            nxt[l["from"]].append(l["to"])
            led_into.add(l["to"])
    steps = [i for i, e in els.items() if e["type"] == "step"]
    seen, order = set(), []

    def walk(i, done):
        seen.add(i)
        for j in reversed(nxt[i]):
            if j not in seen:
                walk(j, done)
        done.append(i)
        return done
    for s in [s for s in steps if s not in led_into] + steps:  # then steps only reachable through a loop
        if s not in seen:
            order += walk(s, [])[::-1]
    return order


def delta(field, old, new):
    """One field's change, in words."""
    label = field.replace("_", " ")
    if isinstance(old, dict) or isinstance(new, dict):
        old, new = old or {}, new or {}
        return "; ".join(delta(k, old.get(k), new.get(k)) for k in {**old, **new} if old.get(k) != new.get(k))
    if isinstance(old, list) or isinstance(new, list):
        old, new = old or [], new or []
        said = [f'adds "{x}"' for x in new if x not in old] + [f'drops "{x}"' for x in old if x not in new]
        return f"{label} {join(said)}" if said else f"{label} reordered"
    if old is None:
        return f"{label} set to {value(new)}"
    return f"{label} {value(old)} removed" if new is None else f"{label} {value(old)} to {value(new)}"


def read_map(doc, level=1, base=None, base_name=None):
    """The read-out of one map as a list of lines. `base` is the current map a future map is based on."""
    els, links = doc["elements"], doc.get("links", [])
    name = lambda i: (els.get(i) or (base or {}).get("elements", {}).get(i) or {}).get("name", i)
    head = lambda depth, text: ["", f"{'#' * (level + depth)} {text}", ""]
    groups = {e["parent"] for e in els.values() if e["type"] == "step" and e.get("parent")}
    out, into = defaultdict(list), defaultdict(list)
    for l in links:
        out[l["from"]].append(l)
        into[l["to"]].append(l)

    def relations(i):
        said = defaultdict(list)
        for side, (mine, other) in enumerate(((out, "to"), (into, "from"))):
            for l in mine[i]:
                if l["type"] != "next":
                    extra = [x for x in (l.get("label"), props(l.get("properties", {}))) if x]
                    said[VERBS[l["type"]][side]].append(name(l[other]) + (f" ({'; '.join(extra)})" if extra else ""))
        parts = [name(k) for k, e in els.items() if e.get("parent") == i and e["type"] != "step"]
        if parts:
            said["Includes"] = parts
        first = [v for v in ("Done by", "Performs") if v in said]
        return " ".join(f"{v} {join(said[v])}." for v in first + [v for v in said if v not in first])

    def about(i):
        e = els[i]
        text = [sentence(e["description"])] if e.get("description") else []
        # a step is listed under its process, so only a process inside another one says where it belongs
        text += [f"Part of {name(e['parent'])}."] if e.get("parent") and (e["type"] != "step" or i in groups) else []
        text += [f"Replaces {join(map(name, e['replaces']))}."] if e.get("replaces") else []
        return " ".join(text + [relations(i)]).strip()

    def notes(i, indent):
        e = els[i]
        more = ([f"Details: {props(e['properties'])}"] if e.get("properties") else []) + \
               ([f"Tags: {value(e['tags'])}"] if e.get("tags") else []) + \
               [f"Pain point: {p}" for p in e.get("pain_points", [])] + \
               [f"Opportunity: {o}" for o in e.get("opportunities", [])] + \
               ([f"Source: {e['source']}"] if e.get("source") else [])
        return [f"{' ' * indent}- {m}" for m in more]

    def entry(i, indent):
        e = els[i]
        tag = ", ".join(x for x in (e.get("kind"), "not described yet" if e.get("status") == "unknown" else None) if x)
        text = f"**{e['name']}**" + (f" ({tag})" if tag else "") + "."
        text += f" {about(i)}" if about(i) else ""
        if e["type"] == "step":
            nx = [l for l in out[i] if l["type"] == "next"]
            to = lambda l: name(l["to"]) + (f" ({l['label']})" if l.get("label") else "")
            if len(nx) > 1 and not any(l.get("condition") for l in nx):
                text += f" Next, at the same time: {join(map(to, nx))}."
            elif nx:
                text += "".join(f" If {l['condition']}, next is {to(l)}." if l.get("condition") else f" Next is {to(l)}." for l in nx)
            elif any(l["type"] == "next" for l in into[i]):
                text += " The flow ends here."
        return [text] + notes(i, indent)

    status = defaultdict(list)
    for i, e in els.items():
        status[e.get("status", "assumed")].append(i)
    md = [f"{'#' * level} {doc['name']} ({doc['state']})"]
    md += ["", doc["description"]] if doc.get("description") else []
    md += ["", f"{len(els)} elements and {len(links)} links. " +
           ", ".join(f"{len(status[s])} {s}" for s in ("confirmed", "assumed", "unknown") if status[s]) + "."]

    if doc.get("goals"):
        md += head(1, "Goals")
        for g in doc["goals"]:
            span = " ".join(f"{word} {g[k]}" for word, k in (("from", "baseline"), ("to", "target")) if k in g)
            md.append(f"- **{sentence(g['text'])}**" + (f" Measured by {g['metric']}" + (f": {span}" if span else "") + "."
                                                         if g.get("metric") else "") +
                      (f" Source: {sentence(g['source'])}" if g.get("source") else ""))

    order = flow_order(els, links)
    for p in [p for p in els if p in groups] + [None]:
        steps = [s for s in order if els[s].get("parent") == p and s not in groups]
        if not steps:
            continue
        md += head(1, els[p]["name"] if p else "Other steps" if groups else "Steps")
        if p and els[p]["type"] == "step":
            intro, more = about(p), notes(p, 0)
            md += ([intro, ""] if intro else []) + more + ([""] if more else [])
        for n, s in enumerate(steps, 1):
            first, *more = entry(s, 4)
            md += [f"{n}. {first}"] + more

    for t, title in TYPES.items():
        ids = [i for i, e in els.items() if e["type"] == t]
        if ids:
            md += head(1, title)
            for i in ids:
                first, *more = entry(i, 2)
                md += [f"- {first}"] + more

    for key, title in NOTES.items():
        if doc.get(key):
            md += head(1, title)
            md += [f"- {sentence(x['text'])}" + (f" About {join(map(name, x['applies_to']))}." if x.get("applies_to") else "")
                   + (f" Source: {sentence(x['source'])}" if x.get("source") else "") for x in doc[key]]

    loose = sum(1 for l in links if l.get("status", "assumed") != "confirmed")
    if status["assumed"] or status["unknown"] or loose:
        md += head(1, "Not confirmed yet")
        md += [f"- Assumed: {join(map(name, status['assumed']))}."] if status["assumed"] else []
        md += [f"- Not described yet: {join(map(name, status['unknown']))}."] if status["unknown"] else []
        md += [f"- {loose} of {len(links)} links are not confirmed."] if loose else []

    if base_name:
        md += head(1, f"What changes from {base_name}")
        md += read_changes(base, doc, name) if base else [f"{base_name} is missing or has errors, so this map isn't compared with it."]
    return md


def read_changes(base, doc, name):
    c = changes(base, doc)
    md = [f"{doc['based_on']['file']} has changed since this map was made from it, so this map may be out of date.", ""] \
        if doc["based_on"].get("hash") != content_hash(base) else []
    for label, items in (("Added", [name(i) for i in c["added"]]),
                         ("Replaced", [f"{name(old)} by {name(new)}" for old, new in c["replaced"]]),
                         ("Removed", [name(i) for i in c["removed"]])):
        md += [f"- {label}: {join(items)}."] if items else []
    for key in c["sections changed"]:
        said = delta("", [x["text"] for x in base.get(key, [])], [x["text"] for x in doc.get(key, [])]).strip()
        md.append(f"- {key.replace('_', ' ').capitalize()}: {'what they apply to changed' if said == 'reordered' else said}.")
    for i, fields in c["changed"].items():
        md.append(f"- Changed {name(i)}: " + "; ".join(delta(f, base["elements"][i].get(f), doc["elements"][i].get(f)) for f in fields) + ".")
    old, new = ({_link_key(l): l for l in d.get("links", [])} for d in (base, doc))
    say = lambda l: f"{name(l['from'])} {VERBS[l['type']][0].lower()} {name(l['to'])}" + (f" ({l['label']})" if l.get("label") else "")
    for key in c["links changed"]:
        fields = [f for f in {**old[key], **new[key]} if f != "status" and old[key].get(f) != new[key].get(f)]
        md.append(f"- Changed link {say(new[key])}: " + "; ".join(delta(f, old[key].get(f), new[key].get(f)) for f in fields) + ".")
    for label, keys, links in (("Links added", c["links added"], new), ("Links removed", c["links removed"], old)):
        md += [f"- {label}:"] + [f"  - {say(links[k])}" for k in keys] if keys else []
    return md


def read_across(docs):
    """Ids that files of the same state share, and handoffs: an item or data made in one area and used in another."""
    md, states = [], defaultdict(dict)
    for p, d in docs.items():
        states[d["state"]][p] = d
    for state, group in states.items():
        where = defaultdict(list)
        for d in group.values():
            for i in d["elements"]:
                where[i].append(d)
        shared = {i: ds for i, ds in where.items() if len(ds) > 1}
        if not shared:
            continue
        md += ["", f"### {state.capitalize()}", ""]
        for i, ds in shared.items():
            el = ds[0]["elements"][i]
            md.append(f"- **{el['name']}** ({el['type']}) is in {join(d['name'] for d in ds)}.")
            made, used = [], []
            for d in ds:
                for l in d.get("links", []):
                    if l["to"] == i and l["type"] in ("produces", "writes", "consumes", "reads"):
                        (made if l["type"] in ("produces", "writes") else used).append((d["name"], d["elements"][l["from"]]["name"]))
            used = [(area, by) for area, by in used if area not in {a for a, _ in made}]
            if made and used:
                md.append(f"  - Handoff: made by {join(f'{b} in {a}' for a, b in made)}; "
                          f"used by {join(f'{b} in {a}' for a, b in used)}.")
    return ["", "## Across areas"] + md if md else []


def read_file(path, doc, level=1, docs={}):
    """The read-out lines of one valid map, compared with its based_on file when that file is valid."""
    base_path = path.parent / doc["based_on"]["file"] if doc.get("based_on") else None
    try:
        base = docs.get(base_path) or (load(base_path) if base_path and base_path.exists() else None)
    except Exception:  # broken YAML: validating that file gives the details
        base = None
    return read_map(doc, level, None if base is None or check(base) else base, base_path and base_path.name)


def read(path):
    """The read-out of a file, or of every .onto.yaml file under a folder, as Markdown.
    Raises ValueError listing the errors if any file isn't valid."""
    path = Path(path)
    paths = sorted(path.rglob("*.onto.yaml")) if path.is_dir() else [path]
    if not paths:
        raise ValueError("no .onto.yaml files in this folder")
    docs = {}
    for p in paths:
        try:
            docs[p] = load(p)
        except Exception as e:  # missing file or broken YAML
            raise ValueError(f"{p}: {e}") from e
    errors = [f"{p}: {e}" for p, d in docs.items() for e in check(d)]
    if errors:
        raise ValueError("\n".join(errors))

    one = lambda p, d, level: read_file(p, d, level, docs)
    if not path.is_dir():
        return "\n".join(one(path, docs[path], 1)) + "\n"
    md = [f"# {path.resolve().name}", "", "Files:", ""]
    md += [f"- {p.relative_to(path).as_posix()}: {d['name']} ({d['state']})" for p, d in docs.items()]
    md += read_across(docs)
    for p, d in docs.items():
        md += [""] + one(p, d, 2)
    return "\n".join(md) + "\n"
