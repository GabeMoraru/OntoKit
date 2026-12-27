"""Plain-language read-out of a bundle as Markdown, and the compact context and search an agent asks for.
The same files always give the same text."""
import re
from collections import defaultdict

from .core import changes, futures, link_key, load

# How each link type reads from its `from` end and from its `to` end.
VERBS = {"performs": ("Performs", "Done by"), "next": ("Is followed by", "Follows"), "uses": ("Uses", "Used by"),
         "reads": ("Reads", "Read by"), "writes": ("Writes", "Written by"), "feeds": ("Feeds", "Fed by"),
         "stored_in": ("Stored in", "Stores"), "owns": ("Owns", "Owned by"), "located_at": ("Located at", "Here:"),
         "related": ("Related to", "Related to")}
TYPES = {"object": "Business objects", "role": "People and teams", "system": "Systems", "asset": "Equipment",
         "location": "Places"}
NOTES = {"assumptions": "Assumptions", "open_questions": "Open questions"}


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
        return "; ".join(delta(f"{label} {k}".strip(), old.get(k), new.get(k)) for k in {**old, **new} if old.get(k) != new.get(k))
    if isinstance(old, list) or isinstance(new, list):
        old, new = old or [], new or []
        said = [f'adds "{value(x)}"' for x in new if x not in old] + [f'drops "{value(x)}"' for x in old if x not in new]
        return f"{label} {join(said)}" if said else f"{label} reordered"
    if field == "body":
        return "text changed" if old and new else "text added" if new else "text removed"
    if old is None:
        return f"{label} set to {value(new)}"
    return f"{label} {value(old)} removed" if new is None else f"{label} {value(old)} to {value(new)}"


class Reader:
    """Sentences about the elements of one graph. `base` is the current graph, for names a future removed."""

    def __init__(self, doc, base=None):
        self.doc, self.els, self.links = doc, doc["elements"], doc["links"]
        self.base = base or {"elements": {}}
        self.out, self.into = defaultdict(list), defaultdict(list)
        for l in self.links:
            self.out[l["from"]].append(l)
            self.into[l["to"]].append(l)

    def name(self, i):
        return (self.els.get(i) or self.base["elements"].get(i) or {}).get("name", i)

    def about_rules(self, i):
        """Rules and metrics that apply to an element."""
        return [r for r, e in self.els.items() if e["type"] in ("rule", "metric") and i in e.get("applies_to", [])]

    def relations(self, i):
        said = defaultdict(list)
        for side, (mine, other) in enumerate(((self.out, "to"), (self.into, "from"))):
            for l in mine[i]:
                if l["type"] != "next":
                    extra = [x for x in (l.get("label"), l.get("ref"), props(l.get("properties", {})),
                                         "assumed" if l.get("status", "assumed") == "assumed" else None) if x]
                    said[VERBS[l["type"]][side]].append(self.name(l[other]) + (f" ({'; '.join(extra)})" if extra else ""))
        parts = [self.name(k) for k, e in self.els.items() if e.get("parent") == i and e["type"] != "step"]
        if parts:
            said["Includes"] = parts
        first = [v for v in ("Done by", "Performs") if v in said]
        return " ".join(f"{v} {join(said[v])}." for v in first + [v for v in said if v not in first])

    def object_lines(self, e):
        """Synonyms, states, fields and actions of an object or other concept."""
        out = []
        if e.get("synonyms"):
            out.append(f"Also called {join(e['synonyms'])}.")
        if e.get("avoid"):
            out.append(f"Don't call it {join(e['avoid'])}.")
        if e.get("states"):
            out.append(f"States: {', '.join(e['states'])}.")
        unsure = lambda x: [x["status"]] if x.get("status", "confirmed") != "confirmed" else []
        for n, f in (e.get("fields") or {}).items():
            kind = ([f"refers to {'several ' if f.get('many') else ''}{self.name(f['object'])}"] if "object" in f else []) + \
                   ([f["type"]] if f.get("type") else []) + (["key"] if f.get("key") else []) + \
                   ([f"set by {self.name(f['owner'])}"] if f.get("owner") else []) + unsure(f)
            out.append(f"Field {n}" + (f" ({', '.join(kind)})" if kind else "") + (f": {sentence(f['description'])}" if f.get("description") else "."))
        for a in (e.get("actions") or {}).values():
            parts = ([f"by {join(map(self.name, a['by']))}"] if a.get("by") else []) + \
                    ([f"from {' or '.join(a['from'])}"] if a.get("from") else []) + ([f"to {a['to']}"] if a.get("to") else []) + \
                    ([f"needs approval from {self.name(a['approval'])}"] if a.get("approval") else []) + \
                    ([f"rules: {join(map(self.name, a['rules']))}"] if a.get("rules") else [])
            out.append(f"Action {a['name']}" + "".join(f" ({x})" for x in unsure(a)) + (f": {', '.join(parts)}." if parts else ".") + (f" {sentence(a['description'])}" if a.get("description") else ""))
        return out

    def about(self, i, under_process=False):
        e = self.els[i]
        text = [sentence(e["description"])] if e.get("description") else []
        text += [f"Part of {self.name(e['parent'])}."] if e.get("parent") and not under_process else []
        text += [f"Replaces {join(map(self.name, e['replaces']))}."] if e.get("replaces") else []
        text += [f"Applies to {join(map(self.name, e['applies_to']))}."] if e.get("applies_to") else []
        return " ".join(text + [self.relations(i)]).strip()

    def notes(self, i, indent):
        e = self.els[i]
        rules = self.about_rules(i)
        more = self.object_lines(e) + \
            ([f"Details: {props(e['properties'])}"] if e.get("properties") else []) + \
            ([f"Tags: {value(e['tags'])}"] if e.get("tags") else []) + \
            [f"Pain point: {p}" for p in e.get("pain_points", [])] + \
            [f"Opportunity: {o}" for o in e.get("opportunities", [])] + \
            ([f"Rules and measures: {join(map(self.name, rules))}"] if rules else []) + \
            ([f"Source: {e['source']}"] if e.get("source") else [])
        return [f"{' ' * indent}- {m}" for m in more]

    def entry(self, i, indent, under_process=False):
        e = self.els[i]
        st = e.get("status", "assumed")
        tag = ", ".join(x for x in (e.get("kind"), "not described yet" if st == "unknown" else "assumed" if st == "assumed" else None) if x)
        text = f"**{e['name']}**" + (f" ({tag})" if tag else "") + "."
        about = self.about(i, under_process)
        text += f" {about}" if about else ""
        if e["type"] == "step":
            nx = [l for l in self.out[i] if l["type"] == "next"]
            to = lambda l: self.name(l["to"]) + (f" ({l['label']})" if l.get("label") else "")
            if len(nx) > 1 and not any(l.get("condition") for l in nx):
                text += f" Next, at the same time: {join(map(to, nx))}."
            elif nx:
                text += "".join(f" If {l['condition']}, next is {to(l)}." if l.get("condition") else f" Next is {to(l)}." for l in nx)
            elif any(l["type"] == "next" for l in self.into[i]):
                text += " The flow ends here."
        body = [f"{' ' * indent}  {line}" if line.strip() else "" for line in e.get("body", "").splitlines()]
        return [text] + self.notes(i, indent) + ([""] + body if body else [])


def read_doc(doc, level=1, base=None, base_name=None):
    """The read-out of one graph as a list of lines. With `base`, it ends with what changes from it."""
    r = Reader(doc, base)
    els, links = r.els, r.links
    head = lambda depth, text: ["", f"{'#' * (level + depth)} {text}", ""]
    status = defaultdict(list)
    for i, e in els.items():
        status[e.get("status", "assumed")].append(i)
    md = [f"{'#' * level} {doc['name']} ({doc['state']})"]
    md += ["", doc["description"]] if doc.get("description") else []
    md += ["", f"{len(els)} elements and {len(links)} links. " +
           ", ".join(f"{len(status[s])} {s}" for s in ("confirmed", "assumed", "unknown") if status[s]) + "."]

    metrics = [i for i, e in els.items() if e["type"] == "metric"]
    if metrics:
        md += head(1, "Measures and goals")
        for i in metrics:
            e = els[i]
            span = " ".join(f"{word} {e[k]}" for word, k in (("from", "baseline"), ("to", "target")) if k in e)
            md.append(f"- **{e['name']}**" + (f": {e['measure']}" if e.get("measure") else "") + (f", {span}" if span else "") + "."
                      + (f" Applies to {join(map(r.name, e['applies_to']))}." if e.get("applies_to") else "")
                      + (f" Source: {sentence(e['source'])}" if e.get("source") else ""))

    order = flow_order(els, links)
    for p in [i for i, e in els.items() if e["type"] == "process"]:
        md += head(1, els[p]["name"])
        intro, more = r.about(p), r.notes(p, 0)
        md += ([intro, ""] if intro else []) + more + ([""] if more else [])
        md += [line for line in els[p].get("body", "").splitlines()] + ([""] if els[p].get("body") else [])
        for n, s in enumerate([s for s in order if els[s]["parent"] == p], 1):
            first, *rest = r.entry(s, 4, under_process=True)
            md += [f"{n}. {first}"] + rest

    for t, title in TYPES.items():
        ids = [i for i, e in els.items() if e["type"] == t]
        if ids:
            md += head(1, title)
            for i in ids:
                first, *rest = r.entry(i, 2)
                md += [f"- {first}"] + rest

    rules = [i for i, e in els.items() if e["type"] == "rule"]
    if rules:
        md += head(1, "Rules")
        for i in rules:
            e = els[i]
            text = [f"- **{e['name']}**" + (" (assumed)" if e.get("status", "assumed") == "assumed" else "") + "."]
            text[0] += f' "{e["quote"]}"' if e.get("quote") else ""
            text[0] += f" Applies to {join(map(r.name, e['applies_to']))}." if e.get("applies_to") else ""
            text[0] += f" Source: {sentence(e['source'])}" if e.get("source") else ""
            md += text + [f"  {line}" if line.strip() else "" for line in e.get("body", "").splitlines()]

    for key, title in NOTES.items():
        if doc.get(key):
            md += head(1, title)
            md += [f"- {sentence(x['text'])}" + (f" About {join(map(r.name, x['applies_to']))}." if x.get("applies_to") else "")
                   + (f" Source: {sentence(x['source'])}" if x.get("source") else "") for x in doc[key]]

    loose = sum(1 for l in links if l.get("status", "assumed") != "confirmed")
    if status["assumed"] or status["unknown"] or loose:
        md += head(1, "Not confirmed yet")
        md += [f"- Assumed: {join(map(r.name, status['assumed']))}."] if status["assumed"] else []
        md += [f"- Not described yet: {join(map(r.name, status['unknown']))}."] if status["unknown"] else []
        md += [f"- {loose} of {len(links)} links are not confirmed."] if loose else []

    if base is not None:
        md += head(1, f"What changes from {base_name}")
        md += read_changes(base, doc, r.name)
    return md


def read_changes(base, doc, name):
    c = changes(base, doc)
    md = []
    for label, items in (("Added", [name(i) for i in c["added"]]),
                         ("Replaced", [f"{name(old)} by {name(new)}" for old, new in c["replaced"]]),
                         ("Removed", [name(i) for i in c["removed"]])):
        md += [f"- {label}: {join(items)}."] if items else []
    for key in c["sections changed"]:
        said = delta("", [x["text"] for x in base.get(key, [])], [x["text"] for x in doc.get(key, [])]).strip()
        md.append(f"- {key.replace('_', ' ').capitalize()}: {'what they apply to changed' if said == 'reordered' else said}.")
    for i, fields in c["changed"].items():
        md.append(f"- Changed {name(i)}: " + "; ".join(delta(f, base["elements"][i].get(f), doc["elements"][i].get(f)) for f in fields) + ".")
    old, new = ({link_key(l): l for l in d.get("links", [])} for d in (base, doc))
    say = lambda l: f"{name(l['from'])} {VERBS[l['type']][0].lower()} {name(l['to'])}" + (f" ({l['label']})" if l.get("label") else "")
    for key in c["links changed"]:
        fields = [f for f in {**old[key], **new[key]} if f != "status" and old[key].get(f) != new[key].get(f)]
        md.append(f"- Changed link {say(new[key])}: " + "; ".join(delta(f, old[key].get(f), new[key].get(f)) for f in fields) + ".")
    for label, keys, links in (("Links added", c["links added"], new), ("Links removed", c["links removed"], old)):
        md += [f"- {label}:"] + [f"  - {say(links[k])}" for k in keys] if keys else []
    return md or ["- Nothing yet."]


def load_valid(root, future=None):
    """A bundle's graph, or ValueError listing what's wrong."""
    doc, errors, files, homes = load(root, future)
    if doc is None or errors:
        raise ValueError("\n".join(errors))
    return doc, files


def read(root, future=None):
    """The read-out of a bundle as Markdown: the current state, then what each future changes.
    With `future`, that future in full and what it changes. Raises ValueError listing errors."""
    doc, _ = load_valid(root)
    if future is not None:
        fdoc, _ = load_valid(root, future)
        return "\n".join(read_doc(fdoc, 1, doc, "the current state")) + "\n"
    md = read_doc(doc)
    for name in futures(root):
        fdoc, _ = load_valid(root, name)
        r = Reader(fdoc, doc)
        md += ["", f"## Future: {name}", ""] + ([fdoc["description"], ""] if fdoc.get("description") else []) + read_changes(doc, fdoc, r.name)
    return "\n".join(md) + "\n"


def search(doc, files, words):
    """Elements whose id, name, synonyms or text contain every word, best matches first: (id, type, name, file)."""
    words = [w.lower() for w in words]
    hits = []
    for i, e in doc["elements"].items():
        names = [i, e["name"], *e.get("synonyms", [])]
        text = " ".join(map(str, [*names, e.get("kind", ""), e.get("description", ""), e.get("body", ""),
                                  *(e.get("fields") or {}), *e.get("states", [])])).lower()
        has = lambda w, t: re.search(rf"\b{re.escape(w)}s?\b", t)  # whole words, plurals too
        if all(has(w, text) for w in words):
            exact = " ".join(words) in {n.lower() for n in names}
            hits.append((not exact, not all(has(w, " ".join(names).lower()) for w in words), i))
    return [(i, doc["elements"][i]["type"], doc["elements"][i]["name"], files.get(i, "")) for *_, i in sorted(hits)]


def lookup(doc, files, about):
    """The ids among some ids and search words: each id itself, and the best three matches for the other words."""
    ids = [w for w in about if w in doc["elements"]]
    words = [w for w in about if w not in doc["elements"]]
    if words:
        hits = search(doc, files, words)
        if not hits:
            raise ValueError(f"nothing matches {' '.join(words)}; try `ontokit search` with fewer words")
        ids += [i for i, *_ in hits[:3] if i not in ids]
    return ids


def context(doc, files, ids, depth=1):
    """What an agent needs about some elements, compactly: each one in full, the rules and measures on it,
    and its neighbours up to `depth` links away in one line each. Facts that aren't confirmed say so."""
    r = Reader(doc)
    md, seen = [], set(ids)
    for i in ids:
        e = doc["elements"][i]
        where = f"{e['type']}" + (f" in {r.name(e['parent'])}" if e.get("parent") else "") + (f", {files[i]}" if i in files else "")
        first, *rest = r.entry(i, 0)
        md += [f"## {e['name']} ({where})", "", first] + rest
        for x in r.about_rules(i):
            x_el = doc["elements"][x]
            md.append(f"- {x_el['type'].capitalize()} {x_el['name']}: " + " ".join(
                t for t in (x_el.get("quote"), x_el.get("measure"), x_el.get("body", "").replace("\n", " ")) if t))
        qs = [q["text"] for k in ("open_questions",) for q in doc.get(k, []) if i in q.get("applies_to", [])]
        md += [f"- Open question: {q}" for q in qs]
        md.append("")
    ring = set(ids)
    for _ in range(depth):
        ring = {l[end] for l in doc["links"] for end in ("from", "to") if l["from"] in ring or l["to"] in ring} - seen
        ring |= {doc["elements"][i]["parent"] for i in ids if doc["elements"][i].get("parent")} - seen
        if not ring:
            break
        seen |= ring
    near = [i for i in doc["elements"] if i in seen and i not in ids]
    if near:
        md += ["## Nearby", ""]
        for i in near:
            e = doc["elements"][i]
            st = e.get("status", "assumed")
            md.append(f"- {e['name']} ({e['type']}{', ' + st if st != 'confirmed' else ''}, id {i})" + (f": {e['description']}" if e.get("description") else ""))
    return "\n".join(md).rstrip() + "\n"
