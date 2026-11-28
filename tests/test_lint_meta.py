# SPDX-License-Identifier: Apache-2.0
"""What the validator must never do, held by reading its source.

While the validator was nopekit's (``src/nopekit/receive.py``), nopekit's own
meta-tests held it to the spine's rules: standard library only
(`test_meta`), no wall clock (`NoWallClockBelowTheEdge`), no git but through
`vcs` (`NoGitOutsideVcs`), and the round record reached from one function
(`test_round`). On this branch the validator is Eddy's (``src/eddylint/``),
where none of those tests look, so the rules would have left with the move.
This file is where they are held now, with nopekit's own scanners where it
has them.

Why each matters here: a validator that read the clock could refuse on
Tuesday what it accepted on Monday; one that started git itself would run
outside `vcs`'s clean environment, inside a hook, on a repository anyone
pushed to; one that read the environment would answer for the wrong object
store; one that imported a third-party module would make a push's fate
depend on what is installed in the image; and one that read the round record
anywhere but in the function that holds a pushed tree's state file would be
a reader of that record for truth.

Each scanner has a planted break beside it: a scanner that cannot be shown
to fire is a logger.

Run:  python3 -m unittest discover -s tests
"""
from __future__ import annotations

import ast
import os
import sys
import unittest

import _nopekit  # first: it puts the pinned nopekit's helpers and spine, and src/, on the path
import test_meta as nopekit_meta   # nopekit's scanners: _clock_findings, _git_findings

LINT_DIR = os.path.join(_nopekit.REPO, "src", "eddylint")
#: The validator, which the rules below bind. `cli.py` is the edge: it may read
#: `sys.stdin` and `sys.argv`, and is held to the import rule only.
VALIDATOR = os.path.join(LINT_DIR, "receive.py")
MODULES = ("__init__.py", "receive.py", "cli.py")
#: What `eddylint` may import beyond the standard library: nopekit's spine,
#: from the pinned commit, and itself.
ALLOWED_TOP = frozenset({"nopekit", "eddylint"})
#: The round record's accessors (`rounds.read`, `.state`, `.write`,
#: `.path_of`), and the one function that may reach them: it holds a pushed
#: tree's state file to that tree, the question nopekit's `status` asks, never
#: a status.
ROUND_ACCESS = frozenset({"read", "state", "write", "path_of"})
ROUND_HOLDER = "state_file_problems"


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def import_findings(source: str, filename: str = "<planted>") -> list[str]:
    """Every import in ``source``, function-local ones included, whose top
    module is neither the standard library's nor in `ALLOWED_TOP`."""
    findings: list[str] = []
    for node in ast.walk(ast.parse(source, filename)):
        if isinstance(node, ast.Import):
            tops = [alias.name.split(".", 1)[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            tops = [] if node.level else [(node.module or "").split(".", 1)[0]]
        else:
            continue
        for top in tops:
            if top not in sys.stdlib_module_names and top not in ALLOWED_TOP:
                findings.append(f"{filename}:{node.lineno}: imports {top}")
    return sorted(set(findings))


def process_findings(source: str, filename: str = "<planted>") -> list[str]:
    """Every way ``source`` could start a process or read the environment:
    an import of `subprocess`, `multiprocessing` or `pty`, and any use of
    `os.system`, `os.popen`, an `os.exec*`/`os.spawn*`, `os.fork`,
    `os.environ` or `os.getenv`."""
    findings: list[str] = []
    for node in ast.walk(ast.parse(source, filename)):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = ([alias.name for alias in node.names] if isinstance(node, ast.Import)
                     else [node.module or ""])
            for name in names:
                if name.split(".", 1)[0] in ("subprocess", "multiprocessing", "pty"):
                    findings.append(f"{filename}:{node.lineno}: imports {name}")
        elif (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
              and node.value.id == "os"):
            attr = node.attr
            if (attr in ("system", "popen", "fork", "environ", "getenv", "putenv")
                    or attr.startswith(("exec", "spawn"))):
                findings.append(f"{filename}:{node.lineno}: os.{attr}")
    return sorted(set(findings))


def round_findings(source: str, filename: str = "<planted>") -> list[str]:
    """Every reach for the round record (`rounds.<accessor>`) outside
    `ROUND_HOLDER`, and every ``from nopekit.rounds import`` (a name taken out
    of the module is a reach this scan would not see)."""
    tree = ast.parse(source, filename)
    findings: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").endswith("rounds"):
            findings.append(f"{filename}:{node.lineno}: imports names from rounds")

    def walk(node: ast.AST, func: str) -> None:
        for child in ast.iter_child_nodes(node):
            inside = child.name if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                else func
            if (isinstance(child, ast.Attribute) and isinstance(child.value, ast.Name)
                    and child.value.id == "rounds" and child.attr in ROUND_ACCESS
                    and func != ROUND_HOLDER):
                findings.append(f"{filename}:{child.lineno}: {func} reaches rounds.{child.attr}")
            walk(child, inside)

    walk(tree, "<module>")
    return sorted(set(findings))


class TheValidatorKeepsTheSpinesRules(unittest.TestCase):
    def test_it_imports_the_standard_library_and_nopekit_only(self):
        findings: list[str] = []
        for name in MODULES:
            path = os.path.join(LINT_DIR, name)
            self.assertTrue(os.path.isfile(path), f"{path} is missing")
            findings += import_findings(_read(path), os.path.relpath(path, _nopekit.REPO))
        self.assertEqual(findings, [], "eddylint imports the standard library and nopekit's "
                                       "spine, and nothing an image would have to install")

    def test_it_reads_no_clock(self):
        findings = nopekit_meta._clock_findings(_read(VALIDATOR), "src/eddylint/receive.py")
        self.assertEqual(findings, [], "the validator's answer must be the tree's own")

    def test_it_starts_no_process_and_reads_no_environment(self):
        source = _read(VALIDATOR)
        findings = (nopekit_meta._git_findings(source, "src/eddylint/receive.py")
                    + process_findings(source, "src/eddylint/receive.py"))
        self.assertEqual(findings, [], "every question the validator asks git is a vcs call, "
                                       "and the hook script hands the environment in as flags")

    def test_only_one_function_reaches_the_round_record(self):
        source = _read(VALIDATOR)
        self.assertIn(f"def {ROUND_HOLDER}(", source,
                      f"{ROUND_HOLDER} is gone: this rule has nothing to hold")
        self.assertEqual(round_findings(source, "src/eddylint/receive.py"), [])

    def test_planted_breaks_are_caught(self):
        """The positive controls: each scanner fires on a source that breaks its
        rule, so an empty result above is a clean validator, not a blind scanner."""
        planted = {
            "a third-party import": (import_findings, "import requests\n"),
            "a function-local third-party import": (
                import_findings, "def f():\n    from numpy import array\n    return array\n"),
            "a clock read": (nopekit_meta._clock_findings, "import time\nnow = time.time()\n"),
            "a git process": (nopekit_meta._git_findings,
                              "import subprocess\nsubprocess.run(['git', 'log'])\n"),
            "a subprocess import": (process_findings, "import subprocess\n"),
            "an environment read": (process_findings, "import os\nd = os.environ.get('GIT_DIR')\n"),
            "a shell": (process_findings, "import os\nos.system('true')\n"),
            "a reach for the round record": (
                round_findings, "from nopekit import rounds\ndef walk(root):\n"
                                "    return rounds.read(root)\n"),
            "a name taken out of rounds": (round_findings, "from nopekit.rounds import read\n"),
        }
        for what, (scanner, source) in planted.items():
            with self.subTest(planted=what):
                self.assertTrue(scanner(source), f"the scanner missed {what}")
        allowed = ("from nopekit import rounds\nSTATE_REL = rounds.ROUND_REL\n"
                   f"def {ROUND_HOLDER}(root):\n    return rounds.read(root)\n")
        self.assertEqual(round_findings(allowed), [])
        self.assertEqual(import_findings("import json\nfrom nopekit import vcs\n"
                                         "from . import receive\n"), [])


if __name__ == "__main__":
    unittest.main()
