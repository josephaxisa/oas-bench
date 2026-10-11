"""Check that every quoted citation appears in the specification text.

The OpenAPI Initiative publishes each version as Markdown in its GitHub repository. Quotes are
compared with that text after Markdown links are reduced to their text, inline markup is removed
and whitespace is collapsed.
"""

from __future__ import annotations

import re
import urllib.request
from collections.abc import Iterable, Iterator
from pathlib import Path

from oas_conformance.cases import Case

SOURCE = "https://raw.githubusercontent.com/OAI/OpenAPI-Specification/main/versions/{version}.md"

_ANCHOR = re.compile(r"<a name=\"[^\"]*\"></a>")
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_EMPHASIS = re.compile(r"(?<![\w*])[*_]{1,2}(\S(?:.*?\S)?)[*_]{1,2}(?![\w*])")


def normalize(text: str) -> str:
    text = _LINK.sub(r"\1", _ANCHOR.sub("", text)).replace("`", "")
    text = _EMPHASIS.sub(r"\1", text)
    return " ".join(text.split())


def specification(version: str, cache: Path) -> str:
    """The normalized Markdown of one version, downloaded once into ``cache``."""
    path = cache / f"{version}.md"
    if not path.is_file():
        cache.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(SOURCE.format(version=version), timeout=60) as response:
            path.write_bytes(response.read())
    return normalize(path.read_text(encoding="utf-8"))


def missing_quotes(cases: Iterable[Case], cache: Path) -> Iterator[str]:
    texts: dict[str, str] = {}
    for case in cases:
        text = texts.setdefault(case.oas, specification(case.oas, cache))
        for citation in case.citations:
            if normalize(citation.quote) not in text:
                yield f"{case.id}: not found in OAS {case.oas}: {citation.quote!r}"
