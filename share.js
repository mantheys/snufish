// What a shared link of the page names: its keys, the preset names and the result-template ids. These are public
// (docs/api.md, "Calculator") so links people have shared keep working; tests/test_public_api.py holds them against
// a committed snapshot. Kept apart from app.js so that node can import them without a page.
import { CHECKS, PRESETS as EXPERIMENTS } from "./checks.js";

// the solar flux components, in the page's order
export const ORDER = ["pp", "pep", "hep", "Be7", "B8", "N13", "O15", "F17"];

// the detector presets: the opening example (a thumb held up to the Sun: every solar neutrino, ES on its electrons, a
// perfect detector) and the experiments of checks.js
export const PRESETS = {
  thumb: { detector: "water", channel: "es", site: "SURF", threshold: 0, "res-model": "quadrature", "res-a": 0, "res-b": 0,
           "eff-model": "parametric", eff: 100, "eff-e50": 0, mass: "", years: "", "unc-scale": 0, "unc-res": 0, "unc-norm": 0,
           components: ORDER, quantity: "rate", period: "annual", unit: "g" },
  ...EXPERIMENTS,
};

// the result templates ("check" in a link): the opening example and the published checks
export const TEMPLATE_IDS = ["thumb", ...CHECKS.map((c) => c.id)];

// share-link keys: control id -> key (select and input values), radio group -> key, and the two set apart
// (components, a comma-separated list; orbit, "1" when the real Earth–Sun distance is on)
export const KEYS = { set: "set", solar: "solar", site: "site", earth: "earth", detector: "target", channel: "channel",
                      xsec: "xsec", preset: "preset", threshold: "threshold", "res-model": "resolution", "res-a": "a", "res-b": "b",
                      eff: "eff", "eff-e50": "e50", "eff-width": "width", mass: "mass", years: "years", "unc-scale": "dscale",
                      "unc-res": "dres", "unc-norm": "dnorm", "eff-model": "efficiency", unit: "unit", check: "check" };
export const RADIOS = { b8: "b8", es: "es", quantity: "q", period: "period" };
export const FLAGS = { components: "components", orbit: "orbit" };
