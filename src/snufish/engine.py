"""Solar neutrino rates and their uncertainty budgets, from one set of inputs
and a provider of oscillation probabilities.

The inputs are a plain dict (fluxes, spectral shapes, cross-section tables,
detector targets, sites, parameter sets): ``snufish.export.collect_inputs``
builds it from the repository and an app bundle stores it as
``inputs.json``. Everything here is NumPy, so the same code runs in the
command line and, ported to JavaScript (web/engine.js, checked against this
module by tests/test_web_engine.py), in the web page.

A probability provider has two methods:

- ``day(osc, solar_model, component, energies)``: array [E, 3] of the
  mass-eigenstate fractions F_i(E) leaving the Sun, averaged over the
  component's production region;
- ``night(osc, earth_model, site)``: (energies, array [E, 3] of
  P(nu_i -> nu_e) through the Earth averaged over the site's nights).

:class:`TableProbabilities` interpolates the tables of an app bundle;
``snufish.export.ExactProbabilities`` runs the B2 and B3 solvers.

Uncertainties are kept in two kinds, as in ``snufish budget``: sampled
(oscillation parameters, solar fluxes with their correlations, statistics
for an exposure), reported as a standard deviation; and model choices
(cross-section model, ES radiative corrections, Earth model, solar model),
reported as the range of the alternatives and never folded into a sigma.
Ranges run over the state-of-the-art alternatives only (``status``, from
reference/status.yaml): a legacy model or an approximation is selectable,
but its difference from the current ones is not an uncertainty.
"""

import json
from dataclasses import dataclass, replace
from math import erf
from pathlib import Path

import numpy as np

from .reference.xsec import es_above
from .spec import pmns

# Public and stable (docs/api.md); every other name may change in any release.
__all__ = [
    "ES_MODELS", "PARAMETERS", "PERIODS", "QUANTITY_NAMES", "STATUSES",
    "Inputs", "Setup", "Table", "TableProbabilities",
    "budget", "check", "combine", "component_spectra", "component_totals", "cross_section",
    "flux_summary", "oscillation", "parameters", "quantity_value", "spectra", "statistical_sigma", "totals",
]

PARAMETERS = ("sin2_theta12", "sin2_theta13", "sin2_theta23", "delta_cp_deg", "dm2_21_eV2", "dm2_31_eV2")
DISPLAY = {"pp": "pp", "pep": "pep", "hep": "hep", "Be7": "7Be", "B8": "8B", "N13": "13N", "O15": "15O",
           "F17": "17F"}


class Inputs:
    """The inputs dict, with its arrays converted once."""

    def __init__(self, data):
        self.data = data
        self.components = {}
        for name, info in data["components"].items():
            if "lines" in info:
                lines = np.array(info["lines"], dtype=float)
                self.components[name] = ("line", lines[:, 0], lines[:, 1])
            else:
                energy, shape = np.array(info["energy"]), np.array(info["shape"])
                keep = energy > 0  # tables start at E = 0, where the shape vanishes
                self.components[name] = ("continuum", energy[keep], shape[keep])
        self.xsec = {channel: {variant: (np.array(t["energy"]), np.array(t["sigma"])) for variant, t in table.items()}
                     for channel, table in data["xsec"].items()}
        self.es_ratio = {flavour: (np.array(t["energy"]), np.array(t["ratio"]))
                         for flavour, t in data["es_radiative_ratio"].items()}

    @classmethod
    def load(cls, path):
        with Path(path).open() as handle:
            return cls(json.load(handle))

    def __getitem__(self, key):
        return self.data[key]

    def flux(self, solar_model, component, b8_flux="model"):
        if component == "B8" and b8_flux == "sno_nc":
            return self.data["b8_measured"]["flux"]
        return self.data["solar_models"][solar_model]["fluxes"][component]

    def xsec_models(self, channel):
        """Selectable models of a channel ("#" marks internal tables, e.g. B(GT)-shifted ones)."""
        return [m for m in self.xsec.get(channel, {"default": None}) if "#" not in m]


# ---------------------------------------------------------------- parameters

def parameters(inputs, set_name=None, custom=None):
    """{parameter: {"value", "error": [minus, plus]}}: the defaults, then a
    parameter set, then ``custom`` (same form; a bare number fixes a value
    with no error)."""
    registry = inputs["parameter_sets"]
    out = {k: dict(v) for k, v in registry["defaults"].items() if isinstance(v, dict)}
    if set_name is not None:
        out.update({k: dict(v) for k, v in registry["sets"][set_name].items() if isinstance(v, dict)})
    for k, v in (custom or {}).items():
        out[k] = dict(v) if isinstance(v, dict) else {"value": float(v), "error": [0.0, 0.0]}
    return out


def oscillation(params):
    """Oscillation block (B2/B3 spec format) at the central values."""
    return dict({k: params[k]["value"] for k in PARAMETERS}, ordering="normal")


def split_normal(rng, value, error, n):
    """Draws with a different sigma below and above ``value`` (asymmetric errors)."""
    minus, plus = error
    z = rng.standard_normal(n)
    return value + np.where(z < 0, z * minus, z * plus)


def sample_oscillation(params, rng, n):
    """n oscillation blocks; parameters independent (no source publishes their correlation)."""
    draws = {k: split_normal(rng, params[k]["value"], params[k]["error"], n) for k in PARAMETERS}
    return [dict({k: float(draws[k][i]) for k in PARAMETERS}, ordering="normal") for i in range(n)]


def sample_fluxes(inputs, rng, solar_model, components, n, b8_flux="model"):
    """Array [n, len(components)] of flux multipliers (1 = the nominal flux),
    with the solar model's correlations; the measured 8B flux, when used, is
    independent of the rest. None if the model publishes no uncertainties."""
    model = inputs["solar_models"][solar_model]
    errors = model.get("flux_uncertainty")
    out = np.ones((n, len(components)))
    sampled = [c for c in components if not (c == "B8" and b8_flux == "sno_nc")]
    if sampled:
        if errors is None:
            return None
        order = inputs["component_order"]
        index = [order.index(c) for c in sampled]
        sigma = np.array([errors[c] for c in sampled])
        corr = np.array(model.get("flux_correlation") or np.eye(len(order)))[np.ix_(index, index)]
        draws = 1 + rng.multivariate_normal(np.zeros(len(sampled)), corr * np.outer(sigma, sigma), n)
        for k, c in enumerate(sampled):
            out[:, components.index(c)] = draws[:, k]
    if "B8" in components and b8_flux == "sno_nc":
        out[:, components.index("B8")] = 1 + inputs["b8_measured"]["error"] * rng.standard_normal(n)
    return out


# ---------------------------------------------------------------- rates

@dataclass(frozen=True, eq=False)
class Table:
    """An imported detector response, compared by ``id`` (so setups stay cheap to
    hash). Efficiency: ``x`` energies (MeV) and ``y`` efficiencies (0-1). Smearing:
    ``x`` true-bin edges, ``y`` observed-bin edges (MeV) and ``matrix`` [true][observed]
    probabilities (rows may sum to less than 1); ``true_axis`` "observed" (the
    true value of the observed energy) or "neutrino" (CC: E_nu, shifted by -Q; ES:
    E_nu, one matrix per flavour in ``flavours``, (("nue", matrix), ("numu", matrix)),
    each row P(observed bin | an interaction at E_nu))."""
    id: str
    x: tuple
    y: tuple
    matrix: tuple = ()
    true_axis: str = "observed"
    flavours: tuple = ()

    def __eq__(self, other):
        return isinstance(other, Table) and self.id == other.id

    def __hash__(self):
        return hash(self.id)


def electron_smearing(inputs, channel, xsec_model, b, step=0.1, top=25.0):
    """Smearing matrix in neutrino energy (a Table) for the electron of a CC event alone,
    its de-excitation gammas undetected: each nuclear level takes its share of the cross
    section to T = E_nu - Q - E_level, smeared by a Gaussian of sigma = b T (b = 0: none).
    The shares come from the model's measured levels (their 1-sigma tables: sigma is linear
    in each strength); the rest of the cross section (unmeasured levels) goes to the highest."""
    table = inputs["xsec"][channel]
    energy, total = np.asarray(table[xsec_model]["energy"]), np.asarray(table[xsec_model]["sigma"])
    levels = inputs["xsec_levels"][channel][xsec_model]
    edges = np.round(np.arange(0.0, top + step / 2, step), 10)
    centres = 0.5 * (edges[1:] + edges[:-1])
    sigma = np.interp(centres, energy, total, left=0.0)
    shares = [np.interp(centres, energy, (np.interp(energy, table[l["name"]]["energy"], table[l["name"]]["sigma"]) - total)
                        * l["strength"] / l["error"], left=0.0) for l in levels]
    shares = [np.clip(np.divide(s, sigma, out=np.zeros_like(s), where=sigma > 0), 0, None) for s in shares]
    shares[-1] = shares[-1] + np.where(sigma > 0, np.clip(1 - sum(shares), 0, None), 0)
    cdf = np.vectorize(lambda z: 0.5 * (1 + erf(z / np.sqrt(2))))
    matrix = np.zeros((len(centres), len(edges) - 1))
    for level, share in zip(levels, shares):
        t = centres - inputs["visible_offset_MeV"][channel] - level["level_MeV"]
        for i in np.flatnonzero((share > 0) & (t > 0)):
            if b > 0:
                c = cdf((edges - t[i]) / (b * t[i]))
                row = np.diff(c)
                row[0] += c[0]
                row[-1] += 1 - c[-1]
            else:
                row = np.zeros(len(edges) - 1)
                row[min(np.searchsorted(edges, t[i], side="right") - 1, len(row) - 1)] = 1
            matrix[i] += share[i] * row
    return Table(f"electron:{channel}:{xsec_model}:{b:g}", tuple(edges), tuple(edges), tuple(map(tuple, matrix)), "neutrino")


def published_response(inputs, detector):
    """The B5 spec's published response of ``detector`` (part 2) as Setup fields: threshold, resolution,
    efficiency and detector uncertainties. {} if the detector has none."""
    r = inputs.data.get("responses", {}).get(detector)
    if not r:
        return {}
    res, eff, unc = r["resolution"], r["efficiency"], r.get("uncertainties", {})
    out = dict(threshold=r["threshold_MeV"], resolution_a=0.0, resolution_b=0.0, resolution_poly=(),
               resolution_energy="total", efficiency=1.0, efficiency_e50=0.0, efficiency_table=None,
               energy_scale_error=unc.get("energy_scale", 0.0), resolution_error=unc.get("resolution", 0.0),
               normalisation_error=unc.get("normalisation", 0.0))
    if res["form"] == "poly":
        out.update(resolution_poly=tuple(res["coefficients"]), resolution_energy=res["energy"])
    else:
        out.update(resolution_a=res["a"], resolution_b=res["b"])
    if "curve" in eff:
        c = inputs["efficiency_curves"][eff["curve"]]
        out["efficiency_table"] = Table(f"curve:{eff['curve']}", tuple(c["x"]), tuple(c["y"]))
    else:
        out["efficiency"] = eff["plateau"]
    return out


@dataclass(frozen=True)
class Setup:
    """Everything but the oscillation parameters."""
    solar_model: str = "b23_mb22m"
    components: tuple = ("B8",)
    b8_flux: str = "model"          # "model" or "sno_nc" (measured total 8B flux)
    earth_model: str = "prem_crust1"
    site: str = "Kamioka"
    detector: str = "water"
    channel: str = "es"
    xsec_model: str = "default"     # nuclear model of a CC channel (B4 variants)
    es_model: str = "bks"           # "bks" (radiative corrections, BKS 1995), "tree" or "snowglobes"
    period: str = "day"             # "day", "night" or "annual"
    night_fraction: float = 0.5     # share of the exposure by night: annual = (1 - f) day + f night, and the
                                    # statistics split the exposure the same way (0.507 at SURF in SOLAR)
    nu_threshold: float = 0.0       # MeV: only neutrinos with E_nu above it interact (a cut in true neutrino
                                    # energy, on top of the observed-energy threshold)
    # detector response, in observed energy (ES: electron kinetic energy T; CC: visible energy E_nu - Q)
    threshold: float = 0.0          # MeV
    resolution_a: float = 0.0       # sigma = sqrt((a sqrt(E))^2 + (b E)^2), a in MeV^1/2
    resolution_b: float = 0.0       # b: constant term, a fraction
    efficiency: float = 1.0         # plateau
    efficiency_e50: float = 0.0     # MeV where the efficiency reaches half its plateau (0: flat)
    efficiency_width: float = 0.5   # MeV, width of the logistic turn-on
    resolution_poly: tuple = ()     # (c0, c1, c2): sigma = c0 + c1 sqrt(E) + c2 E in place of a, b, with E the
                                    # total electron energy for ES (T + m_e), as Super-K publishes it
    resolution_energy: str = "total"  # E of resolution_poly for ES: "total" (T + m_e, Super-K) or "kinetic" (T, SNO)
    energy_scale: float = 1.0       # observed energy = scale x true (for the energy-scale uncertainty)
    resolution_scale: float = 1.0   # sigma multiplied by this (for the resolution uncertainty)
    efficiency_table: Table = None  # imported efficiency curve, in place of efficiency and its turn-on
    smearing_table: Table = None    # imported smearing matrix, in place of the resolution
    energy_scale_error: float = 0.0     # detector uncertainties (fractions, 1 sigma), sampled in the budget:
    resolution_error: float = 0.0       # on the energy scale, on sigma,
    normalisation_error: float = 0.0    # and on the rate (efficiencies, fiducial volume, cuts...)
    exposure: float = None          # kton-years, for the statistical uncertainty
    profile_model: str = None       # solar model of the day fractions, if not solar_model
    orbit: bool = False             # day and night rates times the site's mean (1 AU / R)^2 over its days or nights
                                    # (exposure.orbital_factors); False: at 1 AU, the convention of published A_DN
                                    # (experiments correct each event for the Earth-Sun distance)

    def replace(self, **changes):
        return replace(self, **changes)


QUANTITY_NAMES = ("rate", "adn", "ratio")  # ratio: rate / the rate without oscillations
PERIODS = ("day", "night", "annual")


def check(inputs, setup, quantity="rate"):
    """Raise ValueError, with what is allowed, if ``setup`` mixes options that
    do not go together (e.g. a channel the detector does not have)."""
    def allowed(what, value, options):
        if value not in options:
            raise ValueError(f"{what} {value!r} is not available; choose one of: {', '.join(map(str, options))}")

    def within(what, value, low, high):
        if not low <= value <= high:
            raise ValueError(f"{what} must be between {low:g} and {high:g} (got {value:g})")

    allowed("quantity", quantity, QUANTITY_NAMES)
    allowed("period", setup.period, PERIODS)
    within("the night fraction", setup.night_fraction, 0.0, 1.0)
    within("the neutrino-energy threshold (MeV)", setup.nu_threshold, 0.0, 30.0)
    allowed("solar model", setup.solar_model, list(inputs["solar_models"]))
    if not setup.components:
        raise ValueError("select at least one flux component")
    for c in setup.components:
        allowed("flux component", c, list(inputs.components))
    allowed("8B flux", setup.b8_flux, ["model", "sno_nc"])
    allowed("detector", setup.detector, list(inputs["detectors"]))
    channels = list(inputs["detectors"][setup.detector]["channels"])
    if setup.channel not in channels:
        raise ValueError(f"channel {setup.channel!r} is not available in {setup.detector}; "
                         f"choose one of: {', '.join(channels)}")
    if setup.channel == "es":
        allowed("ES model", setup.es_model, ES_MODELS)
    else:
        allowed(f"cross-section model of {setup.channel}", setup.xsec_model, inputs.xsec_models(setup.channel))
    within("the threshold (MeV)", setup.threshold, 0.0, OBSERVED_MAX)
    within("the resolution a (MeV^1/2)", setup.resolution_a, 0.0, 2.0)
    within("the resolution b", setup.resolution_b, 0.0, 1.0)
    within("the efficiency", setup.efficiency, 0.0, 1.0)
    within("the efficiency turn-on (MeV)", setup.efficiency_e50, 0.0, OBSERVED_MAX)
    within("the turn-on width (MeV)", setup.efficiency_width, 1e-3, 10.0)
    if len(setup.resolution_poly) not in (0, 3):
        raise ValueError("resolution_poly takes three coefficients (c0, c1, c2)")
    allowed("resolution energy", setup.resolution_energy, ["total", "kinetic"])
    within("the energy scale", setup.energy_scale, 0.5, 1.5)
    within("the resolution scale", setup.resolution_scale, 0.0, 3.0)
    within("the energy-scale uncertainty", setup.energy_scale_error, 0.0, 0.2)
    within("the resolution uncertainty", setup.resolution_error, 0.0, 1.0)
    within("the normalisation uncertainty", setup.normalisation_error, 0.0, 1.0)
    for name, table in (("efficiency", setup.efficiency_table), ("smearing", setup.smearing_table)):
        if table is not None and (len(table.x) < 2 or np.any(np.diff(table.x) <= 0)):
            raise ValueError(f"the imported {name} needs increasing energies")
    t = setup.smearing_table
    if t is not None:
        if _es_in_neutrino_energy(setup):
            given = dict(t.flavours)
            if set(given) != {"nue", "numu"}:
                raise ValueError("an ES smearing matrix in neutrino energy needs one matrix for nue and one for numu")
            matrices = list(given.values())
        elif t.true_axis == "neutrino" and setup.channel.startswith("nc_"):
            raise ValueError("a smearing matrix in neutrino energy applies to CC and ES channels only")
        else:
            matrices = [t.matrix]
        for matrix in matrices:
            if len(matrix) != len(t.x) - 1 or any(len(row) != len(t.y) - 1 for row in matrix):
                raise ValueError("the imported smearing matrix needs one row per true bin and one column per "
                                 "observed bin")
    allowed("site", setup.site, list(inputs["sites"]))
    allowed("Earth model", setup.earth_model, list(inputs["earth_models"]))
    if setup.orbit:
        if quantity == "ratio":
            raise ValueError("a rate over the rate without oscillations does not depend on the Earth-Sun distance; "
                             "leave orbit off")
        if "orbit_day" not in inputs["sites"][setup.site]:
            raise ValueError("these inputs have no orbital factors: rebuild them (snufish export-app --inputs-only)")
    if setup.exposure is not None and setup.exposure <= 0:
        raise ValueError("the exposure must be > 0 (or None for no statistical uncertainty)")


# ---------------------------------------------------------------- observed energy

OBSERVED_MIN, OBSERVED_MAX = 0.01, 25.0   # MeV; a first bin [0, 0.01] collects everything below
PER_DECADE, FINE = 16, 4                  # display bins per decade, fine bins per display bin


def observed_edges(threshold=0.0):
    """(fine, display) bin edges in observed energy: 0, then log-spaced from
    0.01 to 25 MeV; the threshold is a fine edge, so the cut is exact."""
    n = int(round(np.log10(OBSERVED_MAX / OBSERVED_MIN) * PER_DECADE))
    display = np.concatenate([[0.0], np.logspace(np.log10(OBSERVED_MIN), np.log10(OBSERVED_MAX), n + 1)])
    fine = np.concatenate([[0.0], np.logspace(np.log10(OBSERVED_MIN), np.log10(OBSERVED_MAX), n * FINE + 1)])
    if threshold > 0 and not np.any(np.isclose(fine, threshold, rtol=0, atol=1e-9)):
        fine = np.sort(np.append(fine, threshold))
    return fine, display


def setup_edges(inputs, setup):
    """(fine, display) edges of ``setup``: ``observed_edges``, plus, for a CC smearing table in neutrino
    energy, the table's true edges in visible energy, so that each fine bin lies inside one table row (a
    log-spaced fine bin, 0.36 MeV wide at 10 MeV, holds several 0.1 MeV rows: one of them for all would
    put each level's electron at one energy per fine bin, and a cut on that comb is off by up to 40 %)."""
    fine, display = observed_edges(setup.threshold)
    t = setup.smearing_table
    if t is None or t.true_axis != "neutrino" or setup.channel == "es":
        return fine, display
    extra = np.asarray(t.x, float) - inputs["visible_offset_MeV"][setup.channel]
    extra = extra[(extra > fine[0]) & (extra < fine[-1])]
    extra = extra[np.min(np.abs(extra[:, None] - fine[None, :]), axis=1) > 1e-9]
    return np.sort(np.concatenate([fine, extra])), display


# Channels without a model of the visible energy: their observed axis is the neutrino energy itself
# (NC on 40Ar: the de-excitation gammas are not modelled), so a threshold there is a cut in E_nu.
NEUTRINO_AXIS = ("nc_ar40",)


def observable(channel):
    if channel in NEUTRINO_AXIS:
        return "Neutrino energy E_nu (MeV)"
    if channel.startswith("nc_"):
        return "Neutron-capture gamma energy (MeV)"
    return "Electron kinetic energy T (MeV)" if channel == "es" else "Visible energy E_nu - Q (MeV)"


def _quadrature(kind, energy, weight, low=0.0):
    """Weights q_k with sum_k q_k f(E_k) = the trapezoid integral of shape * f (continuum),
    or sum of branching * f (lines), over E > ``low``: the interval holding ``low`` counts
    its part above it, exactly for shape * f linear in the interval."""
    if kind == "line":
        return np.where(energy > low, weight, 0.0) if low > 0 else weight
    q = np.zeros_like(energy)
    h = np.diff(energy)
    if low <= energy[0]:
        q[:-1] += 0.5 * h
        q[1:] += 0.5 * h
        return q * weight
    j = int(np.searchsorted(energy, low, side="right")) - 1   # energy[j] <= low < energy[j + 1]
    if j >= len(energy) - 1:
        return q
    q[j + 1:-1] += 0.5 * h[j + 1:]
    q[j + 2:] += 0.5 * h[j + 1:]
    t = (low - energy[j]) / h[j]
    q[j] += h[j] * 0.5 * (1 - t) ** 2
    q[j + 1] += h[j] * 0.5 * (1 - t * t)
    return q * weight


def _targets(inputs, setup):
    detector = inputs["detectors"][setup.detector]
    return detector["targets"][detector["channels"][setup.channel]]


def _edges_key(edges):
    edges = np.asarray(edges, dtype=float)
    return (len(edges), float(edges[1]), float(edges[-1]), float(edges.sum()))


def _kernels(inputs, setup, component, edges):
    """Cached, oscillation-independent pieces of one component: ES: per neutrino
    energy, the cross section into each recoil bin [E, bins] for nu_e and nu_x;
    CC: the cross section sigma(E)."""
    neutrino = _es_in_neutrino_energy(setup)
    key = (component, setup.detector, setup.channel, setup.es_model, setup.xsec_model, setup.threshold,
           _edges_key(edges)) + ((setup.smearing_table.id, setup.energy_scale) if neutrino else ())
    cache = inputs.__dict__.setdefault("_kernels", {})
    if key not in cache:
        kind, energy, weight = inputs.components[component]
        if setup.channel == "es" and neutrino:  # sigma(E) times the flavour's matrix row at E: observed bins
            matrices = dict(setup.smearing_table.flavours)
            cache[key] = tuple(_es_recoil_bins(inputs, setup, flavour, energy, [0.0, np.inf])[:, 0, None]
                               * _neutrino_rows(setup, matrices[flavour], energy, edges)
                               for flavour in ("nue", "numu"))
        elif setup.channel == "es":
            cache[key] = tuple(_es_recoil_bins(inputs, setup, flavour, energy, edges) for flavour in ("nue", "numu"))
        else:
            cache[key] = cross_section(inputs, setup.channel, energy, setup.xsec_model)
    return cache[key]


def cross_section(inputs, channel, energy, xsec_model="default", es_model="bks", flavour="nue", t_min=0.0):
    """sigma(E) in cm^2 per target at neutrino energies ``energy`` (MeV), as the rates use it. A CC or NC
    channel: its ``xsec_model`` table, linear in E, zero outside the table and below the channel's threshold
    (``es_model``, ``flavour`` and ``t_min`` are not used). ES: per electron, for ``flavour`` "nue" or "numu"
    (nu_tau as nu_mu), with recoils above ``t_min`` MeV, for the ``es_model``."""
    energy = np.asarray(energy, dtype=float)
    if channel == "es":
        return _es_recoil_bins(inputs, Setup(es_model=es_model), flavour, energy, [t_min, np.inf])[:, 0]
    e, sigma = inputs.xsec[channel][xsec_model]
    s = np.interp(energy, e, sigma, left=0.0, right=0.0)  # zero outside the table
    return np.where(energy < inputs["xsec_thresholds_MeV"].get(channel, 0.0), 0.0, s)


def _es_recoil_bins(inputs, setup, flavour, energy, edges):
    """[E, bins] ES cross section into each recoil-energy bin, sigma(E; T in bin), for the setup's ES model."""
    edges = np.asarray(edges, dtype=float)
    above = np.stack([es_above(energy, flavour, inputs["constants"], t) for t in edges], axis=1)
    k = above[:, :-1] - above[:, 1:]  # exact for the tree-level formula
    if setup.es_model == "snowglobes":  # its tables start at 0.5 MeV: BKS below
        e, ratio = inputs.es_ratio[flavour]
        k = k * np.interp(energy, e, ratio, left=1.0, right=1.0)[:, None]
        below = energy < e[0]
        if below.any():
            b = above[below] * bks_ratio(inputs, flavour, energy[below], edges)
            k[below] = b[:, :-1] - b[:, 1:]
    elif setup.es_model == "bks":
        above = above * bks_ratio(inputs, flavour, energy, edges)
        k = above[:, :-1] - above[:, 1:]
    return k


def _es_in_neutrino_energy(setup):
    t = setup.smearing_table
    return setup.channel == "es" and t is not None and t.true_axis == "neutrino"


def _spread(setup, observed, edges):
    """[imported observed bin, fine bin]: each imported bin (energy-scaled) spread uniformly over the fine bins."""
    obs = setup.energy_scale * np.asarray(observed, float)
    spread = np.clip(np.minimum(obs[1:, None], edges[None, 1:]) - np.maximum(obs[:-1, None], edges[None, :-1]), 0, None)
    return spread / np.diff(obs)[:, None]


def _neutrino_rows(setup, matrix, energy, edges):
    """[E, fine observed bin]: the row of an imported matrix in neutrino energy for each neutrino energy (the
    true bin holding it; zero outside the matrix), spread over the fine observed bins."""
    t = setup.smearing_table
    true_edges, energy = np.asarray(t.x, float), np.asarray(energy, float)
    out = np.zeros((len(energy), len(edges) - 1))
    inside = (energy >= true_edges[0]) & (energy < true_edges[-1])
    rows = np.searchsorted(true_edges, energy[inside], side="right") - 1
    out[inside] = np.asarray(matrix, float)[rows] @ _spread(setup, t.y, np.asarray(edges, float))
    return out


def bks_ratio(inputs, flavour, energy, edges):
    """[E, edges] ratio of the radiatively corrected (BKS) to the tree-level sigma(E; T > t), interpolated
    linearly in ln E and in t / T_max on the exported table (the web engine does the same)."""
    table = inputs.data["es_bks"]
    grid, fraction, ratio = np.log(table["energy"]), np.array(table["fraction"]), np.array(table[flavour])
    me = inputs["constants"]["m_e_MeV"]
    out = np.ones((len(energy), len(edges)))
    for k, e in enumerate(energy):
        u = np.asarray(edges) / (2 * e**2 / (me + 2 * e))
        x = min(max(np.log(e), grid[0]), grid[-1])
        i = min(int(np.searchsorted(grid, x, side="right")) - 1, len(grid) - 2)
        w = (x - grid[i]) / (grid[i + 1] - grid[i])
        out[k] = (1 - w) * np.interp(u, fraction, ratio[i]) + w * np.interp(u, fraction, ratio[i + 1])
    return out


def resolution(inputs, setup, energy):
    """sigma (MeV) at true (unsmeared) observed energies: sqrt((a sqrt(E))^2 + (b E)^2), or
    c0 + c1 sqrt(E) + c2 E in total electron energy for ES (Super-K; ``resolution_energy``
    "kinetic": in T, as SNO); times resolution_scale."""
    energy = np.asarray(energy, dtype=float)
    if setup.resolution_poly:
        c0, c1, c2 = setup.resolution_poly
        total = energy + (inputs["constants"]["m_e_MeV"]
                          if setup.channel == "es" and setup.resolution_energy == "total" else 0.0)
        sigma = np.maximum(c0 + c1 * np.sqrt(total) + c2 * total, 0.0)
    else:
        sigma = np.hypot(setup.resolution_a * np.sqrt(energy), setup.resolution_b * energy)
    return setup.resolution_scale * sigma


def _response_key(setup):
    return (setup.channel, setup.threshold, setup.resolution_a, setup.resolution_b, tuple(setup.resolution_poly),
            setup.resolution_energy,
            setup.energy_scale, setup.resolution_scale, setup.efficiency, setup.efficiency_e50, setup.efficiency_width,
            setup.efficiency_table and setup.efficiency_table.id, setup.smearing_table and setup.smearing_table.id)


def _imported_matrix(inputs, setup, edges):
    """[fine true bin, fine observed bin] from an imported smearing matrix: each fine bin
    takes the row of the imported true bin holding its centre (none outside: kept as
    is), each imported observed bin spread over the fine bins it overlaps."""
    t = setup.smearing_table
    true_edges = np.asarray(t.x, float)
    if t.true_axis == "neutrino":
        true_edges = true_edges - inputs["visible_offset_MeV"][setup.channel]
    probs = np.asarray(t.matrix, float)
    spread = _spread(setup, t.y, edges)   # [imported observed bin, fine observed bin]
    centres = 0.5 * (edges[1:] + edges[:-1])
    matrix = np.eye(len(centres))
    inside = (centres >= true_edges[0]) & (centres < true_edges[-1])
    rows = np.searchsorted(true_edges, centres[inside], side="right") - 1
    matrix[inside] = probs[rows] @ spread
    return matrix


def _response(inputs, setup, edges):
    """(matrix [true bin, observed bin], acceptance per observed bin): energy scale,
    Gaussian resolution, efficiency and threshold. Identity and ones for a perfect detector."""
    key = _response_key(setup) + (_edges_key(edges),)
    cache = inputs.__dict__.setdefault("_responses", {})
    if key not in cache:
        centres = 0.5 * (edges[1:] + edges[:-1])
        sigma = np.zeros_like(centres) if setup.smearing_table is not None else resolution(inputs, setup, centres)
        scale = setup.energy_scale
        matrix = np.eye(len(centres))
        if _es_in_neutrino_energy(setup):
            pass  # the kernels map neutrino energy to observed energy themselves
        elif setup.smearing_table is not None:
            matrix = _imported_matrix(inputs, setup, edges)
        elif scale != 1.0:  # without resolution: each bin's content spread uniformly over its scaled width
            low, high = scale * edges[:-1], scale * edges[1:]
            overlap = np.clip(np.minimum(high[:, None], edges[None, 1:]) - np.maximum(low[:, None], edges[None, :-1]), 0, None)
            matrix = overlap / (high - low)[:, None]
            matrix[:, -1] += 1 - matrix.sum(axis=1)  # scaled beyond the last edge: kept in the last bin
        smeared = sigma > 0
        if np.any(smeared):
            cdf = np.vectorize(lambda z: 0.5 * (1 + erf(z / np.sqrt(2))))
            z = (edges[None, :] - scale * centres[smeared, None]) / sigma[smeared, None]
            rows = np.diff(cdf(z), axis=1)
            rows[:, 0] += cdf(z[:, 0])         # smeared below 0: the first bin (below any threshold)
            rows[:, -1] += 1 - cdf(z[:, -1])   # above the last edge: the last bin
            matrix[smeared] = rows
        acceptance = np.full(len(centres), setup.efficiency)
        if setup.efficiency_table is not None:
            t = setup.efficiency_table
            acceptance = np.interp(centres, t.x, t.y, left=0.0, right=t.y[-1])
        elif setup.efficiency_e50 > 0:
            acceptance = acceptance / (1 + np.exp(-(centres - setup.efficiency_e50) / setup.efficiency_width))
        acceptance = np.where(edges[:-1] >= setup.threshold - 1e-12, acceptance, 0.0)
        cache[key] = (matrix, acceptance)
    return cache[key]


def orbital(inputs, setup):
    """(day, night) factors of the rates: the site's mean (1 AU / R)^2 over its
    days and nights with ``setup.orbit``, else (1, 1)."""
    if not setup.orbit:
        return 1.0, 1.0
    site = inputs["sites"][setup.site]
    return site["orbit_day"], site["orbit_night"]


def survival(inputs, probabilities, setup, osc, night=True):
    """{component: (P_ee by day, P_ee by night or None)} at the component's energies."""
    U2 = np.abs(pmns(osc)) ** 2
    night_e = night_p = None
    if night:
        night_e, night_p = probabilities.night(osc, setup.earth_model, setup.site)
    out = {}
    for c in setup.components:
        energy = inputs.components[c][1]
        F = probabilities.day(osc, setup.profile_model or setup.solar_model, c, energy)
        pee_night = None
        if night:
            P = np.stack([np.interp(energy, night_e, night_p[:, i], left=U2[0, i]) for i in range(3)], axis=-1)
            pee_night = np.sum(F * P, axis=1)
        out[c] = (F @ U2[0], pee_night)
    return out


def _visible(inputs, setup, kind, energy, density, edges):
    """CC: the rate in each fine bin of visible energy E - Q (a continuum's density
    integrated over the bin, lines in the bin holding them; below the first edge: first bin),
    from neutrinos above ``setup.nu_threshold`` only."""
    low = setup.nu_threshold
    if kind == "line" and low > 0:
        density = np.where(energy > low, density, 0.0)
    fixed = inputs.data.get("visible_fixed_MeV", {}).get(setup.channel)
    if fixed is not None:  # NC: every event deposits the same energy (the neutron-capture gamma)
        total = float(np.sum(density)) if kind == "line" else float(_quadrature(kind, energy, np.ones_like(energy),
                                                                                 low) @ density)
        out = np.zeros(len(edges) - 1)
        out[min(max(int(np.searchsorted(edges, fixed, side="right")) - 1, 0), len(out) - 1)] = total
        return out
    shifted = edges + inputs["visible_offset_MeV"][setup.channel]
    shifted[0], shifted[-1] = -np.inf, np.inf
    if kind == "line":
        return np.histogram(energy, shifted, weights=density)[0].astype(float)
    if low > energy[0]:  # the cumulative integral from E_nu = low (linear density inside its interval)
        shifted = np.maximum(shifted, low)
        cut = _cumulative_linear(energy, density, low)
    else:
        cut = None
    cumulative = np.concatenate([[0.0], np.cumsum(0.5 * (density[1:] + density[:-1]) * np.diff(energy))])
    at = np.interp(shifted, energy, cumulative, left=0.0, right=cumulative[-1])
    if cut is not None:
        at = np.where(shifted <= low, cut, at)
    return np.diff(at)


def _cumulative_linear(energy, density, x):
    """Integral of the piecewise-linear density from energy[0] to x."""
    if x <= energy[0]:
        return 0.0
    if x >= energy[-1]:
        return float(np.sum(0.5 * (density[1:] + density[:-1]) * np.diff(energy)))
    j = int(np.searchsorted(energy, x, side="right")) - 1
    whole = float(np.sum(0.5 * (density[1:j + 1] + density[:j]) * np.diff(energy[:j + 1])))
    at_x = density[j] + (density[j + 1] - density[j]) * (x - energy[j]) / (energy[j + 1] - energy[j])
    return whole + 0.5 * (density[j] + at_x) * (x - energy[j])


def observed_rates(inputs, probabilities, setup, osc, night=True, edges=None):
    """{component: {"day", "night"}}: interactions per kton-year in each fine
    bin of observed energy (``observed_edges``, or the given ``edges``: true and
    observed bins alike), after the detector response. The reference path:
    ``component_totals`` and ``component_spectra`` give the same numbers faster."""
    edges = setup_edges(inputs, setup)[0] if edges is None else np.asarray(edges, dtype=float)
    matrix, acceptance = _response(inputs, setup, edges)
    seconds, targets = inputs["seconds_per_year"], _targets(inputs, setup)
    g_day, g_night = orbital(inputs, setup)
    out = {}
    for c, (pee_day, pee_night) in survival(inputs, probabilities, setup, osc, night).items():
        kind, energy, weight = inputs.components[c]
        scale = targets * inputs.flux(setup.solar_model, c, setup.b8_flux) * seconds
        kernels = _kernels(inputs, setup, c, edges)

        def spectrum(pee, g):
            if pee is None:
                return None
            if is_nc(setup):
                pee = np.ones_like(pee)  # all active flavours alike
            if setup.channel == "es":
                q = scale * _quadrature(kind, energy, weight, setup.nu_threshold)
                true = (q * pee) @ kernels[0] + (q * (1 - pee)) @ kernels[1]
            else:
                true = _visible(inputs, setup, kind, energy, scale * weight * pee * kernels, edges)
            return g * (true @ matrix) * acceptance

        out[c] = {"day": spectrum(pee_day, g_day), "night": spectrum(pee_night, g_night)}
    return out


def _prepared(inputs, setup, component):
    """Cached products of the kernels with the detector response, so that a draw
    costs one short product per component: for each true bin, the accepted
    fraction g = R a; ES also the kernels times g (totals) and times R, a and the
    display re-binning (spectra)."""
    key = (component, setup.detector, setup.channel, setup.es_model, setup.xsec_model,
           setup.nu_threshold) + _response_key(setup)
    cache = inputs.__dict__.setdefault("_prepared", {})
    if key not in cache:
        edges, display = setup_edges(inputs, setup)
        matrix, acceptance = _response(inputs, setup, edges)
        identity = bool(np.array_equal(matrix, np.eye(len(matrix))))

        def observe(rows):  # true bins (last axis) -> accepted, display-binned observed bins
            smeared = rows if identity else rows @ matrix
            return np.apply_along_axis(rebin, -1, smeared * acceptance, edges, display)

        kind, energy, weight = inputs.components[component]
        prep = dict(edges=edges, display=display, matrix=matrix, acceptance=acceptance, identity=identity,
                    accepted=acceptance if identity else matrix @ acceptance)
        kernels = _kernels(inputs, setup, component, edges)
        if setup.channel == "es":
            q = _quadrature(kind, energy, weight, setup.nu_threshold)
            diff, base = kernels[0] - kernels[1], q @ kernels[1]  # true = (q P) @ (K_e - K_x) + q @ K_x
            prep.update(q=q, diff_total=diff @ prep["accepted"], base_total=float(base @ prep["accepted"]),
                        diff_display=observe(diff), base_display=observe(base))
        else:
            prep.update(sigma=kernels)
        cache[key] = prep
    return cache[key]


def _fast(inputs, probabilities, setup, osc, night, spectra):
    g_day, g_night = orbital(inputs, setup)
    out = {}
    for c, peeses in survival(inputs, probabilities, setup, osc, night).items():
        kind, energy, weight = inputs.components[c]
        prep = _prepared(inputs, setup, c)
        scale = inputs["seconds_per_year"] * _targets(inputs, setup) * inputs.flux(setup.solar_model, c, setup.b8_flux)

        def value(pee):
            if pee is None:
                return None if spectra else np.nan
            if is_nc(setup):
                pee = np.ones_like(pee)  # all active flavours alike
            if setup.channel == "es":
                w = prep["q"] * pee
                if spectra:
                    return scale * (w @ prep["diff_display"] + prep["base_display"])
                return float(scale * (w @ prep["diff_total"] + prep["base_total"]))
            true = _visible(inputs, setup, kind, energy, scale * weight * pee * prep["sigma"], prep["edges"])
            if not spectra:
                return float(true @ prep["accepted"])
            smeared = true if prep["identity"] else true @ prep["matrix"]
            return rebin(smeared * prep["acceptance"], prep["edges"], prep["display"])

        day, nite = value(peeses[0]), value(peeses[1])
        out[c] = {"day": day if day is None else g_day * day, "night": nite if nite is None else g_night * nite}
        if not spectra:  # without oscillations (every neutrino a nu_e): the denominator of "ratio"
            out[c]["ref"] = value(np.ones_like(peeses[0]))
    return out


def component_totals(inputs, probabilities, setup, osc, night=True):
    """{component: {"day", "night"}} of observed rates per kton-year (= totals of observed_rates)."""
    return _fast(inputs, probabilities, setup, osc, night, spectra=False)


def component_spectra(inputs, probabilities, setup, osc, night=True):
    """{component: {"day", "night"}} per display bin of observed energy (= observed_rates re-binned)."""
    return _fast(inputs, probabilities, setup, osc, night, spectra=True)


def flux_summary(inputs, probabilities, setup, osc):
    """Flux at Earth of the selected components (cm^-2 s^-1) and the flux-weighted
    nu_e fraction by day: dict(total, nue_day, components={c: (flux, mean P_ee by day)})."""
    out = {}
    for c, (pee, _) in survival(inputs, probabilities, setup, osc, night=False).items():
        kind, energy, weight = inputs.components[c]
        out[c] = (inputs.flux(setup.solar_model, c, setup.b8_flux), float(_quadrature(kind, energy, weight) @ pee))
    total = sum(f for f, _ in out.values())
    return dict(total=total, nue_day=sum(f * p for f, p in out.values()) / total, components=out)


def totals(rates):
    """{component: {"day", "night"}} of total rates per kton-year."""
    return {c: {p: (float(np.sum(r[p])) if r[p] is not None else np.nan) for p in ("day", "night")}
            for c, r in rates.items()}


def combine(per_component, components, multipliers=None):
    """(day, night, ref) summed over components, each scaled by its flux multiplier;
    ref, the rate without oscillations, when the totals have it (else NaN)."""
    m = np.ones(len(components)) if multipliers is None else multipliers
    day = sum(m[k] * per_component[c]["day"] for k, c in enumerate(components))
    night = sum(m[k] * per_component[c]["night"] for k, c in enumerate(components))
    ref = sum(m[k] * per_component[c].get("ref", np.nan) for k, c in enumerate(components))
    return day, night, ref


def quantity_value(quantity, period, day, night, ref=np.nan, night_fraction=0.5):
    """The rate by day, by night or over the year ((1 - f) day + f night, f the night share of the
    exposure), its ratio to ``ref``, or A_DN = 2 (N - D) / (N + D) (rates, not counts: f does not enter)."""
    if quantity == "adn":
        return 2 * (night - day) / (night + day)
    rate = {"day": day, "night": night, "annual": (1 - night_fraction) * day + night_fraction * night}[period]
    return rate / ref if quantity == "ratio" else rate


def statistical_sigma(quantity, period, day, night, exposure, ref=np.nan, night_fraction=0.5):
    """Poisson error for ``exposure`` kton-years, a share ``night_fraction`` of it by night
    (no backgrounds). The ratio's: the rate's, over the no-oscillation rate (a prediction, without error)."""
    if not exposure:
        return None
    f = night_fraction
    if quantity == "ratio":
        return statistical_sigma("rate", period, day, night, exposure, night_fraction=f) / ref
    if quantity == "adn":
        D, N = day * exposure * (1 - f), night * exposure * f
        # A = 2 (n - d) / (n + d) with the rates d = D / (1 - f), n = N / f: Poisson errors on D and N
        d, n = day, night
        dA_dd, dA_dn = -4 * n / (n + d) ** 2, 4 * d / (n + d) ** 2
        return float(np.sqrt((dA_dd * d) ** 2 / D + (dA_dn * n) ** 2 / N))
    rate = quantity_value(quantity, period, day, night, night_fraction=f)
    live = {"day": exposure * (1 - f), "night": exposure * f, "annual": exposure}[period]
    return float(np.sqrt(rate * live) / live)


def is_nc(setup):
    return setup.channel.startswith("nc_")


def needs_night(quantity, period):
    return quantity == "adn" or period != "day"


def rebin(values, fine, display):
    """Fine-bin values summed into the display bins (each fine bin goes where its centre falls)."""
    index = np.clip(np.searchsorted(display, 0.5 * (fine[1:] + fine[:-1])) - 1, 0, len(display) - 2)
    return np.bincount(index, weights=values, minlength=len(display) - 1)


# ---------------------------------------------------------------- budget

ES_MODELS = ("bks", "tree", "snowglobes")
ES_RANGE = ("bks", "snowglobes")  # the radiatively corrected calculations; tree level is selectable, not a model
RANGE_LABELS = {"xsec_model": "cross-section model", "es_model": "ES radiative corrections",
                "earth_model": "Earth model", "solar_model": "solar model"}
# reference/status.yaml: current (state of the art; current entries compete, their spread is the model
# uncertainty), legacy (superseded), approximation (a simplified current entry), reproduction (a paper's inputs)
STATUSES = ("current", "legacy", "approximation", "reproduction")


def status(inputs, category, name, channel=None):
    """dict(status, summary, superseded_by) of one choice (``category``: solar_model, parameter_set,
    earth_model, es_model or xsec_model, which takes the ``channel``). Unlisted: current; a parameter
    set of kind "paper" (the calculator's published checks): reproduction."""
    table = inputs.data.get("status", {}).get(category, {})
    if category == "xsec_model":
        table = table.get(channel, {})
    found = dict(table.get(name) or {})
    if not found and category == "parameter_set":
        info = inputs["parameter_sets"]["sets"].get(name, {})
        if info.get("kind") == "paper":
            found = dict(status="reproduction", summary=f"As used in {info.get('source', 'a paper')}.")
    return dict(status=found.get("status", "current"), summary=found.get("summary", ""),
                superseded_by=found.get("superseded_by"))


def is_current(inputs, category, name, channel=None):
    return status(inputs, category, name, channel)["status"] == "current"


def not_current(inputs, setup, quantity="rate", set_name=None):
    """[dict(category, name, status, summary, superseded_by)] of the choices of ``setup`` (and the
    parameter set) that are not state of the art and matter for ``quantity``: the solar model, the
    Earth model at night, the ES model for ES, the cross-section model otherwise."""
    night = needs_night(quantity, setup.period)
    flux_only_measured = list(setup.components) == ["B8"] and setup.b8_flux == "sno_nc"
    choices = [("parameter_set", set_name, None) if set_name else None,
               ("solar_model", setup.solar_model, None) if not (flux_only_measured and quantity == "rate") else None,
               ("earth_model", setup.earth_model, None) if night else None,
               ("es_model", setup.es_model, None) if setup.channel == "es" else
               ("xsec_model", setup.xsec_model, setup.channel)]
    out = []
    for category, name, channel in filter(None, choices):
        found = status(inputs, category, name, channel)
        if found["status"] != "current":
            out.append(dict(category=category, name=name, **found))
    return out


def alternatives(inputs, setup, choice, scope="current"):
    """The models a range of ``choice`` runs over: the state-of-the-art ones (``scope`` "current"), or
    every selectable one, legacy and approximations included ("all")."""
    if choice == "xsec_model":  # without the tables that are incomplete (zero below 5 MeV)
        incomplete = inputs.data.get("xsec_incomplete", {}).get(setup.channel, [])
        options = [m for m in inputs.xsec_models(setup.channel) if m not in incomplete] if setup.channel != "es" else []
    elif choice == "es_model":
        options = list(ES_RANGE if scope == "current" else ES_MODELS) if setup.channel == "es" else []
    elif choice == "earth_model":
        options = list(inputs["earth_models"])
    elif choice == "solar_model":
        options = list(inputs["solar_models"])
    else:
        raise KeyError(choice)
    if scope == "all":
        return options
    return [o for o in options if is_current(inputs, choice, o, setup.channel)]


def flux_label(setup):
    measured = setup.b8_flux == "sno_nc" and "B8" in setup.components
    if len(setup.components) == 1:
        return f"{DISPLAY[setup.components[0]]} flux ({'SNO NC' if measured else 'solar model'})"
    return "solar fluxes" + (" (8B from SNO NC)" if measured else "")


def budget(inputs, probabilities, setup, params, quantity="rate", n=400, seed=1,
           ranges=("solar_model", "earth_model", "xsec_model", "es_model"), solar_range="full", legacy=False):
    """(rows, samples) of the error budget of one quantity ("rate" in
    ``setup.period``, or "adn"). Rows: dict(Source, Kind, Central, Sigma,
    Relative, Low, High); samples: {source: array}. ``solar_range``
    "fluxes" takes the solar-model range from the fluxes alone, with the
    day fractions of ``setup.solar_model`` (one table instead of all; the
    density profile moves F_i by ~1e-3, the fluxes by ~10%). Model ranges
    run over the state-of-the-art models only (reference/status.yaml);
    ``legacy`` adds a "legacy spread" row per choice over every selectable
    model, where that is wider: context, not an uncertainty."""
    check(inputs, setup, quantity)
    night = needs_night(quantity, setup.period)
    comps = list(setup.components)

    def value(osc=None, s=setup, multipliers=None):
        per = component_totals(inputs, probabilities, s, osc or oscillation(params), night)
        return quantity_value(quantity, s.period, *combine(per, comps, multipliers), night_fraction=s.night_fraction)

    rng, osc_draws, flux_draws = _draws(inputs, setup, params, n, seed)
    nominal = component_totals(inputs, probabilities, setup, oscillation(params), night)
    day0, night0, ref0 = combine(nominal, comps)
    central = quantity_value(quantity, setup.period, day0, night0, ref0, setup.night_fraction)

    rows, samples = [], {}

    def sampled(source, values):
        values = np.asarray(values, dtype=float)
        sigma = float(np.std(values, ddof=1))
        rows.append(dict(Source=source, Kind="sampled", Central=central, Sigma=sigma,
                         Relative=_relative(sigma, central), Low=np.nan, High=np.nan))
        samples[source] = values

    per_draw = [component_totals(inputs, probabilities, setup, o, night) for o in osc_draws]
    sampled("oscillation parameters",
            [quantity_value(quantity, setup.period, *combine(p, comps), night_fraction=setup.night_fraction) for p in per_draw])
    total = np.array([quantity_value(quantity, setup.period, *combine(p, comps, flux_draws[i]
                                                                       if flux_draws is not None else None),
                                     night_fraction=setup.night_fraction)
                      for i, p in enumerate(per_draw)])
    if flux_draws is not None and not (quantity != "rate" and len(comps) == 1):  # one flux cancels in a ratio
        sampled(flux_label(setup), [quantity_value(quantity, setup.period, *combine(nominal, comps, m),
                                                   night_fraction=setup.night_fraction)
                                    for m in flux_draws])
    # rows in the order of the calculator's steps (B1 oscillation parameters, B2 fluxes, B4 nuclear strengths,
    # B5 statistics and detector), then the total; the model ranges likewise (B2 solar model, B3 Earth, B4)
    for source, sigma in level_sigmas(inputs, probabilities, setup, params, quantity, central, night):
        z = rng.standard_normal(n)  # one Gaussian draw per source: its row and its share of the total
        sampled(source, central + sigma * z)
        total = total + sigma * z
    stat = statistical_sigma(quantity, setup.period, day0, night0, setup.exposure, ref0, setup.night_fraction)
    if stat is not None:
        sampled(f"statistics ({setup.exposure:g} kt yr)", central + stat * rng.standard_normal(n))
        total = total + stat * rng.standard_normal(n)
    for source, sigma in detector_sigmas(inputs, probabilities, setup, params, quantity, central, night):
        z = rng.standard_normal(n)
        sampled(source, central + sigma * z)
        total = total + sigma * z
    for source, sigma in earth_density_sigmas(inputs, probabilities, setup, params, quantity, central, night):
        z = rng.standard_normal(n)
        sampled(source, central + sigma * z)
        total = total + sigma * z
    sampled("total sampled", total)

    for scope, kind in (("current", "model range"), ("all", "legacy spread"))[:2 if legacy else 1]:
        for choice in ranges:
            options = alternatives(inputs, setup, choice, scope)
            if choice == "earth_model" and not night:
                options = []
            if len(options) < 2 or (scope == "all" and options == alternatives(inputs, setup, choice)):
                continue
            fixed = {"profile_model": setup.solar_model} if choice == "solar_model" and solar_range == "fluxes" else {}
            values = [value(s=setup.replace(**{choice: o}, **fixed)) for o in options]
            low, high = min(values), max(values)
            if high - low <= (1e-12 if scope == "current" else 1e-5) * abs(central):
                continue  # e.g. the solar model when the only flux is measured; the Earth model for a rate
            label = "40Ar nuclear model" if choice == "xsec_model" and setup.channel == "cc_nue_ar40" \
                else RANGE_LABELS[choice]
            rows.append(dict(Source=label, Kind=kind, Central=central, Sigma=np.nan,
                             Relative=_relative(max(high - central, central - low), central), Low=low, High=high))
    return rows, samples


DETECTOR_SOURCES = ("energy_scale_error", "resolution_error", "normalisation_error")


def detector_sigmas(inputs, probabilities, setup, params, quantity, central, night):
    """[(source, sigma)] of the detector uncertainties that are set: the quantity at
    the energy scale (or resolution) shifted by +-1 sigma, half the difference; the
    normalisation scales a rate (and cancels in A_DN)."""
    def value(s):
        per = component_totals(inputs, probabilities, s, oscillation(params), night)
        return quantity_value(quantity, s.period, *combine(per, list(s.components)), night_fraction=s.night_fraction)

    out = []
    if setup.energy_scale_error > 0:
        e = setup.energy_scale_error
        up, down = (value(setup.replace(energy_scale=setup.energy_scale * (1 + k * e))) for k in (1, -1))
        out.append((f"energy scale (±{100 * e:g} %)", abs(up - down) / 2))
    if setup.resolution_error > 0 and setup.smearing_table is None:  # an imported matrix has no sigma to scale
        r = setup.resolution_error
        up, down = (value(setup.replace(resolution_scale=setup.resolution_scale * (1 + k * r))) for k in (1, -1))
        out.append((f"energy resolution (±{100 * r:g} %)", abs(up - down) / 2))
    if setup.normalisation_error > 0 and quantity == "rate":
        out.append((f"detector normalisation (±{100 * setup.normalisation_error:g} %)",
                    abs(central) * setup.normalisation_error))
    return out


def earth_density_sigmas(inputs, probabilities, setup, params, quantity, central, night):
    """[(source, sigma)] of the matter density near the detector (reference/earth/near_detector_density.yaml,
    snufish.earth_density): the quantity with each term at +-1 sigma, half the difference. Only when the night
    enters and the provider solves radial ``regions:`` models (``solves_regions``, as ExactProbabilities; the
    app's tables do not), for a radial Earth model with regions (prem_crust1, prem_full, prem_four)."""
    if not night or not getattr(probabilities, "solves_regions", False):
        return []
    from . import earth_density  # repository files and the B3 driver: not part of the web engine

    def value(s):
        per = component_totals(inputs, probabilities, s, oscillation(params), night)
        return quantity_value(quantity, s.period, *combine(per, list(s.components)), night_fraction=s.night_fraction)

    out = []
    for label, text, models in earth_density.variants(setup.earth_model, setup.site):
        up, down = (value(setup.replace(earth_model=m)) for m in models)
        out.append((f"Earth density: {label} (±{text})", abs(up - down) / 2))
    return out


def level_sigmas(inputs, probabilities, setup, params, quantity, central, night):
    """[(source, sigma)] of measured nuclear strengths, when the cross-section model has
    them: one table per level with its B(GT) raised by 1 sigma (sigma is linear in each),
    levels independent, so sigma^2 = sum of the squared shifts of the quantity."""
    if setup.channel == "es":
        return []
    levels = inputs.data.get("xsec_levels", {}).get(setup.channel, {}).get(setup.xsec_model)
    if not levels:
        return []
    def value(s):
        per = component_totals(inputs, probabilities, s, oscillation(params), night)
        return quantity_value(quantity, s.period, *combine(per, list(s.components)), night_fraction=s.night_fraction)
    variance = sum((value(setup.replace(xsec_model=level["name"])) - central) ** 2 for level in levels)
    return [(f"measured B(GT) ({len(levels)} levels)", float(np.sqrt(variance)))]


def _relative(error, central):
    return error / abs(central) if central != 0 else np.nan


def _draws(inputs, setup, params, n, seed):
    """(rng, oscillation draws, flux multipliers): the same for a budget and
    the spectra of one seed."""
    rng = np.random.default_rng(seed)
    osc_draws = sample_oscillation(params, rng, n)
    return rng, osc_draws, sample_fluxes(inputs, rng, setup.solar_model, list(setup.components), n, setup.b8_flux)


def spectra(inputs, probabilities, setup, params, n=400, seed=1, night=True):
    """Rates per kton-year in display bins of observed energy: dict(edges,
    observable, components={c: {"day", "night"}} at the central parameters,
    day/night totals, and draws_day/draws_night [n, bins] of the totals for the
    sampled oscillation parameters and fluxes (the draws of ``budget`` with the
    same seed)."""
    check(inputs, setup)
    _, display = observed_edges(setup.threshold)
    comps = list(setup.components)
    _, osc_draws, flux_draws = _draws(inputs, setup, params, n, seed)

    def total(per, multipliers=None):
        m = np.ones(len(comps)) if multipliers is None else multipliers
        day = sum(m[k] * per[c]["day"] for k, c in enumerate(comps))
        return day, (sum(m[k] * per[c]["night"] for k, c in enumerate(comps)) if night else None)

    nominal = component_spectra(inputs, probabilities, setup, oscillation(params), night)
    draws = [total(component_spectra(inputs, probabilities, setup, o, night),
                   None if flux_draws is None else flux_draws[i]) for i, o in enumerate(osc_draws)]
    day, nite = total(nominal)
    return dict(edges=display, observable=observable(setup.channel), components=nominal, day=day, night=nite,
                draws_day=np.array([d for d, _ in draws]),
                draws_night=np.array([x for _, x in draws]) if night else None)


# ---------------------------------------------------------------- tables

def _cell(axis, x):
    """Index of the lower grid point and fraction to the next; clamped to the grid."""
    x = min(max(x, axis[0]), axis[-1])
    i = int(np.clip(np.searchsorted(axis, x, side="right") - 1, 0, len(axis) - 2))
    return i, (x - axis[i]) / (axis[i + 1] - axis[i])


def _bilinear(x_axis, y_axis, values, x, y):
    i, tx = _cell(x_axis, x)
    j, ty = _cell(y_axis, y)
    return ((1 - tx) * (1 - ty) * values[i, j] + tx * (1 - ty) * values[i + 1, j]
            + (1 - tx) * ty * values[i, j + 1] + tx * ty * values[i + 1, j + 1])


def read_table(directory, name):
    """{key: array} of a table written by ``snufish.export.write_table``."""
    directory = Path(directory)
    with (directory / f"{name}.json").open() as handle:
        meta = json.load(handle)
    out = {k: np.array(v) for k, v in meta["values"].items()}
    data = np.fromfile(directory / meta["bin"], dtype="<f4")
    for key, entry in meta["arrays"].items():
        start = entry["offset"] // 4
        out[key] = data[start:start + int(np.prod(entry["shape"]))].reshape(entry["shape"])
    return out


class TableProbabilities:
    """Probabilities interpolated from an app bundle: bilinear in
    (sin^2 theta12, Delta m^2_21), linear in log E (day) or E (night). The
    tables are computed at the default theta13, theta23, delta and Delta m^2_31.
    theta13 is followed as nu_3 decouples: F_1,2 and P_1e,2e scale with
    cos^2 theta13, F_3 and P_3e with sin^2 theta13 (P_ee = c13^4 P_ee^2nu + s13^4,
    without the c13^2 in the matter potential); the others enter only through
    |U_ei|^2. Points outside the grid are clamped to its edge and counted in
    ``clamped``."""

    def __init__(self, directory, reference_s13=None):
        self.directory = Path(directory)
        self._tables = {}
        self.clamped = 0
        if reference_s13 is None:  # the theta13 the tables were made with: the registry default
            with (self.directory / "inputs.json").open() as handle:
                reference_s13 = json.load(handle)["parameter_sets"]["defaults"]["sin2_theta13"]["value"]
        self.reference_s13 = reference_s13

    def _theta13(self, osc):
        """(cos^2 ratio, sin^2 ratio) of theta13 to the tables'."""
        s13 = osc["sin2_theta13"]
        return (1 - s13) / (1 - self.reference_s13), s13 / self.reference_s13

    def _load(self, name):
        if name not in self._tables:
            self._tables[name] = read_table(self.directory, name)
        return self._tables[name]

    def _point(self, table, osc):
        s12, dm21 = osc["sin2_theta12"], osc["dm2_21_eV2"] * 1e5
        if not (table["s12"][0] <= s12 <= table["s12"][-1] and table["dm21"][0] <= dm21 <= table["dm21"][-1]):
            self.clamped += 1
        return s12, dm21

    def day(self, osc, solar_model, component, energies):
        t = self._load(f"day_{solar_model}")
        table_e = t[f"energy_{component}"]
        F12 = _bilinear(t["s12"], t["dm21"], t[f"F_{component}"], *self._point(t, osc))  # [E, 2]
        log_e = np.log(np.clip(energies, table_e[0], table_e[-1]))
        c, _ = self._theta13(osc)
        F1, F2 = (c * np.interp(log_e, np.log(table_e), F12[:, i]) for i in (0, 1))
        return np.stack([F1, F2, 1 - F1 - F2], axis=-1)

    def night(self, osc, earth_model, site):
        t = self._load(f"night_{earth_model}")
        s = list(t["sites"]).index(site)
        c, s3 = self._theta13(osc)
        return t["energy"], _bilinear(t["s12"], t["dm21"], t["P"][s], *self._point(t, osc)) * np.array([c, c, s3])
