"""The Earth-density rows of the error budget (snufish.earth_density, engine.earth_density_sigmas)."""

import os
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("SNUFISH_ROOT", str(ROOT))

from snufish import crust, earth_density, engine  # noqa: E402
from snufish.spec import load_spec  # noqa: E402

DRIVER = ROOT / "contributions" / "nufast-earth" / "scripts" / "b3_driver"
needs_driver = pytest.mark.skipif(not DRIVER.exists(), reason="NuFast-Earth driver not built")
RADIUS = load_spec("B3_earth")["earth"]["radius_km"]


def _rho(regions, r):
    inner = 0.0
    for region in regions:
        if inner <= r < region["outer_radius_km"]:
            return sum(c * (r / RADIUS) ** k for k, c in enumerate(region["coefficients"])) * region["ye"]
        inner = region["outer_radius_km"]
    raise ValueError(r)


def test_config_terms_have_sources():
    for name, term in earth_density.terms("SURF").items():
        assert term["kind"] in ("density", "ye", "moho"), name
        assert term["sigma"] > 0 and term["refs"], name


def test_moho_depth():
    assert earth_density.moho_depth(earth_density.base_regions("prem_full", "SURF"), RADIUS) == pytest.approx(24.4)
    moho = crust.columns()["SURF"]["moho_depth_km"]
    assert earth_density.moho_depth(earth_density.base_regions("prem_crust1", "SURF"), RADIUS) == pytest.approx(moho)
    assert earth_density.base_regions("prem_prob3", "SURF") is None  # constant shells: not varied


def test_scaled_changes_only_its_depths():
    base = earth_density.base_regions("prem_full", "SURF")
    out = earth_density.scaled(base, RADIUS, 10.0, 150.0, density=1.02, ye=0.99)
    for depth in (1, 5, 9.9, 10.1, 30, 100, 149.9, 150.1, 400, 3000, 6000):
        r = RADIUS - depth
        expected = 1.02 * 0.99 if 10 < depth < 150 else 1.0
        assert _rho(out, r) == pytest.approx(expected * _rho(base, r), rel=1e-12), depth
    assert out[-1]["outer_radius_km"] == RADIUS


def test_moho_shift_moves_the_moho_and_stretches_the_crust():
    base = crust.regions("prem_crust1", "SURF")
    deeper = crust.regions("prem_crust1", "SURF", moho_shift_km=4.8)
    assert earth_density.moho_depth(deeper, RADIUS) == pytest.approx(earth_density.moho_depth(base, RADIUS) + 4.8)
    assert [r["coefficients"] for r in deeper[-5:]] == [r["coefficients"] for r in base[-5:]]


def test_no_rows_without_a_regions_solver():
    class Tables:  # like TableProbabilities: no solves_regions
        pass
    setup = engine.Setup(site="SURF", earth_model="prem_crust1")
    assert engine.earth_density_sigmas(None, Tables(), setup, None, "adn", 0.04, True) == []


@needs_driver
def test_budget_rows_are_linear_in_sigma(monkeypatch):
    from snufish.export import ExactProbabilities, collect_inputs
    inputs = engine.Inputs(collect_inputs())
    params = engine.parameters(inputs, "nufit61_global")
    setup = engine.Setup(solar_model="b16_gs98", components=("B8",), detector="argon", site="SURF",
                         earth_model="prem_crust1", channel="cc_nue_ar40", period="annual")
    central = engine.quantity_value("adn", "annual", *engine.combine(
        engine.component_totals(inputs, ExactProbabilities(), setup, engine.oscillation(params)), ["B8"]))
    one = {"crust_density": dict(earth_density.terms("SURF")["crust_density"], sigma=0.01)}
    two = {"crust_density": dict(one["crust_density"], sigma=0.02)}
    sig = []
    for terms in (one, two):
        monkeypatch.setattr(earth_density, "terms", lambda site, t=terms: t)
        [(source, sigma)] = engine.earth_density_sigmas(inputs, ExactProbabilities(), setup, params, "adn",
                                                        central, True)
        assert source.startswith("Earth density: crust density")
        sig.append(sigma / central)
    assert 0.005 < sig[0] < 0.03          # A_DN follows rho*Ye in the crust about one to one
    assert sig[1] == pytest.approx(2 * sig[0], rel=0.03)
    assert np.isfinite(sig).all()
