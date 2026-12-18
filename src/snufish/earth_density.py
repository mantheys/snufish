"""Uncertainty of the matter density near the detector: the Earth-density rows of the error budget.

The night rate, and so A_DN, responds to rho*Ye along the last ~100 km of every chord, which is the crust and
lithospheric mantle under the detector; the deep Earth hardly enters (docs/methods.md, "Earth density
uncertainty"). ``reference/earth/near_detector_density.yaml`` lists coherent changes of the radial model, one per
term (a depth range scaled in density or Ye, or the Moho moved), each with its 1 sigma and its source. For each
term, :func:`variants` writes the model at +1 and -1 sigma as a ``regions:`` file that the B3 driver solves;
``engine.budget`` takes half the difference of the quantity as the term's sigma and adds the terms in
quadrature with the other sampled sources.

Only radial models with continuous or layered regions can be varied: ``prem_crust1`` (the site's CRUST1.0
column) and the B3 spec's region models (``prem_full``, ``prem_four``). Others (constant shells, the chords of
``prem_crust1_3d``) get no rows.
"""

import functools

import yaml

from . import crust
from .paths import repo_root
from .spec import load_spec

CONFIG = ("reference", "earth", "near_detector_density.yaml")
CRUST_MAX_DENSITY = 3.0  # g/cm^3: the constant regions from the surface down to the first denser one are the crust
SPLIT_KM = 50.0          # as scan.SPLIT_KM: NuFast-Earth's mean density per crossing follows the profile


@functools.lru_cache(maxsize=1)
def config():
    with repo_root().joinpath(*CONFIG).open() as handle:
        return yaml.safe_load(handle)


def terms(site):
    """{name: term} of the site: the defaults with the site's overrides."""
    data = config()
    out = {name: dict(term) for name, term in data["terms"].items()}
    for name, override in (data.get("sites") or {}).get(site, {}).items():
        out[name] = dict(out.get(name, {}), **override)
    return out


def base_regions(earth_model, site):
    """Regions (innermost first) of a model that can be varied, else None."""
    if earth_model == "prem_crust1":
        return crust.regions(earth_model, site)
    model = load_spec("B3_earth")["earth_models"].get(earth_model, {})
    return [dict(r) for r in model["regions"]] if "regions" in model else None


def moho_depth(regions, radius):
    """Depth (km) of the bottom of the crust: the constant regions lighter than CRUST_MAX_DENSITY at the top."""
    inner = radius
    for k in range(len(regions) - 1, -1, -1):
        r = regions[k]
        if len(r["coefficients"]) != 1 or r["coefficients"][0] > CRUST_MAX_DENSITY:
            break
        inner = regions[k - 1]["outer_radius_km"] if k else 0.0
    return radius - inner


def scaled(regions, radius, top_km, bottom_km, density=1.0, ye=1.0):
    """The regions with everything between ``top_km`` and ``bottom_km`` below the surface scaled in density
    (every polynomial coefficient) and Ye; regions cut at the two depths."""
    r_low, r_high = radius - bottom_km, radius - top_km
    out, inner = [], 0.0
    for region in regions:
        outer = region["outer_radius_km"]
        cuts = sorted({inner, outer, *(c for c in (r_low, r_high) if inner < c < outer)})
        for a, b in zip(cuts[:-1], cuts[1:]):
            piece = dict(region, outer_radius_km=round(b, 6))
            if r_low <= a and b <= r_high:
                piece["coefficients"] = [c * density for c in region["coefficients"]]
                piece["ye"] = region["ye"] * ye
            out.append(piece)
        inner = outer
    return out


def _depth(value, moho):
    return moho if value == "moho" else float(value)


def variants(earth_model, site):
    """[(label, sigma text, (earth model at +1 sigma, at -1 sigma))] for every term that applies, the models as
    ``regions:FILE`` names. Empty for a model that cannot be varied."""
    regions = base_regions(earth_model, site)
    if regions is None:
        return []
    radius = load_spec("B3_earth")["earth"]["radius_km"]
    moho = moho_depth(regions, radius)
    out = []
    for name, term in terms(site).items():
        sigma, kind = float(term["sigma"]), term["kind"]
        if sigma <= 0:
            continue
        if kind == "moho":
            if earth_model != "prem_crust1":
                continue
            pair = [crust.regions(earth_model, site, moho_shift_km=k * sigma) for k in (1, -1)]
            text = f"{sigma:g} km"
        else:
            top, bottom = (_depth(v, moho) for v in term["depth_km"])
            if bottom <= top:
                continue
            factor = {"density": "density", "ye": "ye"}[kind]
            pair = [scaled(regions, radius, top, bottom, **{factor: 1 + k * sigma}) for k in (1, -1)]
            text = f"{100 * sigma:g} %"
        models = tuple(f"regions:{crust.write_regions(crust.split(r, SPLIT_KM), f'{earth_model}_{site}_{name}{s}')}"
                       for r, s in zip(pair, ("up", "down")))
        out.append((term.get("label", name), text, models))
    return out
