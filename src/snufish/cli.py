"""``snufish`` command line: validate, build, reference."""

import argparse
import datetime
import sys

from . import __version__
from .contribution import find_contributions, load_contribution, validate, write_contribution
from .paths import contributions_dir
from .spec import available_benchmarks, load_spec


def cmd_validate(args):
    paths = args.paths or find_contributions(args.benchmark, args.extra)
    failed = 0
    if not args.paths and args.benchmark in (None, "B2_sun"):  # B2: the solar-model registry
        from .contribution import validate_ssm

        for model, problems in validate_ssm().items():
            print(f"{'ok     ' if not problems else 'INVALID'} B2_sun/models/{model}")
            for problem in problems:
                print(f"  - {problem}")
            failed += bool(problems)
    for path in paths:
        problems = validate(load_contribution(path))
        print(f"{'ok     ' if not problems else 'INVALID'} {path}")
        for problem in problems:
            print(f"  - {problem}")
        failed += bool(problems)
    return 1 if failed else 0


def cmd_build(args):
    from .build import BUILDERS, build, combine_day_night, combine_observed, combine_rates, combine_ssm

    combine_ssm(args.out)
    for benchmark in args.benchmark or available_benchmarks():
        if benchmark in BUILDERS and benchmark != "B5_rates":
            build(benchmark, extra_roots=args.extra, out_dir=args.out, strict=not args.skip_invalid)
    combine_day_night(args.out)
    combine_rates(args.out)
    combine_observed(args.out)
    if "B5_rates" in (args.benchmark or available_benchmarks()):  # needs the folded rates above
        build("B5_rates", extra_roots=args.extra, out_dir=args.out, strict=not args.skip_invalid)
    return 0


def _reference_records(spec):
    if spec.id == "B3_earth":
        from .reference import earth

        variants = earth.solved_variants(spec)
        return variants, ("constant shells: exact matrix exponential per segment; continuous regions: fourth-order "
                          f"commutator-free Magnus along the chord, {earth.CONVERGED_STEP_KM} km steps ending on "
                          "every region border"), [
            r for variant in variants for grid in spec.grids for r in earth.solve_b3(spec, variant, grid)]
    if spec.id == "B4_xsec":
        from .reference import xsec

        return ["default", "es_bks"], ("nu-e elastic scattering, all recoil energies and above each ES threshold of the spec: tree-level SM "
                                       "(default) and with the BKS 1995 radiative corrections (es_bks)"), [
            r for grid in spec.grids for r in xsec.solve_b4(spec, grid)]
    from .reference import sun

    variants = list(spec.variants)
    return variants, "adiabatic: |V_ei(r0)|^2 from the eigenvectors at the production point", [
        r for variant in variants for grid in spec.grids for r in sun.solve_b2(spec, variant, grid)]


def cmd_reference(args):
    spec = load_spec(args.benchmark)
    variants, method, records = _reference_records(spec)
    meta = {
        "tool": "snufish-reference",
        "tool_version": __version__,
        "tool_commit": None,
        "benchmark": spec.id,
        "benchmark_version": spec.version,
        "contributor": "SNUfish maintainers",
        "date": datetime.date.today().isoformat(),
        "command": f"snufish reference {spec.id}",
        "settings": {"method": method, "variants": variants},
        "license": "CC-BY-4.0",
    }
    path = contributions_dir() / meta["tool"] / spec.id / meta["tool_version"]
    write_contribution(path, meta, records, spec)
    print(f"wrote {path} ({len(records)} rows)")
    return 0


def cmd_scan(args):
    import numpy as np

    from .build import _write_frame
    from .paths import build_dir
    from .scan import scan

    out = build_dir()
    out.mkdir(parents=True, exist_ok=True)
    dm2 = np.round(np.arange(args.dm2_min, args.dm2_max + 1e-9, args.dm2_step), 4)
    _status_notes([("solar_model", args.solar_model)])
    for name, frame in scan(dm2, site=args.site, solar_model=args.solar_model).items():
        _write_frame(frame, out / f"{name}.parquet")
        print(f"wrote   {out / name}.parquet ({len(frame)} rows)")
    return 0


def _status_notes(choices):
    """Print a note for every (category, name) that is not the state of the art (reference/status.yaml)."""
    from . import engine
    from .uncertainty import inputs

    for category, name in choices:
        found = engine.status(inputs(), category, name)
        if found["status"] != "current":
            instead = f"; state of the art: {found['superseded_by']}" if found["superseded_by"] else ""
            print(f"note    {name} is {found['status']}{instead}. {found['summary']}")


def _xsec_status(channel, name):
    from . import engine
    from .uncertainty import inputs

    return engine.status(inputs(), "xsec_model", name, channel)


def cmd_status(args):
    from . import engine
    from .uncertainty import inputs

    table = inputs()["status"]
    for category in ("parameter_set", "solar_model", "earth_model", "es_model", "xsec_model"):
        entries = [(channel, name) for channel, models in table[category].items() for name in models] \
            if category == "xsec_model" else [(None, name) for name in table[category]]
        for channel, name in entries:
            found = engine.status(inputs(), category, name, channel)
            where = f"{category}:{channel}" if channel else category
            instead = f" -> {found['superseded_by']}" if found["superseded_by"] else ""
            print(f"{where:26} {name:32} {found['status']:13}{instead}")
    print("\nModel ranges run over the 'current' entries only; see docs/status-of-inputs.md.")
    return 0


def cmd_budget(args):
    from .build import _write_frame
    from .paths import build_dir
    from .engine import TableProbabilities
    from .uncertainty import predictions, write_budget

    _status_notes([("solar_model", args.solar_model), *(("parameter_set", s) for s in args.sets)])
    probabilities = TableProbabilities(args.tables) if args.tables else None
    frames = write_budget(args.sets, args.solar_model, args.n, args.seed, probabilities=probabilities)
    frames["Budget_Predictions"] = predictions(frames["Budget"])
    _write_frame(frames["Budget_Predictions"], build_dir() / "Budget_Predictions.parquet")
    for name, frame in frames.items():
        print(f"wrote   build/data/{name}.parquet ({len(frame)} rows)")
    return 0


def cmd_export_app(args):
    from .export import export_app

    manifest = export_app(args.out, s12=args.s12, dm21=args.dm21, jobs=args.jobs, inputs_only=args.inputs_only)
    for name in manifest["files"]:
        print(f"wrote   {args.out}/{name}")
    return 0


def cmd_export_sections(args):
    from .sections import export_sections

    print(f"wrote   {export_sections(args.tables)}")
    return 0


def cmd_export_pkl(args):
    from .pkl import solar_spectrum, write_pkl

    _status_notes([("solar_model", args.solar_model)] + ([("parameter_set", args.parameter_set)] if args.period != "none" else []))
    frame = solar_spectrum(args.solar_model, args.period, args.parameter_set, args.site, args.earth_model)
    print(f"wrote   {write_pkl(frame, args.out, args.datafile, args.path)} ({len(frame)} rows)")
    return 0


def cmd_export_xsec(args):
    from .pkl import xsec_comparison, write_pkl

    found = _xsec_status("cc_nuebar_ar40", args.nuebar_model)
    if found["status"] != "current":
        print(f"note    {args.nuebar_model} is {found['status']}; state of the art: {found['superseded_by']}. {found['summary']}")
    records = xsec_comparison(args.marley, args.cc_model, nuebar_model=args.nuebar_model, nc_model=args.nc_model)
    out = write_pkl(records, args.out, args.datafile, args.path)
    print(f"wrote   {out} ({len(records)} curves, nu_e CC: {args.cc_model}, nu_e-bar CC: {args.nuebar_model}, NC: {args.nc_model})")
    return 0


def _parser():
    """The command line: its subcommands, options and defaults are public (docs/api.md; tests/test_public_api.py)."""
    parser = argparse.ArgumentParser(prog="snufish", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("validate", help="check contributions against their benchmark spec")
    p.add_argument("paths", nargs="*", help="contribution directories (default: all)")
    p.add_argument("--benchmark")
    p.add_argument("--extra", nargs="*", default=[], help="extra contribution roots (private overlays)")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("build", help="validate and write plotipus frames to build/data")
    p.add_argument("--benchmark", nargs="*")
    p.add_argument("--extra", nargs="*", default=[], help="extra contribution roots (private overlays)")
    p.add_argument("--out", help="output directory (default build/data)")
    p.add_argument("--skip_invalid", action="store_true", help="skip invalid contributions instead of stopping")
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("reference", help="(re)compute the SNUfish reference contribution")
    p.add_argument("benchmark", choices=["B2_sun", "B3_earth", "B4_xsec"])
    p.set_defaults(func=cmd_reference)

    p = sub.add_parser("scan", help="solar observables against Delta m^2_21 and at each parameter set")
    p.add_argument("--dm2_min", type=float, default=4.0, help="1e-5 eV^2")
    p.add_argument("--dm2_max", type=float, default=10.0)
    p.add_argument("--dm2_step", type=float, default=0.2)
    p.add_argument("--site", default="Kamioka")
    p.add_argument("--solar_model", default="b16_gs98")
    p.set_defaults(func=cmd_scan)

    p = sub.add_parser("budget", help="uncertainty propagation: error budget of the 8B rates and A_DN")
    p.add_argument("--sets", nargs="+", default=["juno_2025", "solar_global_2024"])
    p.add_argument("--solar_model", default="b23_mb22m")
    p.add_argument("--n", type=int, default=400)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--tables", help="app tables directory (snufish export-app) instead of the exact solvers")
    p.set_defaults(func=cmd_budget)

    p = sub.add_parser("status", help="which inputs are the state of the art, legacy or approximations")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("export-app", help="inputs and probability tables of the SNUfish app")
    p.add_argument("--out", default="build/app")
    p.add_argument("--s12", type=float, nargs=3, default=[0.24, 0.38, 0.01], metavar=("START", "STOP", "STEP"))
    p.add_argument("--dm21", type=float, nargs=3, default=[3.0, 11.0, 0.2], metavar=("START", "STOP", "STEP"),
                   help="1e-5 eV^2")
    p.add_argument("--jobs", type=int, default=None, help="worker processes (default: all cores)")
    p.add_argument("--inputs-only", action="store_true", help="rewrite inputs.json only (the tables are unchanged)")
    p.set_defaults(func=cmd_export_app)

    p = sub.add_parser("export-sections", help="uncertainty and impact of each benchmark, for the web page")
    p.add_argument("--tables", default="build/app", help="app tables (snufish export-app); sections.json goes there")
    p.set_defaults(func=cmd_export_sections)

    p = sub.add_parser("export-pkl", help="the solar neutrino spectrum as a plotipus pickle (DUNE papers' layout)")
    p.add_argument("--solar_model", default="b16_gs98")
    p.add_argument("--period", choices=["none", "day", "night", "annual"], default="none",
                   help="none: the model's flux; day/night/annual: the nu_e flux in the detector (times P_ee)")
    p.add_argument("--parameter_set", default="solar_global_2024", help="oscillation parameters, with --period")
    p.add_argument("--site", default="Kamioka", help="detector site, with --period night/annual")
    p.add_argument("--earth_model", default="prem_crust1")
    p.add_argument("--out", default="build/pkl", help="plotipus data_root")
    p.add_argument("--path", default="theory", help="subdirectory (plotipus --path)")
    p.add_argument("--datafile", default="Solar_Neutrino_Spectrum", help="file name without .pkl (plotipus --datafile)")
    p.set_defaults(func=cmd_export_pkl)

    p = sub.add_parser("export-xsec", help="neutrino-argon cross sections up to 100 MeV as a plotipus pickle (paper fig. 2)")
    p.add_argument("--marley", required=True, help="built MARLEY checkout (nu_e CC on 40Ar and ES; NC and nu_e-bar CC "
                   "are SNUfish's reference tables)")
    p.add_argument("--cc_model", default="ar40_marley1_allowed", help="B4 MARLEY variant of the nu_e CC curve")
    p.add_argument("--nuebar_model", default="vandessel2019", choices=["vandessel2019", "vandessel2019_quenched"],
                   help="nu_e-bar CC on 40Ar: Van Dessel et al. 2019 (HF+CRPA, free g_A = 1.27), or the legacy variant "
                   "with the unnatural-parity strength quenched to g_A = 1.00")
    p.add_argument("--nc_model", default="default", choices=["default", "vandessel2019", "tornow2025", "snowglobes"],
                   help="NC on 40Ar: default, the measured discrete 1+ strength (Tornow et al. 2025) plus the HF+CRPA "
                   "continuum (Van Dessel et al. 2019); vandessel2019 or tornow2025, either part alone; snowglobes, "
                   "SNOwGLoBES's table (QRPA, unpublished; legacy)")
    p.add_argument("--out", default="build/pkl", help="plotipus data_root")
    p.add_argument("--path", default="theory", help="subdirectory (plotipus --path)")
    p.add_argument("--datafile", default="xs_comparison", help="file name without .pkl (plotipus --datafile)")
    p.set_defaults(func=cmd_export_xsec)
    return parser


def main(argv=None):
    args = _parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
