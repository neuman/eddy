# SPDX-License-Identifier: Apache-2.0
"""eddylint.cli — `eddy validate`, the command over `receive.validate_push`.

Two callers, one path: ``server/pre-receive`` (``validate <repo> --stdin``,
inside the hook, with the quarantine handed over as flags) and the server's
keeper (``python3 server/eddy.py validate <repo> <ref> <old> <new>``, which
hands its arguments here). On this branch the nopekit plugin has no copy of
this command: an agent learns what a push is told from the push.

Moved from nopekit's ``cli.cmd_validate`` (branch ``eddy-m0``, commit
9632a9b) with its behaviour kept line for line, because
``tests/test_receive.py`` holds every line it prints. What did not come with
it: ``-C`` (it was inherited from nopekit's common flags and ignored: the
repository is the positional) and the index rebuild nopekit runs after a
command (a bare repository has no index, and ``validate`` was exempt).

Exit codes, as nopekit's command had them:

    0   accepted (with notes or without)
    1   refused: a rule refuses the push
    2   could not validate: git did not answer (E07), a malformed line or
        argument, no such repository — the hook declines on 1 and 2 alike

It reads no ``GIT_*`` variable: ``--objects``/``--alternates`` build the
``vcs.ObjectDirs`` the hook script read from its environment.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

from nopekit import vcs
from nopekit.util import NopekitError, printable

from . import receive


def _say(text: str = "") -> None:
    """One line to stdout, flushed: inside a hook each line reaches the pusher
    as git relays it, not when the process ends."""
    print(text, flush=True)


def _dump(obj: Any) -> None:
    """One JSON document to stdout: sorted keys, indent 2 (nopekit's ``--json``)."""
    print(json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False, default=str),
          flush=True)


def _validate_label(ref: str) -> str:
    """``cand/<name>``, ``draft/<name>``, ``main`` — the ref as the summary line
    names it; a ref outside the layout keeps its full name."""
    kind, name = receive.classify_ref(ref)
    return f"{kind}/{name}" if kind in ("cand", "draft") else name


def cmd_validate(args: argparse.Namespace) -> int:
    """`eddy validate REPO (REF OLD NEW | --stdin)`: what the pre-receive hook
    says of a push (``docs/EDDY_CONTRACT.md``).

    `receive.validate_push` returns the report and this handler prints it — one
    line per refusal and per note (`receive.format_line`), then a summary per
    ref. ``new`` may be ``HEAD`` and ``old`` may be ``0``. Under ``--stdin``
    (the hook's form) the ``accepted:`` line is withheld, so no line a hostile
    tree could forge — a path holding ``accepted:`` — imitates it; every other
    line passes through ``util.printable``.
    """
    repo = os.path.abspath(args.repo)
    if not os.path.isdir(repo):
        raise NopekitError(f"{args.repo}: no such directory")
    updates: list[tuple[str, str, str]] = []
    if args.stdin:
        if args.ref or args.old or args.new:
            raise NopekitError("--stdin reads the push's lines from stdin; give no REF OLD NEW")
        for line in sys.stdin.read().splitlines():
            words = line.split()
            if not words:
                continue
            if len(words) != 3:
                raise NopekitError(f"not a pre-receive line: {printable(line)!r} (expected "
                                   f"<old> <new> <ref>)")
            updates.append((words[0], words[1], words[2]))
    else:
        if not (args.ref and args.old and args.new):
            raise NopekitError("validate takes REPO REF OLD NEW, or REPO --stdin")
        new = args.new
        if new == "HEAD":
            head = vcs.git_head(repo)
            if head is None:
                raise NopekitError(f"{args.repo}: HEAD names no commit")
            new = head
        old = "0" * len(new) if args.old == "0" else args.old
        updates.append((old, new, args.ref))
    objects = vcs.ObjectDirs(args.objects, args.alternates or "") if args.objects else None
    report = receive.validate_push(repo, updates, objects=objects, pusher=args.by or "")

    if args.json:
        _dump({"refs": [{"ref": found.ref, "old": found.old, "new": found.new,
                         "refusals": [item._asdict() for item in found.refusals],
                         "notes": [item._asdict() for item in found.notes],
                         "commits": [{"sha": c.sha, "kind": c.kind, "name": c.name}
                                     for c in found.commits],
                         "spec_tree": found.spec_tree, "accepted_spec": found.accepted_spec}
                        for found in report.refs],
               "unanswered": report.unanswered, "pusher": report.pusher,
               "ok": report.accepted})
        return 2 if report.unanswered else (0 if report.accepted else 1)
    for found in report.refs:
        for item in found.refusals:
            _say(receive.format_line(item))
        for item in found.notes:
            _say(receive.format_line(item))
        label = printable(_validate_label(found.ref))
        if found.refusals:
            _say(f"refused: {len(found.refusals)} problem(s) on {label}; nothing landed — a "
                 f"pre-receive hook refuses the whole push")
        elif not args.stdin:
            if receive.is_zero(found.new):
                _say(f"accepted: {label} deleted")
            else:
                waiting = ""
                if found.accepted_spec is False and found.spec_tree:
                    waiting = (f", awaiting acceptance of its gates "
                               f"(spec {found.spec_tree[:12]})")
                _say(f"accepted: {label} at {found.new[:12]}{waiting}")
    if report.unanswered:
        _say(report.unanswered)
        return 2
    return 0 if report.accepted else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="eddy", description="Eddy's push validator: what the pre-receive hook says of a push.")
    sub = parser.add_subparsers(dest="command")
    p = sub.add_parser("validate",
                       help="validate a push the way the pre-receive hook does: refs, "
                            "trailers, trees, the state file, the object scan; executes "
                            "nothing, writes nothing")
    p.add_argument("repo", help="a bare or non-bare repository")
    p.add_argument("ref", nargs="?", help="the full ref, refs/heads/cand/<name>")
    p.add_argument("old", nargs="?", help="the ref's tip before the push, or 0 for a new ref")
    p.add_argument("new", nargs="?", help="the commit pushed, or HEAD")
    p.add_argument("--stdin", action="store_true",
                   help="read pre-receive's \"<old> <new> <ref>\" lines from stdin (the hook's "
                        "form; the accepted: line is withheld)")
    p.add_argument("--objects", metavar="DIR",
                   help="GIT_OBJECT_DIRECTORY as the hook received it: the quarantine")
    p.add_argument("--alternates", default="", metavar="DIRS",
                   help="GIT_ALTERNATE_OBJECT_DIRECTORIES as the hook received it")
    p.add_argument("--by", default="", metavar="LOGIN",
                   help="the signed-in pusher (NOPE_PUSHER); recorded, judged by no rule yet")
    p.add_argument("--json", action="store_true",
                   help="machine-readable output; nothing else goes to stdout")
    p.set_defaults(func=cmd_validate)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Parse, run, and turn exceptions into exit codes. `NopekitError` is the
    caller's problem and prints as one sentence; anything else keeps its
    traceback here — and, inside the hook, is caught by ``server/pre-receive``
    and read as a refusal."""
    parser = build_parser()
    try:
        args = parser.parse_args(list(sys.argv[1:] if argv is None else argv))
    except SystemExit as exc:                # --help or a bad flag
        return int(exc.code or 0)
    handler = getattr(args, "func", None)
    if handler is None:
        parser.print_help(sys.stderr)
        return 2
    try:
        return int(handler(args) or 0)
    except NopekitError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except BrokenPipeError:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        return 141
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130
