"""What depends on a concept or step: what to check, and who to tell, before changing it."""
from .read import Reader, join

# For each link type, how its `from` end depends on its `to` end, and how its `to` end depends on its `from` end.
DEPENDS = {"performs": (None, "is done by {}"), "next": (None, "comes after {}"), "uses": ("uses {}", None),
           "reads": ("reads {}", None), "writes": ("writes {}", "is written by {}"), "feeds": (None, "is fed by {}"),
           "stored_in": ("is stored in {}", None), "owns": (None, "is owned by {}"), "located_at": ("is at {}", None),
           "related": ("is related to {}", "is related to {}")}


def dependents(r, i):
    """What depends directly on element `i`, and why: [(id, reason)]."""
    out = [(l["from"], DEPENDS[l["type"]][0]) for l in r.into[i]] + [(l["to"], DEPENDS[l["type"]][1]) for l in r.out[i]]
    out += [(t, "must follow {}" if r.els[i]["type"] == "rule" else None) for t in r.els[i].get("applies_to", [])]
    for id, e in r.els.items():
        if e["type"] == "metric" and {i, r.els[i].get("parent")} & set(e.get("applies_to", [])):
            out.append((id, "measures {}"))
        if e.get("parent") == i:
            out.append((id, "is part of {}"))
        for name, f in (e.get("fields") or {}).items():
            out += [(id, f"refers to {{}} in its field {name}")] if f.get("object") == i else []
            out += [(id, f"has its field {name} set by {{}}")] if f.get("owner") == i else []
        for a in (e.get("actions") or {}).values():
            out += [(id, f"has the action {a['name']}, done by {{}}")] if i in a.get("by", []) else []
            out += [(id, f"has the action {a['name']}, approved by {{}}")] if a.get("approval") == i else []
            out += [(id, f"has the action {a['name']}, which must follow {{}}")] if i in a.get("rules", []) else []
    return [(id, why) for id, why in out if why and id != i]


def impact(doc, files, ids, depth=2):
    """What a change to these elements could affect, nearest first, as Markdown. Each line says why."""
    r = Reader(doc)
    md, seen, ring = [f"# What depends on {join(map(r.name, ids))}"], set(ids), list(ids)
    for step in range(depth):
        found = {}
        for i in ring:
            for id, why in dependents(r, i):
                if id not in seen:
                    reasons = found.setdefault(id, [])
                    reasons += [why.format(r.name(i))] if why.format(r.name(i)) not in reasons else []
        if not found:
            break
        md += ["", "## Directly" if step == 0 else f"## {step + 1} steps away", ""]
        for id, reasons in found.items():
            e = doc["elements"][id]
            st = e.get("status", "assumed")
            where = e["type"] + (f" in {r.name(e['parent'])}" if e["type"] == "step" else "") + (f", {st}" if st != "confirmed" else "")
            md.append(f"- {e['name']} ({where}, id {id}, {files.get(id, '')}): {join(reasons)}")
        seen |= set(found)
        ring = list(found)
    if len(md) == 1:
        md += ["", "Nothing in the bundle."]
    tell = {}
    for l in doc["links"]:
        if l["type"] in ("performs", "owns") and l["to"] in seen and doc["elements"][l["from"]]["type"] == "role":
            tell.setdefault(l["from"], []).append(r.name(l["to"]))
    if tell:
        md += ["", "## Who to tell", ""] + [f"- {r.name(i)}: {join(dict.fromkeys(what))}" for i, what in tell.items()]
    return "\n".join(md) + "\n"
