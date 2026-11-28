# SPDX-License-Identifier: Apache-2.0
"""Eddy's lint: the push validator (`receive`) and its command (`cli`).

On this branch (``lint-in-eddy``) the rules a push is held to live here, in
Eddy's own repository, and nowhere in the nopekit plugin. The validator
still judges a push with nopekit's spine — the strict readers of a tree's
records, round record, verdict cache and trace, and the one git edge — from
the commit pinned as ``vendor/nopekit``: it imports ``nopekit`` and nothing
else outside the standard library (``tests/test_lint_meta.py``).
"""
