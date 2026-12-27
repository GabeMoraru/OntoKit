import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from ontokit.cli import main
from ontokit.core import changes, load, validate

ROOT = Path(__file__).parents[1]
EXAMPLE = ROOT / "examples" / "inbound-supply"
INDEX = "---\nontokit: 2\nname: T\n---\n"


def bundle(folder, files):
    """Write a bundle from {relative path: text}, with a plain index.md unless one is given."""
    for rel, text in {"index.md": INDEX, **files}.items():
        p = folder / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return folder


def fm(**fields):
    """A concept file's text from its front matter, written as JSON, which is YAML too."""
    return "---\n" + "\n".join(f"{k}: {json.dumps(v)}" for k, v in fields.items()) + "\n---\n"


PROCESS = fm(type="process", name="Work", steps={
    "a": {"name": "A", "links": [{"from": "clerk", "type": "performs"}, {"to": "b", "type": "next"}]},
    "b": {"name": "B", "status": "confirmed", "links": [{"to": "po", "type": "writes"}]}})
SMALL = {"processes/work.md": PROCESS, "roles/clerk.md": fm(type="role", name="Clerk", status="confirmed"),
         "objects/po.md": fm(type="object", name="PO", states=["draft", "sent"],
                             actions={"send": {"name": "Send", "by": ["clerk"], "from": ["draft"], "to": "sent"}})}


def test_the_example_is_valid_and_its_future_changes_what_it_says():
    errors, warnings, lines = validate(EXAMPLE)
    assert errors == [] and warnings == []
    assert lines[0].startswith("3 processes, 5 roles, 5 systems, 5 objects, 3 rules, 2 metrics, 1 location, 1 asset, 15 steps")
    assert "  replaced: chase-supplier -> flag-late-po" in lines


def test_steps_and_links_compile_into_one_graph(tmp_path):
    doc, errors, files, homes = load(bundle(tmp_path, SMALL))
    assert errors == []
    assert doc["elements"]["a"] == {"type": "step", "name": "A", "parent": "work"} and files["a"] == "processes/work.md"
    assert {"from": "clerk", "to": "a", "type": "performs"} in doc["links"]
    # a link has the status of what it's written on
    assert {"from": "b", "to": "po", "type": "writes", "status": "confirmed"} in doc["links"]
    assert homes["clerk -performs-> a"] == "a"


@pytest.mark.parametrize("files, error", [
    ({"roles/x.md": fm(type="rolee", name="X")}, "roles/x.md: type: 'rolee' is not one of"),
    ({"roles/Bad_Id.md": fm(type="role", name="X")}, "the file name is the id"),
    ({"roles/x.md": "no front matter"}, "roles/x.md: no YAML front matter"),
    ({"roles/x.md": "---\nname: a\nname: b\n---\n"}, 'duplicate key "name"'),
    ({"roles/x.md": fm(type="role", name="X", links=[{"to": "ghost", "type": "owns"}])}, "unknown id 'ghost'"),
    ({"roles/x.md": fm(type="role", name="X", links=[{"to": "a", "type": "next"}])}, "'next' can't go from role 'x' to step 'a'"),
    ({"roles/x.md": fm(type="role", name="X", links=[{"to": "work", "type": "related"}])}, "'label' is a required property"),
    ({"objects/po.md": fm(type="object", name="PO", states=["draft"], actions={"send": {"name": "S", "to": "gone"}})},
     "action 'send' names state 'gone'"),
    ({"objects/po.md": fm(type="object", name="PO", actions={"send": {"name": "S", "by": ["po"]}})}, "is a object, not a role or system"),
    ({"processes/other.md": fm(type="process", name="O", steps={"a": {"name": "Again"}})}, "step id 'a' is also used by"),
    ({"processes/work.md": PROCESS.replace("name: \"Work\"", "name: \"Work\"\nparent: \"work\"")}, "work: parent cycle"),
    ({"roles/x.md": fm(type="role", name="X", links=[{"to": "work", "type": "owns"}, {"to": "work", "type": "owns"}])}, "duplicate link"),
])
def test_errors(tmp_path, files, error):
    errors, _, _ = validate(bundle(tmp_path, {**SMALL, **files}))
    assert any(error in e for e in errors), errors


def test_a_future_overlays_the_current_files(tmp_path):
    root = bundle(tmp_path, {**SMALL, "index.md": INDEX.replace("name: T", 'name: T\nopen_questions: [{text: "Who sends?", applies_to: [clerk]}, {text: "A?", applies_to: [a]}]'),
        "futures/bot/index.md": fm(future="Bot", removes=["a"], open_questions=[{"text": "Does the bot log?"}]),
        "futures/bot/systems/bot.md": fm(type="system", name="Bot", kind="ai-agent", links=[{"to": "b", "type": "performs"}]),
        "futures/bot/roles/clerk.md": fm(type="role", name="Clerk", status="confirmed", replaces=[])})
    cur, errors, _, _ = load(root)
    fut, ferrors, files, _ = load(root, "bot")
    assert errors == ferrors == []
    assert "a" not in fut["elements"] and files["bot"] == "futures/bot/systems/bot.md"
    # a future's notes add to the bundle's, and the bundle's notes about what it removes no longer apply
    assert [n["text"] for n in fut["open_questions"]] == ["Who sends?", "Does the bot log?"]
    c = changes(cur, fut)
    assert c["added"] == ["bot"] and c["removed"] == ["a"] and c["changed"] == {"clerk": ["replaces"]}
    assert "bot -performs-> b" in c["links added"] and c["sections changed"] == ["open_questions"]
    assert load(root, "nope")[1] == ["no future called 'nope'; this bundle has bot"]


def test_cli(tmp_path, capsys):
    assert main(["validate", str(ROOT / "examples")]) == 0
    assert main(["diff", str(EXAMPLE), "exception-agent"]) == 0
    assert "added: flag-late-po" in capsys.readouterr().out
    assert main(["search", str(EXAMPLE / "objects/asn.md"), "ship", "notice"]) == 0
    assert capsys.readouterr().out.splitlines()[0].startswith("asn\tobject\tAdvance ship notice")
    assert main(["context", str(EXAMPLE), "purchase-order"]) == 0
    out = capsys.readouterr().out
    assert "Don't call it order." in out and "Rule PO approval limits: Purchase orders over $25,000" in out and "## Nearby" in out
    assert main(["context", str(EXAMPLE), "flag-late-po", "--future", "exception-agent"]) == 0
    assert "Exception agent" in capsys.readouterr().out
    (tmp_path / "old.onto.yaml").write_text("x: 1\n")
    for args in (["read", str(tmp_path)], ["validate", str(tmp_path / "old.onto.yaml")], ["context", str(EXAMPLE), "zzz"]):
        assert main(args) == 1
    err = capsys.readouterr()
    assert "run `ontokit migrate`" in err.out and "nothing matches zzz" in err.err


def test_output_survives_a_legacy_code_page(tmp_path):
    """A Windows pipe uses the system code page, which can't print every character a file can hold."""
    bundle(tmp_path, {"roles/x.md": fm(type="role", name="注文", links=[{"to": "注文", "type": "owns"}])})
    run = subprocess.run([sys.executable, "-m", "ontokit.cli", "validate", str(tmp_path)], capture_output=True,
                         env={**os.environ, "PYTHONIOENCODING": "cp1252"})
    assert run.returncode == 1 and "注文" in run.stdout.decode("utf-8") and not run.stderr


@pytest.mark.skipif(os.name == "nt", reason="sets a POSIX locale")
def test_files_are_utf8_whatever_the_locale(tmp_path):
    name = "Café — triage →"
    bundle(tmp_path, {"index.md": INDEX.replace("T", name)})
    code = f"from ontokit.core import load; assert load({ascii(str(tmp_path))})[0]['name'] == {ascii(name)}"
    run = subprocess.run([sys.executable, "-X", "utf8=0", "-c", code], env={**os.environ, "LC_ALL": "C", "LANG": "C"})
    assert run.returncode == 0


def test_migrate_turns_version_1_maps_into_a_bundle(tmp_path, capsys):
    old = tmp_path / "old"
    old.mkdir()
    (old / "current.onto.yaml").write_text("""ontology: 0.1
name: Refunds
state: current
goals: [{text: Refund faster, metric: days to refund, baseline: 9, target: 2}]
rules: [{text: Refunds over $500 need a manager, applies_to: [approve]}]
elements:
  agent: {type: actor, name: Support agent, status: confirmed}
  crm: {type: system, name: CRM}
  tickets: {type: data, name: Tickets table, parent: crm}
  refund: {type: item, name: Refund}
  request: {type: step, name: Request refund}
  approve: {type: step, name: Approve refund, status: confirmed}
links:
  - {from: agent, to: approve, type: performs, status: confirmed}
  - {from: request, to: approve, type: next}
  - {from: approve, to: refund, type: produces}
  - {from: request, to: tickets, type: reads}
""")
    (old / "future.onto.yaml").write_text((old / "current.onto.yaml").read_text().replace("state: current", "state: future")
                                          .replace("  request: {type: step, name: Request refund}\n", "")
                                          .replace("  - {from: request, to: approve, type: next}\n", "")
                                          .replace("  - {from: request, to: tickets, type: reads}\n", ""))
    new = tmp_path / "refunds"
    assert main(["migrate", str(old), str(new)]) == 0
    doc, errors, files, _ = load(new)
    assert errors == []
    assert doc["elements"]["agent"]["type"] == "role" and doc["elements"]["refund"]["type"] == "object"
    assert {"from": "tickets", "to": "crm", "type": "stored_in"} in [{k: l[k] for k in ("from", "to", "type")} for l in doc["links"]]
    assert {"from": "approve", "to": "refund", "type": "writes", "status": "confirmed"} in doc["links"]
    assert doc["elements"]["approve"]["parent"] == "refunds" and files["approve"] == "processes/refunds.md"
    assert {e["type"] for e in doc["elements"].values()} >= {"rule", "metric"}
    fut, ferrors, _, _ = load(new, "future")
    assert ferrors == [] and "request" not in fut["elements"]
    assert main(["migrate", str(old), str(new)]) == 1  # never over a bundle that's there


def run_hook(event, *python_flags, env=None):
    return subprocess.run([sys.executable, *python_flags, ROOT / "scripts/check_onto.py"], input=json.dumps(event),
                          capture_output=True, text=True, env=env)


def test_hook_checks_the_bundle_of_a_written_file_and_recent_files_at_stop(tmp_path):
    bundle(tmp_path, {**SMALL, "roles/x.md": fm(type="rolee", name="X")})
    write = {"hook_event_name": "PostToolUse", "tool_name": "Write", "tool_input": {"file_path": str(tmp_path / "objects/po.md")}}
    stop = {"hook_event_name": "Stop", "cwd": str(tmp_path), "stop_hook_active": False}
    for event in (write, stop):
        run = run_hook(event)
        assert run.returncode == 2 and "rolee" in run.stderr
        assert ("leave the files alone" in run.stderr) == (event is stop)  # at Stop the file may not be Claude's
    assert run_hook({**stop, "stop_hook_active": True}).returncode == 0
    assert run_hook({**write, "tool_input": {"file_path": str(ROOT / "README.md")}}).returncode == 0  # not in a bundle


@pytest.mark.skipif(os.name == "nt", reason="uses a shell script as the stand-in command")
def test_hook_falls_back_to_the_ontokit_command(tmp_path):
    """A pipx or uv install keeps ruamel.yaml away from the hook's Python, so the hook runs the command instead."""
    bundle(tmp_path / "b", {"roles/x.md": fm(type="rolee", name="X")})
    fake = tmp_path / "bin" / "ontokit"
    fake.parent.mkdir()
    fake.write_text(f'#!/bin/sh\nexec "{sys.executable}" -c "import sys; from ontokit.cli import main; sys.exit(main())" "$@"\n')
    fake.chmod(0o755)
    event = {"hook_event_name": "PostToolUse", "tool_input": {"file_path": str(tmp_path / "b/roles/x.md")}}
    run = run_hook(event, "-S", env={**os.environ, "PATH": str(fake.parent)})  # -S hides installed packages
    assert run.returncode == 2 and "rolee" in run.stderr


def test_skill_names_match_folders():
    from ruamel.yaml import YAML
    for skill in ROOT.glob("skills/*/SKILL.md"):
        name = YAML(typ="safe", pure=True).load(skill.read_text(encoding="utf-8").split("---")[1])["name"]
        assert name == skill.parent.name and name.startswith("ontokit")
        assert "$ARGUMENTS" not in skill.read_text(), "other agents don't fill it in; Claude Code appends arguments itself"


@pytest.mark.parametrize("manifest", [".claude-plugin/plugin.json", "plugin.json", "gemini-extension.json"])
def test_manifest_versions_match_the_package(manifest):
    from ontokit import __version__
    assert json.loads((ROOT / manifest).read_text())["version"] == __version__


@pytest.mark.parametrize("name", ["SCHEMA.md", "schema.json"])
def test_skill_reference_copies_match(name):
    copy = ROOT / "skills/ontokit/references" / name
    assert copy.read_text() == (ROOT / name).read_text(), f"run: cp {name} skills/ontokit/references/"


def start(root, port):
    from ontokit.viewer import serve
    threading.Thread(target=serve, args=(root, port, False), daemon=True).start()
    time.sleep(0.5)
    return f"http://127.0.0.1:{port}/api"


def call(url, body=None, method="GET"):
    req = urllib.request.Request(url, json.dumps(body).encode() if body is not None else None, method=method)
    try:
        return 200, json.load(urllib.request.urlopen(req))
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def test_viewer_serves_the_bundle_and_writes_edits_back_to_each_file(tmp_path):
    root = tmp_path / "inbound-supply"
    shutil.copytree(EXAMPLE, root)
    before = {p: p.read_text() for p in root.rglob("*.md")}
    url = start(root, 8798)
    _, data = call(url)
    page = data["doc"]
    assert data["errors"] == [] and data["futures"] == ["exception-agent"] and data["rules"]["uses"][0] == ["role", "step", "system"]
    assert "three-way-match" not in page["elements"] and {"id": "otif", "name": "On time in full"}.items() <= page["goals"][0].items()
    with pytest.raises(urllib.error.HTTPError) as e:  # DNS rebinding: another site's name pointing at 127.0.0.1
        urllib.request.urlopen(urllib.request.Request(url, headers={"Host": "attacker.example:8798"}))
    assert e.value.code == 403

    put = lambda doc, mtime=None: call(url, {"doc": doc, "layout": {"a": {"x": 1, "y": 2}}, "mtime": mtime or data["mtime"]}, "PUT")
    code, saved = put(page)
    assert code == 200 and saved["written"] == saved["removed"] == []
    assert {p: p.read_text() for p in root.rglob("*.md")} == before  # an unchanged graph writes nothing
    assert (root / ".layout.yaml").read_text() == "a: {x: 1, y: 2}\n"

    page["elements"]["count-goods"]["name"] = "Count goods"
    page["elements"]["handle-exception"]["status"] = "confirmed"
    page["elements"]["dock-lead"] = {"type": "role", "name": "Dock lead"}
    page["elements"]["label-pallet"] = {"type": "step", "name": "Label pallet", "parent": "receive"}
    page["links"] += [{"from": "dock-lead", "to": "label-pallet", "type": "performs"}, {"from": "put-away", "to": "label-pallet", "type": "next"}]
    del page["elements"]["handheld-scanner"]
    page["links"] = [l for l in page["links"] if "handheld-scanner" not in (l["from"], l["to"])]
    assert put(page, "0")[0] == 409  # a file changed on disk since the page loaded
    code, saved = put(page)
    assert code == 200 and saved["written"] == ["processes/receive.md", "roles/dock-lead.md"] and saved["removed"] == ["assets/handheld-scanner.md"]
    text = (root / "processes/receive.md").read_text()
    assert "    name: Count goods\n" in text and "      - { from: receiving-clerk, type: performs, status: assumed }\n" in text
    assert "  label-pallet:\n    name: Label pallet\n    links:\n      - { from: dock-lead, type: performs }\n" in text
    assert "      - { to: label-pallet, type: next }\n" in text and "handheld-scanner" not in text
    assert validate(root)[0] == []

    code, refused = put(dict(page, elements={**page["elements"], "lost": {"type": "step", "name": "Lost"}}), saved["mtime"])
    assert code == 400 and "must be part of a process" in refused["errors"][0]
    code, refused = put(dict(page, elements={**page["elements"], "../../x": {"type": "role", "name": "X"}}), saved["mtime"])
    assert code == 400 and not (tmp_path / "x.md").exists()
    code, refused = put(dict(page, links=page["links"] + [{"from": "dock-lead", "to": "sku", "type": "next"}]), saved["mtime"])
    assert code == 400 and "'next' can't go from role 'dock-lead' to object 'sku'" in refused["errors"][0]


def test_viewer_shows_a_future_read_only_and_waits_out_unreadable_files(tmp_path):
    root = tmp_path / "b"
    shutil.copytree(EXAMPLE, root)
    url = start(root, 8796)
    _, fut = call(url + "?future=exception-agent")
    assert fut["readonly"] and ["chase-supplier", "flag-late-po"] in fut["changes"]["replaced"]
    assert fut["changes"]["was"]["chase-supplier"] == "Chase supplier for a ship date"
    assert call(url + "?future=exception-agent", {"doc": fut["doc"], "layout": {}, "mtime": fut["mtime"]}, "PUT")[0] == 405
    assert call(url + "?future=nope")[0] == 404
    _, good = call(url)
    (root / "roles/buyer.md").write_text("---\ntype: role\nname: [unclosed\n---\n")
    _, broken = call(url)
    assert broken["unreadable"] and "doc" not in broken
    assert call(url, {"doc": good["doc"], "layout": {}, "mtime": broken["mtime"]}, "PUT")[0] == 400
    (root / "roles/buyer.md").write_text((EXAMPLE / "roles/buyer.md").read_text())
    assert "unreadable" not in call(url)[1]
