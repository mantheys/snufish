# SNUfish

[![ci](https://github.com/mantheys/snufish/actions/workflows/ci.yml/badge.svg)](https://github.com/mantheys/snufish/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/mantheys/snufish/graph/badge.svg)](https://codecov.io/gh/mantheys/snufish)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24045166.svg)](https://doi.org/10.5281/zenodo.24045166)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-%E2%89%A53.10-blue)](pyproject.toml)
[![Calculator](https://img.shields.io/badge/calculator-online-2ea44f)](https://mantheys.github.io/snufish/)
[![Sponsor](https://img.shields.io/badge/Sponsor-%E2%9D%A4-db61a2?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/mantheys)

**Calculator: [mantheys.github.io/snufish](https://mantheys.github.io/snufish/)** ·
**Documentation: [docs/](docs/README.md)** ·
**Cite: v0.5.0, [10.5281/zenodo.24569636](https://doi.org/10.5281/zenodo.24569636)** (every version: [10.5281/zenodo.24045166](https://doi.org/10.5281/zenodo.24045166))

Community benchmarks of solar neutrino tools. Every tool computes the same
fixed problem; SNUfish validates the outputs and plots them side by side
with [plotipus](https://github.com/mantheys/plotipus), so users can see
which tools agree, where and by how much. On top of the validated solvers it
computes interaction rates, day-night asymmetries and their uncertainty
budgets, from the command line or in a static web page.

(The name: the Solar Neutrino Unit, the Sun, nu, and a fish to swim with
plotipus.)

## Goals

1. **Separate the solver from the inputs.** A solar neutrino prediction
   chains a solar model, MSW propagation in the Sun, propagation through the
   Earth, a cross section and a detector response. When two calculations
   disagree it is rarely clear which link is responsible. SNUfish fixes every
   input of each link (grids, oscillation parameters, matter profiles,
   constants) in a benchmark spec, so contributions differ only by the tool.
2. **Show the spread that matters.** Each benchmark also carries model
   variants (ten solar models, five Earth models, nine ν<sub>e</sub>–<sup>40</sup>Ar
   nuclear models, three ES cross-section treatments), so the difference
   between tools can be read next to the difference between physics inputs.
3. **Every number traceable.** Every input file records its paper, table or
   figure, retrieval date and method (table or digitised); every
   contribution records the tool version, commit, command and settings.
   Published numbers are recomputed with the inputs their paper states
   ([docs/crosschecks.md](docs/crosschecks.md)).
4. **Uncertainties kept honest.** Sampled uncertainties (oscillation
   parameters, solar fluxes with their correlations, statistics, detector
   scale and resolution) are reported as a σ; model choices (nuclear model,
   radiative corrections, Earth model, solar model) are reported as ranges
   and never folded into a σ.
5. **Current and legacy kept apart.** Every solar model, parameter set,
   Earth model and cross section is labelled state of the art, legacy
   (superseded, kept to reproduce papers) or approximation, from the
   literature ([docs/status-of-inputs.md](docs/status-of-inputs.md)).
   Model ranges compare the competing state-of-the-art inputs only; a
   result that uses a legacy input says so.
6. **Open and cheap to use.** Contributions and products are Parquet (data
   only); the calculator is a static page that runs the same engine in the
   browser, with no server.

## Use cases

| You are… | SNUfish gives you |
|---|---|
| **A tool developer** (oscillation, cross-section or rate code) | A fixed problem to run, a validator with physics checks (unitarity, vacuum limit at the horizon, normalisation), and plots of your tool against the others and the reference solvers. See [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md). |
| **A detector physicist** planning or checking a solar analysis | Rates and spectra in observed energy for water, argon, scintillator and heavy water, with threshold, resolution, efficiency (or an imported smearing matrix and efficiency curve), exposure and detector uncertainties; presets for Super-K IV, Hyper-K, DUNE, SNO, Borexino and JUNO. B5 benchmarks the published responses of Super-K IV, SNO (salt), Borexino and DUNE, and takes a tool's own. |
| **A phenomenologist** asking what separates solar and reactor Δm²<sub>21</sub> | `snufish scan`: the <sup>8</sup>B day-night asymmetry, the slope and curvature of the daytime P<sub>ee</sub> and the upturn, against Δm²<sub>21</sub> and at each published parameter set, next to the measurements. |
| **Anyone quoting a rate** | An error budget split into sampled sources and model ranges (`snufish budget`, or the calculator), so the dominant uncertainty and the model dependence are visible separately. |
| **A reviewer or student** | A one-click reproduction of published numbers (Borexino, Super-K, SNO, JUNO, BKS) in the calculator, each linked to its paper, and the official figures recomputed. |

## What we have learned

Details and references: [docs/status-of-inputs.md](docs/status-of-inputs.md).

1. **Reactors fix Δm²₂₁; the Sun prefers it 1.5σ lower.** JUNO measures
   it to 1.6 %, solar data alone to about 15 %; the gap is physics to
   resolve, not an input to choose.
2. **Solar composition is the largest open flux uncertainty.** AAG21
   predicts 16 % less <sup>8</sup>B, 8 % less <sup>7</sup>Be and 30 % less CNO than
   MB22m, each beyond MB22m's own 1σ.
3. **The crust near the detector shifts A<sub>DN</sub> by −2.5 % to +3.7 %**,
   with a size and sign set by the site. Taking it along each night chord
   instead of under the detector moves it by at most 0.2 %: the Earth range,
   with one crust model. Han et al.'s 3D Earth (LITHO1.0 on a 3D mantle)
   differs from it by 3–4 % of A<sub>DN</sub> at LNGS and SURF; neither is included
   yet.
4. **<sup>40</sup>Ar CC is uncertain by 37 % because the Gamow–Teller quenching is
   unsettled.** MARLEY 2 and the Suzuki–Honma shell model agree within 3 %;
   Kostensalo's shell model is 27–35 % lower with g<sub>A</sub> = 1.00.
5. **SNOwGLoBES matches SNUfish to 0.4 % for <sup>8</sup>B and hep, not below
   2 MeV.** On the same fluxes and cross sections its full chain is 16–21 %
   lower for <sup>7</sup>Be, pep and <sup>13</sup>N, because GLoBES evaluates
   flux × σ once per 0.5 MeV bin, at its midpoint (reproduced to 10⁻⁵). The
   detector response matters more: Super-K IV keeps 52 % of the <sup>8</sup>B
   ES rate above its threshold; DUNE's and SNO's resolutions take 4.4 % and
   3.6 % off the CC rate.
6. **The tools agree; the inputs do not.** Through the same Earth,
   NuFast-Earth, nuSQuIDS and PEANUTS agree with the reference to
   10⁻⁸–10⁻⁵; out of the Sun, NuFast-Earth and PEANUTS to 3 × 10⁻⁸ and
   10⁻⁴; the ES radiative corrections to 0.1 %,
   orders of magnitude below the spread of competing inputs; what is left is
   each tool's hard-coded constants. NuFast-Earth's mean density per crossing
   on PREM (0.3 % on the <sup>8</sup>B A<sub>DN</sub>) is removed in the calculator by
   50 km shells.
7. **Most large spreads were outdated inputs, not uncertainties.** The
   <sup>40</sup>Ar tables of SNOwGLoBES differ by a factor 5–7, Earth models without
   a crust overstate A<sub>DN</sub> by up to 40 %, and B16 gives 6.5 % more <sup>8</sup>B.
8. **One or two inputs limit each prediction.** ES rates by the solar model
   (16 % for <sup>8</sup>B, 8 % for <sup>7</sup>Be; the SNO NC <sup>8</sup>B flux
   takes 16 % to 4 %), CC on <sup>40</sup>Ar by the nuclear model (36 % for
   <sup>8</sup>B) and, for hep, equally by its flux (29 %), A<sub>DN</sub> by
   statistics (64 % at 100 kt·yr in water). The oscillation parameters add
   under 3 %, the Earth model, among current models, 0.1 % or less.

## Results so far

One figure per stage of the chain, from the solar model to the rate in a
detector.

<table>
<tr>
<td width="50%">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/dark/b2_fluxes.png">
  <img src="docs/images/light/b2_fluxes.png" alt="pp, 7Be, 8B and 15O fluxes of ten solar models relative to B16-GS98, with each model's published uncertainty.">
</picture>
<b>B2 · Sun: solar models.</b> All ten models (legacy ones included) relative to
B16-GS98: <sup>8</sup>B from 0.76 to 1.04, CNO −30 % to +14 %, pp within
1.5 %. The state-of-the-art pair, B23 MB22 and AAG21, differs by 16 % on
<sup>8</sup>B.
</td>
<td width="50%">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/dark/b2_pee.png">
  <img src="docs/images/light/b2_pee.png" alt="Daytime electron-neutrino survival probability against energy for each flux component, falling from 0.54 to about 0.33.">
</picture>
<b>B2 · MSW in the Sun.</b> Daytime P<sub>ee</sub> per component, averaged over
where it is produced: 0.54 at low energy; at 10 MeV 0.326 for <sup>8</sup>B,
0.386 for hep (made further out, at lower density).
</td>
</tr>
<tr>
<td width="50%">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/dark/b3_tools.png">
  <img src="docs/images/light/b3_tools.png" alt="P(nu2 -> nue) through the Earth's core for NuFast-Earth and the SNUfish reference, with their difference at the 1e-8 level.">
</picture>
<b>B3 · Earth crossing.</b> NuFast-Earth against the exact SNUfish
reference through the core: they agree to a few 10<sup>−8</sup>. Differences in
predictions come from the inputs, not the solvers.
</td>
<td width="50%">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/dark/b23_adn.png">
  <img src="docs/images/light/b23_adn.png" alt="8B day-night asymmetry at SURF against energy for three Earth models.">
</picture>
<b>B2 × B3 · Day-night asymmetry.</b> <sup>8</sup>B at SURF (DUNE), 10 MeV:
2.8 % with full PREM, 3.4–3.9 % with the crustless approximations: the
error of leaving out the crust, not an Earth-model uncertainty. The local
crust (CRUST1.0, the default) moves it by −2.4 % of itself.
</td>
</tr>
<tr>
<td width="50%">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/dark/b4_ar40.png">
  <img src="docs/images/light/b4_ar40.png" alt="Charged-current cross section on argon-40 for five nuclear models, with the ratio to MARLEY 2.">
</picture>
<b>B4 · Cross sections.</b> ν<sub>e</sub> CC on <sup>40</sup>Ar: the measured
B(GT) set moves MARLEY 2 by 8–23 %; the legacy tables are off by more
(SNOwGLoBES's MARLEY table, without the Coulomb factor, 30 % low at
10 MeV; KLMV 66 % high at 6 MeV).
</td>
<td width="50%">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/dark/b5_rates.png">
  <img src="docs/images/light/b5_rates.png" alt="8B charged-current interactions on argon per kiloton-year for ten solar models and four nuclear models.">
</picture>
<b>B5 · Rates.</b> <sup>8</sup>B CC on <sup>40</sup>Ar per kt·yr, all models:
the solar model moves it by ±16 %, the nuclear model by up to 47 %. With
state-of-the-art inputs only: 16 % (composition) and 37 % (Gamow–Teller
quenching).
</td>
</tr>
</table>

As a check against data: the folded pp elastic-scattering rate (B16-GS98) is
136 interactions per day per 100 t of scintillator electrons; Borexino
measured 134 ± 10 ([more cross-checks](docs/crosschecks.md)). Figures are
regenerated with `python scripts/readme_images.py` after `snufish build`.

## Benchmarks

The benchmarks are the calculator's steps, in the same order and under the
same names.

| Step | id | Compares |
|---|---|---|
| B1 Oscillation parameters | **B1_osc** | Measurements and global fits of Δm²₂₁ and sin²θ₁₂ in one format, with their status |
| B2 Sun | **B2_sun** | Ten standard solar models (B16, BS05, B23 / SF-III) in one format (fluxes, electron density, production profiles), and the mass-eigenstate fractions leaving the Sun for every model, averaged per flux component |
| B3 Earth | **B3_earth** | P(ν<sub>i</sub> → ν<sub>e</sub>) through the Earth on PREM variants; night averages per detector site |
| B4 Interaction | **B4_xsec** | Cross sections per detection channel; nuclear models of <sup>40</sup>Ar as variants |
| B5 Detector | **B5_rates** | Interactions per kton-year by solar model, detector, channel and flux component, for every B4 model (part 1), and the observed rates through the published responses of Super-K IV, SNO, Borexino and DUNE (part 2) |

B2 and B3 combine into day and night P<sub>ee</sub> and the day-night
asymmetry. Tools so far: the SNUfish reference solvers,
[NuFast-Earth](https://github.com/PeterDenton/NuFast-Earth) (B2, B3),
[PEANUTS](https://github.com/michelelucente/PEANUTS) (B2, B3),
[nuSQuIDS](https://github.com/arguelles/nuSQuIDS) (B3),
[SNOwGLoBES](https://github.com/SNOwGLoBES/snowglobes) (B4, B5) and
[MARLEY](https://github.com/MARLEY-MC/marley) (B4, B5); see
[catalogue/tools](catalogue/tools). Details of every benchmark:
[docs/benchmarks.md](docs/benchmarks.md).

## Quick start

Install into a virtual environment; the `snufish` command exists only while
it is active (or call `.venv/bin/snufish`):

```bash
git clone --recurse-submodules https://github.com/mantheys/snufish && cd snufish
python -m venv .venv && source .venv/bin/activate      # once; then activate in each new shell
pip install -e ".[dev,plots]"
snufish validate                 # check every contribution against its spec
snufish build                    # validated contributions -> build/data/*.parquet for plotipus
plotipus run b3                  # figures in output/plots (also b2, b45)
pytest
```

The analyses below need the NuFast-Earth driver for the night:
`make -C contributions/nufast-earth/scripts`.

```bash
snufish scan                     # solar observables against Delta m^2_21; plotipus run scan
snufish budget                   # error budget of the 8B rates and A_DN; plotipus run budget
snufish export-app --out build/app      # tables of the web page, ~3 min on 8 cores
snufish export-sections                 # data of the benchmark pages (benchmarks.html)
python web/build.py --out build/site    # page + tables + plotipus wheel (--plotipus ../plotipus)
python -m http.server -d build/site     # open http://localhost:8000
```

Every command and option, the Python engine API and the calculator are
described in [docs/usage.md](docs/usage.md).

## The web page

**[mantheys.github.io/snufish](https://mantheys.github.io/snufish/)**: a
static site (plain JavaScript, no server) on top of the same engine. The
calculator's steps are the result and then the five benchmarks under the
same names (B1 Oscillation parameters, B2 Sun, B3 Earth, B4 Interaction, B5
Detector), each with links to its sources (the Earth step can
include the real Earth–Sun distance:
[cross-checks](docs/crosschecks.md#earthsun-distance)), and returns the
spectrum in observed energy, the distribution of the sampled values and the
error budget, in ~50 ms. "Result Templates" sets every step to a
paper's inputs. "Render with plotipus" draws the plotipus figures in the
browser (Pyodide); "Download" gives Parquet, figures and a plotipus command
list. `web/engine.js` agrees with `snufish.engine` to ~1e-14
(`tests/test_web_engine.py`).

## Documentation

| Page | Contents |
|---|---|
| [docs/architecture.md](docs/architecture.md) | How the pieces fit: specs, contributions, validation, build, engine, web page |
| [docs/benchmarks.md](docs/benchmarks.md) | B1–B5 in detail: inputs, grids, quantities, variants, checks, products |
| [docs/methods.md](docs/methods.md) | The physics and numerics: Sun, Earth, exposure, cross sections, rates, detector response, uncertainties, interpolation tables |
| [docs/status-of-inputs.md](docs/status-of-inputs.md) | Which inputs are the state of the art, which are legacy or approximations, and why (literature as of 2026) |
| [docs/sources.md](docs/sources.md) | Every input with its source: solar models, spectra, oscillation sets, Earth models, sites, cross sections, detectors, measurements, tools |
| [docs/usage.md](docs/usage.md) | Command line, Python API, plotipus lists, output frames, the calculator, deployment |
| [docs/api.md](docs/api.md) | Inline Python use (`snufish.rate`, `snufish.spectrum`, `snufish.cross_section`) and the public names |
| [docs/crosschecks.md](docs/crosschecks.md) | Published numbers recomputed: reproduced, not reproduced, measurements |
| [docs/status.md](docs/status.md) | What is missing, known limitations and open questions |
| [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md) | Contributing a tool's results |

## Layout

```text
benchmarks/<id>/spec.yaml        fixed inputs, grids and checks of one benchmark
catalogue/tools/<tool>.yaml      tool entries
contributions/<tool>/<benchmark>/<tool_version>/
    data.parquet                 long format, columns set by the spec
    meta.yaml                    provenance (tool, version, commit, settings, ...)
contributions/<tool>/scripts/    how a tool's contribution is produced
reference/                       shared inputs (solar models, spectra, parameter sets, measurements), with provenance
input/plots/<list>_scripts.txt   plotipus command lists
scripts/                         import of solar models, cross-checks, README figures
src/snufish/                     validator, builder, reference solvers, engine
web/                             the web page (static; engine.js ports snufish.engine)
docs/                            documentation
```

Contributions and build products are Parquet: data only, safe to share and
to load from others. `snufish build --extra ../some-overlay/contributions`
adds contributions kept outside this repository (e.g. results not yet
public) to a local build.

## Contributing

See [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md). Open work is listed in
[docs/status.md](docs/status.md).

## Licence

Code: MIT ([LICENSE](LICENSE)). Contributions carry their own licence in
`meta.yaml` (CC-BY-4.0 so far); reference data keep the licence of their
source ([docs/sources.md](docs/sources.md)).
