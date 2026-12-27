"""Fact sentences, sign-off, and what a future changes for each role."""
import shutil
from pathlib import Path

from ontokit.cli import main
from ontokit.core import load, validate
from ontokit.facts import facts, plain, role_changes
from ontokit.viewer import mtime_of, save, view

EXAMPLE = Path(__file__).parents[1] / "examples" / "inbound-supply"


def test_every_fact_is_a_sentence_with_someone_to_ask():
    doc = load(EXAMPLE)[0]
    out = facts(doc)
    said = [plain(f["text"], doc["elements"]) for f in out["facts"]]
    assert "After “Approve PO”, if rejected, “Raise PO” comes next (rework)." in said
    assert "Records of SKU live in Planning spreadsheet, in reorder points tab." in said
    assert "Each Purchase order has its promised date, set by Buyer. The ship date the supplier confirmed." in said
    assert "Approve PO (Purchase order): Buyer can do this when it is draft, which makes it approved. Procurement lead must approve it. It follows PO approval limits." in said
    assert not [s for s in said if "[[" in s or "None" in s]
    assert len(out["facts"]) == len({(f["on"], f["kind"], f["ref"]) for f in out["facts"]})
    # Its process's owner, or else who does the step; a rule asks whoever owns what it applies to.
    assert [out["owners"][i] for i in ("approve-po", "handle-exception", "expedite-late-po", "buyer", "wms")] == \
        [["buyer"], ["receiving-clerk", "buyer"], ["buyer"], ["buyer"], []]


def test_a_future_says_what_changes_for_each_role():
    page = view(EXAMPLE, "exception-agent")
    roles = {r["role"]: r for r in page["roles"]}
    rows = {(r["kind"], r["on"]): r for r in roles["buyer"]["rows"]}
    assert set(rows) == {("gone", "chase-supplier"), ("new", "approve-chase"), ("changed", "expedite-late-po")}
    assert rows["gone", "chase-supplier"]["after"] == ["[[exception-agent]] will do this, as [[flag-late-po]]."]
    assert {"It is done by hand.", "It takes 15 minutes.", "It happens 40 times a week."} <= set(rows["gone", "chase-supplier"]["before"])
    assert roles["ap-clerk"] == {"role": "ap-clerk", "rows": [], "same": ["match-invoice", "resolve-mismatch"]}
    assert len(roles["supplier"]["rows"]) == 1
    doc = load(EXAMPLE)[0]
    assert all(not r["rows"] for r in role_changes(doc, doc))


def test_signing_writes_who_and_until_when_and_a_future_does_not_count_it_as_a_change(tmp_path):
    root = tmp_path / "b"
    shutil.copytree(EXAMPLE, root)
    doc = view(root)["doc"]
    mark = {"status": "confirmed", "verified": [{"by": "human:buyer", "at": "2026-12-27"}]}
    doc["elements"]["expedite-late-po"].update(mark, stale_after="2020-01-01")
    doc["elements"]["purchase-order"]["actions"]["approve"].update(mark)
    link = next(l for l in doc["links"] if (l["from"], l["to"]) == ("buyer", "raise-po"))
    link.update(mark)
    assert save(root, doc) == (["objects/purchase-order.md", "processes/replenish.md", "rules/expedite-late-po.md"], [])
    text = (root / "rules/expedite-late-po.md").read_text()
    assert "status: confirmed\nverified:\n  - {by: human:buyer, at: '2026-12-27'}\n" in text
    assert "- { from: buyer, type: performs, status: confirmed, verified: [{by: human:buyer, at: '2026-12-27'}] }\n" in (root / "processes/replenish.md").read_text()
    errors, _, lines = validate(root)
    assert errors == [] and "1 due to be confirmed again" in lines[0]
    before, after = view(EXAMPLE, "exception-agent")["changes"], view(root, "exception-agent")["changes"]
    assert after["changed"] == before["changed"]
    assert view(root)["doc"]["elements"]["expedite-late-po"]["stale_after"] == "2020-01-01"
    stamp = mtime_of(root)
    assert save(root, view(root)["doc"]) == ([], []) and mtime_of(root) == stamp


def test_review_checks_the_owner_before_opening(capsys):
    assert main(["review", str(EXAMPLE), "--owner", "nobody", "--no-browser"]) == 1
    assert "no role 'nobody'; this bundle has ap-clerk, buyer" in capsys.readouterr().err
