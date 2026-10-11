"""Adapter for openapi-generator, from its PyPI distribution (bundles the jar; needs Java 11+).

resolve: the ``openapi`` generator, which writes the description as openapi-generator parsed it.
codegen: the ``python`` generator; each instance is loaded with the generated model's ``from_dict``.
"""

from __future__ import annotations

import enum
import importlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import openapi_generator_cli

from oas_conformance.adapters import serve

JAR = Path(openapi_generator_cli.__file__).with_name("openapi-generator.jar")
PACKAGE = "oac_client"


def generate(generator: str, entry: str, output: Path, *options: str) -> None:
    command = ["java", "-jar", str(JAR), "generate", "-g", generator, "-i", entry, "-o", str(output)]
    done = subprocess.run(
        [*command, "--skip-validate-spec", *options], capture_output=True, text=True, check=False
    )
    if done.returncode:
        problems = [
            line
            for line in (done.stdout + done.stderr).splitlines()
            if "Exception" in line or "ERROR" in line
        ]
        raise RuntimeError(problems[0] if problems else f"openapi-generator exited with {done.returncode}")


def resolve(request: dict[str, Any]) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        generate("openapi", request["entry"], Path(tmp))
        return {"document": json.loads((Path(tmp) / "openapi.json").read_text(encoding="utf-8"))}


def codegen(request: dict[str, Any]) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        generate(
            "python",
            request["entry"],
            Path(tmp),
            "--additional-properties",
            f"packageName={PACKAGE}",
            "--global-property",
            "models,supportingFiles,modelDocs=false,modelTests=false",
        )
        sys.path.insert(0, tmp)
        models = importlib.import_module(f"{PACKAGE}.models")
        classes = {
            _key(name): getattr(models, name)
            for name in dir(models)
            if isinstance(getattr(models, name), type)
        }
        return {
            "results": [
                [
                    load(classes.get(_key(probe["model"])), probe["model"], instance)
                    for instance in probe["instances"]
                ]
                for probe in request["probes"]
            ]
        }


def _key(name: str) -> str:
    """Schema names become class names (capital_balance -> CapitalBalance); compare them loosely."""
    return re.sub(r"[^a-z0-9]", "", name.lower())


def load(model: Any, name: str, instance: Any) -> str | None:
    """None if the generated ``model`` loads ``instance``, else why it did not."""
    if model is None:
        return f"no model named {name} was generated"
    try:
        if issubclass(model, enum.Enum):
            model(instance)  # enum schemas become Enum classes, built from the value
        else:
            model.from_dict(instance)
    except Exception as exc:  # the generated code's own validation error is the finding
        first_line = (str(exc).strip().splitlines() or [""])[0]
        return f"{type(exc).__name__}: {first_line}"[:200]
    return None


if __name__ == "__main__":
    serve(lambda request: {"resolve": resolve, "codegen": codegen}[request["kind"]](request))
