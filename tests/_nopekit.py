# SPDX-License-Identifier: Apache-2.0
"""The pinned nopekit, put on the import path for this repository's tests.

Eddy's tests build real nopekit projects and push them, so they use nopekit's
own test helpers (``_env``: the one environment every child process runs in;
``_projects``: a bracket copy) and its spine, both from the submodule
``vendor/nopekit`` at the commit this repository pins, and this repository's
own ``src`` (`eddylint`, the validator). Every test module here imports this
one first.

Run:  python3 -m unittest discover -s tests       (from the repository's root)
"""
import os
import sys

#: This repository's root, and the pinned nopekit inside it.
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOPEKIT = os.path.join(REPO, "vendor", "nopekit")

if not os.path.isfile(os.path.join(NOPEKIT, "src", "nopekit", "__init__.py")):
    # What slipped through on the first plain clone: every test died on
    # `import _env` with no word about the submodule.
    raise SystemExit("vendor/nopekit is empty; run `git submodule update --init` "
                     "in this checkout")

for _entry in (os.path.join(NOPEKIT, "tests"), os.path.join(NOPEKIT, "src"),
               os.path.join(REPO, "src")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)
