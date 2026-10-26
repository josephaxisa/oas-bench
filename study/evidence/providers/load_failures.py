"""Regenerate a client and print the full error for each failed component example."""

import importlib
import sys
import tempfile
from pathlib import Path

from oasbench.adapters.openapi_generator import PACKAGE, _key, generate
from study.codegen import probes
from study.document import load

root, rid, oas = sys.argv[1], sys.argv[2], sys.argv[3]
path = f"{root}/{rid}/openapi.yaml"
requested = probes(load(path), oas)
with tempfile.TemporaryDirectory() as tmp:
    generate(
        "python",
        path,
        Path(tmp),
        "--additional-properties",
        f"packageName={PACKAGE}",
        "--global-property",
        "models,supportingFiles,modelDocs=false,modelTests=false",
    )
    sys.path.insert(0, tmp)
    models = importlib.import_module(f"{PACKAGE}.models")
    classes = {_key(n): getattr(models, n) for n in dir(models) if isinstance(getattr(models, n), type)}
    for probe in requested:
        for instance in probe["instances"]:
            try:
                classes[_key(probe["model"])].from_dict(instance)
            except Exception as exc:
                print("==", probe["model"], str(exc).replace("\n", " | ")[:500])
