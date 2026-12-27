"""Turn OntoKit 1 maps (.onto.yaml) into a bundle. Run once; check the result with `ontokit validate`."""
import io
import re
from pathlib import Path

from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap, CommentedSeq

from .core import FOLDERS, _plain

TYPE = {"actor": "role", "data": "object", "item": "object"}
LINK = {"consumes": "reads", "produces": "writes"}


def slug(text, taken):
    base = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40].strip("-") or "x"
    base = base if base[0].isalpha() else "x-" + base
    out, n = base, 2
    while out in taken:
        out, n = f"{base}-{n}", n + 1
    return out


def concepts(doc):
    """The concepts of one v1 map: {id: front matter}, the index fields, and notes on what was guessed."""
    els, out, notes = doc.get("elements", {}), {}, []
    for id, el in els.items():
        if el["type"] == "step" and el.get("kind") != "process":
            continue
        fm = {"type": "process" if el["type"] == "step" else TYPE.get(el["type"], el["type"]), "name": el["name"]}
        fm.update({k: v for k, v in el.items() if k not in ("type", "name", "parent") and not (k == "kind" and v == "process")})
        if el.get("parent"):
            if el["type"] == "data":  # a table inside an app: the object is stored in the app
                fm.setdefault("links", []).append({"to": el["parent"], "type": "stored_in"})
            else:
                fm["parent"] = el["parent"]
        out[id] = fm
    loose = [id for id, el in els.items() if el["type"] == "step" and el.get("kind") != "process"
             and (els.get(el.get("parent"), {}).get("kind") != "process")]
    if loose:
        pid = slug(doc.get("name", "process"), set(els))
        out[pid] = {"type": "process", "name": doc.get("name", "Process")}
        notes.append(f"steps with no process went into a new process '{pid}'")
    for id, el in els.items():
        if el["type"] == "step" and el.get("kind") != "process":
            owner = el["parent"] if id not in loose else pid
            out[owner].setdefault("steps", {})[id] = {k: v for k, v in el.items() if k not in ("type", "parent")}
    home = {sid: (pid, s) for pid, fm in out.items() for sid, s in fm.get("steps", {}).items()} | {i: (i, fm) for i, fm in out.items()}
    for l in doc.get("links", []):
        l = {**l, "type": LINK.get(l["type"], l["type"])}
        written_on = l["to"] if l["type"] == "performs" else l["from"]
        entry = {"from": l["from"]} if l["type"] == "performs" else {"to": l["to"]}
        entry.update({k: v for k, v in l.items() if k not in ("from", "to")})
        if "status" in entry and entry["status"] == home[written_on][1].get("status"):  # a link has the status of what it's written on
            del entry["status"]
        home[written_on][1].setdefault("links", []).append(entry)
    for kind, section in (("rule", "rules"), ("metric", "goals")):
        for note in doc.get(section, []):
            id = slug(note["text"], set(out) | set(home))
            fm = {"type": kind, "name": note["text"]}
            if kind == "metric":
                fm.update({k: note[k] for k in ("baseline", "target") if k in note})
                fm.update({"measure": note["metric"]} if "metric" in note else {})
            fm.update({k: note[k] for k in ("applies_to", "source") if k in note})
            out[id] = fm
    head = {k: doc[k] for k in ("assumptions", "open_questions") if doc.get(k)}
    return out, head, notes


def dump(fm, body=""):
    """Front matter as YAML between --- lines, with links on one line each."""
    def node(x, flow=False):
        if isinstance(x, dict):
            m = CommentedMap((k, node(v, k == "links" or k == "properties")) for k, v in x.items())
            if flow:
                m.fa.set_flow_style()
            return m
        if isinstance(x, list):
            seq = CommentedSeq(node(v, flow) for v in x)
            if not any(isinstance(v, (dict, list)) for v in x) and not any("," in str(v) for v in x):
                seq.fa.set_flow_style()
            return seq
        return x
    rt = YAML()
    rt.width = 4096
    rt.indent(mapping=2, sequence=4, offset=2)
    out = io.StringIO()
    rt.dump(node(fm), out)
    return f"---\n{out.getvalue()}---\n" + (f"{body.strip()}\n" if body.strip() else "")


def write_bundle(folder, concepts, head):
    folder = Path(folder)
    for id, fm in concepts.items():
        p = folder / FOLDERS[fm["type"]] / f"{id}.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(dump(fm), encoding="utf-8", newline="")
    (folder / "index.md").write_text(dump(head), encoding="utf-8", newline="")


def merge(maps):
    """Several v1 maps of one state as one: a shared id keeps the fullest copy."""
    out, head, notes = {}, {}, []
    for doc in maps:
        c, h, n = concepts(doc)
        notes += n
        for id, fm in c.items():
            if id in out and fm.get("steps") and out[id].get("steps"):
                fm = {**out[id], **fm, "steps": {**out[id]["steps"], **fm["steps"]}}
            if len(str(fm)) >= len(str(out.get(id, ""))):
                out[id] = fm
        for k, v in h.items():
            head.setdefault(k, []).extend(x for x in v if x not in head[k])
    return out, head, notes


def migrate(source, target):
    """Write a bundle at `target` from a v1 file or a folder of them. Current maps become the bundle; each other state
    becomes a future holding only what it changes. Returns notes on what was guessed."""
    source, target = Path(source), Path(target)
    if target.exists() and any(target.iterdir()):
        raise ValueError(f"{target} isn't empty")
    paths = sorted(source.rglob("*.onto.yaml")) if source.is_dir() else [source]
    if not paths:
        raise ValueError("no .onto.yaml files there")
    load = lambda p: _plain(YAML(typ="safe", pure=True).load(p.read_text(encoding="utf-8")))
    maps = [load(p) for p in paths]
    by_state = {}
    for doc in maps:
        by_state.setdefault(doc.get("state", "current"), []).append(doc)
    current = by_state.pop("current", None) or by_state.pop(next(iter(by_state)))
    base, head, notes = merge(current)
    name = current[0].get("name", "Bundle") if len(current) == 1 else source.resolve().name
    write_bundle(target, base, {"ontokit": 2, "name": name, **({"description": current[0]["description"]}
                                                                if len(current) == 1 and current[0].get("description") else {}), **head})
    for state, docs in by_state.items():
        fut, fhead, more = merge(docs)
        notes += more
        changed = {id: fm for id, fm in fut.items() if base.get(id) != fm}
        removed = [id for id in base if id not in fut]  # steps go with their process, which the future rewrites
        folder = target / "futures" / slug(state, set())
        write_bundle(folder, changed, {"future": state, **{k: [x for x in v if x not in head.get(k, [])] for k, v in fhead.items()},
                                       **({"removes": removed} if removed else {})})
    return notes
