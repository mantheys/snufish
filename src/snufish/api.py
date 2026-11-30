"""Inline interface: rates and cross sections from a script or a notebook.

    import snufish

    r = snufish.rate("cc_nue_ar40", "argon", components=("B8", "hep"), nu_threshold=5.0, site="SURF")
    r.annual, r.day, r.night, r.adn           # per kt-yr, A_DN = 2 (N - D) / (N + D)

    s = snufish.spectrum("es", "water", threshold=3.49)
    s.edges, s.annual, s.per_mev()            # MeV bin edges, rate per bin, per MeV

    sigma = snufish.cross_section("cc_nue_ar40", [5.0, 10.0, 15.0])   # cm^2 per 40Ar

All three are thin wrappers over :mod:`snufish.engine`, the code behind the command line, the scripts and (ported)
the web page: they add no physics. They print nothing, write nothing beyond what the engine's inputs need
(``snufish.export.collect_inputs`` builds ``build/data/B4_Sigma.parquet`` once if it is missing) and raise
exceptions: ``ValueError`` for a setup that does not go together, ``TypeError`` for an unknown keyword,
:class:`NightUnavailableError` when the night is asked for and the NuFast-Earth driver is not built.

The inputs are read from the repository (``SNUFISH_ROOT`` or the working directory upwards), once per
process.
"""

import difflib
import functools
import math
from dataclasses import dataclass, field, fields
from types import MappingProxyType

import numpy as np

from . import engine
from .paths import repo_root

__all__ = ["NightUnavailableError", "Rate", "Spectrum", "cross_section", "inputs", "rate", "spectrum"]

DEFAULT_PARAMETER_SET = "nufit61_global"
SETUP_FIELDS = tuple(f.name for f in fields(engine.Setup))


class NightUnavailableError(RuntimeError):
    """The night (or annual) rate needs the NuFast-Earth driver, which is not built."""


@dataclass(frozen=True)
class Rate:
    """Interaction rates per kt-yr of target material, summed over ``setup.components``.

    ``day``, ``night`` and ``annual`` ((1 - f) day + f night, f = ``setup.night_fraction``) are the observed
    rates (after the detector response of ``setup``); ``no_oscillation`` is the rate without oscillations
    (every neutrino a nu_e, at 1 AU: the denominator of the engine's "ratio"). ``night``, ``annual`` and ``adn`` are NaN when
    computed with ``night=False``. ``per_component``: {component: {"day", "night", "ref"}}, as
    :func:`snufish.engine.component_totals` gives it. ``params``: the oscillation parameters used (central
    values)."""
    day: float
    night: float
    annual: float
    adn: float
    no_oscillation: float
    per_component: MappingProxyType = field(repr=False)
    setup: engine.Setup = field(repr=False)
    params: MappingProxyType = field(repr=False)
    unit: str = "per kt-yr"

    def to_dict(self):
        """Plain dict (the setup as a dict of its fields), for JSON or a DataFrame row."""
        return {"day": self.day, "night": self.night, "annual": self.annual, "adn": self.adn,
                "no_oscillation": self.no_oscillation, "unit": self.unit,
                "per_component": {c: dict(v) for c, v in self.per_component.items()},
                "params": dict(self.params),
                "setup": {name: getattr(self.setup, name) for name in SETUP_FIELDS}}


@dataclass(frozen=True, eq=False)
class Spectrum:
    """Rates per kt-yr in each bin of observed energy, summed over ``setup.components``.

    ``edges``: the bin edges (MeV) on the axis ``observable`` (ES: the electron's kinetic energy T; CC: the
    visible energy E_nu - Q; NC on 40Ar: E_nu; NC on d: the capture gamma). ``day``, ``night`` and ``annual``:
    arrays of len(edges) - 1, the rate in each bin (``night`` and ``annual`` NaN with ``night=False``).
    ``per_component``: {component: {"day", "night"}} arrays. The arrays are read-only."""
    edges: np.ndarray = field(repr=False)
    day: np.ndarray = field(repr=False)
    night: np.ndarray = field(repr=False)
    annual: np.ndarray = field(repr=False)
    observable: str
    per_component: MappingProxyType = field(repr=False)
    setup: engine.Setup = field(repr=False)
    params: MappingProxyType = field(repr=False)
    unit: str = "per kt-yr per bin"

    @property
    def centres(self):
        """Bin centres (MeV)."""
        return 0.5 * (self.edges[1:] + self.edges[:-1])

    def per_mev(self, period="annual"):
        """The ``period``'s rates per kt-yr per MeV (each bin over its width)."""
        return getattr(self, period) / np.diff(self.edges)

    def to_dict(self):
        """Plain lists (the setup as a dict of its fields), for JSON."""
        return {"edges": self.edges.tolist(), "day": self.day.tolist(), "night": self.night.tolist(),
                "annual": self.annual.tolist(), "observable": self.observable, "unit": self.unit,
                "per_component": {c: {k: v.tolist() for k, v in d.items()} for c, d in self.per_component.items()},
                "params": dict(self.params), "setup": {name: getattr(self.setup, name) for name in SETUP_FIELDS}}


@functools.lru_cache(maxsize=4)
def _inputs(root):
    from .export import collect_inputs  # reads the specs at import: only when the inputs are first needed

    return engine.Inputs(collect_inputs())


def inputs():
    """The engine's inputs (:class:`snufish.engine.Inputs`) of the repository, built once per process."""
    return _inputs(str(repo_root().resolve()))


@functools.lru_cache(maxsize=1)
def _exact():
    from .export import ExactProbabilities

    return ExactProbabilities()


def _setup(setup_fields):
    unknown = [k for k in setup_fields if k not in SETUP_FIELDS]
    if unknown:
        hints = {k: difflib.get_close_matches(k, SETUP_FIELDS, n=3) for k in unknown}
        text = "; ".join(f"{k!r}" + (f" (did you mean {', '.join(v)}?)" if v else "") for k, v in hints.items())
        raise TypeError(f"unknown keyword {text}; the setup fields are: {', '.join(SETUP_FIELDS)}")
    if isinstance(setup_fields.get("components"), (list, str)):
        c = setup_fields["components"]
        setup_fields = {**setup_fields, "components": (c,) if isinstance(c, str) else tuple(c)}
    return engine.Setup(**setup_fields)


def rate(channel="es", detector="water", *, parameter_set=DEFAULT_PARAMETER_SET, params=None, night=True,
         probabilities=None, **setup):
    """Rates of one detection channel in one detector (a :class:`Rate`, per kt-yr).

    ``channel`` and ``detector``: as in :class:`snufish.engine.Setup` (``"es"``, ``"cc_nue_ar40"``,
    ``"nc_ar40"``, ``"cc_nue_o16"``, ``"cc_nue_d"``, ``"nc_d"``; ``"water"``, ``"argon"``,
    ``"scintillator_pc"``, ``"scintillator_lab"``, ``"heavy_water"``). Every other field of ``Setup`` is a
    keyword: ``components``, ``solar_model``, ``site``, ``earth_model``, ``xsec_model``, ``es_model``,
    ``threshold`` (MeV of observed energy), ``nu_threshold`` (MeV of neutrino energy), ``night_fraction``,
    the detector response...

    ``parameter_set``: a set of reference/oscillation/parameter_sets.yaml (None: its defaults only);
    ``params``: overrides, {name: value} in the engine's names and units (``sin2_theta12``, ``dm2_21_eV2``
    in eV^2, ...). ``night=False`` computes the day only (no NuFast-Earth driver needed); ``night``,
    ``annual`` and ``adn`` are then NaN. ``probabilities``: a provider (``snufish.export.ExactProbabilities``
    with other options, ``snufish.engine.TableProbabilities``); default: the exact solvers, B3's night.
    """
    s, p, per = _run(engine.component_totals, channel, detector, parameter_set, params, night, probabilities, setup)
    day, nite, ref = engine.combine(per, list(s.components))
    day, nite, ref = float(day), float(nite), float(ref)
    if night:
        annual = engine.quantity_value("rate", "annual", day, nite, night_fraction=s.night_fraction)
        adn = engine.quantity_value("adn", "annual", day, nite)
    else:
        nite = annual = adn = math.nan
    return Rate(day=day, night=nite, annual=float(annual), adn=float(adn), no_oscillation=ref,
                per_component=MappingProxyType({c: MappingProxyType(dict(v)) for c, v in per.items()}),
                setup=s, params=_frozen_params(p))


def spectrum(channel="es", detector="water", *, parameter_set=DEFAULT_PARAMETER_SET, params=None, night=True,
             probabilities=None, **setup):
    """Rates per kt-yr in bins of observed energy (a :class:`Spectrum`), the spectra of the calculator's
    plots. Same arguments as :func:`rate`. The bins are the engine's display bins (0, then 16 per decade from
    0.01 to 25 MeV) on the channel's observed axis (``Spectrum.observable``); each array holds the rate in a
    bin, not per MeV (``Spectrum.per_mev`` divides by the widths). Their sums are the rates of :func:`rate`
    for the same arguments."""
    s, p, per = _run(engine.component_spectra, channel, detector, parameter_set, params, night, probabilities, setup)
    comps = list(s.components)
    day = _readonly(sum(per[c]["day"] for c in comps))
    if night:
        nite = _readonly(sum(per[c]["night"] for c in comps))
        annual = _readonly((1 - s.night_fraction) * day + s.night_fraction * nite)
    else:
        nite = annual = _readonly(np.full_like(day, np.nan))
    components = MappingProxyType({c: MappingProxyType({k: _readonly(v) if v is not None else nite
                                                        for k, v in per[c].items()}) for c in comps})
    edges = _readonly(engine.setup_edges(inputs(), s)[1])
    return Spectrum(edges=edges, day=day, night=nite, annual=annual, observable=engine.observable(s.channel),
                    per_component=components, setup=s, params=_frozen_params(p))


def _run(compute, channel, detector, parameter_set, params, night, probabilities, setup):
    data = inputs()
    s = _setup(dict(setup, channel=channel, detector=detector))
    engine.check(data, s)
    p = engine.parameters(data, parameter_set, params)
    provider = _exact() if probabilities is None else probabilities
    try:
        return s, p, compute(data, provider, s, engine.oscillation(p), night=night)
    except FileNotFoundError as error:
        if night and "not built" in str(error):  # scan._nufast_driver
            raise NightUnavailableError(f"{error}; or pass night=False for the day only") from error
        raise


def _frozen_params(p):
    return MappingProxyType({k: v["value"] for k, v in p.items()})


def _readonly(values):
    a = np.array(values, dtype=float)
    a.flags.writeable = False
    return a


def cross_section(channel, energy, model="default", *, es_model="bks", flavour="nue", t_min=0.0):
    """sigma(E) in cm^2 per target (ES: per electron) at neutrino energies ``energy`` (MeV, a number or an
    array; returns the same shape), the cross section the rates use (:func:`snufish.engine.cross_section`).

    ``model``: the nuclear model of a CC or NC channel (a B4 variant, e.g. ``"ar40_marley1_allowed"``;
    ``"default"``: the channel's default). ES: ``es_model`` ``"bks"`` (radiative corrections), ``"tree"`` or
    ``"snowglobes"``, ``flavour`` ``"nue"`` or ``"numu"`` (nu_tau as nu_mu), recoils above ``t_min`` MeV."""
    data = inputs()
    if channel != "es":
        if channel not in data.xsec:
            raise ValueError(f"channel {channel!r} is not available; choose one of: es, {', '.join(data.xsec)}")
        if model not in data.xsec_models(channel):
            raise ValueError(f"model {model!r} of {channel} is not available; choose one of: "
                             f"{', '.join(data.xsec_models(channel))}")
    else:
        if es_model not in engine.ES_MODELS:
            raise ValueError(f"es_model {es_model!r} is not available; choose one of: {', '.join(engine.ES_MODELS)}")
        if flavour == "nutau":
            flavour = "numu"
        if flavour not in ("nue", "numu"):
            raise ValueError(f"flavour {flavour!r} is not available; choose one of: nue, numu, nutau")
    e = np.asarray(energy, dtype=float)
    if np.any(e <= 0) or not np.all(np.isfinite(e)):
        raise ValueError("energies must be finite and > 0 (MeV)")
    return engine.cross_section(data, channel, e.ravel(), model, es_model, flavour, t_min).reshape(e.shape)
