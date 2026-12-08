import os
import shutil
import time
from pathlib import Path

import pytest

from ontokit.cli import main
from ontokit.core import check, combine, compare, content_hash, load, shared, validate

ROOT = Path(__file__).parents[1]
EXAMPLES = sorted(ROOT.glob("examples/*/*.onto.yaml"))


def doc(elements, links=(), **extra):
    return {"ontology": 0.1, "name": "t", "state": "current", "elements": elements, "links": list(links), **extra}


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_examples_are_valid(path):
    errors, _, _ = validate(path)
    assert errors == []


def test_validate_prints_counts_for_summaries(capsys):
    assert main(["validate", str(EXAMPLES[0])]) == 0
    d = load(EXAMPLES[0])
    assert f"elements: {len(d['elements'])}, links: {len(d['links'])}, open questions: {len(d.get('open_questions') or [])}" in capsys.readouterr().out


def test_schema_errors():
    errors = check(doc({"A": {"type": "thing", "name": "x"}}))
    assert any("does not match" in e for e in errors)
    assert any("is not one of" in e for e in errors)


def test_reference_cycle_and_duplicate_errors():
    errors = check(doc(
        {"a": {"type": "step", "name": "A", "parent": "b"}, "b": {"type": "step", "name": "B", "parent": "a"}},
        [{"from": "a", "to": "b", "type": "next"}, {"from": "a", "to": "b", "type": "next"}, {"from": "a", "to": "zz", "type": "next"}],
        open_questions=[{"text": "?", "applies_to": ["ghost"]}],
    ))
    assert "links[2].to: unknown id 'zz'" in errors
    assert "open_questions[0].applies_to: unknown id 'ghost'" in errors
    assert "elements.a: parent cycle" in errors
    assert any("duplicate link" in e for e in errors)


def test_link_endpoint_types():
    errors = check(doc(
        {"s": {"type": "step", "name": "S"}, "app": {"type": "system", "name": "App"}},
        [{"from": "s", "to": "app", "type": "writes"}, {"from": "app", "to": "s", "type": "performs"}],
    ))
    assert errors == ["links[0]: 'writes' can't go from step 's' to system 'app'"]


def test_compare_reports_changes_and_staleness():
    current = doc({"a": {"type": "step", "name": "A"}, "b": {"type": "step", "name": "B", "status": "confirmed"},
                   "d": {"type": "step", "name": "D"}},
                  [{"from": "b", "to": "d", "type": "next"}])
    future = doc({"c": {"type": "system", "name": "C", "replaces": ["a"]}, "c2": {"type": "step", "name": "C2", "replaces": ["a"]},
                  "b": {"type": "step", "name": "B"}, "d": {"type": "step", "name": "D2"}},
                 [{"from": "c", "to": "b", "type": "performs"}], state="future",
                 based_on={"file": "current.onto.yaml", "hash": content_hash(current)})
    lines, warnings = compare(current, future)
    assert "replaced: a -> c, a -> c2" in lines  # a split shows both parts
    assert "changed: d (name)" in lines  # b only lost its status, which isn't a change
    assert "links added: c -performs-> b" in lines
    assert "links removed: b -next-> d" in lines
    assert warnings == []
    current["elements"]["a"]["name"] = "A2"
    future["elements"]["c"]["replaces"] = ["ghost"]
    _, warnings = compare(current, future)
    assert any("may be stale" in w for w in warnings)
    assert "'c' replaces 'ghost', which isn't in the current file" in warnings
    assert content_hash(dict(current, updated="2030-01-01")) == content_hash(current)


def test_status_never_makes_a_future_file_stale_but_a_changed_rule_is_reported():
    current = doc({"a": {"type": "step", "name": "A"}}, [{"from": "a", "to": "a", "type": "next"}],
                  rules=[{"text": "Refunds over $500 need approval"}], goals=[{"text": "Faster"}])
    confirmed = doc({"a": {"type": "step", "name": "A", "status": "confirmed"}},
                    [{"from": "a", "to": "a", "type": "next", "status": "confirmed"}],
                    rules=[{"text": "Refunds over $500 need approval"}], goals=[{"text": "Faster"}])
    assert content_hash(confirmed) == content_hash(current)
    future = dict(current, rules=[{"text": "Refunds over $2000 need approval"}], open_questions=[{"text": "Who approves?"}])
    lines, _ = compare(current, future)
    assert lines == ["sections changed: rules, open_questions"]


def test_a_missing_or_broken_based_on_file_is_a_warning(tmp_path, capsys):
    future = tmp_path / "future.onto.yaml"
    future.write_text("ontology: 0.1\nname: x\nstate: future\nbased_on: {file: current.onto.yaml}\nelements: {}\n")
    assert main(["validate", str(future)]) == 0
    assert "warning: based_on file not found" in capsys.readouterr().out
    (tmp_path / "current.onto.yaml").write_text("<<<<<<< HEAD\nname: x\n")
    assert main(["validate", str(future)]) == 0
    out = capsys.readouterr().out
    assert "current.onto.yaml has errors" in out and "hash: " in out and "<<<<<<<" not in out


def test_validate_names_an_empty_folder_and_reads_one_with_brackets(tmp_path, capsys):
    (tmp_path / "empty").mkdir()
    assert main(["validate", str(tmp_path / "empty")]) == 1
    assert "no .onto.yaml files in this folder" in capsys.readouterr().out
    (tmp_path / "maps [draft]").mkdir()
    shutil.copy(EXAMPLES[0], tmp_path / "maps [draft]")
    assert main(["validate", str(tmp_path / "maps [draft]")]) == 0


def test_output_survives_a_legacy_code_page(tmp_path):
    """A Windows pipe uses the system code page, which can't print every character a file can hold."""
    import subprocess, sys
    path = tmp_path / "x.onto.yaml"
    path.write_text("ontology: 0.1\nname: x\nstate: current\nelements:\n  注文: {type: step, name: A}\n", encoding="utf-8")
    run = subprocess.run([sys.executable, "-m", "ontokit.cli", "validate", str(path)], capture_output=True,
                         env={**os.environ, "PYTHONIOENCODING": "cp1252"})
    assert run.returncode == 1 and "注文" in run.stdout.decode("utf-8") and not run.stderr


def test_duplicate_ids_are_errors(tmp_path, capsys):
    """YAML keeps only the last of two equal keys, which would silently drop an element."""
    path = tmp_path / "x.onto.yaml"
    path.write_text("ontology: 0.1\nname: x\nstate: current\nelements:\n  a: {type: step, name: A}\n  a: {type: actor, name: B}\n")
    assert main(["validate", str(path)]) == 1
    assert 'duplicate key "a"' in capsys.readouterr().out


@pytest.mark.skipif(os.name == "nt", reason="sets a POSIX locale")
def test_files_are_utf8_whatever_the_locale(tmp_path):
    import subprocess, sys
    path = tmp_path / "x.onto.yaml"
    name = "Café — triage →"
    path.write_text(f"ontology: 0.1\nname: {name}\nstate: current\nelements: {{}}\n", encoding="utf-8")
    code = f"from ontokit.core import load; assert load({ascii(str(path))})['name'] == {ascii(name)}"
    run = subprocess.run([sys.executable, "-X", "utf8=0", "-c", code], env={**os.environ, "LC_ALL": "C", "LANG": "C"})
    assert run.returncode == 0


def test_unquoted_dates_and_numeric_version_load(tmp_path):
    path = tmp_path / "x.onto.yaml"
    path.write_text("ontology: 0.1\nname: x\nstate: current\nupdated: 2026-12-06\nelements: {}\n")
    assert load(path)["updated"] == "2026-12-06"
    assert check(load(path)) == []


def test_cli_exit_codes(tmp_path, capsys):
    bad = tmp_path / "bad.onto.yaml"
    bad.write_text("name: x\n")
    assert main(["validate", str(EXAMPLES[0])]) == 0
    assert main(["validate", str(bad)]) == 1
    pair = sorted((ROOT / "examples/order-fulfillment").glob("*.onto.yaml"))
    assert main(["diff", *map(str, pair)]) == 0
    assert "added:" in capsys.readouterr().out
    assert main(["diff", str(bad), str(tmp_path / "missing.onto.yaml")]) == 1
    assert f"error: {bad}: " in capsys.readouterr().out


def run_hook(event, *python_flags, env=None):
    import json, subprocess, sys
    return subprocess.run([sys.executable, *python_flags, ROOT / "scripts/check_onto.py"], input=json.dumps(event),
                          capture_output=True, text=True, env=env)


BROKEN = "ontology: 0.1\nname: x\nstate: current\nelements:\n  a: {type: stepp, name: A}\n"


def test_hook_checks_written_file_and_recent_files_at_stop(tmp_path):
    (tmp_path / "x.onto.yaml").write_text(BROKEN)
    write = {"hook_event_name": "PostToolUse", "tool_name": "Write", "tool_input": {"file_path": str(tmp_path / "x.onto.yaml")}}
    stop = {"hook_event_name": "Stop", "cwd": str(tmp_path), "stop_hook_active": False}
    for event in (write, stop):
        run = run_hook(event)
        assert run.returncode == 2 and "stepp" in run.stderr
        assert ("leave the file alone" in run.stderr) == (event is stop)  # at Stop the file may not be Claude's
    assert run_hook({**stop, "stop_hook_active": True}).returncode == 0


@pytest.mark.skipif(os.name == "nt", reason="uses a shell script as the stand-in command")
def test_hook_falls_back_to_the_ontokit_command(tmp_path):
    """A pipx or uv install keeps ruamel.yaml away from the hook's Python, so the hook runs the command instead."""
    import sys
    (tmp_path / "x.onto.yaml").write_text(BROKEN)
    fake = tmp_path / "bin" / "ontokit"
    fake.parent.mkdir()
    fake.write_text(f'#!/bin/sh\nexec "{sys.executable}" -c "import sys; from ontokit.cli import main; sys.exit(main())" "$@"\n')
    fake.chmod(0o755)
    event = {"hook_event_name": "PostToolUse", "tool_input": {"file_path": str(tmp_path / "x.onto.yaml")}}
    run = run_hook(event, "-S", env={**os.environ, "PATH": str(fake.parent)})  # -S hides installed packages
    assert run.returncode == 2 and "stepp" in run.stderr


CLASH = ("ontology: 0.1\nname: {0}\nstate: current\nelements:\n  po: {{type: {1}, name: PO}}\n")


@pytest.mark.parametrize("python_flags", [(), ("-S",)], ids=["module", "command"])
def test_hook_reports_an_id_that_clashes_with_an_unchanged_sibling(tmp_path, python_flags):
    import sys
    for area, kind in (("procurement", "data"), ("freight", "item")):
        (tmp_path / area).mkdir()
        (tmp_path / area / "current.onto.yaml").write_text(CLASH.format(area, kind))
    old = time.time() - 3600
    os.utime(tmp_path / "freight/current.onto.yaml", (old, old))
    fake = tmp_path / ".bin" / "ontokit"
    fake.parent.mkdir()
    fake.write_text(f'#!/bin/sh\nexec "{sys.executable}" -c "import sys; from ontokit.cli import main; sys.exit(main())" "$@"\n')
    fake.chmod(0o755)
    env = {**os.environ, "PATH": str(fake.parent)} if python_flags else None
    write = {"hook_event_name": "PostToolUse", "cwd": str(tmp_path),
             "tool_input": {"file_path": str(tmp_path / "procurement/current.onto.yaml")}}
    for event in (write, {"hook_event_name": "Stop", "cwd": str(tmp_path)}):
        run = run_hook(event, *python_flags, env=env)
        assert run.returncode == 2 and run.stderr.count("'po' has type") == 1, run.stderr


def test_validate_expands_globs_and_folders_itself(capsys):
    assert main(["validate", str(ROOT / "examples/*/*.onto.yaml")]) == 0
    assert main(["validate", str(ROOT / "examples")]) == 0
    out = capsys.readouterr().out
    assert out.count(".onto.yaml: ok") == 2 * len(EXAMPLES) and out.count("shared ids: ok\n") == 2


def test_sibling_files_share_ids(tmp_path, capsys):
    buyer = {"type": "actor", "name": "Buyer"}
    procurement = doc({"buyer": buyer, "po": {"type": "item", "name": "Purchase order"},
                       "order": {"type": "step", "name": "Place order"}},
                      [{"from": "buyer", "to": "order", "type": "performs"}, {"from": "order", "to": "po", "type": "produces"}],
                      name="Procurement")
    freight = doc({"po": {"type": "item", "name": "PO", "description": "What the dock receives against"},
                   "receive": {"type": "step", "name": "Receive goods"}},
                  [{"from": "receive", "to": "po", "type": "consumes"}], name="Inbound freight")
    future = doc({"po": {"type": "data", "name": "PO"}}, state="future")
    errors, warnings = shared({"a": procurement, "b": freight, "c": future})
    assert errors == [] and warnings == ["'po' is called 'Purchase order' in a but 'PO' in b"]  # other states are separate

    both = combine({"a": procurement, "b": freight}, "ops", "current")
    assert check(both) == [] and both["elements"]["po"]["description"]  # the fullest copy wins
    assert len(both["links"]) == 3

    from ruamel.yaml import YAML
    for name, d in (("procurement", procurement), ("freight", dict(freight, elements={**freight["elements"], "buyer": {"type": "system", "name": "Buyer"}}))):
        (tmp_path / name).mkdir()
        YAML().dump(d, tmp_path / name / "current.onto.yaml")
    assert main(["validate", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "shared ids: FAIL" in out and "'buyer' has type system in" in out


def test_viewer_shows_a_folder_combined_and_edits_each_map_against_the_others(tmp_path):
    import json, threading, time, urllib.request, urllib.error
    from ontokit.viewer import serve

    shutil.copytree(ROOT / "examples", tmp_path / "store")
    threading.Thread(target=serve, args=(tmp_path / "store", 8791, False), daemon=True).start()
    time.sleep(0.5)
    url = "http://127.0.0.1:8791/api"
    get = lambda query="": json.load(urllib.request.urlopen(url + query))
    send = lambda query, body, method="PUT", route="": urllib.request.urlopen(urllib.request.Request(
        url + route + query, json.dumps(body).encode(), {"Content-Type": "application/json"}, method=method))
    data = get()
    assert data["readonly"] and data["errors"] == [] and data["doc"]["state"] == "current" and data["changes"] is None
    assert list(data["where"]["customer"]) == ["order-fulfillment/current.onto.yaml", "support-triage/current.onto.yaml"]
    assert [f["state"] for f in data["files"]] == ["current", "future", "current", "future"]
    assert get("?state=future")["changes"]["added"]  # each future map against its own current map
    with pytest.raises(urllib.error.HTTPError) as e:
        send("", {})
    assert e.value.code == 405
    with pytest.raises(urllib.error.HTTPError) as e:  # only maps in the folder
        get("?file=../x.onto.yaml")
    assert e.value.code == 404
    assert "## Across areas" in json.load(send("", {"doc": {}}, "POST", "/read"))["markdown"]

    one = "?file=support-triage%2Fcurrent.onto.yaml"
    data = get(one)
    assert data["file"] == "support-triage/current.onto.yaml" and not data.get("readonly") and set(data["where"]) == {"customer", "email"}
    assert json.load(send(one, {"doc": data["doc"]}, "POST", "/read"))["markdown"].startswith("# Support ticket triage (current)")
    clashing = {**data["doc"], "elements": {**data["doc"]["elements"], "order": {"type": "data", "name": "Order"}}}
    with pytest.raises(urllib.error.HTTPError) as e:  # an id another map of this state uses for an item
        send(one, {"doc": clashing, "layout": {}, "mtime": data["mtime"]})
    assert e.value.code == 400 and "'order' has type data in support-triage/current.onto.yaml but item in" in e.value.read().decode()
    data["doc"]["elements"]["email"]["name"] = "Email inbox"  # a name that differs is only a warning
    saved = json.load(send(one, {"doc": data["doc"], "layout": {}, "mtime": data["mtime"]}))
    assert saved["changed"] and saved["where"]["email"]["order-fulfillment/current.onto.yaml"]["name"] == "Email"

    (tmp_path / "store/support-triage/future.onto.yaml").write_text("elements: [")
    assert get()["left_out"] == ["support-triage/future.onto.yaml"]  # its state can't be read, so it is named
    (tmp_path / "store/support-triage/current.onto.yaml").write_text(CLASH.format("x", "data").replace("po:", "customer:"))
    data = get()
    assert data["clashes"] == ["customer"] and data["readonly"] and "doc" not in data  # the cause, not the link errors it would make


def test_skill_names_match_folders():
    from ruamel.yaml import YAML
    for skill in ROOT.glob("skills/*/SKILL.md"):
        name = YAML(typ="safe", pure=True).load(skill.read_text(encoding="utf-8").split("---")[1])["name"]
        assert name == skill.parent.name and name.startswith("ontokit")
        assert "$ARGUMENTS" not in skill.read_text(), "other agents don't fill it in; Claude Code appends arguments itself"


@pytest.mark.parametrize("manifest", [".claude-plugin/plugin.json", "plugin.json", "gemini-extension.json"])
def test_manifest_versions_match_the_package(manifest):
    import json
    from ontokit import __version__
    assert json.loads((ROOT / manifest).read_text())["version"] == __version__


@pytest.mark.parametrize("name", ["SCHEMA.md", "schema.json"])
def test_skill_reference_copies_match(name):
    copy = ROOT / "skills/ontokit/references" / name
    assert copy.read_text() == (ROOT / name).read_text(), f"run: cp {name} skills/ontokit/references/"


def test_viewer_api(tmp_path):
    import json, threading, time, urllib.request, urllib.error
    from ontokit.viewer import serve

    path = tmp_path / "current.onto.yaml"
    shutil.copy(EXAMPLES[0], path)
    threading.Thread(target=serve, args=(path, 8798, False), daemon=True).start()
    time.sleep(0.5)
    url = "http://127.0.0.1:8798/api"
    data = json.load(urllib.request.urlopen(url))
    assert data["errors"] == [] and data["doc"]["elements"] and data["rules"]["uses"][0] == ["actor", "step", "system"]
    with pytest.raises(urllib.error.HTTPError) as e:  # DNS rebinding: another site's name pointing at 127.0.0.1
        urllib.request.urlopen(urllib.request.Request(url, headers={"Host": "attacker.example:8798"}))
    assert e.value.code == 403

    def put(doc, mtime=data["mtime"]):
        body = {"doc": doc, "layout": {"a": {"x": 1, "y": 2}}, "mtime": mtime}
        return urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), method="PUT"))

    bad = dict(data["doc"], links=[{"from": "nope", "to": "nope", "type": "next"}])
    with pytest.raises(urllib.error.HTTPError) as e:
        put(bad)
    assert e.value.code == 400
    with pytest.raises(urllib.error.HTTPError) as e:
        put(data["doc"], mtime="0")
    assert e.value.code == 409
    saved = json.load(put(data["doc"]))
    assert saved["mtime"] == json.load(urllib.request.urlopen(url + "/mtime"))["mtime"]
    assert check(load(path)) == []
    assert load(tmp_path / "current.layout.yaml") == {"a": {"x": 1, "y": 2}}


def test_viewer_marks_changes_and_takes_the_next_free_port(tmp_path):
    import json, socket, threading, time, urllib.request
    from ontokit.viewer import serve

    for path in EXAMPLES[:2]:
        shutil.copy(path, tmp_path / path.name)
    busy = socket.socket()
    busy.bind(("127.0.0.1", 8795))
    threading.Thread(target=serve, args=(tmp_path / "future.onto.yaml", 8795, False), daemon=True).start()
    time.sleep(0.5)
    changes = json.load(urllib.request.urlopen("http://127.0.0.1:8796/api"))["changes"]
    busy.close()
    assert changes["file"] == "current.onto.yaml" and ["stock-sheet", "stock-db"] in changes["replaced"]
    assert changes["was"]["copy-orders"] == "Copy orders into stock sheet" and "copy-orders" in changes["removed"]


@pytest.mark.parametrize("path", EXAMPLES)
def test_viewer_saves_only_what_changed(tmp_path, path):
    from ontokit.viewer import write_changes

    copy = tmp_path / "map.onto.yaml"
    shutil.copy(path, copy)
    original = copy.read_text()
    doc = load(copy)
    assert write_changes(copy, doc) is False and copy.read_text() == original

    first = next(iter(doc["elements"]))
    doc["elements"][first]["name"] = "Renamed"
    doc["links"].append({"from": first, "to": first, "type": "related", "label": "test"})
    assert write_changes(copy, doc) is True
    assert load(copy) == doc
    old, new = original.splitlines(), copy.read_text().splitlines()
    removed = [line for line in old if line not in new]
    added = [line for line in new if line not in old]
    assert len(removed) == 1 and "name:" in removed[0]
    assert added[-1] == f"  - {{ from: {first}, to: {first}, type: related, label: test }}"
    assert new[0].startswith("#")


def test_viewer_saves_date_like_text_and_refuses_a_save_it_cannot_make(tmp_path):
    from ontokit.viewer import write_changes

    path = tmp_path / "map.onto.yaml"
    head = "ontology: 0.1\nname: x\nstate: current\nelements:\n"
    path.write_text(head + "  a: { type: step, name: A }\n")
    doc = load(path)
    doc["elements"]["a"]["source"] = "2026-02-30"  # not a real date, so it must stay text
    assert write_changes(path, doc) is True and load(path) == doc

    shared = head + "  a: { type: step, name: A, tags: &t [x] }\n  b: { type: step, name: B, tags: *t }\n"
    path.write_text(shared)
    doc = load(path)
    doc["elements"]["a"]["tags"].append("y")  # the anchor makes this a change to b as well
    with pytest.raises(ValueError):
        write_changes(path, doc)
    assert path.read_text() == shared


def test_viewer_save_keeps_comments_and_blank_lines_between_links(tmp_path):
    from ontokit.viewer import write_changes

    copy = tmp_path / "map.onto.yaml"
    text = EXAMPLES[0].read_text(encoding="utf-8").replace("\n\n  - {", "\n\n  # a note\n  - {")
    copy.write_text(text, encoding="utf-8")
    doc = load(copy)
    first = doc["links"][0]
    first["status"] = "unknown"
    doc["links"].append({"from": first["from"], "to": first["from"], "type": "related", "label": "test"})
    write_changes(copy, doc)
    old, new = text.splitlines(), copy.read_text(encoding="utf-8").splitlines()
    assert "  # a note" in old and len(new) == len(old) + 1
    assert len([line for line in old if line not in new]) == 1  # only the first link's own line changed


def test_viewer_waits_out_an_unreadable_file(tmp_path):
    import json, threading, time, urllib.request, urllib.error
    from ontokit.viewer import serve

    path = tmp_path / "current.onto.yaml"
    shutil.copy(EXAMPLES[0], path)
    threading.Thread(target=serve, args=(path, 8797, False), daemon=True).start()
    time.sleep(0.5)
    url = "http://127.0.0.1:8797/api"
    good = json.load(urllib.request.urlopen(url))
    path.write_text(path.read_text() + "\nelements: [unclosed\n")
    broken = json.load(urllib.request.urlopen(url))
    assert broken["unreadable"] and "doc" not in broken
    body = {"doc": good["doc"], "layout": {}, "mtime": broken["mtime"]}
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), method="PUT"))
    assert e.value.code == 409
    for break_it in (path.unlink, lambda: path.write_bytes(b"name: caf\xc3"), lambda: path.write_text("1: x\n")):
        break_it()  # moved away by git, cut off mid-character, or a key that isn't text
        assert json.load(urllib.request.urlopen(url))["unreadable"]
        assert "mtime" in json.load(urllib.request.urlopen(url + "/mtime"))
    shutil.copy(EXAMPLES[0], path)
    assert "unreadable" not in json.load(urllib.request.urlopen(url))
