# Usage

## Installation

```bash
git clone --recurse-submodules https://github.com/mantheys/snufish && cd snufish
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,plots]"          # plots: plotipus; dev: pytest
```

Python ≥ 3.10; the package needs NumPy, pandas, PyArrow, PyYAML and SciPy
(for the BKS radiative corrections). The repository root is found by
walking up from the working directory to the folder holding `benchmarks/`,
or set with `SNUFISH_ROOT`.

Everything that runs the night solver needs the NuFast-Earth driver:

```bash
git submodule update --init                    # if cloned without --recurse-submodules
make -C contributions/nufast-earth/scripts     # builds b2_driver and b3_driver
```

The other tools' contributions are committed data; only regenerating them
needs the tools. Each is pinned (versions in `catalogue/tools/`):

```bash
# PEANUTS 1.7: the submodule contributions/peanuts/scripts/PEANUTS, run from its checkout
pip install -r contributions/peanuts/scripts/requirements.txt    # numba, mpmath
(cd contributions/peanuts/scripts && python run_b2.py && python run_b3.py)
# nuSQuIDS 1.13.3 on SQuIDS 1.3.1: build_nusquids.sh clones and builds both into scripts/local
# (needs g++, GSL and HDF5 headers: apt install libgsl-dev libhdf5-dev)
(cd contributions/nusquids/scripts && make && python run_b3.py --jobs 8)    # hours: GSL on continuous PREM
```

## Command line

| Command | Does | Needs |
|---|---|---|
| `snufish validate [paths…]` | check contributions against their specs (all by default) | — |
| `snufish build` | validate, then write plotipus frames to `build/data/` | — |
| `snufish reference <B2_sun\|B3_earth\|B4_xsec>` | recompute the SNUfish reference contribution | — |
| `snufish scan` | solar observables against Δm²₂₁ and at each parameter set | NuFast-Earth driver |
| `snufish status` | which inputs are the state of the art, legacy or approximations (`reference/status.yaml`) | — |
| `snufish budget` | error budgets of the ⁸B rates and A<sub>DN</sub> | `build`, NuFast-Earth driver (or `--tables`) |
| `snufish export-app` | inputs and probability tables of the web page | `build`, NuFast-Earth driver |
| `snufish export-sections` | `sections.json` of the benchmark pages: what each benchmark contributes to the uncertainty | `export-app`, `build` |

### `snufish validate`

```bash
snufish validate                                       # every contribution
snufish validate contributions/nufast-earth/B3_earth/1.2.0-3-g327586d
snufish validate --benchmark B4_xsec
snufish validate --extra ../private/contributions      # also contributions kept elsewhere
```

Prints `ok` or `INVALID` per contribution with each problem; exits 1 if any
is invalid. The checks are listed in
[architecture.md](architecture.md#validation).

### `snufish build`

```bash
snufish build                                # everything
snufish build --benchmark B3_earth B2_sun    # some benchmarks (the solar models and the combinations always run)
snufish build --extra ../private/contributions --skip_invalid --out /tmp/data
```

Writes the frames below. Stops at the first invalid contribution unless
`--skip_invalid`.

### `snufish scan`

```bash
snufish scan --dm2_min 4 --dm2_max 10 --dm2_step 0.2 --site Kamioka --solar_model b16_gs98
plotipus run scan
```

Δm²₂₁ in 10⁻⁵ eV². Writes `Scan_DM21` and `Scan_Sets`
([methods.md](methods.md#snufish-scan)).

### `snufish budget`

```bash
snufish budget --sets juno_2025 solar_global_2024 --solar_model b23_mb22m --n 400 --seed 1
snufish budget --tables build/app            # the app tables instead of the exact solvers
plotipus run budget
```

Writes `Budget`, `Budget_Samples` and `Budget_Predictions`
([methods.md](methods.md#snufish-budget)). Model ranges run over the
state-of-the-art models; a legacy solar model or parameter set is
accepted, with a note.

### `snufish export-app`

```bash
snufish export-app --out build/app                       # ~3 min on 8 cores
snufish export-app --s12 0.24 0.38 0.01 --dm21 3 11 0.2  # the (sin^2 theta12, Delta m^2_21) grid
snufish export-app --inputs-only                         # rewrite inputs.json only
snufish export-app --jobs 4
```

Writes `inputs.json`, `day_<solar model>.{json,bin}`,
`night_<Earth model>.{json,bin}` and a manifest
([methods.md](methods.md#app-tables)).

### `snufish export-pkl`

```bash
snufish export-pkl                                  # build/pkl/theory/Solar_Neutrino_Spectrum.pkl, B16-GS98
snufish export-pkl --solar_model b23_mb22m          # any B2 solar model
snufish export-pkl --period day --parameter_set juno_2025   # nu_e flux in the detector (x P_ee by day)
snufish export-pkl --period annual --site SURF      # night and annual: through the Earth (NuFast-Earth driver)
plotipus line --path theory --datafile Solar_Neutrino_Spectrum -i Source -x Energy -y Flux --logx --logy --exact
```

The solar neutrino spectrum as a plotipus pickle in the layout of the DUNE
papers (left panel of the LOWE reconstruction paper's fig. 1): one row per
component with arrays `Flux` and `Energy`, `Source` (`pp pep b7 b8 n13 o15 f17 hep`)
and `Plot` (the solar model). Continua are in cm<sup>-2</sup> s<sup>-1</sup> MeV<sup>-1</sup>; lines
(<sup>7</sup>Be, pep) are `Energy = [E, E]`, `Flux = [0, F]` with F in cm<sup>-2</sup> s<sup>-1</sup>, each
<sup>7</sup>Be line its own row. The continua reproduce the paper's pickle to 10<sup>-5</sup>; the paper's
line heights are scaled for display, SNUfish's are the physical fluxes.
`--period none` (default) is the model's flux, flavours summed; `day`, `night` and `annual` multiply by
P<sub>ee</sub>(E). `plotipus` option `--path`/`--datafile` correspond to `--path`/`--datafile` here (`--out` is its `data_root`).

### `snufish export-xsec`

```bash
snufish export-xsec --marley ~/Code/marley   # build/pkl/theory/xs_comparison.pkl
```

The neutrino-argon cross sections of the LOWE reconstruction paper's fig. 2 (`xs_comparison.pkl`, a list of
`Config`, `Flavor`, `Energy`, `XS` in 10<sup>-38</sup> cm<sup>2</sup>, `Interaction`) from 0.5 to 100 MeV (1001
points, log-spaced as SNOwGLoBES's tables), with the settings of DUNE's official MARLEY production
(`roiana_marley_dune.fcl`: MARLEY v1.2.1, `ve40ArCC_Bhattacharya2009.react` and `ES.react`). ν<sub>e</sub> CC on
<sup>40</sup>Ar is `marley xsec` of the checkout given (`--cc_model`, a B4 MARLEY variant; default
`ar40_marley1_allowed`, MARLEY v1.2.1's cross section), not limited to the B4 grid. ES (ν<sub>e</sub>,
ν&#772;<sub>e</sub>, ν<sub>μ</sub>/ν<sub>τ</sub>) is `ES.react`: tree level, per electron, within 3 % of SNOwGLoBES's table.
MARLEY has neither NC nor ν&#772;<sub>e</sub> CC; both are SNUfish's reference tables. NC is SNUfish's default NC model,
the measured discrete 1⁺ strength (Tornow et al. 2025) plus the HF+CRPA continuum of Van Dessel et al. 2019, fig. 8
(`--nc_model`: `vandessel2019` or `tornow2025` for either part, `snowglobes` for the SNOwGLoBES table used until then;
see `docs/status-of-inputs.md`). ν&#772;<sub>e</sub> CC is the HF+CRPA calculation of Van Dessel, Jachowicz &
Nikolakopoulos, PRC 100, 055503 (2019), fig. 9 (`reference/xsec/vandessel2019_nuebar_ar40.yaml`, free g<sub>A</sub>),
zero up to 16 MeV, where the published curve leaves zero (the reaction threshold is 8.50 MeV). No SNOwGLoBES
checkout is needed; until this change the ν&#772;<sub>e</sub> CC row was SNOwGLoBES's `xs_nuebar_Ar40.dat`, which has no
documented source; the new curve is 15–73 % above it from 18 to 100 MeV. `--nuebar_model vandessel2019_quenched`
selects SNUfish's legacy variant, the unnatural-parity strength quenched to g<sub>A</sub> = 1.00 (12–14 % lower;
`snufish status` and `docs/status-of-inputs.md` give its approximations).

### `snufish export-sections`

```bash
snufish export-sections --tables build/app   # a few seconds; writes build/app/sections.json
```

The data of `benchmarks.html`, one page per benchmark. For six reference
observables (⁸B ES in water, ⁸B and hep CC on ⁴⁰Ar, ⁷Be ES in scintillator,
the ES day-night asymmetry, ⁸B + hep NC on ⁴⁰Ar; `sections.OBSERVABLES`) it runs the error budget
on the app tables and assigns every source to the benchmark it comes from:
B1 the oscillation parameters, B2 the fluxes (sampled, and the range between
models with the production profiles fixed) and the density and production
profiles (the range between models with the fluxes fixed), B3 the Earth
model, B4 the cross sections. B2 also gets the shift of three
production-region approximations, computed with the exact B2 solver: every
component on ⁸B's profile, every component at the centre, and one density
for every component (n<sub>e</sub> = 66.7 N<sub>A</sub>/cm³, as in NuFast-Earth's examples).
With them: the curves each page plots and the agreement between tools (B2,
B3: largest difference from the reference; B5: full-chain rates over
SNUfish's folding).

## Scripts

| Script | Does |
|---|---|
| `scripts/import_ssm.py --b23 <dir> --peanuts <dir>` | convert the published solar model tables into `reference/ssm/` and `benchmarks/B2_sun/models.yaml` (inputs read as numbers only) |
| `scripts/crosscheck.py [--exact]` | recompute the published numbers of [crosschecks.md](crosschecks.md) (app tables, or with `--exact` the B2 solver and NuFast-Earth); needs `build/app` |
| `scripts/dune_solar_tables.py [--earth <model>]` | the CC, ES and NC rate tables of DUNE solar analyses in SOLAR's conventions ([dune-solar-tables.md](dune-solar-tables.md)) |
| `scripts/dune_phase1_rates.py [--out <dir>]` | the raw rates of the DUNE solar Phase I paper as LaTeX macros, a table and JSON ([dune-solar-tables.md](dune-solar-tables.md#phase-i-paper)); NuFast-Earth driver needed |
| `scripts/dune_phase1_daynight.py [--out <dir>]` | the CC and ES day-night asymmetries in argon for the Phase I paper, spectrum-weighted, with A<sub>ES</sub>/A<sub>CC</sub> ([dune-solar-tables.md](dune-solar-tables.md#day-night-asymmetry-of-cc-and-es)); NuFast-Earth driver needed |
| `scripts/readme_images.py` | render the README figures (`input/plots/readme_scripts.txt`) in light and dark into `docs/images/` |
| `contributions/<tool>/scripts/run_*.py` | produce a tool's contribution (see each script's docstring for how to build the tool) |

## Plots

`plotipus.toml` points plotipus at `build/data` (data),
`input/plots` (command lists) and `output/` (figures), and loads
`snufish.plotipus_plugin` (axis labels for SNUfish columns).

| `plotipus run …` | Figures | Frames |
|---|---|---|
| `b2` | solar model fluxes, densities, production profiles; F<sub>i</sub>, daytime P<sub>ee</sub> per component, day-night | `B2_*`, `B23_DayNight` |
| `b3` | P<sub>ie</sub> against energy and nadir, maps, night averages, tool differences | `B3_*` |
| `b45` | cross sections, rate spectra and totals, full-chain comparison | `B4_Sigma`, `B5_*` |
| `scan` | observables against Δm²₂₁ | `Scan_*` |
| `budget` | error budgets and predictions | `Budget*` |
| `readme` | the README figures | various |
| `app` | the calculator's figures, from its download | the downloaded Parquet |

Add `--jobs N` to render in parallel.

## Output frames

All in `build/data/`, one row per series with arrays in the cells.

| Frame | Columns |
|---|---|
| `B2_Fluxes` | Model, Family, Composition, Component, Flux, RelativeFlux, RelativeFluxError |
| `B2_Profiles` | Model, Family, Composition, Radius, LogNe |
| `B2_Production` | Model, Family, Composition, Component, Radius, Density |
| `B2_Energy` | Tool, Version, Label, Variant, Quantity, RadiusBin, Energy, Fraction |
| `B2_Average` | Tool, Version, Label, Variant, Component, Energy, F1, F2, F3, PeeDay |
| `B3_Energy` | Tool, Version, Label, Variant, Quantity, Nadir, Energy, Probability, Regeneration |
| `B3_Nadir` | Tool, Version, Label, Variant, Quantity, EnergyBin, CosNadir, Probability, Regeneration |
| `B3_Map` | Tool, Version, Label, Grid, Variant, Quantity, EnergyGrid, CosNadirGrid, ProbabilityGrid, RegenerationGrid |
| `B3_Night` | Tool, Version, Label, Variant, Quantity, Site, Latitude, Energy, Night, Regeneration |
| `B23_DayNight` | Tool, Version, Label, SunVariant, EarthVariant, Site, Component, Energy, PeeDay, PeeNight, ADN |
| `B4_Sigma` | Tool, Version, Label, Variant, Channel, Model, Energy, Sigma, SigmaPerE |
| `B5_Spectrum` | SolarModel, Tool, Version, Label, Variant, Model, Detector, Channel, Component, Binning, Energy, Rate, EnergyLow, EnergyHigh |
| `B5_Totals` | SolarModel, Tool, Version, Label, Variant, Model, Detector, Channel, Component, Total, Above5, Coverage |
| `B5_DayNight` | SolarModel, Tool, Version, Label, Variant, Model, Detector, Channel, Component, EarthModel, EarthTool, Site, Day, Night, Annual, ADN, DayAbove5, NightAbove5, AnnualAbove5, ADNAbove5 |
| `B5_Chain` | Tool, Version, Variant, SolarModel, Detector, Channel, Component, Threshold, Case, Rate, Folded, Coverage, Ratio |
| `B5_Observed` | SolarModel, Detector, Channel, Preset, Component, Threshold, Interactions, Observed, AboveThreshold, TrueAboveThreshold, EnergyLow, EnergyHigh, Energy, Rate, Above |
| `B5_ObservedChain` | Tool, Version, Variant, SolarModel, Response, CrossSection, Case, Detector, Channel, Component, Threshold, Rate, Folded, Ratio, PresetThreshold, RateAbove, FoldedAbove, RatioAbove |
| `Scan_DM21` | EarthModel, Site, SolarModel, Observable, DM21, Value |
| `Scan_Sets` | Set, Label, Kind, EarthModel, Site, DM21, adn_es, adn_pee, pee_10, slope_10, upturn, chi2_quadratic |
| `Budget` | Quantity, Label, Set, SolarModel, Flux, Central, Source, Kind, Sigma, Relative, Low, High |
| `Budget_Samples` | Quantity, Label, Set, SolarModel, Flux, Central, Source, Values |
| `Budget_Predictions` | Quantity, Label, Set, Flux, Value, Series, ValueError-, ValueError+, Position |

## Python API

For rates, spectra and cross sections in one call (`snufish.rate`, `snufish.spectrum`,
`snufish.cross_section`) and the list of public names, see [api.md](api.md). Below: the engine itself.

The engine takes an inputs dict and a probability provider
([architecture.md](architecture.md#engine)). With the app tables:

```python
from snufish import engine

inputs = engine.Inputs.load("build/app/inputs.json")
probs = engine.TableProbabilities("build/app")      # or snufish.export.ExactProbabilities()
setup = engine.Setup(solar_model="b23_mb22m", components=("B8",), detector="water", channel="es",
                     site="Kamioka", earth_model="prem_crust1", threshold=3.49, period="annual")
params = engine.parameters(inputs, "juno_2025")              # custom={"dm2_21_eV2": 6.1e-5} overrides
osc = engine.oscillation(params)

per = engine.component_totals(inputs, probs, setup, osc)          # {component: {"day", "night"}}
day, night, ref = engine.combine(per, list(setup.components))     # ref: the rate without oscillations
adn = engine.quantity_value("adn", setup.period, day, night)      # 2 (N - D) / (N + D)

rows, samples = engine.budget(inputs, probs, setup, params, quantity="adn", n=400, seed=1)
for row in rows:
    print(row["Source"], row["Kind"], row["Sigma"], row["Low"], row["High"])
```

Other entry points: `engine.spectra` (rates in display bins of observed
energy, with sampled bands), `engine.component_spectra`,
`engine.flux_summary`, `engine.check` (validate a setup), `engine.Table`
(an imported efficiency curve or smearing matrix). `Setup` fields are
documented in `src/snufish/engine.py`; the main ones:

| Field | Values |
|---|---|
| `solar_model` | a B2 solar model id |
| `components` | tuple of pp, pep, hep, Be7, B8, N13, O15, F17 |
| `b8_flux` | `model` or `sno_nc` (measured) |
| `site`, `earth_model` | a B3 site; `prem_crust1` (default), `prem_crust1_3d`, `prem_full`, `prem_four`, `prem_prob3` |
| `detector`, `channel` | `water` (es, cc_nue_o16), `argon` (es, cc_nue_ar40, nc_ar40), `scintillator_pc`, `scintillator_lab` (es), `heavy_water` (es, cc_nue_d, nc_d) |
| `es_model`, `xsec_model` | `bks`, `tree`, `snowglobes`; a B4 variant of the channel |
| `period` | `day`, `night`, `annual` |
| `night_fraction` | share of the exposure by night (default 0.5): annual = (1 − f) day + f night, and the statistics split the exposure the same way; SOLAR uses 0.507 at SURF |
| `nu_threshold` | MeV: a cut in true neutrino energy, on top of the observed-energy `threshold` (for tables "above E<sub>ν</sub>"); exact inside a flux interval |
| detector response | `threshold`, `resolution_a`, `resolution_b`, `resolution_poly`, `efficiency`, `efficiency_e50`, `efficiency_width`, `efficiency_table`, `smearing_table` |
| uncertainties | `energy_scale_error`, `resolution_error`, `normalisation_error` (fractions), `exposure` (kt·yr) |

`nc_ar40` (NC on ⁴⁰Ar, all neutrino flavours) is by default the measured
discrete 1⁺ strength (Tornow et al. 2025) plus the HF+CRPA continuum of Van
Dessel et al. 2019 (`snufish.export.nc_ar40_default`; 105.7 per kt·yr for
⁸B + hep above E<sub>ν</sub> = 5 MeV, with the caveats of
`docs/status-of-inputs.md`). `xsec_model` `tornow2025` and `vandessel2019`
select either part, `snowglobes` SNOwGLoBES's table (28.8, the default until
then, legacy). None has a
visible-energy model, so its observed axis is the neutrino energy and
`threshold` is a cut in E<sub>ν</sub>.

`snufish.export.ExactProbabilities(night_mode="solar")` takes the night of
the SOLAR analysis: detector 1.478 km deep, latitude 44.35°, W(η) sampled at
the centres of 80 night bins in cos nadir (SOLAR's 40 bins × 4
oversampling over [−1, 1]); the Earth model is still `setup.earth_model`
(SOLAR's is set in its NuFast-Earth binding, which is not in its
repository). `depth_km`, `latitude_deg` and `nadir_bins` override each
piece. `night_fraction`, `nu_threshold` and the SOLAR night are Python only:
the calculator does not offer them yet.

Lower-level pieces: `snufish.reference.sun.adiabatic_fractions`,
`snufish.reference.earth.probabilities_ie`,
`snufish.reference.xsec.es_total` / `es_above`,
`snufish.reference.radiative.es_differential` / `es_above`,
`snufish.exposure.solar_weight` / `cell_weights`,
`snufish.solar.electron_density` / `production_weights` / `fluxes`,
`snufish.scan.observables`.

## The calculator

[mantheys.github.io/snufish/rates.html](https://mantheys.github.io/snufish/rates.html).

**Steps.** Each step has an "i" button with the sources of what is
selected. Every choice is labelled state of the art, legacy or
approximation, with the reason under the control; the result says
whether every input is current ([status-of-inputs.md](status-of-inputs.md)).

The steps after the result are the benchmarks, in the same order and under
the same names as on the benchmark pages ([benchmarks.md](benchmarks.md)):

- **Result**: interaction rate, day-night asymmetry, or the rate over the
  rate without oscillations (SNO's φ<sub>CC</sub>/φ<sub>NC</sub> for CC on deuterium); day,
  night or annual; units per kt·yr, t·yr, kg·yr, g·yr, kt·day or
  cpd/100 t.
- **B1 Oscillation parameters**: a parameter set.
- **B2 Sun**: solar model, flux components, ⁸B flux from the model or
  measured (SNO NC); the oscillations inside the Sun follow from the model.
- **B3 Earth**: site, Earth model and the Earth–Sun distance.
- **B4 Interaction**: target, channel, ES cross section (BKS, tree level,
  SNOwGLoBES) or nuclear model.
- **B5 Detector**: the folding, then the detector response: a preset, or
  manual settings for the threshold, resolution (quadrature
  formula, Super-K IV, or an imported smearing matrix), efficiency
  (logistic turn-on, or an imported curve), exposure for the statistical
  error, and detector uncertainties (energy scale, resolution, rate).
  Imported files are read in the browser and never uploaded.

**Results.** The headline value with its sampled σ and model ranges, the
flux summary, the spectrum in observed energy (per component, with the
sampled band), the distribution of sampled values, the error budget as a
figure and a table.

**Result Templates.** Sets every step to a paper's inputs (or the thumb example) and
shows its number next to SNUfish's; grouped by result (rates, flux ratios,
day-night asymmetry), each linked to its paper, several with the paper's
official figure recomputed ([crosschecks.md](crosschecks.md)).

**Actions.** "Render with plotipus" draws the plotipus figures in the
browser (Pyodide in a worker, ~15 s the first time, ~2 s after);
"Download" gives a zip with the result as Parquet, the figures, a plotipus
command list and colour registry (`plotipus run app`); "Share" copies a link that encodes
the setup in the URL (imported files are not part of it).

**Accuracy.** Probabilities come from the app tables: 2 × 10⁻⁴ for rates
and 1 % for A<sub>DN</sub> against the exact solvers.

### Building and deploying the page

```bash
snufish build && snufish export-app --out build/app
python web/build.py --out build/site            # --plotipus <checkout> (default ../plotipus), --tables <dir>
python -m http.server -d build/site             # http://localhost:8000
bash web/deploy.sh                              # build and force-push to gh-pages (needs a clean tree)
```

CI does the last step on every push to `main` once lint and tests pass
(the `deploy` job in `.github/workflows/ci.yml`).

`web/build.py --artifact` builds a variant for hosts that cannot fetch
from other origins (bundled Pyodide, no downloads or shareable links).
The JavaScript engine is checked by `tests/test_web_engine.py`, which
writes fixtures and runs `node web/test/engine.test.mjs <fixtures> <tables>`
(skipped without Node.js or `build/app`).
