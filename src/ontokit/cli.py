"""Command line: ontokit validate | diff | read | context | search | view | review | migrate."""
import argparse
import sys
from pathlib import Path

from . import __version__
from .core import compare, find_bundles, validate

NOT_A_BUNDLE = "no OntoKit bundle here: a bundle is a folder whose index.md front matter has `ontokit: 2`"


def bundle(path):
    """The bundle a path names: the folder itself, or the bundle a file inside it belongs to."""
    from .core import bundle_of
    found = bundle_of(path) if Path(path).exists() else None
    if found is None:
        hint = "; run `ontokit migrate` to turn a .onto.yaml map into one" if str(path).endswith(".onto.yaml") else ""
        raise ValueError(f"{path}: {NOT_A_BUNDLE}{hint}")
    return found


def errors_out(e):
    print("\n".join(f"error: {line}" for line in str(e).splitlines()), file=sys.stderr)
    return 1


def cmd_validate(args):
    failed = False
    for path in args.paths:
        roots = find_bundles(path) if Path(path).is_dir() else []
        if not roots:
            try:
                roots = [bundle(path)]
            except ValueError as e:
                failed = True
                print(f"{path}: FAIL\n  error: {str(e).split(': ', 1)[1]}")
                continue
        for root in roots:
            errors, warnings, lines = validate(root)
            failed |= bool(errors)
            print(f"{root}: {'FAIL' if errors else 'ok'}")
            for line in [f"error: {e}" for e in errors] + lines + [f"warning: {w}" for w in warnings]:
                print(f"  {line}")
    return 1 if failed else 0


def cmd_diff(args):
    from .read import load_valid
    try:
        root = bundle(args.bundle)
        lines, warnings = compare(load_valid(root)[0], load_valid(root, args.future)[0])
    except ValueError as e:
        return errors_out(e)
    print("\n".join(lines + [f"warning: {w}" for w in warnings]) or "no differences")
    return 0


def cmd_read(args):
    from .read import read
    try:
        print(read(bundle(args.bundle), args.future), end="")
    except ValueError as e:
        return errors_out(e)
    return 0


def cmd_search(args):
    from .read import load_valid, search
    try:
        doc, files = load_valid(bundle(args.bundle), args.future)
    except ValueError as e:
        return errors_out(e)
    hits = search(doc, files, args.words)
    print("\n".join(f"{i}\t{t}\t{name}\t{f}" for i, t, name, f in hits[:args.limit]) or "no matches")
    return 0


def cmd_context(args):
    from .read import context, load_valid, search
    try:
        doc, files = load_valid(bundle(args.bundle), args.future)
    except ValueError as e:
        return errors_out(e)
    ids = [w for w in args.about if w in doc["elements"]]
    words = [w for w in args.about if w not in doc["elements"]]
    if words:
        hits = search(doc, files, words)
        if not hits:
            return errors_out(f"nothing matches {' '.join(words)}; try `ontokit search` with fewer words")
        ids += [i for i, *_ in hits[:3] if i not in ids]
    print(context(doc, files, ids, args.depth), end="")
    return 0


def cmd_view(args):
    from .viewer import serve
    try:
        root = bundle(args.bundle)
    except ValueError as e:
        return errors_out(e)
    return serve(root, args.port, not args.no_browser, args.future)


def cmd_review(args):
    from .viewer import serve
    try:
        root = bundle(args.bundle)
        if args.owner:
            from .read import load_valid
            roles = [i for i, e in load_valid(root)[0]["elements"].items() if e["type"] == "role"]
            if args.owner not in roles:
                raise ValueError(f"no role '{args.owner}'; this bundle has {', '.join(roles) or 'none'}")
    except ValueError as e:
        return errors_out(e)
    return serve(root, args.port, not args.no_browser, page=f"#review{f'={args.owner}' if args.owner else ''}")


def cmd_migrate(args):
    from .migrate import migrate
    try:
        notes = migrate(args.source, args.target)
    except (ValueError, OSError) as e:
        return errors_out(e)
    print(f"wrote {args.target}" + "".join(f"\n  note: {n}" for n in notes))
    return cmd_validate(argparse.Namespace(paths=[args.target]))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="ontokit", description="Tools for OntoKit bundles: folders of Markdown files that map how a business works.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(required=True)

    def command(name, func, help, bundle_arg=True, future=True):
        p = sub.add_parser(name, help=help)
        if bundle_arg:
            p.add_argument("bundle", help="the bundle's folder, or any file in it")
        if future:
            p.add_argument("--future", help="use this future instead of the current state")
        p.set_defaults(func=func)
        return p

    p = command("validate", cmd_validate, "check bundles and their futures; a folder checks every bundle under it", False, False)
    p.add_argument("paths", nargs="+")
    p = command("diff", cmd_diff, "list what a future changes", future=False)
    p.add_argument("future")
    command("read", cmd_read, "print the bundle as plain-language Markdown, with what each future changes")
    p = command("context", cmd_context, "print what an agent needs about some ids or words, and what is near them")
    p.add_argument("about", nargs="+", help="ids, or words to search for")
    p.add_argument("--depth", type=int, default=1, help="how many links away to list neighbours (default 1)")
    p = command("search", cmd_search, "find concepts and steps by name, synonym or text")
    p.add_argument("words", nargs="+")
    p.add_argument("--limit", type=int, default=20)
    for p in (command("view", cmd_view, "open a local viewer and editor for a bundle"),
              command("review", cmd_review, "open the viewer on the facts people still have to confirm", future=False)):
        p.add_argument("--port", type=int, default=8765)
        p.add_argument("--no-browser", action="store_true", help="don't open a browser tab")
    p.add_argument("--owner", help="only what this role answers for, by its id")
    p = command("migrate", cmd_migrate, "turn OntoKit 1 maps (.onto.yaml) into a new bundle", False, False)
    p.add_argument("source", help="a .onto.yaml file, or a folder of them")
    p.add_argument("target", help="an empty or new folder for the bundle")

    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # a Windows pipe uses the system code page, which can't print every name
        stream.reconfigure(encoding="utf-8")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
