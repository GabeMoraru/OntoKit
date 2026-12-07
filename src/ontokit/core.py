"""Load, check and compare OntoKit files."""
import datetime
import hashlib
import json
from pathlib import Path

from jsonschema import Draft7Validator
from ruamel.yaml import YAML

_here = Path(__file__).parent
_schema_path = next(p for p in (_here / "schema.json", _here.parents[1] / "schema.json") if p.exists())
SCHEMA = Draft7Validator(json.loads(_schema_path.read_text()))

# Allowed (from types, to types) for each link type, as in SCHEMA.md. None means any type.
ENDPOINTS = {
    "performs": ({"actor", "system"}, {"step"}),
    "next": ({"step"}, {"step"}),
    "uses": ({"step", "actor", "system"}, {"system", "asset"}),
    "reads": ({"step", "system", "asset"}, {"data"}),
    "writes": ({"step", "system", "asset"}, {"data"}),
    "consumes": ({"step"}, {"item"}),
    "produces": ({"step"}, {"item"}),
    "feeds": ({"system", "data", "asset"}, {"system", "data"}),
    "owns": ({"actor"}, {"system", "data", "asset"}),
    "located_at": (None, {"location"}),
    "related": (None, None),
}


def load(path):
    """Read a YAML file, turning YAML dates into YYYY-MM-DD strings. Duplicate keys are an error."""
    def norm(x):
        if isinstance(x, datetime.date):
            return x.isoformat()[:10]
        if isinstance(x, dict):
            return {k: norm(v) for k, v in x.items()}
        if isinstance(x, list):
            return [norm(v) for v in x]
        return x
    return norm(YAML(typ="safe", pure=True).load(Path(path).read_text(encoding="utf-8")))


def check(doc):
    """Return the errors in one ontology."""
    errors = [f"{'/'.join(map(str, e.path)) or 'file'}: {e.message}" for e in SCHEMA.iter_errors(doc)]
    if errors:
        return errors
    els = doc["elements"]

    refs = [(f"links[{i}].{k}", link[k]) for i, link in enumerate(doc.get("links", [])) for k in ("from", "to")]
    refs += [(f"elements.{id}.parent", el["parent"]) for id, el in els.items() if "parent" in el]
    refs += [(f"{section}[{i}].applies_to", ref)
             for section in ("rules", "assumptions", "open_questions")
             for i, note in enumerate(doc.get(section, []))
             for ref in note.get("applies_to", [])]
    errors += [f"{where}: unknown id '{ref}'" for where, ref in refs if ref not in els]

    for i, link in enumerate(doc.get("links", [])):
        if link["from"] not in els or link["to"] not in els:
            continue
        allowed_from, allowed_to = ENDPOINTS[link["type"]]
        a, b = els[link["from"]]["type"], els[link["to"]]["type"]
        if (allowed_from and a not in allowed_from) or (allowed_to and b not in allowed_to):
            errors.append(f"links[{i}]: '{link['type']}' can't go from {a} '{link['from']}' to {b} '{link['to']}'")

    for start in els:
        id = els[start].get("parent")
        for _ in els:
            if id == start:
                errors.append(f"elements.{start}: parent cycle")
                break
            id = els.get(id, {}).get("parent")

    seen = set()
    for i, link in enumerate(doc.get("links", [])):
        key = (link["from"], link["to"], link["type"], link.get("label"))
        if key in seen:
            errors.append(f"links[{i}]: duplicate link; give it a different label")
        seen.add(key)
    return errors


def _no_status(x):
    return {k: v for k, v in x.items() if k != "status"}


def content_hash(doc):
    """Short hash of a file's content, ignoring formatting, comments, `updated` and every `status`,
    so confirming a fact in a current file doesn't make its future files look stale."""
    body = {k: v for k, v in doc.items() if k != "updated"}
    body["elements"] = {id: _no_status(el) for id, el in doc["elements"].items()}
    body["links"] = [_no_status(link) for link in doc.get("links", [])]
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12]


def _link_key(link):
    return f"{link['from']} -{link['type']}-> {link['to']}" + (f" ({link['label']})" if link.get("label") else "")


SECTIONS = ("goals", "rules", "assumptions", "open_questions")


def changes(current, future):
    """What a future file changes against its current file, by id, by link key and by top-level section.
    Status is ignored, so carrying `confirmed` over or dropping it isn't a change."""
    cur, fut = current["elements"], future["elements"]
    replaced = [(old, new) for new, el in fut.items() for old in el.get("replaces", [])]
    links = lambda doc: {_link_key(l): _no_status(l) for l in doc.get("links", [])}
    cl, fl = links(current), links(future)
    return {
        "added": [id for id in fut if id not in cur],
        "replaced": replaced,
        "removed": [id for id in cur if id not in fut and id not in {old for old, _ in replaced}],
        "changed": {id: sorted(k for k in _no_status(cur[id]) | _no_status(fut[id]) if cur[id].get(k) != fut[id].get(k))
                    for id in fut if id in cur and _no_status(cur[id]) != _no_status(fut[id])},
        "links added": [k for k in fl if k not in cl],
        "links removed": [k for k in cl if k not in fl],
        "links changed": [k for k in fl if k in cl and fl[k] != cl[k]],
        "sections changed": [k for k in SECTIONS if current.get(k, []) != future.get(k, [])],
    }


def compare(current, future):
    """Return (report lines, warnings) for a future file against its current file."""
    c = changes(current, future)
    c["replaced"] = [f"{old} -> {new}" for old, new in c["replaced"]]
    c["changed"] = [f"{id} ({', '.join(fields)})" for id, fields in c["changed"].items()]
    lines = [f"{label}: {', '.join(items)}" for label, items in c.items() if items]
    warnings = [f"'{new}' replaces '{old}', which isn't in the current file"
                for new, el in future["elements"].items() for old in el.get("replaces", []) if old not in current["elements"]]
    based_on = (future.get("based_on") or {}).get("hash")
    now = content_hash(current)
    if not based_on:
        warnings.append(f"based_on has no hash; set it to {now}")
    elif based_on != now:
        warnings.append(f"the current file changed since this file was copied (hash {now}, based_on has {based_on}); "
                        "it may be stale. Bring over what matters, then set based_on.hash to the new value")
    return lines, warnings


def shared(docs):
    """Check ids that sibling files of the same state share, since one id means one thing everywhere.
    `docs` maps each file's path to its valid content. Returns (errors, warnings)."""
    errors, warnings, first = [], [], {}
    for path, doc in docs.items():
        for id, el in doc["elements"].items():
            key = (doc["state"], id)
            if key not in first:
                first[key] = path, el
                continue
            p0, e0 = first[key]
            if el["type"] != e0["type"]:
                errors.append(f"'{id}' has type {e0['type']} in {p0} but {el['type']} in {path}; "
                              "one id must mean one thing, so rename one of them")
            elif el["name"] != e0["name"]:
                warnings.append(f"'{id}' is called '{e0['name']}' in {p0} but '{el['name']}' in {path}")
    return errors, warnings


def combine(docs, name, state):
    """One map from the sibling files of one state, for viewing: a shared id becomes one element,
    taken from the file that describes it most fully, and `properties.file` says where each comes from."""
    out = {"ontology": 0.1, "name": name, "state": state, "elements": {}, "links": []}
    files, links = {}, {}
    for path, doc in docs.items():
        for id, el in doc["elements"].items():
            files.setdefault(id, []).append(str(path))
            if len(el) > len(out["elements"].get(id, {})):
                out["elements"][id] = el
        for link in doc.get("links", []):
            links.setdefault(_link_key(link), link)
        for section in SECTIONS:
            out.setdefault(section, []).extend(doc.get(section, []))
    for id, el in out["elements"].items():
        out["elements"][id] = {**el, "properties": {**el.get("properties", {}), "file": ", ".join(files[id])}}
    out["links"] = list(links.values())
    return out


def validate(path):
    """Check one file, and compare it with its based_on file if it has one.

    Returns (errors, warnings, report lines).
    """
    doc = load(path)
    errors = check(doc)
    if errors:
        return errors, [], []
    count = lambda key: len(doc.get(key) or [])
    lines = [f"hash: {content_hash(doc)}",
             f"elements: {count('elements')}, links: {count('links')}, open questions: {count('open_questions')}"]
    if "based_on" not in doc:
        return [], [], lines
    base = Path(path).parent / doc["based_on"]["file"]
    if not base.exists():
        return [], [f"based_on file not found, so not compared: {base}"], lines
    try:
        base_doc = load(base)
        broken = bool(check(base_doc))
    except Exception:  # broken YAML: validating that file gives the details
        broken = True
    if broken:
        return [], [f"{base} has errors, so not compared; validate it too"], lines
    changed, warnings = compare(base_doc, doc)
    return [], warnings, lines + [f"compared with {base.name}"] + changed
