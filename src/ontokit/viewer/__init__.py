"""Local viewer and editor: `ontokit view bundle`, or `--future name` for one of its futures, read-only.

Serves one page on 127.0.0.1. The page edits the bundle as one graph; saving writes each change back to the
concept file it belongs in, keeping the rest of that file's text, and keeps node positions in .layout.yaml.
"""
import difflib
import io
import json
import re
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap, CommentedSeq

from ..core import ENDPOINTS, FOLDERS, _plain as plain, _schema_errors, changes, check, compile, futures, link_key, load, read_md, split
from ..migrate import dump
from ..read import read

HERE = Path(__file__).parent
RULES = {t: [sorted(a) if a else None, sorted(b) if b else None] for t, (a, b) in ENDPOINTS.items()}
STATIC = {"/": ("index.html", "text/html")} | {
    f"/{name}": (name, "text/javascript") for name in ("cytoscape.min.js", "dagre.min.js")
}
OFF_MAP = ("rule", "metric")  # shown as notes beside the map, and edited in their files


def mtime_of(root):
    """Every Markdown file's modified time, as one string: it changes when any file is edited, added or removed."""
    out = []
    for p in sorted(Path(root).rglob("*.md")):
        try:
            out.append(f"{p.relative_to(root).as_posix()}:{p.stat().st_mtime_ns}")
        except OSError:  # removed while listing
            pass
    return ",".join(out)


def to_node(value, flow=False):
    """Plain Python as a round-trip node, with each link and property map on one line, as `ontokit migrate` writes them."""
    if isinstance(value, dict):
        node = CommentedMap((k, to_node(v, k in ("links", "properties"))) for k, v in value.items())
        if flow:
            node.fa.set_flow_style()
        return node
    if isinstance(value, list):
        return CommentedSeq(to_node(v, flow) for v in value)
    return value


def merge(node, new):
    """Change a round-trip node in place to equal `new`, keeping every part that didn't change."""
    if plain(node) == new:
        return node
    if isinstance(node, dict) and isinstance(new, dict):
        for key in [k for k in node if k not in new]:
            del node[key]
        for key, value in new.items():
            node[key] = merge(node[key], value) if key in node else to_node(value)
        return node
    if isinstance(node, list) and isinstance(new, list):
        old, used, items, notes = list(node), set(), [], {}
        flow = any(isinstance(o, dict) and o.fa.flow_style() for o in old)
        for i, value in enumerate(new):
            same = next((j for j, o in enumerate(old) if j not in used and plain(o) == value), None)
            if same is None and i < len(old) and i not in used and isinstance(old[i], dict) and isinstance(value, dict):
                same = i
            if same is None:
                items.append(to_node(value, flow))
            else:
                used.add(same)
                if same in node.ca.items:  # the comment or blank line after a kept item moves with it
                    notes[i] = node.ca.items[same]
                items.append(merge(old[same], value))
        del node[:]
        node.extend(items)
        node.ca.items.update(notes)
        return node
    return to_node(new)


def keep_lines(old_text, new_text):
    """Keep the original text of every line whose content didn't change, such as `{ a: b }` spacing."""
    norm = lambda line: line.replace("{ ", "{").replace(" }", "}")
    old, new = old_text.splitlines(), new_text.splitlines()
    padded = any("{ " in line for line in old)
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, [norm(x) for x in old], [norm(x) for x in new], autojunk=False).get_opcodes():
        if tag == "equal":
            out += old[i1:i2]
        else:
            out += [re.sub(r"^(\s*(?:- )?(?:[^\s:{]+: )?)\{(\S.*\S)\}$", r"\1{ \2 }", x) if padded else x for x in new[j1:j2]]
    return "\n".join(out) + "\n"


def file_text(path, fm, body):
    """A Markdown file's text with this front matter and body, changing only what differs from the file there now."""
    if not path.exists():
        return dump(fm, body)
    rt = YAML()
    rt.preserve_quotes = True
    rt.width = 4096
    rt.indent(mapping=2, sequence=4, offset=2)
    text = path.read_text(encoding="utf-8")
    head, rest = split(text)
    tree = rt.load(head) if head.strip() else None
    if not isinstance(tree, dict):
        return dump(fm, body)
    if plain(tree) != fm:
        merge(tree, fm)
        out = io.StringIO()
        rt.dump(tree, out)
        head = keep_lines(head, out.getvalue())
    if rest.strip() != body:
        rest = f"{body}\n" if body else ""
    return f"---\n{head}---\n{rest}"


def page_doc(doc):
    """The graph as the page draws it: rules and metrics leave the map and become its notes and goals."""
    els = doc["elements"]
    off = {id for id, e in els.items() if e["type"] in OFF_MAP}
    pick = lambda t: [(id, e) for id, e in els.items() if e["type"] == t]
    return {**doc, "elements": {id: e for id, e in els.items() if id not in off},
            "links": [l for l in doc["links"] if l["from"] not in off and l["to"] not in off],
            "rules": [{"id": id, "name": e["name"], "text": e["name"] + (f": {e['quote']}" if e.get("quote") else ""),
                       "applies_to": e.get("applies_to", [])} for id, e in pick("rule")],
            "goals": [{"id": id, "name": e["name"], "text": e["name"], **({"metric": e["measure"]} if "measure" in e else {}),
                       **{k: e[k] for k in ("baseline", "target") if k in e}} for id, e in pick("metric")]}


def bundle_files(root, page):
    """The bundle's files for the page's edited graph: ({id: (path, front matter, body)}, (index front matter, body),
    the files the bundle has now, errors).
    A link stays in the file it is written in; a new one goes on its `from` end, or on the step it performs."""
    doc, errors, files, homes = load(root)
    if doc is None:
        raise ValueError("the bundle's files can't be read right now, so saving would overwrite them: " + "; ".join(errors[:3]))
    gone = set(doc["elements"]) - set(page["elements"])
    off = {id: e for id, e in doc["elements"].items() if e["type"] in OFF_MAP}
    for e in off.values():  # a rule or metric no longer applies to what the page deleted
        if gone & set(e.get("applies_to", [])):
            e["applies_to"] = [i for i in e["applies_to"] if i not in gone]
            if not e["applies_to"]:
                del e["applies_to"]
    els = {**page["elements"], **off}
    links = page["links"] + [l for l in doc["links"] if l["from"] in off or l["to"] in off]
    out, slots = {}, {}
    for id, el in els.items():  # ids become file names, so check them before anything is written
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,62}", id) or el.get("type") not in (*FOLDERS, "step"):
            raise ValueError(f"'{id}' needs an id of lowercase letters, digits and hyphens, and a type from SCHEMA.md")
    for id, el in els.items():
        if el["type"] != "step":
            rel = files[id] if Path(files.get(id, "")).stem == id else f"{FOLDERS[el['type']]}/{id}.md"
            out[id] = (rel, {k: v for k, v in el.items() if k != "body"}, el.get("body", ""))
            slots[id] = out[id][1]
    for id, el in els.items():
        if el["type"] == "step":
            parent = out.get(el.get("parent"))
            if not parent or parent[1]["type"] != "process":
                raise ValueError(f"“{el['name']}” is a step, so it must be part of a process: choose one as its parent")
            slots[id] = parent[1].setdefault("steps", {})[id] = {k: v for k, v in el.items() if k not in ("type", "parent")}
    for link in links:
        home = homes.get(link_key(link))
        if home not in (link["from"], link["to"]):
            home = link["to"] if link["type"] == "performs" else link["from"]
        if home not in slots:
            raise ValueError(f"a {link['type']} link joins '{link['from']}' to '{link['to']}', and one of them isn't on the map")
        entry = {**({"to": link["to"]} if home == link["from"] else {"from": link["from"]}),
                 **{k: v for k, v in link.items() if k not in ("from", "to")}}
        if "status" in entry and entry["status"] == slots[home].get("status"):  # a link has the status of what it's written on
            del entry["status"]
        slots[home].setdefault("links", []).append(entry)
    head, about = read_md(root / "index.md")
    head.update({k: page[k] for k in ("name", "description", "assumptions", "open_questions") if page.get(k)})
    for k in ("description", "assumptions", "open_questions"):
        if not page.get(k):
            head.pop(k, None)
    errors = _schema_errors(head, "index.md", "index") + [e for rel, fm, _ in out.values() for e in _schema_errors(fm, rel)]
    if not errors:
        concepts = {id: (rel, fm, body) for id, (rel, fm, body) in out.items()}
        new, new_files, _, errors = compile(concepts, head)
        errors += check(new, new_files)
    return out, (head, about), files, errors


def save(root, page):
    """Write the page's graph to the bundle. Returns (files written, files removed). Raises ValueError, writing nothing."""
    out, (head, about), files, errors = bundle_files(root, page)
    if errors:
        raise ValueError(*errors)
    texts = {"index.md": (file_text(root / "index.md", head, about), head, about)}
    texts |= {rel: (file_text(root / rel, fm, body), fm, body) for rel, fm, body in out.values()}
    for rel, (text, fm, body) in texts.items():
        h, b = split(text)
        if plain(YAML(typ="safe", pure=True).load(h)) != fm or b.strip() != body:  # such as a YAML anchor two places share
            raise ValueError(f"this edit can't be written to {rel} without changing something else in it; edit the file itself")
    written = []
    for rel, (text, _, _) in texts.items():
        p = root / rel
        if not p.exists() or p.read_text(encoding="utf-8") != text:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8", newline="")
            written.append(rel)
    keep = set(texts)
    removed = sorted(rel for id, rel in files.items() if Path(rel).stem == id and rel not in keep)
    for rel in removed:
        (root / rel).unlink(missing_ok=True)
    return written, removed


def read_layout(root):
    try:
        layout = YAML(typ="safe", pure=True).load((root / ".layout.yaml").read_text(encoding="utf-8"))
    except Exception:  # missing or broken: the page lays the map out again
        return {}
    return layout if isinstance(layout, dict) else {}


def write_layout(root, layout):
    out = io.StringIO()
    YAML(typ="safe", pure=True).dump(dict(sorted(layout.items())), out)
    (root / ".layout.yaml").write_text(out.getvalue(), encoding="utf-8", newline="")


def view(root, future=None):
    """The bundle, or one of its futures, for the page."""
    out = {"file": root.name + (f"/futures/{future}" if future else ""), "mtime": mtime_of(root), "futures": futures(root),
           "future": future, "readonly": future is not None}
    doc, errors, _, _ = load(root, future)
    if doc is None:  # often mid-edit: the page keeps its last good map and waits
        return {**out, "unreadable": "\n".join(errors[:3])}
    diff = None
    if future:
        cur, cur_errors, _, _ = load(root)
        if cur is not None and not cur_errors:
            diff = {**changes(cur, doc), "file": "the current state",
                    "was": {id: e["name"] for id, e in cur["elements"].items() if id not in doc["elements"]}}
    return {**out, "doc": page_doc(doc), "layout": read_layout(root), "errors": errors, "rules": RULES, "changes": diff}


def serve(root, port=8765, open_browser=True, future=None):
    root = Path(root).resolve()

    class Handler(BaseHTTPRequestHandler):
        def send(self, code, body, kind="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def wrong_host(self):
            """Refuse other hostnames, so a site using DNS rebinding can't read or overwrite the bundle."""
            port = self.server.server_port
            if self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}"):
                return False
            self.send(403, {"error": "open the viewer at 127.0.0.1 or localhost"})
            return True

        def parse(self):
            """The request's path and the future it is about, or None for the current state."""
            url = urlsplit(self.path)
            name = {k: v[-1] for k, v in parse_qs(url.query).items()}.get("future")
            if name is not None and name not in futures(root):
                raise LookupError(name)
            return url.path, name

        def body(self):
            return json.loads(self.rfile.read(int(self.headers["Content-Length"])))

        def route(self):
            if self.wrong_host():
                return None, None
            try:
                return self.parse()
            except LookupError:
                self.send(404, {"error": "this bundle has no such future"})
                return None, None

        def do_GET(self):
            path, name = self.route()
            if path in STATIC:
                file, kind = STATIC[path]
                return self.send(200, (HERE / file).read_bytes(), kind)
            if path == "/api/mtime":
                return self.send(200, {"mtime": mtime_of(root)})
            if path == "/api":
                return self.send(200, view(root, name))
            if path is not None:
                self.send(404, {"error": "not found"})

        def do_POST(self):
            path, name = self.route()
            if path is None:
                return
            if path != "/api/read":
                return self.send(404, {"error": "not found"})
            try:
                self.send(200, {"markdown": read(root, name)})
            except ValueError as e:  # the bundle has errors
                self.send(400, {"error": str(e)})

        def do_PUT(self):
            path, name = self.route()
            if path is None:
                return
            if path != "/api":
                return self.send(404, {"error": "not found"})
            if name is not None:
                return self.send(405, {"errors": ["a future is read-only here; edit its files, or the current state"]})
            body = self.body()
            if body["mtime"] != mtime_of(root):
                return self.send(409, {"errors": [f"{root.name} changed on disk since you loaded it"]})
            try:
                written, removed = save(root, body["doc"])
            except ValueError as e:
                return self.send(400, {"errors": list(e.args)})
            write_layout(root, body["layout"])
            self.send(200, {"saved": root.name, "changed": bool(written or removed), "written": written, "removed": removed,
                            "mtime": mtime_of(root)})

        def log_message(self, *args):
            pass

    for port in range(port, port + 10):  # the next port up when one is taken, such as by a second bundle
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    else:
        print(f"ports up to {port} are in use; choose one with --port")
        return 1
    url = f"http://127.0.0.1:{port}/" + (f"?future={future}" if future else "")
    print(f"Viewing {root.name}{f', future {future}' if future else ''} at {url} (Ctrl+C to stop)")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0
