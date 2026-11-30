"""Contributions: ``contributions/<tool>/<benchmark>/<tool_version>/``
holding ``data.parquet`` (long format, columns from the spec) and
``meta.yaml`` (provenance)."""

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from .paths import contributions_dir
from .spec import load_spec, pmns

# public and stable (docs/api.md); the rest is internal
__all__ = ["find_contributions", "load_contribution", "load_response", "validate", "write_contribution"]

META_REQUIRED = {
    "tool": "catalogue id of the tool (catalogue/tools/<tool>.yaml)",
    "tool_version": "release or tag used",
    "tool_commit": "commit hash, or null for a release tarball",
    "benchmark": "benchmark id",
    "benchmark_version": "spec version the data was computed with",
    "contributor": "name (and affiliation)",
    "date": "YYYY-MM-DD",
    "command": "how the data was produced (script, command line)",
    "settings": "tool settings that matter (precision, Earth model for `native`, ...)",
    "license": "licence of the data (CC-BY-4.0 recommended)",
}
META_OPTIONAL = ("reference", "notes")


@dataclass
class Contribution:
    path: Path
    meta: dict
    data: pd.DataFrame
    problems: list = field(default_factory=list)

    @property
    def label(self):
        return f"{self.meta.get('tool')} {self.meta.get('tool_version')}"


def find_contributions(benchmark=None, roots=()):
    """Contribution directories (holding meta.yaml) under the repository's
    contributions/ and any extra roots (e.g. a private overlay)."""
    found = []
    for root in [contributions_dir(), *map(Path, roots)]:
        for meta in sorted(root.glob("*/*/*/meta.yaml")):
            if benchmark is None or meta.parent.parent.name == benchmark:
                found.append(meta.parent)
    return found


def load_contribution(path):
    path = Path(path)
    with (path / "meta.yaml").open() as handle:
        meta = yaml.safe_load(handle) or {}
    data = pd.read_parquet(path / "data.parquet")
    return Contribution(path=path, meta=meta, data=data)


def write_contribution(path, meta, records, spec):
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    columns = ["grid", "variant", "quantity", *spec.grid_names, "value"]
    pd.DataFrame.from_records(records, columns=columns).to_parquet(path / "data.parquet", index=False)
    with (path / "meta.yaml").open("w") as handle:
        yaml.safe_dump(meta, handle, sort_keys=False)


def validate(contribution, spec=None):
    """Fill ``contribution.problems`` (empty when valid) and return it."""
    problems = contribution.problems = []
    meta, df = contribution.meta, contribution.data

    for key in META_REQUIRED:
        if key not in meta:
            problems.append(f"meta.yaml: missing '{key}' ({META_REQUIRED[key]})")
    for key in meta:
        if key not in META_REQUIRED and key not in META_OPTIONAL:
            problems.append(f"meta.yaml: unknown key '{key}'")
    if problems:
        return problems

    spec = spec or load_spec(meta["benchmark"])
    tool_dir, bench_dir, version_dir = contribution.path.parts[-3:]
    if (tool_dir, bench_dir, version_dir) != (meta["tool"], meta["benchmark"], str(meta["tool_version"])):
        problems.append(f"directory {tool_dir}/{bench_dir}/{version_dir} does not match meta.yaml")
    if not spec.accepts(meta["benchmark_version"]):
        problems.append(f"computed with spec {meta['benchmark_version']}, which spec {spec.version} does not accept "
                        "(docs/compatibility.md)")

    columns = ["grid", "variant", "quantity", *spec.grid_names, "value"]
    missing = [c for c in columns if c not in df.columns]
    if missing:
        problems.append(f"data.parquet: missing columns {missing}")
        return problems

    unknown = set(df["variant"]) - set(spec.variants)
    if unknown:
        problems.append(f"unknown variants {sorted(unknown)}")
    unknown = set(df["grid"]) - set(spec.grids)
    if unknown:
        problems.append(f"unknown grids {sorted(unknown)}")
    for name, variant in spec.variants.items():
        if variant.get("required") and name not in set(df["variant"]):
            problems.append(f"required variant '{name}' missing")
    optional = set(spec.data.get("optional_grids", []))  # B5: part 1, part 2 or both
    given = set(df["grid"])
    for variant, sub in df.groupby("variant"):
        missing = (set(spec.grids) - set(sub["grid"])) - (optional - given)
        if missing:
            problems.append(f"[{variant}] grids {sorted(missing)} missing")
    if problems:
        return problems

    for (variant, grid), sub in df.groupby(["variant", "grid"]):
        problems += _check_grid(sub, spec, variant, grid)
    if problems:
        return problems

    low, high = spec["checks"]["range"]
    missing = df["value"].isna()
    if missing.any() and not spec["checks"].get("allow_missing", False):
        problems.append(f"{missing.sum()} missing values (NaN)")
    values = df.loc[~missing, "value"]
    outside = values[(values < low) | (values > high) | ~np.isfinite(values)]
    if len(outside):
        problems.append(f"{len(outside)} values outside [{low}, {high}] or not finite")

    checker = BENCHMARK_CHECKS.get(spec.id)
    if checker:
        problems += checker(df, spec)
    if spec.id == "B5_rates":
        problems += _check_b5_response(contribution, spec)
    return problems


def _check_grid(df, spec, variant, grid):
    problems = []
    where = f"[{variant}/{grid}]"
    for name in spec.grid_names:
        expected = spec.axis(name, grid)
        got = np.sort(df[name].unique())
        if len(got) != len(expected) or not np.allclose(got, expected, atol=1e-9):
            problems.append(f"{where} {name} grid differs from the spec ({len(got)} vs {len(expected)} points)")
    quantities = set(df["quantity"])
    allowed = spec.variants[variant].get("quantities")
    if allowed is not None:  # the quantities the variant may give
        if not quantities <= set(allowed):
            problems.append(f"{where} quantities {sorted(quantities - set(allowed))} are not among {allowed}")
    elif spec.data.get("all_quantities_required", True):
        if quantities != set(spec.quantities):
            problems.append(f"{where} quantities {sorted(quantities)}, expected {spec.quantities}")
    elif not quantities <= set(spec.quantities):
        problems.append(f"{where} unknown quantities {sorted(quantities - set(spec.quantities))}")
    n_expected = len(quantities) * int(np.prod([len(spec.axis(n, grid)) for n in spec.grid_names]))
    if len(df) != n_expected or df.duplicated(["quantity", *spec.grid_names]).any():
        problems.append(f"{where} {len(df)} rows, expected {n_expected} unique grid points")
    return problems


def _check_b3(df, spec):
    problems = []
    checks = spec["checks"]
    wide = df.pivot_table(index=["grid", "variant", "energy", "cos_nadir"], columns="quantity", values="value")
    total = wide[["P1e", "P2e", "P3e"]].sum(axis=1)
    worst = np.abs(total - 1).max()
    if worst > checks["unitarity_tolerance"]:
        problems.append(f"unitarity: |P1e + P2e + P3e - 1| reaches {worst:.2e}")

    vacuum = np.abs(pmns(spec["oscillation"])[0]) ** 2
    horizon = wide.xs(0.0, level="cos_nadir")
    for i, name in enumerate(("P1e", "P2e", "P3e")):
        worst = np.abs(horizon[name] - vacuum[i]).max()
        if worst > checks["horizon_tolerance"]:
            problems.append(f"horizon: {name} differs from |U_e{i + 1}|^2 by {worst:.2e} at cos_nadir = 0")
    return problems


def _check_b2(df, spec):
    wide = df.pivot_table(index=["grid", "variant", "energy", "radius"], columns="quantity", values="value")
    worst = np.abs(wide[["F1", "F2", "F3"]].sum(axis=1) - 1).max()
    if worst > spec["checks"]["unitarity_tolerance"]:
        return [f"unitarity: |F1 + F2 + F3 - 1| reaches {worst:.2e}"]
    return []


def _check_b4(df, spec):
    # nu_e scatters on electrons through CC and NC: always above nu_mu, nu_tau, at every recoil threshold
    # (es_<flavour> and es_<flavour>_T<threshold>) where it is not zero (below threshold both are)
    wide = df[df.quantity.str.startswith("es_")].pivot_table(
        index=["grid", "variant", "energy"], columns="quantity", values="value")
    problems = []
    suffixes = sorted({c[len("es_nue"):] for c in wide.columns if c.startswith("es_nue")})
    for suffix in suffixes:
        nue = wide[f"es_nue{suffix}"]
        for other in (f"es_numu{suffix}", f"es_nutau{suffix}"):
            if other in wide.columns:
                bad = (nue <= wide[other]) & nue.notna() & ~((nue == 0) & (wide[other] == 0))
                if bad.any():
                    problems.append(f"es_nue{suffix} <= {other} at {bad.sum()} energies")
    return problems


RESPONSE_COLUMNS = ["detector", "channel", "kind", "true_axis", "true_low", "true_high", "observed_low",
                    "observed_high", "value"]
FLAVOURS = ("nue", "numu", "nutau")
ROW_SUM_TOLERANCE = 1e-3   # a smearing row may sum to 1 + this (the rounding of published tables, B5 spec)


def load_response(path):
    """A B5 contribution's own detector response (response.parquet), or None."""
    path = Path(path) / "response.parquet"
    return pd.read_parquet(path) if path.exists() else None


def _check_b5_response(contribution, spec):
    """B5 part 2: settings.response is "spec" or "own"; "own" needs response.parquet with an efficiency and a
    smearing matrix for every detector/channel the contribution gives in observed energy."""
    df = contribution.data
    observed = df[df["grid"] == "observed"]
    if observed.empty:
        return []
    from .build import xsec_models

    settings = contribution.meta.get("settings") or {}
    mode = settings.get("response")
    if mode not in ("spec", "own"):
        return ["meta.yaml: settings.response must be 'spec' or 'own' for observed-energy rates (grid observed)"]
    stated = settings.get("cross_sections") or {}
    for channel in sorted({q.split("/")[1] for q in observed["quantity"]} & set(stated)):
        try:
            xsec_models(stated[channel], channel)
        except ValueError as error:
            return [f"meta.yaml: settings.cross_sections: {error}"]
    if mode == "spec":
        return []
    table = load_response(contribution.path)
    if table is None:
        return ["settings.response is 'own' but response.parquet is missing"]
    missing = [c for c in RESPONSE_COLUMNS if c not in table.columns]
    if missing:
        return [f"response.parquet: missing columns {missing}"]
    problems = []
    if "flavour" not in table.columns:
        table = table.assign(flavour="")
    table = table.assign(flavour=table.flavour.fillna("").astype(str))
    for case in sorted({q.rsplit("/", 1)[0] for q in observed["quantity"]}):
        detector, channel = case.split("/")
        sub = table[(table.detector == detector) & (table.channel == channel)]
        if set(sub.flavour) - {"", *FLAVOURS}:
            problems.append(f"response.parquet: flavour of {case} must be one of {', '.join(FLAVOURS)} or empty")
            continue
        for kind in ("efficiency", "smearing"):
            part = sub[sub.kind == kind]
            if part.empty:
                problems.append(f"response.parquet: no {kind} for {case}")
            elif not part["value"].between(0, 1).all():
                problems.append(f"response.parquet: {kind} of {case} outside [0, 1]")
        smearing = sub[sub.kind == "smearing"]
        if not smearing.empty:
            problems += _check_smearing(smearing, case, channel)
    return problems


def _check_smearing(smearing, case, channel):
    """One detector/channel's smearing rows: one true axis; per flavour only for ES in neutrino energy (nue and
    numu, nutau equal to numu); every row summing to at most 1."""
    axes = set(smearing.true_axis)
    if axes - {"observed", "neutrino"} or len(axes) > 1:
        return [f"response.parquet: true_axis of {case} must be one of 'observed' or 'neutrino'"]
    neutrino = axes == {"neutrino"}
    if neutrino and channel.startswith("nc_"):
        return [f"response.parquet: a matrix in neutrino energy applies to CC and ES channels only ({case})"]
    flavours = set(smearing.flavour)
    if channel == "es" and neutrino:
        if not {"nue", "numu"} <= flavours or "" in flavours:
            return [f"response.parquet: an ES matrix in neutrino energy of {case} needs flavour nue and numu rows"]
        if "nutau" in flavours:
            key = ["true_low", "true_high", "observed_low", "observed_high"]
            pair = smearing[smearing.flavour == "numu"].merge(smearing[smearing.flavour == "nutau"], on=key,
                                                               how="outer", suffixes=("_mu", "_tau"))
            if not np.allclose(pair.value_mu.fillna(0), pair.value_tau.fillna(0), rtol=1e-6, atol=1e-12):
                return [f"response.parquet: the nutau matrix of {case} differs from numu's (SNUfish's ES cross "
                        "sections of the two are equal)"]
    elif flavours != {""}:
        return [f"response.parquet: flavour applies to ES matrices in neutrino energy only ({case})"]
    rows = smearing.groupby(["flavour", "true_low", "true_high"])["value"].sum()
    if (rows > 1 + ROW_SUM_TOLERANCE).any():
        return [f"response.parquet: smearing rows of {case} sum to more than 1"]
    return []


BENCHMARK_CHECKS = {"B3_earth": _check_b3, "B2_sun": _check_b2, "B4_xsec": _check_b4}


def validate_ssm(spec=None):
    """B2 part 1 (the solar models) has no contributions: its checks run on the
    solar-model registry (benchmarks/B2_sun/models.yaml). Returns {model: [problems]}."""
    from .solar import COMPONENTS, electron_density, models, table

    spec = spec or load_spec("B2_sun")
    checks = spec["checks"]
    out = {}
    for name, model in models().items():
        problems = []
        flux = model["fluxes"]
        missing = [c for c in COMPONENTS if c not in flux]
        if missing:
            problems.append(f"fluxes missing {missing}")
        bad = [c for c in COMPONENTS if c in flux and not (np.isfinite(flux[c]) and flux[c] > 0)]
        if bad:
            problems.append(f"fluxes not positive and finite: {bad}")
        errors = model.get("flux_uncertainty") or {}
        bad = [c for c, e in errors.items() if not (np.isfinite(e) and e > 0)]
        if bad:
            problems.append(f"flux uncertainties not positive: {bad}")
        if model.get("flux_correlation") is not None:
            c = np.asarray(model["flux_correlation"], dtype=float)
            if c.shape != (len(COMPONENTS), len(COMPONENTS)):
                problems.append(f"flux correlation is {c.shape}, expected {len(COMPONENTS)} x {len(COMPONENTS)}")
            elif not (np.allclose(c, c.T) and np.allclose(np.diag(c), 1.0) and np.abs(c).max() <= 1.0):
                problems.append("flux correlation not symmetric with unit diagonal and |rho| <= 1")
            elif np.linalg.eigvalsh(c).min() < 0:
                problems.append(f"flux correlation not positive semi-definite (eigenvalue {np.linalg.eigvalsh(c).min():.2e})")

        data = table(name)
        r = data[:, 0]
        for k, component in enumerate(COMPONENTS):
            profile = data[:, 2 + k]
            norm = np.trapezoid(profile, r)
            if abs(norm - 1) > checks["production_normalisation_tolerance"]:
                problems.append(f"{component} production profile integrates to {norm:.8f}")
            if (profile < 0).any():
                problems.append(f"{component} production profile negative at {(profile < 0).sum()} radii")
        radius = np.linspace(checks["density_decreasing_beyond"], 0.9, 200)
        log_ne = np.log10(electron_density(name, radius))
        if not np.all(np.diff(log_ne) < 0):
            where = radius[1:][np.diff(log_ne) >= 0]
            problems.append(f"electron density not falling beyond r = {checks['density_decreasing_beyond']} "
                            f"(first at r = {where[0]:.3f})")
        end = r[-1]
        if end < 0.9:  # the fitted tail must join the table
            inside, outside = np.log10(electron_density(name, [end - 1e-4, end + 1e-4]))
            if abs(outside - inside) > checks["tail_jump_tolerance_log10"]:
                problems.append(f"density tail jumps by {outside - inside:+.4f} in log10 n_e at r = {end:.4f}")
        out[name] = problems
    return out
