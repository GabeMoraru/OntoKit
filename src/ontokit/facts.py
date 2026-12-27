"""A bundle's facts as plain sentences, for the people who confirm them, and what a future changes for each role.
Sentences name concepts and steps as [[id]], so a page can link them; `plain` writes the names out."""
import re
from collections import defaultdict

from .read import join, props, value

STEP_KINDS = {"decision": "a decision", "trigger": "what starts things", "outcome": "where things end up"}
LINKS = {"performs": "{a} does {b}.", "uses": "{a} uses {b}.", "reads": "{a} looks at {b}.", "writes": "{a} creates or changes {b}.",
         "feeds": "{a} sends information to {b} automatically.", "stored_in": "Records of {a} live in {b}{ref}.",
         "owns": "{a} is responsible for {b}.", "located_at": "{a} is at {b}.", "related": "{a} {label} {b}."}


# The usual step properties, said the way a person would; any other one is named as it is written.
SAID = {("automation", "manual"): "It is done by hand.", ("automation", "partial"): "It is partly automated.", ("automation", "automated"): "It is automated.",
        "handling_time": "It takes {v}.", "wait_time": "It waits {v}.", "volume": "It happens {v}.", "frequency": "It happens {v}."}


def ref(id):
    return f"[[{id}]]"


def plain(text, els):
    """The sentence with names in place of ids, a step's in quotes, as steps are named after what is done."""
    def name(m):
        e = els.get(m[1], {"name": m[1]})
        return f"“{e['name']}”" if e.get("type") == "step" else e["name"]
    return re.sub(r"\[\[(.+?)\]\]", name, text)


def home(link):
    """The end a link is about: a step, for who performs it, and otherwise the end it starts from."""
    return link["to"] if link["type"] == "performs" else link["from"]


def about_property(k, v):
    v = re.sub(r"^(\S+)/(\w+)$", r"\1 times a \2", value(v))
    v = re.sub(r"^(\d+)(m|h)$", lambda m: f"{m[1]} {'minute' if m[2] == 'm' else 'hour'}{'' if m[1] == '1' else 's'}", v)
    return (SAID.get((k, v)) or SAID.get(k) or f"{k.replace('_', ' ').capitalize()}: {{v}}.").replace("{v}", v)


def about_link(l):
    a, b = ref(l["from"]), ref(l["to"])
    if l["type"] == "next":
        text = f"After {a}, " + (f"if {l['condition']}, " if l.get("condition") else "") + f"{b} comes next" + (f" ({l['label']})." if l.get("label") else ".")
    else:
        text = LINKS[l["type"]].format(a=a, b=b, ref=f", in {l['ref']}" if l.get("ref") else "", label=l.get("label", ""))
        if l.get("label") and l["type"] != "related":
            text = f"{text[:-1]} ({l['label']})."
    return text + (f" {props(l['properties']).capitalize()}." if l.get("properties") else "")


def about_field(id, name, f):
    parts = ([f"{ref(id)} is known by its {name.replace('_', ' ')}"] if f.get("key") else [f"Each {ref(id)} has its {name.replace('_', ' ')}"]) + \
            ([f"which points to {'several ' if f.get('many') else ''}{ref(f['object'])}"] if "object" in f else []) + \
            ([f"set by {ref(f['owner'])}"] if "owner" in f else [])
    return ", ".join(parts) + "." + (f" {f['description'].rstrip('.')}." if f.get("description") else "")


def about_action(id, a):
    who = f"{join(map(ref, a['by']))} can do this" if a.get("by") else "Nobody is named for this"
    move = (f" when it is {' or '.join(a['from'])}" if a.get("from") else "") + (f", which makes it {a['to']}" if a.get("to") else "")
    return f"{a['name']} ({ref(id)}): {who}{move}." + (f" {ref(a['approval'])} must approve it." if "approval" in a else "") + \
        (f" It follows {join(map(ref, a['rules']))}." if a.get("rules") else "") + (f" {a['description'].rstrip('.')}." if a.get("description") else "")


def about_element(id, e, els):
    kind = e.get("kind", e["type"]).replace("-", " ")
    a = "an" if kind[:1] in "aeiou" else "a"
    if e["type"] == "step":
        text = f"{ref(id)} is {STEP_KINDS.get(kind, 'a step')} in {ref(e['parent'])}." if e.get("parent") else f"{ref(id)} is a step."
    elif e["type"] == "rule":
        text = f"{ref(id)} is a rule" + (f" for {join(map(ref, e['applies_to']))}" if e.get("applies_to") else "") + "." + (f" “{e['quote']}”" if e.get("quote") else "")
    elif e["type"] == "metric":
        text = f"{ref(id)} is measured as {e['measure']}." if e.get("measure") else f"{ref(id)} is something we measure."
        text += f" It is {e['baseline']} now." if "baseline" in e else ""
        text += f" The target is {e['target']}." if "target" in e else ""
    elif e["type"] == "object":
        text = f"{ref(id)} is something this work handles."
    else:
        text = f"{ref(id)} is {a} {kind}" + (f" in {ref(e['parent'])}" if e.get("parent") else "") + "."
    if e.get("synonyms"):
        text += f" People also call it {join(e['synonyms'])}."
    if e.get("avoid"):
        text += f" Don't call it {join(e['avoid'])}."
    if e.get("states"):
        text += f" It goes through these states: {', '.join(e['states'])}."
    if e.get("status") == "unknown":
        text += " Nobody has described it yet."
    return " ".join([text, *(e.get(k, "").strip() for k in ("description", "body") if e.get(k))])


def owners(els, links):
    """The roles to ask about each element: who owns it or what it is part of, or else who does the step, or who answers
    for what the rule or metric applies to. A role answers for itself."""
    direct, does = defaultdict(list), defaultdict(list)
    for l in links:
        if els.get(l["from"], {}).get("type") == "role" and l["type"] in ("owns", "performs"):
            (direct if l["type"] == "owns" else does)[l["to"]].append(l["from"])
    out = {}
    for id, e in els.items():
        at, seen = id, set()
        while at in els and at not in direct and els[at]["type"] != "role" and at not in seen:
            seen.add(at)
            at = els[at].get("parent")
        out[id] = direct.get(at) or ([at] if at in els and els[at]["type"] == "role" else does.get(id, []))
    for id, e in els.items():
        out[id] = out[id] or list(dict.fromkeys(r for t in e.get("applies_to", []) for r in out.get(t, [])))
    return out


def facts(doc):
    """Every fact in a graph, in file order. `on` is the element it is about; `kind` and `ref` say where its status is kept."""
    els, links = doc["elements"], doc.get("links", [])
    on = defaultdict(list)
    for l in links:
        on[home(l)].append({"kind": "link", "ref": "|".join((l["from"], l["to"], l["type"], l.get("label", ""))), "text": about_link(l)})
    out = []
    for id, e in els.items():
        out.append({"on": id, "kind": "el", "ref": id, "text": about_element(id, e, els)})
        out += [{"on": id, "kind": "fields", "ref": k, "text": about_field(id, k, f)} for k, f in (e.get("fields") or {}).items()]
        out += [{"on": id, "kind": "actions", "ref": k, "text": about_action(id, a)} for k, a in (e.get("actions") or {}).items()]
        out += [{"on": id, **x} for x in on[id]]
    return {"facts": out, "owners": owners(els, links)}


def role_changes(cur, fut):
    """What a future changes for each role: [{role, rows, same}]. A row has `kind` (gone, new or changed), the step, rule or
    object it is `on`, and sentences for `before` and `after`. `same` lists the role's steps that don't change."""
    docs = (cur, fut)
    replaced = {old: new for new, e in fut["elements"].items() for old in e.get("replaces", [])}

    def performers(doc, id):
        return [l["from"] for l in doc["links"] if l["type"] == "performs" and l["to"] == id]

    def lines(doc, id, role):
        e = doc["elements"][id]
        out = [e[k] for k in ("quote", "description", "body") if e.get(k)]
        out += [about_link(l) for l in doc["links"] if home(l) == id and not (l["type"] == "performs" and l["from"] == role)]
        out += [f"Pain point: {p}" for p in e.get("pain_points", [])]
        return out + [about_property(k, v) for k, v in (e.get("properties") or {}).items()]

    def mine(doc, id, role):
        """What an object lets a role do, or asks of it."""
        e = doc["elements"].get(id, {})
        return [about_action(id, a) for a in (e.get("actions") or {}).values() if role in [*a.get("by", []), a.get("approval")]] + \
               [about_field(id, k, f) for k, f in (e.get("fields") or {}).items() if f.get("owner") == role]

    def row(on, before, after, kind="changed"):
        return {"kind": kind, "on": on, "before": [x for x in before if x not in after], "after": [x for x in after if x not in before]}

    out = []
    for role in dict.fromkeys(i for d in docs for i, e in d["elements"].items() if e["type"] == "role"):
        a, b = ([i for i, e in d["elements"].items() if e["type"] == "step" and role in performers(d, i)] for d in docs)
        rows, same = [], []
        for id in a:
            if id in b:
                r = row(id, lines(cur, id, role), lines(fut, id, role))
                rows.append(r) if r["before"] or r["after"] else same.append(id)
                continue
            now = id if id in fut["elements"] else replaced.get(id)
            who = performers(fut, now) if now else []
            after = [f"{join(map(ref, who))} will do this" + (f", as {ref(now)}." if now != id else ".")] if who else ["This step goes away."]
            rows.append({"kind": "gone", "on": id, "before": lines(cur, id, role), "after": after})
        for id in b:
            if id not in a:
                who = performers(cur, id) if id in cur["elements"] else []
                rows.append({"kind": "new", "on": id, "before": [f"{join(map(ref, who))} does this today."] if who else [], "after": lines(fut, id, role)})
        steps = {*a, *b}
        for id in dict.fromkeys(i for d in docs for i in d["elements"]):
            c, f = (d["elements"].get(id) for d in docs)
            kind = (c or f)["type"]
            if kind == "rule" and steps & {*(c or {}).get("applies_to", []), *(f or {}).get("applies_to", [])}:
                r = row(id, lines(cur, id, role) if c else [], lines(fut, id, role) if f else [])
            elif kind == "object":
                r = row(id, mine(cur, id, role), mine(fut, id, role))
            else:
                continue
            if r["before"] or r["after"]:
                rows.append({**r, "kind": "changed" if c and f else "gone" if c else "new"})
        out.append({"role": role, "rows": rows, "same": same})
    return out
