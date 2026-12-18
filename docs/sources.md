# Sources

Where every input comes from. The data files themselves carry the same
information next to the numbers (`source`, `retrieved`, `method`,
checksums); this page collects it. The web page shows the sources of each
calculator step behind its "i" button (`web/sources.js`) and lists them all
on its home page.

Which of these inputs are the state of the art, which are legacy and which
are approximations: [status-of-inputs.md](status-of-inputs.md).

Rules for adding data ([reference/README.md](../reference/README.md)):
every file has a source (DOI or arXiv id), the table or figure, the
retrieval date, the method (`table` or `digitised`) and a licence.
Digitised values are flagged in every plot that uses them. Catalogue fields
are filled from the tool's own repository or paper, never from memory.

## Oscillation parameters

`reference/oscillation/parameter_sets.yaml`. Normal ordering; errors are
1σ, `[minus, plus]`.

| Set | Δm²₂₁ (10⁻⁵ eV²) | sin²θ₁₂ | Source |
|---|---|---|---|
| defaults (θ₁₃, θ₂₃, δ, Δm²₃₁) | — | — | NuFIT 6.0, [arXiv:2410.05380](https://arxiv.org/abs/2410.05380), table 1 (IC19 w/o SK-atm, NO) |
| `nufit61_global` | 7.530 −0.097 +0.096 | 0.3096 −0.0073 +0.0057 | NuFIT 6.1 with the first JUNO data, [arXiv:2601.09791](https://arxiv.org/abs/2601.09791), eq. 3.1 |
| `nufit60_global` | 7.49 ± 0.19 | 0.307 −0.011 +0.012 | NuFIT 6.0 |
| `juno_2025` | 7.50 ± 0.12 | 0.3092 ± 0.0087 | JUNO, [arXiv:2511.14593](https://arxiv.org/abs/2511.14593) (59 days) |
| `kamland_2013` | 7.54 −0.18 +0.19 | 0.316 −0.026 +0.034 | KamLAND, Phys. Rev. D 88, 033001 (2013), as quoted in arXiv:2312.12907 fig. 47 |
| `solar_global_2024` | 6.10 −0.81 +0.95 | 0.306 ± 0.013 | Super-K, [arXiv:2312.12907](https://arxiv.org/abs/2312.12907), all solar |
| `sk_sno_2024` | 6.10 −0.75 +1.04 | 0.305 ± 0.014 | Super-K, arXiv:2312.12907, SK + SNO |
| `solar_kamland_2024` | 7.50 −0.18 +0.19 | 0.307 ± 0.012 | Super-K, arXiv:2312.12907, solar + KamLAND |

The calculator's published checks add the parameter values stated by each
paper they reproduce (`PAPER_SETS` in `web/checks.js`).

## Solar models

`reference/ssm/<model>.dat`, `benchmarks/B2_sun/models.yaml`, written by
`scripts/import_ssm.py` (retrieved 2026-10-28; per-model SHA-256 of the
source file in `models.yaml`).

| Family | Paper | Obtained from |
|---|---|---|
| B16 (GS98, AGSS09met) | Vinyoles et al., ApJ 835, 202 (2017), [arXiv:1611.09867](https://arxiv.org/abs/1611.09867) | [PEANUTS](https://github.com/michelelucente/PEANUTS) `Data/` @ 39ef11f (public B16 tables, `fluxes_b16.dat`) |
| BS05 (OP, AGS-OP) | Bahcall, Serenelli & Basu, ApJ 621, L85 (2005), [astro-ph/0412440](https://arxiv.org/abs/astro-ph/0412440) | PEANUTS `Data/` @ 39ef11f (zone fractions converted to densities) |
| B23 / SF-III (GS98, AGSS09, C11, AAG21, MB22m, MB22p) | Herrera & Serenelli, Standard Solar Models B23 / SF-III v1.2, [doi:10.5281/zenodo.10174172](https://doi.org/10.5281/zenodo.10174172); cite also Magg et al., A&A 661, A140 (2022) and Solar Fusion III, Rev. Mod. Phys. 97, 035002 (2025) | [Zenodo record 10822316](https://zenodo.org/records/10822316), `SolarModels_ICE2023_v1.2.zip` (sha256 382037d7…), CC-BY-4.0 |

B23 provides flux uncertainties and their correlation matrices; B16 provides
uncertainties only; BS05 neither.

## Spectral shapes

`reference/ssm/shapes/`, from PEANUTS `Data/` @ 39ef11f (retrieved
2026-10-28, method `table`), each normalised to unit area by SNUfish.

| Component | Source | Endpoint |
|---|---|---|
| pp | J. N. Bahcall, Phys. Rev. C 56, 3391 (1997) | 0.42341 MeV |
| hep | J. N. Bahcall, Phys. Rev. C 56, 3391 (1997) | 18.784 MeV |
| ⁸B | W. T. Winter et al., Phys. Rev. C 73, 025503 (2006), table IV, with shape uncertainty; above 15.2 MeV, J. N. Bahcall et al., Phys. Rev. C 54, 411 (1996), table I | Winter's table ends at 15.2 MeV (its strength function starts at E<sub>x</sub> = 1.55 MeV); Bahcall's continues it to 16.0 MeV (1.1 × 10⁻⁵ of the flux) and agrees at 15.2 |
| ¹³N | Bahcall & Ulrich, Rev. Mod. Phys. 60, 297 (1988) | 1.199 MeV |
| ¹⁵O | Bahcall & Ulrich (1988) (file header says N13: a copy slip in PEANUTS) | 1.732 MeV |
| ¹⁷F | Bahcall & Ulrich (1988) | 1.740 MeV |
| ⁷Be | lines 861.3 keV (89.56 %), 384.3 keV (10.44 %) | — |
| pep | line 1.442 MeV | — |

## Earth

| Input | Source |
|---|---|
| PREM | Dziewonski & Anderson, Phys. Earth Planet. Inter. 25, 297 (1981) |
| `prem_prob3`, `prem_four`, `prem_full` | copied from NuFast-Earth `src/Earth.cpp` @ 327586d |
| Yₑ = 0.466 (core), 0.494 (mantle) | hep-ph/0002149, as in NuFast-Earth |
| Local crust (`prem_crust1`) | CRUST1.0 (Laske, Masters, Ma & Pasyanos 2013, [igppweb.ucsd.edu/~gabi/crust1.html](https://igppweb.ucsd.edu/~gabi/crust1.html)), the 1° × 1° cell of each site; `reference/earth/crust1_sites.yaml`, written by `scripts/import_crust1.py` (retrieved 2026-10-30, archive sha256 in the file); laboratory longitudes to 0.01° |
| Earth density near the detector (budget) | `reference/earth/near_detector_density.yaml`: crust density 2 % (spread of the crustal density maps at SURF, Roe 2017, [arXiv:1608.03802](https://arxiv.org/abs/1608.03802); 5 % alternative from Wipperfurth et al. 2020, [arXiv:1907.12184](https://arxiv.org/abs/1907.12184)); Moho depth 4.8 km and lid density 1.4 % (Sjöberg & Abrehdary 2021, J. Appl. Geod. 15, 143); Y<sub>e</sub> 0.494–0.496 and core 0.466–0.471 ([arXiv:2208.00532](https://arxiv.org/abs/2208.00532)) |
| Crust along each chord (`prem_crust1_3d`) | the whole CRUST1.0 grid, `reference/earth/crust1_global.npz` (int16, lossless), written by `scripts/import_crust1.py` from the same archive; Sun's position: low-precision formulae of the Astronomical Almanac, Earth rotation angle (IERS) |
| Night exposure W(η; λ) | Lisi & Montanino, [hep-ph/9702343](https://arxiv.org/abs/hep-ph/9702343), table II, as implemented in NuFast-Earth `src/Solar.cpp` |
| Kamioka 36.48°, LNGS 42.45°, SNOLAB 46.47° | hep-ph/9702343, fig. 3 |
| SURF 44.356° | [arXiv:1707.02322](https://arxiv.org/abs/1707.02322), table 1 |
| Jiangmen 22.12° | JUNO site; 22° N in [arXiv:2006.11760](https://arxiv.org/abs/2006.11760) sec. 2.1 (the hundredths not yet checked) |

## Cross sections

| Channel | Model | Source |
|---|---|---|
| ES, all flavours | tree level, sin²θ<sub>W</sub> = 0.23857 | Standard Model; PDG 2024 (SNUfish reference, B4) |
| ES, all flavours | BKS radiative corrections | Bahcall, Kamionkowski & Sirlin, PRD 51, 6146 (1995), [astro-ph/9502003](https://arxiv.org/abs/astro-ph/9502003), appendices A and B |
| ES, all flavours | SNOwGLoBES tables (from 0.5 MeV) | [SNOwGLoBES](https://github.com/SNOwGLoBES/snowglobes) `xscns/` |
| νₑ ⁴⁰Ar CC | KLMV | Kolbe, Langanke, Martínez-Pinedo & Vogel, as tabulated by SNOwGLoBES (`xs_nue_Ar40_klmv.dat`) |
| νₑ ⁴⁰Ar CC | MARLEY (SNOwGLoBES 2018 tables, zero below 5 MeV) | [arXiv:2101.11867](https://arxiv.org/abs/2101.11867); B(GT): Bhattacharya et al., PRC 80, 055501 (2009) (`marley`), ⁴⁰Ti β decay (`marley1`; SNOwGLoBES does not say which measurement) |
| νₑ ⁴⁰Ar CC | Shell model, Kostensalo, Suhonen & Zuber (g<sub>A</sub> = 1.00) | Phys. Rev. C 97, 034309 (2018), table I (open-access copy [jyx.jyu.fi/handle/123456789/57301](https://jyx.jyu.fi/handle/123456789/57301)), `reference/xsec/kostensalo2018.yaml`; 5–60 MeV in 5–10 MeV steps, interpolated log-log in E − Q (folded ⁸B: 1.725 against the paper's 1.777 × 10⁻⁴² cm²) |
| νₑ ⁴⁰Ar CC | MARLEY 2.0.0 (HF-CRPA + measured B(GT)) | MARLEY 2.0.0 (31 July 2026), [doi:10.5281/zenodo.21880925](https://doi.org/10.5281/zenodo.21880925); Gardiner, PRC 103, 044604 (2021); B(GT): Bhattacharya 2009, Liu et al. PRC 58, 2677 (1998), Bhattacharya et al. PRC 58, 3677 (1998) |
| ν̄ₑ ⁴⁰Ar CC | HF+CRPA, Van Dessel, Jachowicz & Nikolakopoulos (free g<sub>A</sub> = 1.27; Coulomb: Fermi function / MEMA interpolation) | Phys. Rev. C 100, 055503 (2019), [arXiv:1903.07726](https://arxiv.org/abs/1903.07726), fig. 9 (bottom panel, "Total"), digitised from the vector figure in the arXiv source by `scripts/import_vandessel2019_nuebar_ar40.py` (±1.2 × 10⁻⁴³ cm², gnuplot's plotting step); `reference/xsec/vandessel2019_nuebar_ar40.yaml`; 10–100 MeV in 2 MeV steps, zero up to 16 MeV (the curve's last zero; reaction threshold 8.50 MeV), interpolated log-log in E − 16 MeV; the natural- and unnatural-parity panels are digitised too, for the legacy variant `vandessel2019_quenched` (unnatural parity × (1.00/1.27)², SNUfish's, not the paper's). Used by `snufish export-xsec` only |
| νₑ ¹⁶O, ¹³C CC | SNOwGLoBES tables | SNOwGLoBES `xscns/` |
| ν ⁴⁰Ar NC inelastic (`default`) | the two rows below added: measured discrete 1⁺ strength + HF+CRPA continuum | `snufish.export.nc_ar40_default`; the combination MARLEY's authors plan for NC on ⁴⁰Ar (Gardiner et al., [arXiv:2604.26801](https://arxiv.org/abs/2604.26801), sec. VI), which MARLEY v2.1.0 does not have |
| ν ⁴⁰Ar NC, discrete (`tornow2025`) | spin-flip M1 strength of the 1⁺ levels at 9.3–10.3 MeV as GT₀ strength (Langanke et al. 2004), allowed, with MARLEY 2's form factors (adapted Klein–Nystrand, dipole axial, M<sub>A</sub> = 1032 MeV) | Tornow, Tonchev, Finch, Krishichayan & Janssens, Phys. Rev. C 112, 054320 (2025), table II (28 levels, 1.31(18) μ<sub>N</sub>²), accepted manuscript [OSTI 3012352](https://www.osti.gov/pages/biblio/3012352); `reference/xsec/tornow2025_m1_ar40.yaml` (`scripts/import_tornow2025_m1_ar40.py`); `snufish/reference/nc_ar40.py` |
| ν ⁴⁰Ar NC, continuum (`vandessel2019`) | HF+CRPA, Van Dessel, Jachowicz & Nikolakopoulos (free g<sub>A</sub> = 1.27; no discrete levels) | Phys. Rev. C 100, 055503 (2019), [arXiv:1903.07726](https://arxiv.org/abs/1903.07726), fig. 8 (bottom panel, "Total", neutrinos), digitised from the vector figure in the arXiv source by `scripts/import_vandessel2019_nc_ar40.py` (±1.9 × 10⁻⁴³ cm², gnuplot's plotting step); `reference/xsec/vandessel2019_nc_ar40.yaml`; 10–100 MeV in 2 MeV steps, zero up to 10 MeV (the curve's last zero), interpolated log-log in E − 10 MeV |
| ν ⁴⁰Ar NC inelastic (`snowglobes`, legacy) | QRPA, Pirinen & Suhonen (private communication to SNOwGLoBES, 2018; unpublished) | SNOwGLoBES `xscns/xs_nc_nue_Ar40.dat` @ 6fa928e, `reference/xsec/snowglobes_nc_ar40.yaml` (`scripts/import_snowglobes_nc_ar40.py`); negative values at 8–9 MeV set to zero by the engine. The default until this change (28.8 per kt·yr for ⁸B + hep above 5 MeV, the number quoted for DUNE so far) |
| νₑ d CC, ν d NC | Nakamura et al., Nucl. Phys. A 707, 561 (2002), [nucl-th/0201062](https://arxiv.org/abs/nucl-th/0201062), table 1 (AV18, ±1 %) | `reference/xsec/nakamura2002.yaml`; SNOwGLoBES's `xs_nue_d.dat` is the same table from 5 MeV |

SNOwGLoBES tables were taken from the fork
`github.com/mantheys/snowglobes` @ 6fa928e; MARLEY from its v2.0.0 tag.

## Detectors

Targets per kiloton:

| Detector | Targets per kt | Source |
|---|---|---|
| `argon` | 2.71349 × 10³² e⁻, 1.50146 × 10³¹ ⁴⁰Ar | natural argon, 99.60 % ⁴⁰Ar, M = 39.948 g/mol (B5 spec) |
| `water` | 3.34285 × 10³² e⁻, 3.33472 × 10³¹ ¹⁶O | H₂O, M = 18.015 g/mol, 99.757 % ¹⁶O (B5 spec) |
| `scintillator_pc` | 3.307 × 10³² e⁻ | Borexino pseudocumene + PPO, [arXiv:1707.09279](https://arxiv.org/abs/1707.09279) (B5 spec) |
| `scintillator_lab` | 3.38 × 10³² e⁻ | JUNO linear alkylbenzene, [arXiv:2006.11760](https://arxiv.org/abs/2006.11760) (B5 spec) |
| `heavy_water` | 3.007 × 10³² e⁻, 6.014 × 10³¹ d | D₂O, 99.92 % isotopic purity ([arXiv:1109.0763](https://arxiv.org/abs/1109.0763)), M = 20.03 g/mol (B5 spec) |

### Detector responses

The published response of each detector in the B5 spec (part 2,
`response.detectors`), which SNUfish folds into observed spectra
(`B5_Observed`) and the calculator's presets use. Resolutions are Gaussian
widths at the true (unsmeared) energy.

| Detector | Experiment | Resolution σ (MeV) | Efficiency | Threshold | Uncertainties | Source |
|---|---|---|---|---|---|---|
| `water` | Super-K IV | −0.05525 + 0.3162√E + 0.04572 E, E the total electron energy (eq. 9) | fig. 28, final sample (`sk4_final`) | T > 3.49 MeV | scale ±0.48 %, σ ±3 %, rate ±1.1 % | [arXiv:2312.12907](https://arxiv.org/abs/2312.12907) |
| `heavy_water` | SNO salt phase | −0.131 + 0.383√T + 0.03731 T, T the true kinetic energy (eq. A3) | 1 (no CC curve published; selection-efficiency systematic −0.1/+0.2 %, table XXXIV) | T<sub>eff</sub> > 5.5 MeV (sec. IX) | scale ±1.15 %, σ ±3.4 % (table V) | [nucl-ex/0502021](https://arxiv.org/abs/nucl-ex/0502021) |
| `scintillator_pc` | Borexino Phase-II | 0.05 √E ("~50 keV at 1 MeV", sec. II; the √E scaling is photostatistics, ~500 p.e./MeV, not a published curve) | 0.999 (cuts remove ~0.1 % of good events, sec. II) | T > 0.05 MeV (trigger N_p > 20, ~50 keV) | — | [arXiv:1707.09279](https://arxiv.org/abs/1707.09279) |
| `scintillator_lab` | JUNO | 0.03 √T, T the recoil kinetic energy (sec. 2; JUNO's light-output nonlinearity, also applied there, is not modelled) | 1 (dead time and the energy-dependent fiducial volumes are exposure) | T > 2 MeV (analysis threshold, sec. 3) | scale ±0.3 %, rate ±1 % (table 5) | [arXiv:2006.11760](https://arxiv.org/abs/2006.11760) |
| `argon` | DUNE far detector | 0.20 E ("realistic energy resolution is closest to the 20 % level", sec. 6) | 1 above the threshold (step efficiency, fig. 15) | 5 MeV detected energy | — (none published for solar neutrinos) | [arXiv:2008.06647](https://arxiv.org/abs/2008.06647) |

Calculator presets (`PRESETS` in `web/checks.js`), from published numbers
only:

| Preset | Source | What it sets |
|---|---|---|
| Super-K IV | arXiv:2312.12907 | 22.5 kt, 2970 days, 3.49 MeV kinetic threshold, resolution eq. 9, fig. 28 efficiency, scale ±0.48 %, resolution ±3 %, rate ±1.1 %, SNO NC ⁸B flux |
| Hyper-K (one tank) | [arXiv:1805.04163](https://arxiv.org/abs/1805.04163) | 187 kt, 10 years, 4.5 MeV, scale ±0.5 %, resolution ±0.6 % (Super-K IV's resolution as a stand-in) |
| DUNE far detector | [arXiv:2008.06647](https://arxiv.org/abs/2008.06647), [arXiv:1808.08232](https://arxiv.org/abs/1808.08232) | 40 kt LAr, 100 kt·yr, 5 MeV, 20 % resolution, MARLEY 2 |
| SNO phases I + II | arXiv:1109.0763 | 770 t D₂O, 3.5 MeV, 277.3 + 391.4 days, scale ±0.41 % |
| SNO salt | [nucl-ex/0502021](https://arxiv.org/abs/nucl-ex/0502021) | φ<sub>CC</sub>/φ<sub>NC</sub> above 5.5 MeV, 391.4 days, resolution eq. A3, scale ±1.15 %, resolution ±3.4 % |
| Borexino Phase-II | arXiv:1707.09279 | 71.3 t, 1291.51 days, all recoil energies, ~5 %/√E |
| JUNO ⁸B | arXiv:2006.11760 | 2 MeV, 3 %/√E, scale ±0.3 %, efficiency ±1 %, SNO NC ⁸B flux |

Efficiency curves (`reference/detectors/efficiency_curves.yaml`):

| Curve | Source | Method |
|---|---|---|
| `sk4_final` | Super-K IV final sample, arXiv:2312.12907 fig. 28 | marker positions read from the figure's vector PostScript in the arXiv source (`096.eps`): exact to the drawing precision (0.08 % in efficiency), axes calibrated on the tick marks |

## Measurements

`reference/measurements/solar.yaml`:

| Entry | Measurement | Source |
|---|---|---|
| `sk_day_night` | Super-K ⁸B ES A<sub>DN</sub> = −2.86 ± 0.85 (stat) ± 0.32 (syst) % in SK convention, all phases, 3.49 MeV kinetic threshold | arXiv:2312.12907, sec. VIII |
| `sk_sno_pee_quadratic` | daytime ⁸B P<sub>ee</sub>(E) = c₀ + c₁(E − 10) + c₂(E − 10)², c = (0.308, −0.0044, 0.0016), with errors and correlations, valid 3–15 MeV | arXiv:2312.12907, table VIII |
| `borexino_rates` | pp 134, ⁷Be 48.3, pep 2.43 cpd/100 t with errors, inverse covariance, and Borexino's B16-GS98 predictions | arXiv:1707.09279, table II (Nature 562, 505 (2018)); covariance as used in arXiv:2312.12907 sec. VII D |
| `sno_cc_nc` | φ<sub>CC</sub>/φ<sub>NC</sub> = 0.340 ± 0.023 (stat) −0.031 +0.029 (syst), T<sub>eff</sub> > 5.5 MeV | nucl-ex/0502021, sec. XI |
| `sk4_events` | 65,443 ⁸B + hep ES events in 3.49–19.49 MeV, 22.5 kt, 2970 days | arXiv:2312.12907, sec. V B |
| measured ⁸B flux | 5.25 × 10⁶ cm⁻² s⁻¹ ± 3.81 % (SNO NC, as Super-K applies it) | arXiv:2312.12907, fig. 42 (`B8_MEASURED` in `snufish/export.py`) |

## Tools

`catalogue/tools/<tool>.yaml`:

| Tool | Benchmarks | Version used | Status |
|---|---|---|---|
| [SNUfish reference](../catalogue/tools/snufish-reference.yaml) | B2, B3, B4 | 0.1.0 | verified |
| [NuFast-Earth](https://github.com/PeterDenton/NuFast-Earth) (Denton & Parke, [arXiv:2511.04735](https://arxiv.org/abs/2511.04735)) | B2, B3 | 1.2.0-3-g327586d (git submodule) | verified |
| [SNOwGLoBES](https://github.com/SNOwGLoBES/snowglobes) | B4, B5 | git 6fa928e | verified |
| [MARLEY](https://github.com/MARLEY-MC/marley) ([arXiv:2101.11867](https://arxiv.org/abs/2101.11867)) | B4, B5 | 2.0.0 | verified |
| [PEANUTS](https://github.com/michelelucente/PEANUTS) (Gonzalo & Lucente, [arXiv:2303.15527](https://arxiv.org/abs/2303.15527)) | B2, B3 (`prem_prob3`) | 1.7 = 1783f9f (git submodule) | verified (its data directory also supplies the B16 and BS05 tables) |
| [nuSQuIDS](https://github.com/arguelles/nuSQuIDS) (Argüelles, Salvado & Weaver, [arXiv:2112.13804](https://arxiv.org/abs/2112.13804)) | B3 | 1.13.3 = 104914d on SQuIDS 1.3.1 (`build_nusquids.sh`) | verified |

Notes on each tool's wrapper (what it computes, what it assumes) are in
its catalogue entry and in `contributions/<tool>/scripts/`.

## Software

| Package | Used for |
|---|---|
| [plotipus](https://github.com/mantheys/plotipus) | figures (command line and in the browser) |
| NumPy, pandas, PyArrow, PyYAML | the Python package |
| [Plotly.js](https://plotly.com/javascript/) | interactive figures in the page |
| [Pyodide](https://pyodide.org) | plotipus in the browser |
| [hyparquet-writer](https://github.com/hyparam/hyparquet-writer), [fflate](https://github.com/101arrowz/fflate) | Parquet and zip downloads |
