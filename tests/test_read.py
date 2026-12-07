from pathlib import Path

from ruamel.yaml import YAML

from ontokit.cli import main
from ontokit.read import read, read_map

ROOT = Path(__file__).parents[1]
GOLDEN = ROOT / "tests" / "examples.read.md"


def doc(elements, links=(), **extra):
    return {"ontology": 0.1, "name": "t", "state": "current", "elements": elements, "links": list(links), **extra}


def test_examples_read_out_matches_the_checked_in_text():
    # After an intended change in wording: python -c "from ontokit.read import read; print(read('examples'), end='')" > tests/examples.read.md
    assert read(ROOT / "examples") == GOLDEN.read_text(encoding="utf-8")


def test_steps_follow_the_flow_one_branch_at_a_time():
    steps = {i: {"type": "step", "name": i.upper()} for i in "abcde"}
    md = "\n".join(read_map(doc(steps, [
        {"from": "a", "to": "b", "type": "next", "condition": "yes"}, {"from": "a", "to": "d", "type": "next", "condition": "no"},
        {"from": "b", "to": "c", "type": "next"}, {"from": "d", "to": "e", "type": "next"}, {"from": "c", "to": "e", "type": "next"},
        {"from": "e", "to": "a", "type": "next", "label": "redo"}])))
    assert [line[:8] for line in md.splitlines() if line[1:4] == ". *"] == ["1. **A**", "2. **B**", "3. **C**", "4. **D**", "5. **E**"]
    assert "If yes, next is B. If no, next is D." in md and "Next is A (redo)." in md


def test_a_future_map_reads_its_changes_in_words(tmp_path):
    md = read(ROOT / "examples/order-fulfillment/future.onto.yaml")
    assert "- Replaced: Carrier portal by Carrier API and Stock spreadsheet by Stock levels." in md
    assert "- Changed Pack and ship: automation manual to partial; handling time 6m to 3m." in md
    (tmp_path / "future.onto.yaml").write_text((ROOT / "examples/order-fulfillment/future.onto.yaml").read_text())
    assert "current.onto.yaml is missing or has errors" in read(tmp_path / "future.onto.yaml")


def test_a_folder_names_handoffs_between_areas(tmp_path):
    made = doc({"po": {"type": "item", "name": "Purchase order"}, "raise": {"type": "step", "name": "Raise PO"}},
               [{"from": "raise", "to": "po", "type": "produces"}], name="Procurement")
    used = doc({"po": {"type": "item", "name": "Purchase order"}, "receive": {"type": "step", "name": "Receive goods"}},
               [{"from": "receive", "to": "po", "type": "consumes"}], name="Freight")
    for area, d in (("procurement", made), ("freight", used)):
        (tmp_path / area).mkdir()
        YAML().dump(d, tmp_path / area / "current.onto.yaml")
    md = read(tmp_path)
    assert "- **Purchase order** (item) is in Freight and Procurement." in md
    assert "  - Handoff: made by Raise PO in Procurement; used by Receive goods in Freight." in md


def test_read_refuses_invalid_files(tmp_path, capsys):
    bad = tmp_path / "bad.onto.yaml"
    bad.write_text("ontology: 0.1\nname: x\nstate: current\nelements: {a: {type: step}}\n")
    assert main(["read", str(bad)]) == 1
    assert "error:" in capsys.readouterr().err
    assert main(["read", str(tmp_path / "missing.onto.yaml")]) == 1
    assert main(["read", str(ROOT / "examples")]) == 0
