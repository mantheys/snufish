"""The public interface of docs/api.md and roadmap-1.0 item 3 against a committed snapshot
(tests/snapshots/public_api.json): the command line (every subcommand, option and default), the public Python names
and their signatures, the Setup fields and defaults, and the calculator's share-link keys, preset names and
result-template ids. Also the frames `snufish build` writes against usage.md's table.

A failure here means a public name changed. Removing or renaming one is a major change, adding one is minor
(roadmap-1.0 §1). If the change is meant, write the snapshot again and commit it with the change:

    SNUFISH_UPDATE_SNAPSHOTS=1 pytest tests/test_public_api.py
"""

import argparse
import dataclasses
import importlib
import inspect
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("SNUFISH_ROOT", str(ROOT))

from snufish import cli, engine  # noqa: E402

SNAPSHOT = ROOT / "tests" / "snapshots" / "public_api.json"
UPDATE = os.environ.get("SNUFISH_UPDATE_SNAPSHOTS") == "1"
# module -> names beyond its __all__ that are public (docs/api.md: snufish.api adds `inputs` to snufish's names)
MODULES = ["snufish", "snufish.api", "snufish.engine", "snufish.export", "snufish.spec", "snufish.contribution"]
SKIP = {"__version__"}  # public, but it changes with every release


# ------------------------------------------------------------------ what each part of the interface looks like now

def _value(v):
    """A default as the snapshot keeps it: plain JSON where it is one, its repr otherwise."""
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, (list, tuple)) and all(x is None or isinstance(x, (bool, int, float, str)) for x in v):
        return list(v)
    return repr(v)


def _cli():
    """Subcommand -> option -> {default, type, nargs, choices, required, action}."""
    out = {}
    sub = next(a for a in cli._parser()._actions if isinstance(a, argparse._SubParsersAction))
    for name, parser in sorted(sub.choices.items()):
        options = {}
        for a in parser._actions:
            if isinstance(a, argparse._HelpAction):
                continue
            key = ", ".join(a.option_strings) or a.dest
            options[key] = {
                "action": type(a).__name__.removeprefix("_").removesuffix("Action"),
                "default": _value(a.default),
                "type": getattr(a.type, "__name__", None),
                "nargs": a.nargs,
                "choices": list(a.choices) if a.choices is not None else None,
            }
            if a.option_strings:  # a positional's is its nargs (and differs between Python versions for "*")
                options[key]["required"] = a.required
        out[name] = options
    return out


def _annotation(a):
    """An annotation without module paths (pathlib.Path is pathlib._local.Path from Python 3.13 on)."""
    if a is inspect.Parameter.empty:
        return None
    if isinstance(a, type):
        return a.__qualname__
    return re.sub(r"\b(?:\w+\.)+(\w+)", r"\1", a if isinstance(a, str) else inspect.formatannotation(a))


def _signature(obj):
    """Each parameter: [name, kind, default, annotation]; defaults and annotations as text the snapshot can hold."""
    try:
        sig = inspect.signature(obj)
    except (TypeError, ValueError):
        return None
    return [[p.name, p.kind.name, None if p.default is p.empty else _value(p.default), _annotation(p.annotation)]
            for p in sig.parameters.values()]


def _describe(obj):
    if isinstance(obj, type) and issubclass(obj, BaseException):
        return {"kind": "exception", "bases": [b.__name__ for b in obj.__bases__]}
    if dataclasses.is_dataclass(obj):
        return {"kind": "dataclass", "frozen": obj.__dataclass_params__.frozen,
                "fields": [[f.name, _annotation(f.type),
                            None if f.default is dataclasses.MISSING else _value(f.default)]
                           for f in dataclasses.fields(obj)],
                "methods": _methods(obj)}
    if isinstance(obj, type):
        return {"kind": "class", "init": _signature(obj), "methods": _methods(obj)}
    if callable(obj):
        return {"kind": "function", "signature": _signature(obj)}
    return {"kind": "constant", "value": _value(obj)}


def _methods(cls):
    """The class's own public methods and properties (inherited ones are its bases' interface)."""
    out = {}
    for name, member in sorted(vars(cls).items()):
        if name.startswith("_"):
            continue
        if isinstance(member, property):
            out[name] = "property"
        elif isinstance(member, (staticmethod, classmethod)):
            out[name] = _signature(member.__func__)
        elif inspect.isfunction(member):
            out[name] = _signature(member)
    return out


def _python():
    out = {}
    for module in MODULES:
        mod = importlib.import_module(module)
        out[module] = {name: _describe(getattr(mod, name)) for name in sorted(mod.__all__) if name not in SKIP}
    out["snufish.api"]["inputs"] = _describe(importlib.import_module("snufish.api").inputs)
    return out


def _web():
    """The share-link keys, preset names and template ids, from web/share.js (by node)."""
    script = ("import('./web/share.js').then((m) => console.log(JSON.stringify({keys: m.KEYS, radios: m.RADIOS, "
              "flags: m.FLAGS, presets: Object.keys(m.PRESETS), templates: m.TEMPLATE_IDS})))")
    done = subprocess.run(["node", "--input-type=module", "-e", script], cwd=ROOT, capture_output=True, text=True,
                          check=True)
    return json.loads(done.stdout)


# ------------------------------------------------------------------ the snapshot

def _snapshot():
    return json.loads(SNAPSHOT.read_text()) if SNAPSHOT.exists() else {}


def _compare(section, now):
    """`now` against the snapshot's section; with SNUFISH_UPDATE_SNAPSHOTS=1, write it instead."""
    snap = _snapshot()
    now = json.loads(json.dumps(now))  # tuples as lists, as the snapshot holds them
    if UPDATE:
        snap[section] = now
        SNAPSHOT.parent.mkdir(exist_ok=True)
        SNAPSHOT.write_text(json.dumps(snap, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
        return
    assert section in snap, f"no {section!r} in {SNAPSHOT.name}: run with SNUFISH_UPDATE_SNAPSHOTS=1"
    then = snap[section]
    if now == then:
        return
    lines = []
    for path, a, b in _differences(then, now):
        lines.append(f"  {path}: {'(absent)' if a is _ABSENT else json.dumps(a)} -> "
                     f"{'(absent)' if b is _ABSENT else json.dumps(b)}")
    pytest.fail(f"the public {section} interface changed (snapshot -> now):\n" + "\n".join(lines[:40])
                + "\nIf meant: SNUFISH_UPDATE_SNAPSHOTS=1 pytest tests/test_public_api.py, and note it in the release notes.")


_ABSENT = object()


def _differences(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            yield from _differences(a.get(k, _ABSENT), b.get(k, _ABSENT), f"{path}.{k}" if path else k)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b) and a != b:
        for i, (x, y) in enumerate(zip(a, b)):
            yield from _differences(x, y, f"{path}[{i}]")
    elif a != b:
        yield path, a, b


def test_command_line():
    _compare("cli", _cli())


def test_python_names_and_signatures():
    _compare("python", _python())


def test_setup_fields_and_defaults():
    """The engine's Setup: every field and its default (in the snapshot through snufish.engine, checked here by name
    so that a failure says so)."""
    fields = {f.name: _value(f.default) for f in dataclasses.fields(engine.Setup)}
    snap = _snapshot().get("python", {}).get("snufish.engine", {}).get("Setup")
    if UPDATE or snap is None:
        pytest.skip("no snapshot yet")
    assert fields == {name: default for name, _, default in snap["fields"]}


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_share_links():
    _compare("web", _web())


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_page_preset_menu_matches_share_js():
    """The preset menu of rates.html lists exactly the presets of share.js (and the "custom" placeholder)."""
    page = (ROOT / "web" / "rates.html").read_text()
    menu = page.split('<select id="preset">', 1)[1].split("</select>", 1)[0]
    listed = set(re.findall(r'<option value="([^"]+)"', menu)) - {"custom"}
    assert listed == set(_web()["presets"])


# ------------------------------------------------------------------ the frames against usage.md

def _usage_frames():
    page = (ROOT / "docs" / "usage.md").read_text()
    table = page.split("## Output frames", 1)[1].split("\n## ", 1)[0]
    rows = {}
    for line in table.splitlines():
        m = re.match(r"\| `(\w+)` \| (.+) \|$", line.strip())
        if m:
            rows[m.group(1)] = [c.strip() for c in m.group(2).split(",")]
    return rows


DATA = ROOT / "build" / "data"


@pytest.mark.skipif(not (DATA / "B2_Fluxes.parquet").exists(), reason="needs build/data (snufish build)")
def test_build_frames_match_usage():
    """Every frame in build/data is in usage.md's table with exactly its columns, in order."""
    import pyarrow.parquet as pq

    rows = _usage_frames()
    for path in sorted(DATA.glob("*.parquet")):
        name = path.stem
        assert name in rows, f"{name} is written to build/data but missing from docs/usage.md"
        assert pq.read_schema(path).names == rows[name], f"{name}: columns differ from docs/usage.md"
