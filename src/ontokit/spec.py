"""What a developer or coding agent builds from: JSON Schema for the bundle's objects, and a build spec for a future.
Both come from fixed templates, so the same files always give the same output."""
import json

from .core import changes, link_key
from .read import Reader, flow_order, join, load_valid, props, read_changes, sentence

JSON_TYPES = {"text": {"type": "string"}, "string": {"type": "string"}, "number": {"type": "number"}, "integer": {"type": "integer"},
              "money": {"type": "number"}, "date": {"type": "string", "format": "date"},
              "datetime": {"type": "string", "format": "date-time"}, "boolean": {"type": "boolean"}, "list": {"type": "array"}}


def field_schema(els, f):
    """One field. A field that refers to another object holds that object's key. A type we don't know allows any value."""
    if "object" in f:
        target = els[f["object"]]
        key = next((k for k in (target.get("fields") or {}).values() if k.get("key") and "object" not in k), {"type": "text"})
        out = {**field_schema(els, {"type": key.get("type")}), "x-object": f["object"]}
        out = {"type": "array", "items": out} if f.get("many") else out
    else:
        out = dict(JSON_TYPES.get(str(f.get("type", "")).lower(), {}))
    about = [f["description"]] if f.get("description") else []
    about += [f"Type in the bundle: {f['type']}."] if f.get("type") and not out else []
    about += [f"Set by {els[f['owner']]['name']}."] if f.get("owner") else []
    about += [f"Not confirmed: {f['status']}."] if f.get("status", "confirmed") != "confirmed" else []
    return {**out, **({"description": " ".join(map(sentence, about))} if about else {})}


def keys(els, i):
    """The fields that identify an object, as JSON Schema properties; `id` when the bundle doesn't say."""
    fields = els[i].get("fields") or {}
    return {n: field_schema(els, f) for n, f in fields.items() if f.get("key")} or \
        {"id": {"type": "string", "description": "The bundle doesn't say which field identifies this object."}}


def types(doc):
    """JSON Schema with one definition per object: its fields, its states, and its actions as allowed transitions."""
    els, out = doc["elements"], {}
    for i, e in els.items():
        if e["type"] != "object":
            continue
        fields = {n: field_schema(els, f) for n, f in (e.get("fields") or {}).items()}
        state = "lifecycle_state" if "state" in fields else "state"
        about = [e["description"]] if e.get("description") else []
        about += [f"Don't call it {join(e['avoid'])}."] if e.get("avoid") else []
        about += [f"Not confirmed: {e.get('status', 'assumed')}."] if e.get("status") != "confirmed" else []
        out[i] = {"title": e["name"], "type": "object", **({"description": " ".join(map(sentence, about))} if about else {}),
                  "properties": {**fields, **({state: {"enum": e["states"]}} if e.get("states") else {})}}
        required = [n for n, f in (e.get("fields") or {}).items() if f.get("key")]
        out[i].update({"required": required} if required else {})
        if e.get("actions"):
            out[i]["x-actions"] = {a: {k: v for k, v in act.items() if k in ("name", "by", "from", "to", "approval", "rules", "status")}
                                   for a, act in e["actions"].items()}
    return {"$schema": "http://json-schema.org/draft-07/schema#", "title": doc["name"], "definitions": out}


def tool(r, i, a, act):
    """An action as a tool definition, in MCP's shape."""
    e = r.els[i]
    say = [act["description"]] if act.get("description") else [f"{act['name']}: {e['name']}"]
    say += [f"Only for {either(map(r.name, act['by']))}"] if act.get("by") else []
    say += [f"It must be {either(act['from'])}"] if act.get("from") else []
    say += [f"It becomes {act['to']}"] if act.get("to") else []
    say += [f"Needs approval from {r.name(act['approval'])}"] if act.get("approval") else []
    say += [f"Must follow: {join(map(r.name, act['rules']))}"] if act.get("rules") else []
    given = keys(r.els, i)
    if act.get("approval"):
        given["approved_by"] = {"type": "string", "description": f"The {r.name(act['approval'])} who approved it."}
    return {"name": f"{i}_{a}".replace("-", "_"), "description": " ".join(map(sentence, say)),
            "inputSchema": {"type": "object", "properties": given, "required": [k for k in given if k != "approved_by"]}}


def either(names):
    names = list(names)
    return " or ".join(filter(None, [", ".join(names[:-1]), names[-1]]))


def case(given, when, then):
    """One acceptance case on one line."""
    return "1. " + ", ".join(f"**{word}** {' and '.join(parts)}" for word, parts in (("Given", given), ("when", [when]), ("then", then))) + "."


def step_cases(r, s):
    e = r.els[s]
    ends = lambda links, t, end: [r.name(l[end]) for l in links if l["type"] == t]
    who = ends(r.into[s], "performs", "from")
    before = [f'"{r.name(l["from"])}" is done' + (f" with “{l['condition']}”" if l.get("condition") else "") for l in r.into[s] if l["type"] == "next"]
    nxt = [l for l in r.out[s] if l["type"] == "next"]
    plain, branches = [l for l in nxt if not l.get("condition")], [l for l in nxt if l.get("condition")]
    human = e.get("properties", {}).get("human_role")
    then = [f"it has read {join(x)}" for x in [ends(r.out[s], "reads", "to")] if x] + \
           [f"it has created or updated {join(x)}" for x in [ends(r.out[s], "writes", "to")] if x] + \
           [f"it has worked through {join(x)}" for x in [ends(r.out[s], "uses", "to")] if x] + \
           ([f"nothing takes effect until a person has done their part: {human}"] if human in ("review", "approve", "decide") else []) + \
           ["next is " + join(f'"{r.name(l["to"])}"' for l in plain) + (", at the same time" if len(plain) > 1 else "") for _ in plain[:1]]
    out = [case([" or ".join(before) or "the process starts here"], f'{join(who) if who else "someone (the bundle does not say who)"} does "{e["name"]}"',
                then or ["the step is done" if nxt else "the flow ends here"])]
    for l in branches:
        out.append(case([f'"{e["name"]}" is done with “{l["condition"]}”'], "the flow continues", [f'next is "{r.name(l["to"])}"', "no other branch runs"]))
    return out


def action_cases(r, i, act):
    e, name = r.els[i], act["name"]
    by = either(map(r.name, act["by"])) if act.get("by") else "someone"
    start = [f"a {e['name']} that is {either(act['from'])}" if act.get("from") else f"a {e['name']}"]
    lead = r.name(act["approval"]) if act.get("approval") else None
    when = f" if {join(map(r.name, act['rules']))} asks for it" if act.get("rules") else ""
    ok = [f"{lead} has approved it{when}"] if lead else []
    refused = lambda why: [f"it is refused because {why}", f"the {e['name']} doesn't change"]
    out = [case(start + ok, f'{by} does "{name}"', [f"the {e['name']} is {act['to']}" if act.get("to") else "it is done"])]
    other = [s for s in e.get("states", []) if s not in act.get("from", [])]
    if act.get("from") and other:
        out.append(case([f"a {e['name']} that is {either(other)}"], f'anyone does "{name}"', refused("it is in the wrong state")))
    if act.get("by"):
        out.append(case(start + ok, f'anyone but {by} does "{name}"', refused("they may not do it")))
    if lead:
        needs = f"{lead} has not approved it" + (f" and {join(map(r.name, act['rules']))} asks for it" if act.get("rules") else "")
        out.append(case(start + [needs], f'{by} does "{name}"', refused("it needs approval")))
    return out


def scope(base, doc):
    """The steps to build, and what they work with: (steps, objects they write, everything else they touch)."""
    c = changes(base, doc)
    els = doc["elements"]
    touched = {*c["added"], *c["changed"]}
    new = {*c["links added"], *c["links changed"]}
    touched |= {l["from"] if l["type"] == "next" else l["to"] if l["type"] == "performs" else l["from"] for l in doc["links"] if link_key(l) in new}
    touched |= {l["to"] for l in doc["links"] if l["type"] == "performs" and l["from"] in touched and els[l["from"]]["type"] == "system"}
    steps = [s for s in flow_order(els, doc["links"]) if s in touched]
    actors = {i for i in touched if els[i]["type"] == "system"}
    writes = {l["to"] for l in doc["links"] if l["type"] == "writes" and l["from"] in {*steps, *actors}} | {i for i in touched if els[i]["type"] == "object"}
    near = {l[a] for l in doc["links"] for a, b in (("from", "to"), ("to", "from")) if l[b] in {*steps, *actors} and l["type"] != "next"}
    return steps, [i for i in els if i in writes], [i for i in els if i in (touched | near) - set(steps) - writes]


def spec(root, future):
    """A build spec for one future, as Markdown."""
    base, (doc, files) = load_valid(root)[0], load_valid(root, future)
    r = Reader(doc, base)
    els = r.els
    steps, objects, others = scope(base, doc)
    inside = {*steps, *objects, *others}
    md = [f"# Build spec: {doc['name']}, {future}", ""] + ([doc["description"], ""] if doc.get("description") else [])
    md += [f"Generated by `ontokit spec` from the bundle. The bundle is the source of truth: when they differ, change it and run this again. "
           f"For more on any id, run `ontokit context <bundle> <id> --future {future}`.", "", "## What changes", ""]
    md += read_changes(base, doc, r.name)

    metrics = [i for i, e in els.items() if e["type"] == "metric" and inside & set(e.get("applies_to", []))]
    if metrics:
        md += ["", "## What it should improve", ""]
        md += [f"- {els[i]['name']}" + (f": {els[i]['measure']}" if els[i].get("measure") else "") +
               "".join(f", {word} {els[i][k]}" for word, k in (("from", "baseline"), ("to", "target")) if k in els[i]) + "." for i in metrics]

    asks = [q for q in doc.get("open_questions", []) if not q.get("applies_to") or inside & set(q["applies_to"])]
    unsure = [i for i in els if i in inside and els[i].get("status", "assumed") != "confirmed"]
    if asks or unsure:
        md += ["", "## Ask before building", "", "Don't guess these. Ask the person who owns the bundle.", ""]
        md += [f"- [ ] {sentence(q['text'])}" for q in asks]
        md += [f"- [ ] Confirm {r.name(i)} (`{i}`, {els[i].get('status', 'assumed')})." for i in unsure]
    limits = [n for n in doc.get("assumptions", []) if not n.get("applies_to") or inside & set(n["applies_to"])]
    if limits:
        md += ["", "## Assumptions and limits", ""] + [f"- {sentence(n['text'])}" for n in limits]

    parts = [i for i in others if els[i]["type"] in ("system", "object")]
    if parts:
        md += ["", "## What it connects to", ""]
        for i in parts:
            extra = props(els[i].get("properties", {}))
            md.append(f"- **{els[i]['name']}** (`{i}`, {els[i].get('kind', els[i]['type'])}). {r.about(i)}" + (f" {sentence(extra)}" if extra else ""))

    if steps:
        md += ["", "## Steps", "", "Each case is an acceptance test."]
        for s in steps:
            md += ["", f"### {els[s]['name']} (`{s}`)"] + (["", sentence(els[s]["description"])] if els[s].get("description") else []) + [""] + step_cases(r, s)

    applied = {i for s in objects for a in (els[s].get("actions") or {}).values() for i in a.get("rules", [])}
    rules = [i for i, e in els.items() if e["type"] == "rule" and (i in applied or inside & set(e.get("applies_to", [])))]
    if rules:
        md += ["", "## Rules", "", "Test each limit a rule states just below, at and just above it. Cite the rule's id in the test."]
        for i in rules:
            e = els[i]
            words = [f"> {e['quote']}"] if e.get("quote") else []
            words += [""] if words and e.get("body") else []
            words += e.get("body", "").splitlines() or ([] if words else [e.get("description", "The bundle doesn't give its text: ask.")])
            on = [r.name(t) for t in e.get("applies_to", []) if t in inside]
            md += ["", f"### {e['name']} (`{i}`)", "", *words, "",
                   (f"Applies to {join(on)}. " if on else "") + f"Source: {sentence(e.get('source', 'not recorded'))}"]

    acts = [(i, a, act) for i in objects for a, act in (els[i].get("actions") or {}).items()]
    if acts:
        md += ["", "## Actions", "", "These are the only changes the bundle allows to what this build writes. Each case is an acceptance test."]
        may = lambda who: [f'"{act["name"]}"' for _, _, act in acts if who in act.get("by", [])]
        md += [""] + [f"- {r.name(i)} may do {join(may(i))}." if may(i) else f"- {r.name(i)} may do none of them: it leaves them to those who may."
                      for i in others if els[i]["type"] == "system" and any(l["type"] == "performs" for l in r.out[i]) and i not in base["elements"]]
        for i, a, act in acts:
            unsure = f", {act['status']}" if act.get("status", "confirmed") != "confirmed" else ""
            md += ["", f"### {act['name']} (`{i}.{a}`{unsure})", ""] + action_cases(r, i, act)
        md += ["", "As tools for an agent, in MCP's format:", "", "```json",
               json.dumps([tool(r, *x) for x in acts], indent=2, ensure_ascii=False), "```"]
    if objects:
        md += ["", f"For the objects' fields and states as JSON Schema, run `ontokit types <bundle> --future {future}`."]
    return "\n".join(md) + "\n"
