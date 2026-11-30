# Python API

What is public and stable in SNUfish's Python code, and how to use it from a
script or a notebook. Everything not listed here is internal and may change
in any release ([compatibility.md](compatibility.md)); each module's
`__all__` holds its public names, and `tests/test_api.py` checks that every
one of them is listed on this page.

SNUfish reads its inputs from the repository: run from inside a checkout, or
set `SNUFISH_ROOT` to one (`pip install -e .` installs the code). Night and
annual rates need the NuFast-Earth driver
(`make -C contributions/nufast-earth/scripts`, after
`git submodule update --init`); without it, pass `night=False` for day-only
results.

## Inline use: `snufish.rate`, `snufish.spectrum`, `snufish.cross_section`

Three functions over the engine that the command line, the scripts and the
web page use: they add no physics. They print nothing, read the inputs once
per process (about 0.5 s; a day rate then takes about 0.1 s) and raise
exceptions: `ValueError` for a setup that does not go together (with what is
allowed), `TypeError` for an unknown keyword (with the closest names),
`snufish.NightUnavailableError` when the night needs a driver that is not
built.

Units are the engine's: rates per kt·yr of target material, energies in MeV,
cross sections in cm² per target (per electron for ES), oscillation
parameters by their engine names (`sin2_theta12`, `dm2_21_eV2` in eV², …).

### Rates

```python
>>> import snufish
>>> r = snufish.rate("es", "water", threshold=3.49, night=False)
>>> r
Rate(day=687.56..., night=nan, annual=nan, adn=nan, no_oscillation=1538.07..., unit='per kt-yr')
>>> r.params["dm2_21_eV2"]          # NuFIT 6.1, the default parameter set
7.53e-05
>>> round(snufish.rate("es", "water", threshold=3.49, night=False, params={"dm2_21_eV2": 6.1e-5}).day, 1)
669.4

```

`snufish.rate(channel, detector, *, parameter_set="nufit61_global",
params=None, night=True, probabilities=None, **setup)`:

- `channel`, `detector`: `water` (es, cc_nue_o16), `argon` (es, cc_nue_ar40,
  nc_ar40), `scintillator_pc`, `scintillator_lab` (es), `heavy_water` (es,
  cc_nue_d, nc_d).
- Every field of `snufish.engine.Setup` is a keyword: `components` (default
  `("B8",)` only: add `"hep"` for the ⁸B + hep rates of the DUNE tables),
  `solar_model` (default `b23_mb22m`), `site`, `earth_model`, `xsec_model`,
  `es_model`, `threshold` (observed energy), `nu_threshold` (neutrino
  energy), `night_fraction`, the detector response (`resolution_a`,
  `efficiency`, `smearing_table`, …). [usage.md](usage.md#python-api) lists
  them.
- `parameter_set`: a set of `reference/oscillation/parameter_sets.yaml`
  (`None`: its defaults only); `params`: overrides, `{name: value}`.
- `night=False`: the day only, no driver needed; `night`, `annual` and `adn`
  are then NaN.
- `probabilities`: a provider, e.g.
  `snufish.export.ExactProbabilities(night_mode="solar")` (the SOLAR
  analysis's night) or `snufish.engine.TableProbabilities("build/app")` (the
  web page's interpolated tables); default: the exact solvers with B3's
  night.

It returns a frozen `snufish.Rate`: `day`, `night`, `annual`
((1 − f) day + f night, f = `setup.night_fraction`), `adn`
(2 (N − D) / (N + D)), `no_oscillation` (every neutrino a ν<sub>e</sub>, at
1 AU), `per_component` (`{component: {"day", "night", "ref"}}`), `setup`
(the `engine.Setup`), `params` (the central values used), `unit` and
`to_dict()`.

A threshold scan in a loop:

```python
>>> for t in (0, 5, 8, 10):
...     r = snufish.rate("cc_nue_ar40", "argon", components=("B8", "hep"),
...                      xsec_model="ar40_marley1_allowed", threshold=t, night=False)
...     print(t, round(r.day, 1))
0 2351.3
5 2256.1
8 1420.9
10 541.0

```

(`threshold` is on the visible energy E<sub>ν</sub> − Q, the electron plus
the de-excitation gammas; a cut on the electron alone, T<sub>e</sub>, takes
`smearing_table=snufish.engine.electron_smearing(...)` as in
`scripts/dune_phase1_rates.py`; that builder is internal, not frozen.)

The DUNE solar Phase I numbers (CC 2416, ES 1081, NC 105.7 per kt·yr above
E<sub>ν</sub> = 5 MeV, annual) come out of `snufish.rate` with the script's
settings; `tests/test_api.py` checks every cut of the script this way:

```python
from snufish.export import ExactProbabilities

solar = dict(parameter_set="nufit60_global", probabilities=ExactProbabilities(night_mode="solar"),
             params={"dm2_21_eV2": 6e-5, "sin2_theta12": 0.304, "sin2_theta13": 0.022, "dm2_31_eV2": 2.515e-3},
             solar_model="b16_gs98", components=("B8", "hep"), site="SURF", earth_model="prem_full",
             night_fraction=0.507, nu_threshold=5.0)
snufish.rate("cc_nue_ar40", "argon", xsec_model="ar40_marley1_allowed", **solar).annual   # 2416.1
snufish.rate("es", "argon", **solar).annual                                               # 1081.3
snufish.rate("nc_ar40", "argon", **solar).annual                                          # 105.74
```

### Spectra

```python
>>> s = snufish.spectrum("cc_nue_ar40", "argon", components=("B8", "hep"),
...                      xsec_model="ar40_marley1_allowed", night=False)
>>> s.observable
'Visible energy E_nu - Q (MeV)'
>>> len(s.edges), round(float(s.day.sum()), 1)        # 55 bins; the sum is the rate
(56, 2351.3)
>>> round(float(s.centres[s.per_mev("day").argmax()]), 2)
8.46

```

`snufish.spectrum` takes the arguments of `rate` and returns a
`snufish.Spectrum`: `edges` (MeV: 0, then 16 bins per decade from 0.01 to
25 MeV, the display bins of the web page), `day`, `night` and `annual` (the
rate in each bin, per kt·yr; read-only arrays), `observable` (the axis: T
for ES, E<sub>ν</sub> − Q for CC, E<sub>ν</sub> for NC on ⁴⁰Ar),
`per_component`, `setup`, `params`, `centres`, `per_mev(period)` and
`to_dict()`. For a plot:

```python
import matplotlib.pyplot as plt

plt.stairs(s.per_mev("day"), s.edges)
plt.xscale("log"); plt.xlabel(s.observable); plt.ylabel("Interactions / (kt yr MeV)")
```

### Cross sections

```python
>>> import numpy as np
>>> E = np.array([5.0, 10.0, 15.0])
>>> (snufish.cross_section("cc_nue_ar40", E, "ar40_marley1_allowed") / 1e-42).round(3)
array([ 0.185,  7.241, 29.23 ])
>>> (snufish.cross_section("es", E, flavour="numu", t_min=3.49) / 1e-45).round(2)   # recoils above 3.49 MeV, BKS
array([ 1.75,  9.  , 16.59])

```

`snufish.cross_section(channel, energy, model="default", *, es_model="bks",
flavour="nue", t_min=0.0)` returns σ(E) in the shape of `energy`: the table
the rates use (linear in E, zero outside the table and below the threshold),
or for ES the cross section per electron with recoils above `t_min`
(`es_model` `bks`, `tree` or `snowglobes`; `flavour` `nue`, `numu` or
`nutau`). The models of a channel:
`snufish.api.inputs().xsec_models("cc_nue_ar40")`.

## The public surface

| Module | Public names |
|---|---|
| `snufish` | `rate`, `spectrum`, `cross_section`, `Rate`, `Spectrum`, `NightUnavailableError`, `__version__` |
| `snufish.api` | the above, and `inputs` (the engine's inputs of the repository, built once per process) |
| `snufish.engine` | `Inputs`, `Setup` and its fields, `Table`, `TableProbabilities`, `check`, `parameters`, `oscillation`, `component_totals`, `component_spectra`, `combine`, `totals`, `flux_summary`, `quantity_value`, `statistical_sigma`, `budget`, `spectra`, `cross_section`; the constants `PARAMETERS`, `PERIODS`, `QUANTITY_NAMES`, `ES_MODELS`, `STATUSES` |
| `snufish.export` | `collect_inputs`, `ExactProbabilities` |
| `snufish.spec` | `load_spec`, `Spec`, `pmns`, `available_benchmarks` |
| `snufish.contribution` | `load_contribution`, `find_contributions`, `validate`, `write_contribution`, `load_response` |

Internal: every name starting with `_`; the internals of `build`,
`sections`, `pkl`, `scan` and `uncertainty` (their interface is the command
line); `crust`, `earth3d`, `plotipus_plugin`, `paths`; in `engine`, the T<sub>e</sub>
smearing builder `electron_smearing` (public once someone needs it). The lower-level
reference solvers listed in [usage.md](usage.md#python-api) stay usable but
are not frozen.
