"""Draft changes from an agent: each lands as an assumed fact in a commit on a branch, for a person to review and merge.
The working files are never touched, so nothing an agent proposes counts as part of the bundle until then."""
import re
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path
from threading import Lock

from .core import FOLDERS, parse, read_md, validate
from .viewer import file_text

BRANCH = "ontokit/proposals"
SIGNED = ("status", "source", "verified", "stale_after")  # what only a person may set, or what describes the old value
_lock = Lock()  # an MCP client can call tools at the same time, and they share one branch


def git(cwd, *args):
    run = subprocess.run(["git", *args], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace")
    if run.returncode:
        raise ValueError(f"git {args[0]} failed: {(run.stderr or run.stdout).strip()}")
    return run.stdout.strip()


@contextmanager
def draft(root):
    """The bundle as it is on the proposals branch, brought up to date with HEAD, in a temporary checkout."""
    try:
        top = Path(git(root, "rev-parse", "--show-toplevel")).resolve()
    except (ValueError, OSError) as e:
        raise ValueError(f"proposals go on a git branch, so the bundle must be in a git repository ({e})")
    head = git(root, "rev-parse", "HEAD")
    exists = git(root, "branch", "--list", BRANCH)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp).resolve() / "work"
        git(root, "worktree", "add", *([str(work), BRANCH] if exists else ["-b", BRANCH, str(work), "HEAD"]))
        try:
            try:
                git(work, "merge", "--no-edit", head)
            except ValueError as e:
                raise ValueError(f"the branch {BRANCH} doesn't merge with the current commit; "
                                 f"ask the person to merge or delete it first ({e})")
            there = work / Path(root).resolve().relative_to(top)
            if not (there / "index.md").exists():
                raise ValueError("the bundle isn't committed yet, so there is nothing to propose a change to")
            yield there
        finally:
            git(root, "worktree", "remove", "--force", str(work))


def assumed(before, entry, source):
    """A field, action or link with an agent's changes, as an assumed fact."""
    return {**{k: v for k, v in {**before, **entry}.items() if k not in SIGNED},
            "status": "unknown" if entry.get("status") == "unknown" else "assumed", "source": source}


def differs(before, entry):
    return any(before.get(k) != v for k, v in entry.items() if k not in SIGNED)


def merged(old, new, source):
    """A concept or step with an agent's changes. Everything added or changed is assumed, whatever the agent said:
    a field, action, step or link carries its own status, and any other change makes the whole concept assumed."""
    out, touched = dict(old), not old
    for key, value in new.items():
        if key in (*SIGNED, "type"):
            continue
        if key in ("fields", "actions", "steps", "properties"):
            if not isinstance(value, dict):
                raise ValueError(f"{key} must be a map keyed by name or id")
            have = dict(out.get(key) or {})
            for name, entry in value.items():
                if key == "properties":
                    touched |= have.get(name) != entry
                    have[name] = entry
                    continue
                if not isinstance(entry, dict):
                    raise ValueError(f"{key}: '{name}' must be a map")
                before = have.get(name) or {}
                if key == "steps":
                    have[name] = merged(before, entry, source)
                elif name not in have or differs(before, entry):
                    have[name] = assumed(before, entry, source)
            out[key] = have
        elif key == "links":
            if not (isinstance(value, list) and all(isinstance(l, dict) for l in value)):
                raise ValueError("links must be a list of maps")
            same = lambda a, b: all(a.get(k) == b.get(k) for k in ("to", "from", "type", "label"))
            links = list(out.get("links", []))
            for link in value:
                at = next((n for n, l in enumerate(links) if same(l, link)), None)
                if at is None:
                    links.append(assumed({}, link, source))
                elif differs(links[at], link):
                    links[at] = assumed(links[at], link, source)
            out["links"] = links
        elif out.get(key) != value:
            out[key], touched = value, True
    if touched:
        out = {k: v for k, v in out.items() if k not in ("verified", "stale_after")}
        sources = [s for s in str(old.get("source", "")).split("; ") if s]
        out["status"] = "unknown" if new.get("status") == "unknown" else "assumed"
        out["source"] = "; ".join(sources + ([source] if source not in sources else []))
    return out


def propose(root, source, id=None, changes=None, type=None, process=None, body=None, question=None):
    """Commit a draft change to the proposals branch and return what it did. Raises ValueError, committing nothing.

    `changes` is front matter for the concept or step `id`: maps (fields, actions, steps, properties) and links are
    merged into what is there, and other keys replace it. A new concept needs `type`; a new step needs `process`.
    `question` adds an open question, about `id` when it's given."""
    if not (source or "").strip():
        raise ValueError("say in `source` where this comes from, such as the file or document that shows it")
    if not question and not (id and (changes or body)):
        raise ValueError("propose either `changes` or a `body` for an `id`, or a `question`")
    with _lock, draft(root) as there:
        concepts, errors = parse(there, there)
        if errors:
            raise ValueError("the bundle has errors, fix them first:\n" + "\n".join(errors))
        writes = {}
        if changes or body:
            owner = next((c for c, (_, fm, _) in concepts.items() if id in (fm.get("steps") or {})), None)
            if owner or (id not in concepts and process):
                if body:
                    raise ValueError("a step has no body; use its `description`")
                if (owner or process) not in concepts:
                    raise ValueError(f"no process '{process}'")
                rel, fm, text = concepts[owner or process]
                writes[rel] = (merged(fm, {"steps": {id: changes}}, source), text)
            elif id in concepts:
                rel, fm, text = concepts[id]
                fm = merged({**fm, "body": text}, {**(changes or {}), "body": (body or text).strip()}, source)
                writes[rel] = (fm, fm.pop("body"))
            else:
                if type not in FOLDERS:
                    raise ValueError(f"'{id}' isn't in the bundle; to add it, give its `type` ({', '.join(FOLDERS)}), or its `process` if it's a step")
                if not re.fullmatch(r"[a-z][a-z0-9-]{0,62}", id):
                    raise ValueError("an id is lowercase letters, digits and hyphens, starting with a letter")
                writes[f"{FOLDERS[type]}/{id}.md"] = ({"type": type, **merged({}, changes or {}, source)}, (body or "").strip())
        if question:
            head, text = read_md(there / "index.md")
            note = {"text": question, **({"applies_to": [id]} if id else {}), "source": source}
            writes["index.md"] = ({**head, "open_questions": [*(head.get("open_questions") or []), note]}, text)
        for rel, (fm, text) in writes.items():
            path = there / rel
            new = file_text(path, fm, text)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(new, encoding="utf-8", newline="")
            if read_md(path) != (fm, text):  # such as a YAML anchor two places share
                raise ValueError(f"this can't be written to {rel} without changing something else in it")
        errors, _, _ = validate(there)
        if errors:
            raise ValueError("this proposal would break the bundle, so nothing was saved:\n" + "\n".join(errors))
        git(there, "add", "--", *writes)
        if not git(there, "status", "--porcelain"):
            raise ValueError("the bundle, or an earlier proposal, already says this")
        git(there, "commit", "-m", f"Propose {id or 'an open question'}\n\nSource: {source}")
        diff = git(there, "show", "--format=", "HEAD")
    return (f"Proposed on the branch {BRANCH}, as an assumed fact. It isn't part of the bundle until a person reviews "
            f"and merges it, so tell them about it.\n\n{diff}\n")
