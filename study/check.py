"""Validate one example with a time limit, as the reference or as a tool's output."""

from __future__ import annotations

import re
import signal
from collections.abc import Callable
from typing import Any

from jsonschema.exceptions import UnknownType
from referencing.exceptions import Unresolvable

from oasbench.validation import DocumentValidator

SECONDS = 1


def _timeout(signum: int, frame: object) -> None:
    raise TimeoutError


def accepts(validator: DocumentValidator, target: str, instance: Any) -> bool | None:
    """Whether the schema at ``target`` accepts ``instance``; None if it cannot be evaluated.

    A pattern with catastrophic backtracking can stall re for minutes, ECMA-262 regex features
    such as \\p{L} do not compile in Python, and a malformed schema cannot be applied; all count as
    not evaluated. Must run in a process's main thread (it uses SIGALRM).
    """
    return _limited(lambda: validator.accepts(target, instance))


def accepts_at(validator: DocumentValidator, uri: str, at: str, instance: Any) -> bool | None:
    """As ``accepts``, for the schema at pointer ``at`` in the file ``uri``."""
    return _limited(lambda: validator.accepts_at(uri, at, instance))


def _limited(check: Callable[[], bool]) -> bool | None:
    signal.signal(signal.SIGALRM, _timeout)
    signal.alarm(SECONDS)
    try:
        return check()
    except (Unresolvable, LookupError, RecursionError, re.error, TimeoutError):
        return None
    except (UnknownType, TypeError, AttributeError):
        # The schema is not a valid Schema Object (``type: double``, ``items: string``), so the
        # validator cannot apply it.
        return None
    finally:
        signal.alarm(0)
