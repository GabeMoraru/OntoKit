"""Load, check and compare OntoKit bundles: folders of Markdown files with YAML front matter."""
import datetime
import json
import re
from pathlib import Path

from jsonschema import Draft7Validator
from ruamel.yaml import YAML

_here = Path(__file__).parent
_schema_path = next(p for p in (_here / "schema.json", _here.parents[1] / "schema.json") if p.exists())
_schema = json.loads(_schema_path.read_text())
SCHEMAS = {name: Draft7Validator({"$ref": f"#/definitions/{name}", "definitions": _schema["definitions"]})
           for name in ("index", "future", "process", "object", "rule", "metric", "other")}

# Allowed (from types, to types) for each link type, as in SCHEMA.md. None means any type.
ENDPOINTS = {
    "performs": ({"role", "system"}, {"step"}),
    "next": ({"step"}, {"step"}),
    "uses": ({"step", "role", "system"}, {"system", "asset"}),
    "reads": ({"step", "system", "asset"}, {"object"}),
    "writes": ({"step", "system", "asset"}, {"object"}),
    "feeds": ({"system", "object", "asset"}, {"system", "object"}),
    "stored_in": ({"object"}, {"system", "asset", "location"}),
    "owns": ({"role"}, {"process", "system", "object", "asset", "rule", "metric"}),
    "located_at": (None, {"location"}),
    "related": (None, None),
}
FOLDERS = {"process": "processes", "role": "roles", "system": "systems", "object": "objects", "rule": "rules",
           "metric": "metrics", "location": "locations", "asset": "assets"}
SECTIONS = ("assumptions", "open_questions")
SKIP = {"index.md", "readme.md"}


def _plain(x):
    """YAML values as plain Python, with dates as YYYY-MM-DD strings."""
    if isinstance(x, datetime.date):
        return x.isoformat()[:10]
    if isinstance(x, dict):
        return {k: _plain(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_plain(v) for v in x]
    return x


def split(text):
    """A Markdown file's front matter text and body. A file with no front matter has an empty one."""
    m = re.match(r"---[ \t]*\r?\n(.*?)^---[ \t]*(?:\r?\n|$)", text, re.S | re.M)
    return (m.group(1), text[m.end():]) if m else ("", text)


def read_md(path):
    """(front matter, body) of a Markdown file. Duplicate keys are an error."""
    head, body = split(Path(path).read_text(encoding="utf-8"))
    fm = _plain(YAML(typ="safe", pure=True).load(head)) if head.strip() else None
    if not isinstance(fm, dict):
        raise ValueError("no YAML front matter between --- lines at the top")
    return fm, body.strip()


def is_bundle(path):
    """True for a folder whose index.md front matter has `ontokit:`."""
    try:
        return "ontokit" in read_md(Path(path) / "index.md")[0]
    except (OSError, ValueError):
        return False


def find_bundles(path):
    """The bundle at `path`, or every bundle under it."""
    path = Path(path)
    if is_bundle(path):
        return [path]
    return sorted(p.parent for p in path.glob("**/index.md")
                  if not any(part.startswith(".") for part in p.relative_to(path).parts) and is_bundle(p.parent))


def bundle_of(path):
    """The bundle a file or folder belongs to, or None."""
    for p in [Path(path).resolve(), *Path(path).resolve().parents]:
        if is_bundle(p):
            return p
    return None


def concept_files(folder, top=True):
    """The concept files in a bundle or future folder: every .md file but index.md and README.md, outside dot folders
    and, at the bundle's top, outside futures/."""
    out = []
    for p in sorted(Path(folder).rglob("*.md")):
        parts = p.relative_to(folder).parts
        if p.name.lower() in SKIP and len(parts) == 1 or any(x.startswith(".") for x in parts) or (top and parts[0] == "futures"):
            continue
        out.append(p)
    return out


def futures(root):
    """Names of a bundle's futures: the folders under futures/ that have an index.md."""
    return sorted(p.parent.name for p in Path(root).glob("futures/*/index.md"))


def _schema_errors(fm, where, kind=None):
    kind = kind or {"process": "process", "object": "object", "rule": "rule", "metric": "metric"}.get(fm.get("type"), "other")
    return [f"{where}: {'/'.join(map(str, e.path)) or 'front matter'}: {e.message}" for e in SCHEMAS[kind].iter_errors(fm)]


def parse(folder, root, top=True):
    """The concepts in a bundle or future folder: ({id: (relative path, front matter, body)}, errors)."""
    concepts, errors = {}, []
    for p in concept_files(folder, top):
        rel = p.relative_to(root).as_posix()
        try:
            fm, body = read_md(p)
        except Exception as e:  # unreadable file, broken YAML or no front matter
            errors.append(f"{rel}: {e}")
            continue
        id = p.stem
        bad = _schema_errors(fm, rel)
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,62}", id):
            bad.append(f"{rel}: the file name is the id, so it must be lowercase letters, digits and hyphens")
        if id in concepts:
            bad.append(f"{rel}: id '{id}' is also {concepts[id][0]}")
        errors += bad
        if not bad:
            concepts[id] = (rel, fm, body)
    return concepts, errors


def compile(concepts, head, state="current"):
    """One graph from concepts: every concept and step is an element, and every link has `from` and `to`.
    Returns (doc, files, homes): the file each element is written in, and the element each link is written on."""
    doc = {"name": head.get("name", ""), "state": state}
    doc.update({k: head[k] for k in ("description", *SECTIONS) if k in head})
    doc["elements"], doc["links"] = {}, []
    files, homes, errors = {}, {}, []

    def add(home, link):
        if "status" not in link and "status" in doc["elements"][home]:  # a link has the status of what it's written on
            link = {**link, "status": doc["elements"][home]["status"]}
        out = {"from": home, **link} if "to" in link else {"from": link["from"], "to": home, **{k: v for k, v in link.items() if k != "from"}}
        out = {"from": out["from"], "to": out["to"], **{k: v for k, v in out.items() if k not in ("from", "to")}}
        homes[link_key(out)] = home
        doc["links"].append(out)

    for id, (rel, fm, body) in concepts.items():
        el = {k: v for k, v in fm.items() if k not in ("links", "steps")}
        if body:
            el["body"] = body
        doc["elements"][id], files[id] = el, rel
        for sid, step in (fm.get("steps") or {}).items():
            if sid in doc["elements"]:
                errors.append(f"{rel}: step id '{sid}' is also used by {files[sid]}")
                continue
            doc["elements"][sid] = {"type": "step", **{k: v for k, v in step.items() if k != "links"}, "parent": id}
            files[sid] = rel
    for id, (rel, fm, body) in concepts.items():
        for link in fm.get("links", []):
            add(id, link)
        for sid, step in (fm.get("steps") or {}).items():
            for link in step.get("links", []):
                add(sid, link)
    return doc, files, homes, errors


def overlay(concepts, head, folder, root):
    """A future's concepts: the bundle's, with the future folder's files in place of the same ids, and its removals.
    Returns (concepts, future head, errors)."""
    head_path = Path(folder) / "index.md"
    rel = head_path.relative_to(root).as_posix()
    try:
        fhead, _ = read_md(head_path)
    except Exception as e:
        return concepts, {}, [f"{rel}: {e}"]
    errors = _schema_errors(fhead, rel, "future")
    changed, more = parse(folder, root, top=False)
    errors += more
    out = {**concepts, **changed}
    removes = fhead.get("removes", []) if not errors else []
    for id in removes:
        if id in out:
            del out[id]
            continue
        owner = next((c for c, (_, fm, _) in out.items() if id in (fm.get("steps") or {})), None)
        if owner is None:
            errors.append(f"{rel}: removes '{id}', which isn't in the bundle")
            continue
        r, fm, body = out[owner]
        out[owner] = (r, {**fm, "steps": {k: v for k, v in fm["steps"].items() if k != id}}, body)
    merged = {"name": head.get("name", ""), **({"description": fhead["description"]} if "description" in fhead else {})}
    merged.update({k: head.get(k, []) + fhead.get(k, []) for k in SECTIONS if k in head or k in fhead})  # a future adds notes
    return out, merged, errors


def load(root, future=None):
    """Read a bundle, or one of its futures, as one graph. Returns (doc, errors, files, homes).
    `doc` is None when files can't be read or don't match the schema; otherwise `errors` lists the graph's problems."""
    root = Path(root)
    try:
        head, _ = read_md(root / "index.md")
    except Exception as e:
        return None, [f"index.md: {e}"], {}, {}
    errors = _schema_errors(head, "index.md", "index")
    concepts, more = parse(root, root)
    errors += more
    state = "current"
    if future is not None:
        folder = root / "futures" / future
        if not (folder / "index.md").exists():
            return None, [f"no future called '{future}'; this bundle has {', '.join(futures(root)) or 'none'}"], {}, {}
        concepts, fhead, more = overlay(concepts, head, folder, root)
        errors += more
        own = {k: fhead.get(k, [])[len(head.get(k, [])):] for k in SECTIONS}
        # the bundle's notes about something this future removes no longer apply
        keep = lambda k, n: n in own[k] or all(t in concepts or any(t in (fm.get("steps") or {}) for _, fm, _ in concepts.values())
                                                for t in n.get("applies_to", []))
        head = {**fhead, **{k: [n for n in fhead[k] if keep(k, n)] for k in SECTIONS if k in fhead}} if fhead else head
        state = future
    if errors:
        return None, errors, {}, {}
    doc, files, homes, errors = compile(concepts, head, state)
    return doc, errors + check(doc, files), files, homes


def check(doc, files=None):
    """The problems in a graph that JSON Schema can't see: unknown ids, link end types, parents and duplicates."""
    els, files = doc["elements"], files or {}
    at = lambda id: f"{files[id]}: " if id in files else ""
    errors = []
    for l in doc["links"]:
        home = l["from"] if l["from"] in files else l["to"]
        for end in ("from", "to"):
            if l[end] not in els:
                errors.append(f"{at(home)}{l['type']} link {l['from']} -> {l['to']}: unknown id '{l[end]}'")
        if l["from"] in els and l["to"] in els:
            allowed_from, allowed_to = ENDPOINTS[l["type"]]
            a, b = els[l["from"]]["type"], els[l["to"]]["type"]
            if (allowed_from and a not in allowed_from) or (allowed_to and b not in allowed_to):
                errors.append(f"{at(home)}'{l['type']}' can't go from {a} '{l['from']}' to {b} '{l['to']}'")

    def ref(where, id, field, types=None):
        if id not in els:
            errors.append(f"{at(where)}{where}: {field} names unknown id '{id}'")
        elif types and els[id]["type"] not in types:
            errors.append(f"{at(where)}{where}: {field} '{id}' is a {els[id]['type']}, not a {' or '.join(sorted(types))}")

    for id, el in els.items():
        if "parent" in el and el["type"] != "step":
            ref(id, el["parent"], "parent", {"process"} if el["type"] == "process" else None)
        for target in el.get("applies_to", []):
            ref(id, target, "applies_to")
        for name, f in (el.get("fields") or {}).items():
            if "object" in f:
                ref(id, f["object"], f"field '{name}'", {"object"})
            if "owner" in f:
                ref(id, f["owner"], f"field '{name}' owner", {"role", "system"})
        for aid, a in (el.get("actions") or {}).items():
            for who in a.get("by", []):
                ref(id, who, f"action '{aid}' by", {"role", "system"})
            if "approval" in a:
                ref(id, a["approval"], f"action '{aid}' approval", {"role"})
            for r in a.get("rules", []):
                ref(id, r, f"action '{aid}' rules", {"rule"})
            for s in [*a.get("from", []), *([a["to"]] if "to" in a else [])]:
                if s not in el.get("states", []):
                    errors.append(f"{at(id)}{id}: action '{aid}' names state '{s}', which isn't in its states")
    for section in SECTIONS:
        for note in doc.get(section, []):
            errors += [f"index.md: {section}: '{note['text'][:40]}' applies to unknown id '{t}'" for t in note.get("applies_to", []) if t not in els]

    for start in els:
        id = els[start].get("parent")
        for _ in els:
            if id == start:
                errors.append(f"{at(start)}{start}: parent cycle")
                break
            id = els.get(id, {}).get("parent")

    seen = set()
    for l in doc["links"]:
        key = link_key(l)
        if key in seen:
            errors.append(f"{at(l['from'])}duplicate link {key}; give one a different label")
        seen.add(key)
    return errors


def _no_status(x):
    """An element or link without how sure we are of it: its status, who confirmed it and until when."""
    return {k: v for k, v in x.items() if k not in ("status", "verified", "stale_after")}


def link_key(link):
    return f"{link['from']} -{link['type']}-> {link['to']}" + (f" ({link['label']})" if link.get("label") else "")


def changes(current, future):
    """What a future changes against the current bundle, by id, by link and by section.
    Status is ignored, so carrying `confirmed` over or dropping it isn't a change."""
    cur, fut = current["elements"], future["elements"]
    replaced = [(old, new) for new, el in fut.items() for old in el.get("replaces", [])]
    links = lambda doc: {link_key(l): _no_status(l) for l in doc.get("links", [])}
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
    """Report lines for a future against the current bundle, and warnings."""
    c = changes(current, future)
    c["replaced"] = [f"{old} -> {new}" for old, new in c["replaced"]]
    c["changed"] = [f"{id} ({', '.join(fields)})" for id, fields in c["changed"].items()]
    lines = [f"{label}: {', '.join(items)}" for label, items in c.items() if items]
    warnings = [f"'{new}' replaces '{old}', which isn't in the current bundle"
                for new, el in future["elements"].items() for old in el.get("replaces", []) if old not in current["elements"]]
    return lines, warnings


def validate(root):
    """Check a bundle and each of its futures. Returns (errors, warnings, report lines)."""
    doc, errors, _, _ = load(root)
    if doc is None or errors:
        return errors, [], []
    count = lambda t: sum(1 for e in doc["elements"].values() if e["type"] == t)
    known = [*doc["elements"].values(), *doc["links"]]
    unconfirmed = sum(1 for x in known if x.get("status", "assumed") != "confirmed")
    stale = sum(1 for x in known if x.get("stale_after", "9999") < datetime.date.today().isoformat())
    lines = [", ".join(f"{count(t)} {FOLDERS[t] if count(t) != 1 else t}" for t in FOLDERS if count(t)) +
             f", {count('step')} steps, {len(doc['links'])} links; {unconfirmed} facts not confirmed, "
             f"{f'{stale} due to be confirmed again, ' if stale else ''}"
             f"{len(doc.get('open_questions', []))} open questions"]
    warnings = []
    for name in futures(root):
        fdoc, ferrors, _, _ = load(root, name)
        errors += [f"future '{name}': {e}" for e in ferrors]
        if fdoc is not None and not ferrors:
            changed, more = compare(doc, fdoc)
            lines += [f"future '{name}':"] + [f"  {line}" for line in changed or ["no changes"]]
            warnings += [f"future '{name}': {w}" for w in more]
    return errors, warnings, lines
