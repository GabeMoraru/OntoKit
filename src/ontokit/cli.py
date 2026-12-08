"""Command line: ontokit validate | diff | read | view."""
import argparse
import glob
import os
import sys

from . import __version__
from .core import check, compare, load, shared, validate


def expand(patterns):
    """Expand folders and glob patterns here, since PowerShell and cmd pass patterns through as typed."""
    found = lambda p: (sorted(glob.glob(os.path.join(glob.escape(p), "**", "*.onto.yaml"), recursive=True)) if os.path.isdir(p)
                       else [p] if os.path.exists(p) else sorted(glob.glob(p, recursive=True)))
    return [p for pattern in patterns for p in (found(pattern) or [pattern])]


def cmd_validate(args):
    failed, docs = False, {}
    for path in expand(args.files):
        try:
            if os.path.isdir(path):
                raise ValueError("no .onto.yaml files in this folder")
            errors, warnings, lines = validate(path)
        except Exception as e:  # unreadable file or broken YAML
            errors, warnings, lines = [str(e)], [], []
        failed |= bool(errors)
        if not errors:
            docs[path] = load(path)
        print(f"{path}: {'FAIL' if errors else 'ok'}")
        for line in errors:
            print(f"  error: {line}")
        for line in lines:
            print(f"  {line}")
        for line in warnings:
            print(f"  warning: {line}")
    if len(docs) > 1:  # sibling files: an id they share must mean the same thing
        errors, warnings = shared(docs)
        failed |= bool(errors)
        print(f"shared ids: {'FAIL' if errors else 'ok'}")
        for line in [f"  error: {e}" for e in errors] + [f"  warning: {w}" for w in warnings]:
            print(line)
    return 1 if failed else 0


def cmd_diff(args):
    docs, errors = [], []
    for path in (args.current, args.future):
        try:
            docs.append(load(path))
            errors += [f"{path}: {e}" for e in check(docs[-1])]
        except Exception as e:  # missing file or broken YAML
            errors.append(f"{path}: {e}")
    if errors:
        print("\n".join(f"error: {e}" for e in errors))
        return 1
    lines, warnings = compare(*docs)
    print("\n".join(lines + [f"warning: {w}" for w in warnings]) or "no differences")
    return 0


def cmd_read(args):
    from .read import read
    try:
        print(read(args.target), end="")
    except Exception as e:  # invalid file, broken YAML or nothing to read
        print("\n".join(f"error: {line}" for line in str(e).splitlines()), file=sys.stderr)
        return 1
    return 0


def cmd_view(args):
    from .viewer import serve
    return serve(args.file, args.port, not args.no_browser, args.state)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="ontokit", description="Tools for .onto.yaml process maps.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(required=True)

    p = sub.add_parser("validate", help="check files; future files are compared with their based_on file, "
                                        "and ids that files of the same state share must match")
    p.add_argument("files", nargs="+")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("diff", help="compare a current file with a future file")
    p.add_argument("current")
    p.add_argument("future")
    p.set_defaults(func=cmd_diff)

    p = sub.add_parser("read", help="print a plain-language read-out of a file or folder as Markdown")
    p.add_argument("target")
    p.set_defaults(func=cmd_read)

    p = sub.add_parser("view", help="open a local viewer and editor for a file, or for every map in a folder")
    p.add_argument("file")
    p.add_argument("--state", default="current", help="for a folder: which state's maps to show combined first")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--no-browser", action="store_true", help="don't open a browser tab")
    p.set_defaults(func=cmd_view)

    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # a Windows pipe uses the system code page, which can't print every name
        stream.reconfigure(encoding="utf-8")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
