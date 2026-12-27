from pathlib import Path

from ontokit.cli import main
from ontokit.read import read, read_doc

ROOT = Path(__file__).parents[1]
EXAMPLE = ROOT / "examples" / "inbound-supply"
GOLDEN = ROOT / "tests" / "examples.read.md"


def test_the_example_read_out_matches_the_checked_in_text():
    # After an intended change in wording: ontokit read examples/inbound-supply > tests/examples.read.md
    assert read(EXAMPLE) == GOLDEN.read_text(encoding="utf-8")


def test_steps_follow_the_flow_one_branch_at_a_time():
    els = {"p": {"type": "process", "name": "P"}} | {i: {"type": "step", "name": i.upper(), "parent": "p"} for i in "abcde"}
    md = "\n".join(read_doc({"name": "t", "state": "current", "elements": els, "links": [
        {"from": "a", "to": "b", "type": "next", "condition": "yes"}, {"from": "a", "to": "d", "type": "next", "condition": "no"},
        {"from": "b", "to": "c", "type": "next"}, {"from": "d", "to": "e", "type": "next"}, {"from": "c", "to": "e", "type": "next"},
        {"from": "e", "to": "a", "type": "next", "label": "redo"}]}))
    assert [line[:8] for line in md.splitlines() if line[1:4] == ". *"] == ["1. **A**", "2. **B**", "3. **C**", "4. **D**", "5. **E**"]
    assert "If yes, next is B. If no, next is D." in md and "Next is A (redo)." in md


def test_a_future_reads_in_full_with_its_changes_in_words():
    md = read(EXAMPLE, "exception-agent")
    assert md.startswith("# Inbound supply (exception-agent)")
    assert "- Replaced: Chase supplier for a ship date by Flag late PO and draft the chase." in md
    assert "**Flag late PO and draft the chase** (task" in md and "Chase supplier for a ship date** (" not in md


def test_read_refuses_a_bundle_with_errors(tmp_path, capsys):
    (tmp_path / "index.md").write_text("---\nontokit: 2\nname: x\n---\n")
    (tmp_path / "roles").mkdir()
    (tmp_path / "roles/x.md").write_text("---\ntype: role\n---\n")
    assert main(["read", str(tmp_path)]) == 1
    assert "'name' is a required property" in capsys.readouterr().err
    assert main(["read", str(EXAMPLE)]) == 0
