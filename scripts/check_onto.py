"""Claude Code hook: validate .onto.yaml files after Claude changes them.

PostToolUse (Write, Edit) checks the file that was written. Stop checks .onto.yaml files
changed in the last few minutes, once per turn, because a script or heredoc can write them too.
Both also check that ids a changed file shares with the other maps under cwd still mean the same thing.
Exits 2 with the errors on stderr so Claude sees and fixes them. At Stop the file may be one Claude
never touched, such as a pulled map with a merge conflict, so the message says to leave those alone.
Validation uses ruamel.yaml and jsonschema from this Python, or else the `ontokit` command on PATH
(a pipx or uv install keeps its packages to itself). With neither, it says so once a day.
"""
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
SKIP = {"node_modules", "venv", "__pycache__", "build", "dist", "target"}  # and every dot folder
RECENT = 600  # seconds
FIX = "fix them"
FIX_OWN = "if you changed this file in this turn, fix them; if you didn't, tell the person and leave the file alone"


def map_files(top):
    for root, dirs, files in os.walk(top):
        dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith(".")]
        yield from (os.path.join(root, f) for f in files if f.endswith(".onto.yaml"))


def changed_files(event):
    if event.get("hook_event_name") != "Stop":
        path = (event.get("tool_input") or {}).get("file_path", "")
        return [path] if path.endswith(".onto.yaml") else []
    if event.get("stop_hook_active"):  # Claude is already fixing what this hook reported
        return []
    cutoff = time.time() - RECENT
    return [p for p in map_files(event.get("cwd") or ".") if os.path.getmtime(p) > cutoff]


def errors_from_module(paths, todo):
    from ontokit.core import validate
    report = []
    for path in paths:
        try:
            errors, _, _ = validate(path)
        except Exception as e:  # broken YAML or duplicate keys
            errors = [str(e)]
        if errors:
            report.append("\n  ".join([f"OntoKit found errors in {path}; {todo}:", *errors]))
    return report


def clashes_from_module(top, paths):
    """Errors from ids that a changed file shares with another map under top, such as one id with two types."""
    from ontokit.core import check, load, shared
    docs = {}
    for path in map_files(top):
        try:
            doc = load(path)
        except Exception:  # broken YAML: its own check reports it
            continue
        if not check(doc):
            docs[path] = doc
    return [e for e in shared(docs)[0] if any(p in e for p in paths)]


def errors_from_command(command, paths, todo):
    run = subprocess.run([command, "validate", *paths], capture_output=True, encoding="utf-8", errors="replace")
    return [f"OntoKit found errors; {todo}:\n{run.stdout}{run.stderr}"] if run.returncode else []


def clashes_from_command(command, top, paths):
    run = subprocess.run([command, "validate", top], capture_output=True, encoding="utf-8", errors="replace")
    tail = run.stdout.partition("\nshared ids: ")[2]
    return [line.strip()[len("error: "):] for line in tail.splitlines()
            if line.strip().startswith("error: ") and any(p in line for p in paths)]


def notice_missing_dependencies():
    folder = Path(os.environ.get("CLAUDE_PLUGIN_DATA") or tempfile.gettempdir())
    marker = folder / "ontokit-missing-deps"
    today = datetime.date.today().isoformat()
    if marker.exists() and marker.read_text() == today:
        return
    folder.mkdir(parents=True, exist_ok=True)
    marker.write_text(today)
    print(json.dumps({"systemMessage": "OntoKit can't check .onto.yaml files: install the ontokit command "
                                       "(see the README) to turn on validation."}))


def main():
    try:
        event = json.load(sys.stdin)
        paths = changed_files(event)
    except (ValueError, TypeError, AttributeError):
        return 0
    if not paths:
        return 0
    todo = FIX_OWN if event.get("hook_event_name") == "Stop" else FIX
    top = os.path.abspath(event.get("cwd") or ".")
    paths = [os.path.abspath(p) for p in paths]  # so they match the paths in clash messages
    try:
        report = errors_from_module(paths, todo)
        clashes = clashes_from_module(top, paths)
    except ImportError:
        command = shutil.which("ontokit")
        if not command:
            notice_missing_dependencies()
            return 0
        report = errors_from_command(command, paths, todo)
        clashes = [c for c in clashes_from_command(command, top, paths) if c not in "".join(report)]
    if clashes:
        report.append("\n  ".join([f"OntoKit found ids that clash with other maps under {top}; {todo}:", *clashes]))
    if report:
        print(*report, sep="\n", file=sys.stderr)
    return 2 if report else 0


sys.exit(main())
