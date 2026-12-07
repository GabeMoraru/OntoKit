"""Claude Code hook: validate .onto.yaml files after Claude changes them.

PostToolUse (Write, Edit) checks the file that was written. Stop checks .onto.yaml files
changed in the last few minutes, once per turn, because a script or heredoc can write them too.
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


def changed_files(event):
    if event.get("hook_event_name") != "Stop":
        path = (event.get("tool_input") or {}).get("file_path", "")
        return [path] if path.endswith(".onto.yaml") else []
    if event.get("stop_hook_active"):  # Claude is already fixing what this hook reported
        return []
    cutoff = time.time() - RECENT
    found = []
    for root, dirs, files in os.walk(event.get("cwd") or "."):
        dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith(".")]
        found += [p for f in files if f.endswith(".onto.yaml")
                  for p in [os.path.join(root, f)] if os.path.getmtime(p) > cutoff]
    return found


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


def errors_from_command(command, paths, todo):
    run = subprocess.run([command, "validate", *paths], capture_output=True, encoding="utf-8", errors="replace")
    return [f"OntoKit found errors; {todo}:\n{run.stdout}{run.stderr}"] if run.returncode else []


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
    try:
        report = errors_from_module(paths, todo)
    except ImportError:
        command = shutil.which("ontokit")
        if not command:
            notice_missing_dependencies()
            return 0
        report = errors_from_command(command, paths, todo)
    if report:
        print(*report, sep="\n", file=sys.stderr)
    return 2 if report else 0


sys.exit(main())
