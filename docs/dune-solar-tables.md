# DUNE solar rate tables in SOLAR's conventions

`python scripts/dune_solar_tables.py` gives the CC, ES and NC rates on argon that DUNE solar analyses
quote (a thesis ch. 3 table and the DUNE solar Phase I paper), with the assumptions of the SOLAR analysis
code (github.com/CIEMAT-Neutrino/SOLAR at ce5721f). The tables these analyses quote were labelled
SNOwGLoBES; this page compares them with SNUfish.

## SOLAR's assumptions

From SOLAR's `config/analysis/physics.json` and `lib/`, as checked on 2026-10-31:

| Item | SOLAR | SNUfish here |
|---|---|---|
| Fluxes | B16-GS98, ⁸B 5.46 × 10⁶, hep 7.98 × 10³ cm⁻² s⁻¹ | the same |
| Oscillation | Δm²₂₁ 6 × 10⁻⁵ eV², sin²θ₁₂ 0.304, sin²θ₁₃ 0.022 (Δm²₃₁ 2.515 × 10⁻³ is never passed to the solver) | the same |
| Sun | production at one density, ρY<sub>e</sub> = 90 g/cm³ | the ⁸B (hep) production profile: SOLAR's choice is −0.6 % on CC, −0.4 % on ES |
| Earth | NuFast-Earth through a Python binding outside SOLAR's repository: **density model not known** | `prem_full` (or `prem_crust1`) |
| Night | 1.478 km deep, latitude 44.35°, W(η) sampled at 80 night bins | `ExactProbabilities(night_mode="solar")`; +0.02 % on rates, +1 % on A<sub>DN</sub> against B3's night |
| Exposure | day 0.493, night 1 − 0.493 (a constant, not from the latitude) | `night_fraction=0.507`: +0.03 % on rates |
| Targets | 1 kt × N<sub>A</sub> / 39.948 = 1.508 × 10³¹ ⁴⁰Ar | 1.501 × 10³¹ (natural argon, 99.60 % ⁴⁰Ar): −0.4 % |
| Year | 365.25 d in `lib/weights.py`, 365 d in two other scripts | 365.25 d |
| CC cross section | `neutrino_cc_final.txt` (CIEMAT /pnfs, `DUNE/SOLAR/data/SOLAR/`), 1 MeV steps from 4.5 MeV: MARLEY's v1 reaction file in the allowed approximation (no form factors), equal to `ar40_marley1_allowed` (`marley xsec` with `"form_factors": "allowed"`) to all six printed digits; 2.8 to 7.6 % above `ar40_marley1_bhattacharya2009` (MARLEY 2.0.0's default form factors) at 6 to 14 MeV | `ar40_marley1_allowed` |
| Signal samples | MARLEY v1.2.1 (`marley v1_2_1d`, via larsim v09_44_02 in dunesw v09_91_04), `ve40ArCC_Bhattacharya2009.react` (`prodmarley_nue_cc_flat_*.fcl`) | `ar40_marley1_allowed`: the same reaction file and cross section, run by MARLEY 2.0.0 |

SOLAR contains no SNOwGLoBES table, script or ES/NC rate. Its MARLEY signal samples are normalised with
SOLAR's own flux × `neutrino_cc_final.txt` integral (the `*_exposure.pkl` counts; the script that writes them
is not in the repository), not with a SNOwGLoBES rate. Its sensitivity fit uses a closed-form pull χ² by
default; iminuit appears only in the legacy `Sensitivity_Fitter` path and the vertex fit.

## Rates

Per kt-yr, annual, ⁸B + hep, `--earth prem_full`, SOLAR's night:

| Channel | above | 5 MeV | 8 MeV | 10 MeV | 15 MeV |
|---|---|---|---|---|---|
| CC `ar40_marley` (SNOwGLoBES 2018 table) | E<sub>ν</sub> | 1552 | 1331 | 819 | 2.76 |
| CC `ar40_marley1_allowed` (MARLEY v1.2.1, DUNE's samples, SOLAR) | E<sub>ν</sub> | 2416 | 2041 | 1254 | 4.17 |
| CC `ar40_marley1_allowed` | T<sub>e</sub> | 1194 | 170.5 | 9.41 | 0 |
| CC `ar40_marley1_bhattacharya2009` (v1 file, MARLEY 2's form factors) | E<sub>ν</sub> | 2306 | 1943 | 1186 | 3.81 |
| CC `ar40_marley2_bhattacharya2009` (MARLEY 2) | E<sub>ν</sub> | 2267 | 1903 | 1151 | 3.65 |
| CC `ar40_marley2_bhattacharya2009` | T<sub>e</sub> | 1125 | 156.5 | 8.51 | 0 |
| ES (BKS) | E<sub>ν</sub> | 1081 | 610 | 276 | 0.411 |
| ES (BKS) | T<sub>e</sub> | 360 | 93.0 | 22.6 | 0.0177 |
| NC (default: measured discrete 1⁺ + HF+CRPA continuum) | E<sub>ν</sub> | 105.7 | 105.7 | 105.7 | 0.746 |
| NC `snowglobes` (SNOwGLoBES table, legacy) | E<sub>ν</sub> | 28.8 | 28.8 | 26.5 | 0.171 |
| *thesis CC* | *E<sub>ν</sub>* | *2380* | *1990* | *1200* | *3.77* |
| *thesis CC* | *T<sub>e</sub>* | *1150* | *156* | *8.36* | – |
| *thesis ES* | *E<sub>ν</sub>* | *1080* | *599* | *265* | *0.384* |
| *thesis ES* | *T<sub>e</sub>* | *358* | *90.9* | *21.7* | *0.0168* |
| *thesis NC* | *E<sub>ν</sub>* | *27.7* | *27.7* | *25.3* | *0.17* |

Above 15 MeV the ⁸B spectrum is its tail: Winter et al.'s table ends at 15.2 MeV and Bahcall et al. 1996
continues it to 16.0 MeV (B5 0.5.0; before, ⁸B stopped at 15.2 MeV and this column was 5–7 % lower). The
column is mostly hep.

**What the thesis table used.** `LOWE_RECONSTRUCTION_PUBLICATION/scripts/generate_snowglobes_solar_interactions.py`,
model `marley2009` (the thesis's macros say so: `references/metrics/main.tex`). Every difference from SNUfish with
SOLAR's settings is accounted for. From `ar40_marley1_bhattacharya2009` (CC above E<sub>ν</sub> = 5 MeV, 2306 → 2384,
+3.4 %; from `ar40_marley1_allowed`, 2416 → 2384, −1.3 %):

| Step | Factor |
|---|---|
| day only (SNOwGLoBES's P<sub>ee</sub> has no Earth) | −2.1 % |
| P<sub>ee</sub> of SNOwGLoBES's `solar_bs05op_mixed.dat` (θ₁₃ = 0, BS05 parameters) instead of SOLAR's | +2.6 % |
| all argon as ⁴⁰Ar, 365 d | +0.3 % |
| cross section in the allowed approximation (`ar40_marley1_allowed`: SOLAR's file, MARLEY v1) | +4.7 % |
| ⁸B shape of Bahcall et al. 1996 (mean 6.735 MeV) instead of Winter et al. 2006 (6.77 MeV) | −2.1 % |

The thesis's NC is SNOwGLoBES's table: with it, the ⁸B shape alone gives the thesis's value (28.9 → 27.65, −4.3 %);
SNUfish's default NC model gives 3.7 times as much (see [status-of-inputs.md](status-of-inputs.md)). Its CC column is not SNOwGLoBES's MARLEY table
(`ar40_marley` is 35 % lower). ES agrees to +0.1 to +4 % (E<sub>ν</sub>) and +0.5 to +4 % (T<sub>e</sub>): fluxes, oscillation and
exposure are the same. SNOwGLoBES's NC table has negative values at 8–9 MeV, which both set to zero.

**CC T<sub>e</sub>.** The thesis's CC T<sub>e</sub> column (1150, 156, 8.36 above 5, 8, 10 MeV) is the generator's
`marley2009` electron spectrum: each level of MARLEY v1.2.1's `ve40ArCC_Bhattacharya2009.react` in the allowed
approximation, T<sub>e</sub> = E<sub>ν</sub> − 1.50441 MeV − E<sub>x</sub>. Run with SNUfish's B16-GS98 ⁸B + hep spectra
it gives 1190, 167 and 8.93, the shape of the thesis column; SNUfish's `ar40_marley1_allowed` gives 1194, 170.5 and 9.41
with SOLAR's settings. What is left (−3 to −6 %) is the ⁸B shape of Bahcall et al. 1996 in the thesis, which weighs
more the higher the cut. The generator reads only 3-column level lines: with a MARLEY 2.0 react file (its header line
`0 1000180400 0` has 3 columns, and the measured levels carry a fourth, their error) it takes the header for a level
and gives rates of about 10¹¹.

Until 2026-11-28 SNUfish's own column was 1211, 144 and 12.7: the true spectrum of a CC channel sits on the log-spaced
fine grid (0.36 MeV wide at 10 MeV), and each fine bin took the row of the 0.1 MeV electron smearing table at its
centre, so each level's electron came out at one energy per fine bin and the cuts fell on that comb. The fine grid
now holds the table's true edges (`engine.setup_edges`); a uniform 0.05 MeV grid gives the same to 0.6 %.

## Phase I paper

`python scripts/dune_phase1_rates.py --out <dir>` writes the raw rates the DUNE solar Phase I paper quotes, with
SOLAR's settings (the table above) and the CC cross section of DUNE's MARLEY samples and of SOLAR,
`ar40_marley1_allowed` (`--cc-model` to change it; MARLEY 2 is −6.2 %). Its T<sub>e</sub> cut takes the ⁴⁰K level shares of
the v1 reaction file's 15 measured levels (below 8 MeV), which carry all of its cross section at solar energies (a
model without levels takes MARLEY 2's).

- `snufish_rates.tex`: one macro per rate, `\snufishRate<CC|ES|NC><Enu|Te><One|Five>`, e.g.
  `\snufishRateCCTeFive` → $1.19\times10^{3}$, plus `\snufishVersion` and `\snufishCommit`;
- `snufish_rates_table.tex`: the booktabs tabular for the paper's appendix table;
- `snufish_rates.json`: day, night and annual rates with the settings and the SNUfish version.

The paper `\input`s the two `.tex` files; `tests/test_dune_phase1_rates.py` pins the values, so a change of any input
that moves a quoted number fails the tests before it reaches the paper.

Annual, per kt-yr, ⁸B + hep, `ar40_marley1_allowed`:

| Cut | CC | ES | NC |
|---|---|---|---|
| E<sub>ν</sub> > 1 MeV | 2426 | 1281 | 105.7 |
| E<sub>ν</sub> > 5 MeV | 2416 | 1081 | 105.7 |
| T<sub>e</sub> > 5 MeV | 1194 | 360 | – |

### Day-night asymmetry of CC and ES

`python scripts/dune_phase1_daynight.py --out <dir>` gives A<sub>DN</sub> = 2(N − D)/(N + D) of CC and ES with the same
settings, from the day and night spectra in electron kinetic energy, and writes `snufish_daynight.json` (integrated
rates and asymmetries per threshold, and the spectra in 1 MeV bins). `tests/test_dune_phase1_daynight.py` pins it.

| T<sub>e</sub> > | A<sub>CC</sub> | A<sub>ES</sub> | A<sub>ES</sub>/A<sub>CC</sub> | one-number estimate |
|---|---|---|---|---|
| 5 MeV | 4.98 % | 2.43 % | 0.49 | 0.63 |
| 8 MeV | 5.93 % | 3.05 % | 0.52 | 0.63 |
| 10 MeV | 6.60 % | 3.51 % | 0.53 | 0.64 |

The one-number estimate, (1 − r)P/(P + r(1 − P)) with the CC-weighted day survival probability P ≈ 0.31 and the
ν<sub>x</sub>/ν<sub>e</sub> ES rate ratio r ≈ 0.15, holds at a single neutrino energy. Above the same T<sub>e</sub>, CC samples
higher E<sub>ν</sub> (T<sub>e</sub> ≈ E<sub>ν</sub> − Q) than ES (T<sub>e</sub> ≤ E<sub>ν</sub>), and regeneration grows with E<sub>ν</sub>,
so the spectrum-weighted ratio is about 0.5.

NC is SNUfish's default model, the measured discrete 1⁺ strength plus the HF+CRPA continuum; with SNOwGLoBES's
table (`--nc-model snowglobes`), which the paper quoted before, it is 28.8 above both cuts.

**The paper's appendix A (CC 482, ES 141, NC 18.8 above E<sub>ν</sub> = 1 MeV) is wrong.** It was made on 2026-09-09 by an
intermediate version of `LOWE_RECONSTRUCTION_PUBLICATION/scripts/generate_snowglobes_solar_interactions.py` that took
SNOwGLoBES's `fluxes/solar_b16gs98_mixed.dat` as its flux. That file, built by hand for the analysis, is not a flux: its
header reads "Solar neutrino CC interaction spectrum … P_ee(E) taken from solar_bs05op_mixed.dat, cross-section from
xs_nue_Ar40_marley.dat", it holds 1531 CC events in the ν<sub>e</sub> column and nothing in the others. Folding it again
applies P<sub>ee</sub> twice: 1531 × ⟨P<sub>ee</sub>⟩ = 495 for CC (482 in the paper; the file was rebuilt on 2026-09-13), and NC gets
(1 + P<sub>ee</sub>)/2 = 0.66 of the true rate (0.68 in the paper); ES (141) is not explained in detail. The table's first version (2026-09-09, before the change)
had CC 1530 and NC 27.7, as the generator in that repository gives today with B16-GS98 component spectra (CC with
SNOwGLoBES's MARLEY table; ES there is all components, 1.67 × 10⁴, against ⁸B + hep here). Replace the appendix table
with `snufish_rates_table.tex`.
