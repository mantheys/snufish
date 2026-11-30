"""snufish.rate, snufish.spectrum and snufish.cross_section (snufish.api): the same numbers as the engine calls the command line
and the scripts make, quiet, with real exceptions."""

import dataclasses
import importlib
import importlib.util
import inspect
import json
import math
import os
import re
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("SNUFISH_ROOT", str(ROOT))

import snufish  # noqa: E402
from snufish import api, engine  # noqa: E402
from snufish.export import ExactProbabilities  # noqa: E402
from snufish.reference.xsec import es_above  # noqa: E402

DRIVER = ROOT / "contributions" / "nufast-earth" / "scripts" / "b3_driver"
needs_driver = pytest.mark.skipif(not DRIVER.exists(), reason="NuFast-Earth driver not built")

DAY_CASES = [
    ("es", "water", dict(threshold=3.49)),
    ("cc_nue_o16", "water", {}),
    ("cc_nue_ar40", "argon", dict(xsec_model="ar40_marley1_allowed", nu_threshold=5.0)),
    ("nc_ar40", "argon", dict(nu_threshold=5.0)),
    ("es", "argon", dict(es_model="snowglobes", solar_model="b16_gs98")),
    ("cc_nue_d", "heavy_water", dict(b8_flux="sno_nc")),
    ("cc_nue_ar40", "argon", dict(threshold=5.0, resolution_a=0.3, efficiency=0.9)),
]


@pytest.fixture(scope="module")
def inputs():
    return api.inputs()


@pytest.mark.parametrize("channel, detector, changes", DAY_CASES)
def test_day_rate_is_the_engines(inputs, channel, detector, changes):
    setup = engine.Setup(channel=channel, detector=detector, components=("B8", "hep"), **changes)
    params = engine.parameters(inputs, "juno_2025", {"dm2_21_eV2": 6.1e-5})
    per = engine.component_totals(inputs, ExactProbabilities(), setup, engine.oscillation(params), night=False)
    day, _, ref = engine.combine(per, ["B8", "hep"])
    r = snufish.rate(channel, detector, components=["B8", "hep"], parameter_set="juno_2025",
                     params={"dm2_21_eV2": 6.1e-5}, night=False, **changes)
    assert r.day == day and r.no_oscillation == ref
    assert r.setup == setup and r.params["dm2_21_eV2"] == 6.1e-5
    assert math.isnan(r.night) and math.isnan(r.annual) and math.isnan(r.adn)
    assert sum(v["day"] for v in r.per_component.values()) == pytest.approx(r.day, rel=1e-15)


@pytest.fixture(scope="module")
def phase1():
    spec = importlib.util.spec_from_file_location("dune_phase1_rates", ROOT / "scripts" / "dune_phase1_rates.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@needs_driver
def test_phase1_paper_rates(phase1, inputs):
    """The published DUNE Phase I rates (scripts/dune_phase1_rates.py), through snufish.rate."""
    expected = phase1.rates()
    probabilities = ExactProbabilities(night_mode="solar")
    common = dict(phase1.SETTINGS, parameter_set="nufit60_global", params=phase1.SOLAR, probabilities=probabilities)
    electron = engine.electron_smearing(inputs, "cc_nue_ar40", phase1.levels_model(inputs, phase1.CC_MODEL), 0.0)
    models = {"CC": dict(xsec_model=phase1.CC_MODEL), "NC": dict(xsec_model=phase1.NC_MODEL), "ES": {}}
    for (channel, axis, threshold), periods in expected.items():
        cut = dict(nu_threshold=threshold) if axis == "Enu" else dict(threshold=threshold)
        if axis == "Te" and channel == "CC":
            cut["smearing_table"] = electron
        r = snufish.rate(phase1.CHANNELS[channel], **common, **models[channel], **cut)
        assert (r.day, r.night, r.annual) == (periods["day"], periods["night"], periods["annual"]), (channel, axis)
    # the numbers of the paper (per kt-yr, E_nu > 5 MeV)
    assert round(expected["CC", "Enu", 5.0]["annual"]) == 2416
    assert round(expected["ES", "Enu", 5.0]["annual"]) == 1081
    assert round(expected["NC", "Enu", 5.0]["annual"], 1) == 105.7


@needs_driver
def test_adn_and_annual(inputs):
    r = snufish.rate("es", "water", threshold=3.49, site="Kamioka", night_fraction=0.5)
    assert r.annual == pytest.approx(0.5 * (r.day + r.night), rel=1e-15)
    assert r.adn == pytest.approx(2 * (r.night - r.day) / (r.night + r.day), rel=1e-15)
    assert 0 < r.adn < 0.1


@pytest.mark.parametrize("channel, detector, changes", DAY_CASES)
def test_day_spectrum_is_the_engines(inputs, channel, detector, changes):
    setup = engine.Setup(channel=channel, detector=detector, components=("B8", "hep"), **changes)
    per = engine.component_spectra(inputs, ExactProbabilities(), setup,
                                   engine.oscillation(engine.parameters(inputs, "nufit61_global")), night=False)
    s = snufish.spectrum(channel, detector, components=("B8", "hep"), night=False, **changes)
    assert np.array_equal(s.day, per["B8"]["day"] + per["hep"]["day"])
    assert np.array_equal(s.edges, engine.setup_edges(inputs, setup)[1]) and len(s.day) == len(s.edges) - 1
    assert s.observable == engine.observable(channel)
    assert np.all(np.isnan(s.night)) and np.all(np.isnan(s.annual))
    # the spectrum sums to the rate
    r = snufish.rate(channel, detector, components=("B8", "hep"), night=False, **changes)
    assert s.day.sum() == pytest.approx(r.day, rel=1e-12)


def test_spectrum_object():
    s = snufish.spectrum("es", "water", threshold=3.49, night=False)
    with pytest.raises(ValueError):
        s.day[0] = 1.0  # read-only
    assert np.array_equal(s.per_mev("day"), s.day / np.diff(s.edges))
    assert np.all((s.centres > s.edges[:-1]) & (s.centres < s.edges[1:]))
    assert s.day[s.edges[1:] <= 3.49].sum() == 0.0  # nothing below the threshold
    json.dumps(s.to_dict())


@needs_driver
def test_annual_spectrum_sums_to_the_rate():
    kwargs = dict(components=("B8", "hep"), site="SURF", night_fraction=0.507, nu_threshold=5.0)
    s, r = snufish.spectrum("cc_nue_ar40", "argon", **kwargs), snufish.rate("cc_nue_ar40", "argon", **kwargs)
    for period in ("day", "night", "annual"):
        assert getattr(s, period).sum() == pytest.approx(getattr(r, period), rel=1e-12)


def test_night_without_driver(monkeypatch):
    def missing():
        raise FileNotFoundError("b3_driver not built: cd contributions/nufast-earth/scripts && make")

    monkeypatch.setattr("snufish.scan._nufast_driver", missing)
    with pytest.raises(snufish.NightUnavailableError, match="night=False"):
        snufish.rate("es", "water")
    with pytest.raises(snufish.NightUnavailableError):
        snufish.spectrum("es", "water")


def test_cross_section_is_what_the_rates_use(inputs):
    setup = engine.Setup(channel="cc_nue_ar40", detector="argon", xsec_model="ar40_marley1_allowed")
    energy = inputs.components["B8"][1]
    kernel = engine._kernels(inputs, setup, "B8", engine.setup_edges(inputs, setup)[0])
    assert np.array_equal(snufish.cross_section("cc_nue_ar40", energy, "ar40_marley1_allowed"), kernel)
    assert snufish.cross_section("cc_nue_ar40", 1.0) == 0.0  # below the 40K* threshold


def test_es_cross_section(inputs):
    energy = np.array([1.0, 5.0, 10.0])
    for flavour in ("nue", "numu"):
        tree = snufish.cross_section("es", energy, es_model="tree", flavour=flavour, t_min=3.49)
        assert np.allclose(tree, es_above(energy, flavour, inputs["constants"], 3.49), rtol=1e-12, atol=0)
        bks = snufish.cross_section("es", energy, flavour=flavour)
        assert np.all(np.abs(bks / snufish.cross_section("es", energy, es_model="tree", flavour=flavour) - 1) < 0.05)
    assert np.array_equal(snufish.cross_section("es", energy, flavour="nutau"), snufish.cross_section("es", energy, flavour="numu"))


def test_cross_section_shapes():
    assert np.ndim(snufish.cross_section("nc_ar40", 10.0)) == 0
    assert snufish.cross_section("es", [[5.0, 6.0], [7.0, 8.0]]).shape == (2, 2)


@pytest.mark.parametrize("call, error, match", [
    (lambda: snufish.rate("cc_nue_ar40", "water", night=False), ValueError, "not available in water"),
    (lambda: snufish.rate("es", "water", treshold=3.0, night=False), TypeError, "did you mean threshold"),
    (lambda: snufish.rate("es", "water", solar_model="nope", night=False), ValueError, "solar"),
    (lambda: snufish.cross_section("cc_nue_ar40", 10.0, "nope"), ValueError, "choose one of"),
    (lambda: snufish.cross_section("cc_nope", 10.0), ValueError, "channel"),
    (lambda: snufish.cross_section("es", 10.0, flavour="nux"), ValueError, "flavour"),
    (lambda: snufish.cross_section("es", [0.0, 5.0]), ValueError, "> 0"),
])
def test_errors(call, error, match):
    with pytest.raises(error, match=match):
        call()


def test_quiet(capsys):
    snufish.rate("es", "water", night=False)
    snufish.spectrum("es", "water", night=False)
    snufish.cross_section("es", 10.0)
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == ""


def test_result_object():
    r = snufish.rate("es", "water", threshold=3.49, night=False)
    with pytest.raises(dataclasses.FrozenInstanceError):
        r.day = 0.0
    with pytest.raises(TypeError):
        r.per_component["B8"] = {}
    json.dumps(r.to_dict())
    assert r.unit == "per kt-yr"


def test_keywords_follow_setup():
    """Every Setup field is a keyword of rate and spectrum, and their own keywords do not shadow one (drift test)."""
    assert api.SETUP_FIELDS == tuple(f.name for f in dataclasses.fields(engine.Setup))
    assert inspect.signature(snufish.rate).parameters.keys() == inspect.signature(snufish.spectrum).parameters.keys()
    own = set(inspect.signature(snufish.rate).parameters) - {"channel", "detector", "setup"}
    assert not own & set(api.SETUP_FIELDS)


def test_public_names():
    assert set(snufish.__all__) == {"NightUnavailableError", "Rate", "Spectrum", "__version__", "cross_section",
                                  "rate", "spectrum"}


@pytest.mark.parametrize("module", ["snufish", "snufish.api", "snufish.engine", "snufish.export", "snufish.spec",
                                    "snufish.contribution"])
def test_public_names_exist_and_are_documented(module):
    """Every name in a module's __all__ exists and is on docs/api.md (drift test)."""
    mod = importlib.import_module(module)
    page = (ROOT / "docs" / "api.md").read_text()
    for name in mod.__all__:
        assert hasattr(mod, name), f"{module}.{name}"
        assert f"`{name}`" in page or f".{name}`" in page, f"{module}.{name} is not on docs/api.md"


def _surface_rows():
    """Module -> the backticked names of its row in the "public surface" table of docs/api.md."""
    page = (ROOT / "docs" / "api.md").read_text()
    rows = {}
    for line in page.split("## The public surface", 1)[1].splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 2 and cells[0].startswith("`snufish"):
            rows[cells[0].strip("`")] = set(re.findall(r"`([A-Za-z_][A-Za-z0-9_]*)`", cells[1]))
    return rows


@pytest.mark.parametrize("module", ["snufish", "snufish.api", "snufish.engine", "snufish.export", "snufish.spec",
                                    "snufish.contribution"])
def test_public_surface_table_matches_all(module):
    """The module's row of the public-surface table lists exactly its __all__ (both ways)."""
    rows = _surface_rows()
    listed = rows[module] | (rows["snufish"] - {"__version__"} if module == "snufish.api" else set())
    assert listed == set(importlib.import_module(module).__all__)


def test_docs_examples_run():
    """The >>> examples of docs/api.md give the outputs shown there."""
    import doctest

    result = doctest.testfile(str(ROOT / "docs" / "api.md"), module_relative=False,
                              optionflags=doctest.ELLIPSIS | doctest.NORMALIZE_WHITESPACE)
    assert result.attempted > 0 and result.failed == 0
