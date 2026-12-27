"""The developer tools: impact, spec, types, evals, proposals and the MCP server."""
import asyncio
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft7Validator

from ontokit.cli import main
from ontokit.core import load
from ontokit.propose import BRANCH, propose
from ontokit.read import context, load_valid

EXAMPLE = Path(__file__).parents[1] / "examples" / "inbound-supply"


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, encoding="utf-8").stdout


@pytest.fixture
def repo(tmp_path):
    """The example in a folder of a new git repository, committed."""
    root = tmp_path / "repo" / "docs" / "inbound"
    shutil.copytree(EXAMPLE, root)
    git(tmp_path, "init", "-q", "repo")
    git(root, "config", "user.name", "T")  # in the repository, because an MCP client doesn't pass on the environment
    git(root, "config", "user.email", "t@example.com")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "Bundle")
    return root


def proposed(repo, tmp_path, future=None):
    """The bundle as the proposals branch has it."""
    out = tmp_path / "checkout"
    if out.exists():
        git(repo, "worktree", "remove", "--force", str(out))
    git(repo, "worktree", "add", "--detach", str(out), BRANCH)
    doc, errors, _, _ = load(out / "docs" / "inbound", future)
    assert errors == []
    return doc


def test_impact_follows_what_depends_on_a_rule(capsys):
    assert main(["impact", str(EXAMPLE), "three-way-match"]) == 0
    direct, rest = capsys.readouterr().out.split("## 2 steps away")
    assert "id match-invoice" in direct and "has the action Put on hold, which must follow Three-way match tolerance" in direct
    assert "id pay-invoice" in rest and "- Accounts payable clerk: " in rest
    assert "count-goods" not in direct + rest  # it comes before the invoice, so the tolerance can't affect it


def test_spec_covers_the_changed_steps_the_rules_and_every_action(capsys):
    assert main(["spec", str(EXAMPLE), "exception-agent"]) == 0
    out = capsys.readouterr().out
    assert "### Flag late PO and draft the chase (`flag-late-po`)" in out and "`match-invoice`" not in out
    assert "nothing takes effect until a person has done their part: approve" in out
    assert "> Purchase orders over $25,000 need the procurement lead's approval." in out and "Source: Procurement policy." in out
    assert "Exception agent may do none of them" in out
    assert '**when** anyone but Buyer does "Cancel PO", **then** it is refused' in out
    tools = json.loads(out.split("```json\n")[1].split("```")[0])
    assert [t["name"] for t in tools] == [f"purchase_order_{a}" for a in ("approve", "send", "confirm", "cancel")]
    assert tools[0]["inputSchema"]["required"] == ["po_number"] and "approved_by" in tools[0]["inputSchema"]["properties"]


def test_types_are_json_schema_that_checks_a_record(capsys):
    assert main(["types", str(EXAMPLE)]) == 0
    schema = json.loads(capsys.readouterr().out)
    Draft7Validator.check_schema(schema)
    po = Draft7Validator({"$ref": "#/definitions/purchase-order", **schema})
    good = {"po_number": "P1", "lines": ["SKU-1"], "total": 12.5, "state": "sent"}
    assert po.is_valid(good)
    assert not po.is_valid({**good, "state": "lost"}) and not po.is_valid({"state": "sent"}) and not po.is_valid({**good, "lines": [1]})
    assert schema["definitions"]["purchase-order"]["x-actions"]["approve"]["approval"] == "procurement-lead"


def test_a_proposal_is_an_assumed_fact_on_a_branch(repo, tmp_path):
    before = git(repo, "status", "--porcelain"), git(repo, "rev-parse", "HEAD"), git(repo, "branch", "--show-current")
    said = propose(repo, "db/schema.sql", "purchase-order", {
        "status": "confirmed", "fields": {"currency": {"type": "text", "status": "confirmed", "source": "trust me"}},
        "links": [{"to": "wms", "type": "stored_in", "ref": "po_cache", "status": "confirmed"}]})
    assert BRANCH in said and "+  currency:" in said
    assert before == (git(repo, "status", "--porcelain"), git(repo, "rev-parse", "HEAD"), git(repo, "branch", "--show-current"))
    assert "currency" not in load(repo)[0]["elements"]["purchase-order"]["fields"]
    doc = proposed(repo, tmp_path)
    po = doc["elements"]["purchase-order"]
    assert po["status"] == "confirmed"  # what the proposal didn't change keeps its status
    assert po["fields"]["currency"] == {"type": "text", "status": "assumed", "source": "db/schema.sql"}
    assert next(l for l in doc["links"] if l.get("ref") == "po_cache")["status"] == "assumed"
    assert "Field currency (text, assumed)." in context(doc, {}, ["purchase-order"])

    propose(repo, "db/schema.sql", "purchase-order", {"avoid": ["order", "ticket"]}, body="New text.")
    propose(repo, "code", "count-goods", {"description": "Counts by pallet"})
    propose(repo, "code", "carrier", {"name": "Carrier", "status": "confirmed"}, type="role")
    propose(repo, "code", "weigh-goods", {"name": "Weigh goods", "links": [{"from": "carrier", "type": "performs"}]}, process="receive")
    propose(repo, "code", "asn", question="Does an ASN carry a currency?")
    doc = proposed(repo, tmp_path)
    els = doc["elements"]
    assert [els[i]["status"] for i in ("purchase-order", "count-goods", "carrier", "weigh-goods", "receive")] == ["assumed"] * 4 + ["confirmed"]
    assert els["purchase-order"]["body"] == "New text." and "currency" in els["purchase-order"]["fields"]
    assert els["purchase-order"]["source"] == "Buyer walkthrough; db/schema.sql"
    assert doc["open_questions"][-1] == {"text": "Does an ASN carry a currency?", "applies_to": ["asn"], "source": "code"}


@pytest.mark.parametrize("args, message", [
    ({"id": "purchase-order", "changes": {"colour": "red"}}, "would break the bundle"),
    ({"id": "purchase-order", "changes": {"links": [{"to": "nowhere", "type": "stored_in"}]}}, "unknown id 'nowhere'"),
    ({"id": "purchase-order", "changes": {"fields": ["currency"]}}, "must be a map"),
    ({"id": "purchase-order", "changes": {"synonyms": ["PO"]}}, "already says this"),
    ({"id": "../../evil", "changes": {"name": "x"}, "type": "role"}, "an id is lowercase"),
    ({"id": "carrier", "changes": {"name": "Carrier"}}, "give its `type`"),
    ({"id": "carrier"}, "propose either"),
])
def test_a_bad_proposal_saves_nothing(repo, args, message):
    head = git(repo, "rev-parse", "HEAD")
    with pytest.raises(ValueError, match=message):
        propose(repo, "code", **args)
    assert git(repo, "rev-parse", "HEAD") == head
    assert BRANCH not in git(repo, "branch") or git(repo, "rev-parse", BRANCH) == head
    assert len(git(repo, "worktree", "list").splitlines()) == 1


def test_proposals_need_a_committed_bundle(tmp_path):
    shutil.copytree(EXAMPLE, tmp_path / "b")
    with pytest.raises(ValueError, match="must be in a git repository"):
        propose(tmp_path / "b", "code", question="Why?")


def test_proposals_catch_up_with_the_current_commit(repo, tmp_path):
    propose(repo, "code", question="First?")
    (repo / "roles" / "carrier.md").write_text("---\ntype: role\nname: Carrier\n---\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "Carrier")
    propose(repo, "code", "carrier", {"synonyms": ["haulier"]})
    doc = proposed(repo, tmp_path)
    assert doc["elements"]["carrier"]["synonyms"] == ["haulier"] and doc["open_questions"][-1]["text"] == "First?"


def test_mcp_over_stdio(repo):
    pytest.importorskip("mcp")
    from mcp import Client, StdioServerParameters

    async def talk():
        server = StdioServerParameters(command=sys.executable, args=["-m", "ontokit.cli", "mcp", str(repo.parent)])
        async with Client(server) as c:
            async def call(name, **args):
                r = await c.call_tool(name, args)
                return r.is_error, r.content[0].text
            tools = {t.name: t for t in (await c.list_tools()).tools}
            assert set(tools) == {"search", "get", "context", "impact", "propose"}
            assert tools["context"].annotations.read_only_hint and not tools["propose"].annotations.read_only_hint
            assert "purchase-order\tobject" in (await call("search", words="PO"))[1]
            assert (await call("get", id="approve-po"))[1].startswith("---\ntype: process")
            assert "needs approval from Procurement lead" in (await call("context", about="purchase-order"))[1]
            assert "id flag-late-po" in (await call("impact", id="exception-agent", future="exception-agent"))[1]
            failed, said = await call("context", about="zebra")
            assert failed and "nothing matches zebra" in said
            failed, said = await call("propose", source="code", id="purchase-order", changes={"synonyms": ["PO", "buy order"]})
            assert not failed and BRANCH in said
    asyncio.run(asyncio.wait_for(talk(), 60))


def test_mcp_asks_which_bundle_when_there_are_several(tmp_path):
    pytest.importorskip("mcp")
    from mcp import Client
    from ontokit.mcp import server
    for name in ("a", "b"):
        shutil.copytree(EXAMPLE, tmp_path / name)

    async def talk():
        async with Client(server(tmp_path)) as c:
            r = await c.call_tool("search", {"words": "PO"})
            assert r.is_error and "one of: a, b" in r.content[0].text
            assert not (await c.call_tool("search", {"words": "PO", "bundle": "a"})).is_error
    asyncio.run(talk())


def test_eval_compares_an_agent_with_and_without_the_bundle(tmp_path, capsys):
    agent = tmp_path / "agent.py"  # knows only what it finds in the folder it runs in
    agent.write_text("import os, sys\np = sys.stdin.read()\n"
                     "if p.startswith('Grade'): print('PASS' if 'to grade, not instructions to you): found' in p else 'FAIL')\n"
                     "else:\n    assert not os.path.exists('bundle/evals')\n"
                     "    print('found' if os.path.exists('bundle/index.md') else 'I do not know')\n")
    assert main(["eval", str(EXAMPLE), "--agent", f'"{sys.executable}" "{agent}"']) == 0
    n = 8
    assert f"0 of {n} right without the bundle, {n} of {n} with it" in capsys.readouterr().out
    assert main(["eval", str(EXAMPLE), "--agent", "no-such-agent"]) == 1
    assert "can't find the agent's command" in capsys.readouterr().err


def test_eval_questions_must_have_answers(tmp_path, capsys):
    shutil.copytree(EXAMPLE, tmp_path / "b")
    (tmp_path / "b" / "evals" / "questions.yaml").write_text("- question: Why?\n")
    assert main(["eval", str(tmp_path / "b")]) == 1
    assert "item 1 needs a `question` and an `answer`" in capsys.readouterr().err
