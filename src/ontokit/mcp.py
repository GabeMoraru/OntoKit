"""Local MCP server: `ontokit mcp`. Agents search and read bundles over stdio, and propose changes for a person to review."""
import functools
from pathlib import Path

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from . import __version__
from .core import find_bundles
from .impact import impact as impact_of
from .propose import propose as propose_to
from .read import context as context_of, load_valid, lookup, search as search_in

INSTRUCTIONS = """OntoKit bundles map how this business works: its processes, roles, systems, business objects, rules and metrics.
Before you design or name anything the business has a word for, search for it and read its context. Use its words and never the
ones it says to avoid. Treat its actions and rules as requirements. Where a fact is assumed, unknown or has an open question, say
so and ask. When the code or a document shows something the bundle lacks or gets wrong, use propose: a person reviews it."""


def server(path):
    app = MCPServer("ontokit", version=__version__, instructions=INSTRUCTIONS)

    def pick(name):
        found = {p.resolve().relative_to(Path(path).resolve()).as_posix() if p.resolve() != Path(path).resolve() else p.resolve().name: p
                 for p in find_bundles(path)}
        if not found:
            raise ValueError(f"no OntoKit bundle under {path}")
        if name is None and len(found) == 1:
            return next(iter(found.values()))
        if name not in found:
            raise ValueError(f"give `bundle` as one of: {', '.join(found)}")
        return found[name]

    def tool(read_only=True):
        """Register a tool whose ValueErrors reach the agent as messages it can act on."""
        def register(f):
            @functools.wraps(f)
            def run(*args, **kwargs):
                try:
                    return f(*args, **kwargs)
                except ValueError as e:
                    raise ToolError(str(e)) from e
            app.tool(annotations=ToolAnnotations(read_only_hint=read_only, destructive_hint=False, open_world_hint=False),
                     structured_output=False)(run)
        return register

    @tool()
    def search(words: str, bundle: str | None = None, future: str | None = None) -> str:
        """Find concepts and steps whose name, synonyms or text contain every word. Returns id, type, name and file.
        `future` searches a planned future state instead of today. `bundle` is needed only when there are several."""
        hits = search_in(*load_valid(pick(bundle), future), words.split())
        return "\n".join("\t".join(h) for h in hits[:20]) or "no matches; try fewer words"

    @tool()
    def get(id: str, bundle: str | None = None, future: str | None = None) -> str:
        """The source file of one concept, or of the process a step is in, exactly as written. Read it before proposing a change."""
        root = pick(bundle)
        _, files = load_valid(root, future)
        if id not in files:
            raise ValueError(f"no concept or step '{id}'; use search")
        return (Path(root) / files[id]).read_text(encoding="utf-8")

    @tool()
    def context(about: str, depth: int = 1, bundle: str | None = None, future: str | None = None) -> str:
        """What you need to know about some ids, or some words, before you build: each concept in full, with its fields,
        states, actions, rules, metrics and open questions, and what is within `depth` links of it."""
        doc, files = load_valid(pick(bundle), future)
        return context_of(doc, files, lookup(doc, files, about.split()), depth)

    @tool()
    def impact(id: str, depth: int = 2, bundle: str | None = None, future: str | None = None) -> str:
        """What depends on a concept or step, and why, up to `depth` steps away, and which roles to tell. Check it before
        changing how the code treats an object, rule or system."""
        doc, files = load_valid(pick(bundle), future)
        return impact_of(doc, files, lookup(doc, files, id.split()), depth)

    @tool(read_only=False)
    def propose(source: str, id: str | None = None, changes: dict | None = None, type: str | None = None,
                process: str | None = None, body: str | None = None, question: str | None = None, bundle: str | None = None) -> str:
        """Propose a fact you learned, or a question the map leaves open. It is saved as assumed, in a commit on the git branch
        ontokit/proposals, and a person reviews it; the files you see don't change. Never include personal details or secrets.

        source: where you learned it, such as a file path or document name.
        id: the concept or step it is about. A new concept needs type; a new step needs process.
        changes: front matter to merge in, such as {"fields": {"currency": {"type": "text"}}} or {"synonyms": ["PO"]}.
          fields, actions, steps, properties and links are added to what is there; any other key replaces its old value.
        body: the concept's new long text.
        question: an open question for the business. Use this when the code and the map disagree and you can't tell which is right."""
        return propose_to(pick(bundle), source, id, changes, type, process, body, question)

    return app
