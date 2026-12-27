"""Claude Code hook: validate OntoKit bundles after Claude changes one of their files.

PostToolUse (Write, Edit) checks the bundle that holds the file that was written. Stop checks the bundles
under cwd with a Markdown file changed in the last few minutes, once per turn, because a script or heredoc
can write them too. Exits 2 with the errors on stderr so Claude sees and fixes them. At Stop the file may be
one Claude never touched, such as a pulled file with a merge conflict, so the message says to leave those alone.
Validation uses this Python's ontokit package when it can import it, or else the `ontokit` command on PATH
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
FIX_OWN = "if you changed these files in this turn, fix them; if you didn't, tell the person and leave the files alone"


def bundle_of(path):
    """The bundle folder a file is in: the nearest folder above it with an index.md that starts `ontokit: 2`, or None."""
    for folder in Path(path).resolve().parents:
        index = folder / "index.md"
        try:
            if index.is_file() and "ontokit: 2" in index.read_text(encoding="utf-8")[:400] and folder.parent.name != "futures":
                return str(folder)
        except OSError:
            pass
    return None


def changed_files(event):
    if event.get("hook_event_name") != "Stop":
        path = (event.get("tool_input") or {}).get("file_path", "")
        return [path] if path.endswith(".md") else []
    if event.get("stop_hook_active"):  # Claude is already fixing what this hook reported
        return []
    cutoff, out = time.time() - RECENT, []
    for root, dirs, files in os.walk(event.get("cwd") or "."):
        dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith(".")]
        out += [p for f in files if f.endswith(".md") and os.path.getmtime(p := os.path.join(root, f)) > cutoff]
    return out


def errors_from_module(bundles, todo):
    from ontokit.core import validate
    report = []
    for root in bundles:
        errors, _, _ = validate(root)
        if errors:
            report.append("\n  ".join([f"OntoKit found errors in the bundle {root}; {todo}:", *errors]))
    return report


def errors_from_command(command, bundles, todo):
    run = subprocess.run([command, "validate", *bundles], capture_output=True, encoding="utf-8", errors="replace")
    return [f"OntoKit found errors; {todo}:\n{run.stdout}{run.stderr}"] if run.returncode else []


def notice_missing_dependencies():
    folder = Path(os.environ.get("CLAUDE_PLUGIN_DATA") or tempfile.gettempdir())
    marker = folder / "ontokit-missing-deps"
    today = datetime.date.today().isoformat()
    if marker.exists() and marker.read_text() == today:
        return
    folder.mkdir(parents=True, exist_ok=True)
    marker.write_text(today)
    print(json.dumps({"systemMessage": "OntoKit can't check bundles: install the ontokit command "
                                       "(see the README) to turn on validation."}))


def main():
    try:
        event = json.load(sys.stdin)
        paths = changed_files(event)
    except (ValueError, TypeError, AttributeError):
        return 0
    bundles = sorted({b for p in paths if (b := bundle_of(p))})
    if not bundles:
        return 0
    todo = FIX_OWN if event.get("hook_event_name") == "Stop" else FIX
    try:
        report = errors_from_module(bundles, todo)
    except ImportError:
        command = shutil.which("ontokit")
        if not command:
            notice_missing_dependencies()
            return 0
        report = errors_from_command(command, bundles, todo)
    if report:
        print(*report, sep="\n", file=sys.stderr)
    return 2 if report else 0


sys.exit(main())
