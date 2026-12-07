"""Local viewer and editor: `ontokit view file.onto.yaml`, or `ontokit view folder` for a read-only combined map.

Serves one page on 127.0.0.1. Saving changes only what was edited in the YAML
file, keeping its comments and layout, and keeps node positions in a separate
<name>.layout.yaml file next to it.
"""
import datetime
import difflib
import io
import json
import re
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap, CommentedSeq

from ..core import ENDPOINTS, changes, check, combine, load, shared

HERE = Path(__file__).parent
RULES = {t: [sorted(a) if a else None, sorted(b) if b else None] for t, (a, b) in ENDPOINTS.items()}
STATIC = {"/": ("index.html", "text/html")} | {
    f"/{name}": (name, "text/javascript") for name in ("cytoscape.min.js", "dagre.min.js")
}


def layout_path(path):
    return path.with_name(path.name.replace(".onto.yaml", "") + ".layout.yaml")


def mtime_of(path):
    """The file's modified time as a string: nanoseconds overflow JavaScript numbers. Empty while the file is away."""
    try:
        return str(path.stat().st_mtime_ns)
    except OSError:
        return ""


def plain(x):
    """A round-trip YAML node as plain Python, with dates as YYYY-MM-DD strings, matching core.load."""
    if isinstance(x, dict):
        return {k: plain(v) for k, v in x.items()}
    if isinstance(x, list):
        return [plain(v) for v in x]
    if isinstance(x, datetime.date):
        return x.isoformat()[:10]
    return x


def to_node(value, flow=False):
    """Plain Python as a round-trip node."""
    if isinstance(value, dict):
        node = CommentedMap((k, to_node(v)) for k, v in value.items())
        if flow:
            node.fa.set_flow_style()
        return node
    if isinstance(value, list):
        return CommentedSeq(to_node(v) for v in value)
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


def write_changes(path, doc):
    """Write `doc` to `path`, changing only what differs. Returns False when nothing changed.
    Raises ValueError, and writes nothing, if the new text wouldn't read back as `doc`."""
    rt = YAML()
    rt.preserve_quotes = True
    rt.width = 4096
    rt.indent(mapping=2, sequence=4, offset=2)
    text = path.read_text(encoding="utf-8")
    tree = rt.load(text)
    if plain(tree) == doc:
        return False
    merge(tree, doc)
    out = io.StringIO()
    rt.dump(tree, out)
    new_text = keep_lines(text, out.getvalue())
    if plain(rt.load(new_text)) != doc:  # such as an edit to a list that two elements share through a YAML anchor
        raise ValueError(f"this edit can't be written to {path.name} without changing something else in it; edit the file itself")
    path.write_text(new_text, encoding="utf-8", newline="")
    return True


def write_layout(path, layout):
    out = io.StringIO()
    YAML(typ="safe", pure=True).dump(dict(sorted(layout.items())), out)
    layout_path(path).write_text(out.getvalue(), encoding="utf-8", newline="")


def changes_from_base(path, doc):
    """What a valid future file changes against its based_on file, for the viewer, or None."""
    try:
        base = path.parent / doc["based_on"]["file"]
        old = load(base)
    except Exception:  # no based_on, or that file is missing or broken
        return None
    if check(old):
        return None
    was = {id: el["name"] for id, el in old["elements"].items() if id not in doc["elements"]}
    return {**changes(old, doc), "file": base.name, "was": was}


def unreadable(path):
    """Why the file can't be read as an ontology right now, or None."""
    try:
        doc = load(path)
        if not isinstance(doc, dict):
            return "The file is empty or isn't a YAML map."
        check(doc)
    except Exception as e:  # broken YAML, moved away, cut off mid-character, or a key that isn't text
        return str(e)


def map_files(folder):
    return sorted(p for p in folder.glob("**/*.onto.yaml") if not any(part.startswith(".") for part in p.relative_to(folder).parts))


def folder_map(folder, state):
    """The read-only combined map of a folder's files in one state, for the page."""
    docs = {}
    for p in map_files(folder):
        name = p.relative_to(folder).as_posix()
        problem = unreadable(p) or (check(load(p)) and "it has errors; run ontokit validate on it")
        if problem:
            return {"file": name, "mtime": folder_mtime(folder), "unreadable": problem}
        doc = load(p)
        if doc["state"] == state:
            docs[name] = doc
    clashes = shared(docs)[0]
    if clashes:  # combining them would hide the cause behind link errors
        return {"file": f"{folder.name}/", "mtime": folder_mtime(folder), "unreadable": "; ".join(clashes)}
    doc = combine(docs, folder.name, state)
    return {"file": f"{folder.name}/, {len(docs)} {state} files", "doc": doc, "layout": {}, "errors": check(doc),
            "mtime": folder_mtime(folder), "rules": RULES, "changes": None, "readonly": True}


def folder_mtime(folder):
    return ",".join(f"{p.name}:{mtime_of(p)}" for p in map_files(folder))


def serve(file, port=8765, open_browser=True, state="current"):
    path = Path(file).resolve()
    if not path.exists():
        print(f"not found: {path}")
        return 1
    folder = path.is_dir()

    class Handler(BaseHTTPRequestHandler):
        def send(self, code, body, kind="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def wrong_host(self):
            """Refuse other hostnames, so a site using DNS rebinding can't read or overwrite the map."""
            port = self.server.server_port
            if self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}"):
                return False
            self.send(403, {"error": "open the viewer at 127.0.0.1 or localhost"})
            return True

        def do_GET(self):
            if self.wrong_host():
                return
            if self.path in STATIC:
                name, kind = STATIC[self.path]
                return self.send(200, (HERE / name).read_bytes(), kind)
            if self.path == "/api/mtime":
                return self.send(200, {"mtime": folder_mtime(path) if folder else mtime_of(path)})
            if self.path == "/api" and folder:
                return self.send(200, folder_map(path, state))
            if self.path == "/api":
                mtime = mtime_of(path)
                problem = unreadable(path)
                if problem:  # often mid-edit: the page keeps its last good map and waits
                    return self.send(200, {"file": path.name, "mtime": mtime, "unreadable": problem})
                doc, lp = load(path), layout_path(path)
                try:
                    layout = load(lp) if lp.exists() else {}
                except Exception:
                    layout = {}
                errors = check(doc)
                return self.send(200, {"file": path.name, "doc": doc, "layout": layout if isinstance(layout, dict) else {},
                                       "errors": errors, "mtime": mtime, "rules": RULES,
                                       "changes": None if errors else changes_from_base(path, doc)})
            self.send(404, {"error": "not found"})

        def do_PUT(self):
            if self.wrong_host():
                return
            if self.path != "/api":
                return self.send(404, {"error": "not found"})
            if folder:
                return self.send(405, {"errors": ["a combined map is read-only; view one file to edit it"]})
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if body["mtime"] != mtime_of(path):
                return self.send(409, {"errors": [f"{path.name} changed on disk since you loaded it"]})
            if unreadable(path):
                return self.send(409, {"errors": [f"{path.name} can't be read right now, so saving would overwrite it"]})
            errors = check(body["doc"])
            if errors:
                return self.send(400, {"errors": errors})
            try:
                wrote = write_changes(path, body["doc"])
            except ValueError as e:
                return self.send(400, {"errors": [str(e)]})
            write_layout(path, body["layout"])
            self.send(200, {"saved": path.name, "changed": wrote, "mtime": mtime_of(path),
                            "changes": changes_from_base(path, body["doc"])})

        def log_message(self, *args):
            pass

    for port in range(port, port + 10):  # the next port up when one is taken, such as by a second map
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    else:
        print(f"ports up to {port} are in use; choose one with --port")
        return 1
    url = f"http://127.0.0.1:{port}/"
    print(f"Viewing {path.name}{f'/, {state} files combined, read-only,' if folder else ''} at {url} (Ctrl+C to stop)")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0
