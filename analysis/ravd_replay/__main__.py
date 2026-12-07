"""Unified CLI for exploratory replay analysis and job generation (S1–S4, E1–E4).

Subcommands:
    python -m analysis.ravd_replay s4          ...
    python -m analysis.ravd_replay step0       ...
    python -m analysis.ravd_replay jobs-a      ...
    python -m analysis.ravd_replay check-reuse ...
    python -m analysis.ravd_replay eval-a      ...
    python -m analysis.ravd_replay jobs-c      ...
    python -m analysis.ravd_replay eval-c      ...
    python -m analysis.ravd_replay audit-c     ...
"""
from __future__ import annotations

import sys

from . import audit_c, eval_a, eval_c, jobs_a, jobs_c, s4_targets, step0

_COMMANDS = {
    "s4": s4_targets.main,
    "step0": step0.main,
    "jobs-a": jobs_a.main,
    "check-reuse": lambda argv: jobs_a.main(["check-reuse", *argv]),
    "eval-a": eval_a.main,
    "jobs-c": jobs_c.main,
    "eval-c": eval_c.main,
    "audit-c": audit_c.main,
}


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        names = ", ".join(_COMMANDS)
        print(f"usage: python -m analysis.ravd_replay <{names}> [args...]")
        return 0 if argv else 2
    cmd, rest = argv[0], argv[1:]
    handler = _COMMANDS.get(cmd)
    if handler is None:
        sys.stderr.write(f"unknown subcommand {cmd!r}; expected one of: {', '.join(_COMMANDS)}\n")
        return 2
    return int(handler(rest) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
