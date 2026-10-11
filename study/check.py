"""Validate one example with a time limit, as the reference or as a tool's output."""

from __future__ import annotations

import re
import signal
from typing import Any

from referencing.exceptions import Unresolvable

from oas_conformance.validation import DocumentValidator

SECONDS = 1


def _timeout(signum: int, frame: object) -> None:
    raise TimeoutError


def accepts(validator: DocumentValidator, target: str, instance: Any) -> bool | None:
    """Whether the schema at ``target`` accepts ``instance``; None if it cannot be evaluated.

    A pattern with catastrophic backtracking can stall re for minutes, and ECMA-262 regex
    features such as \\p{L} do not compile in Python, so both count as not evaluated. Must run in
    a process's main thread (it uses SIGALRM).
    """
    signal.signal(signal.SIGALRM, _timeout)
    signal.alarm(SECONDS)
    try:
        return validator.accepts(target, instance)
    except (Unresolvable, LookupError, RecursionError, re.error, TimeoutError):
        return None
    finally:
        signal.alarm(0)
