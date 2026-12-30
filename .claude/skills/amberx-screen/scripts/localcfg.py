"""Per-machine, per-person settings for the amberx-screen skill.

Everything that differs between machines or Claude accounts lives in
<repo>/amberx.local.json, which is git-ignored: company display name, office,
time zone, email signature, how each integration is reached, the Tesseract path.
The repo itself never holds anything personal, so a fresh clone on another
machine works as soon as `amberx.py setup` has written this file.
"""
from __future__ import annotations

import json
from pathlib import Path

from files import read_json

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
PATH = REPO / "amberx.local.json"
TEMPLATE = HERE.parent / "references" / "amberx.local.template.json"

# Integration modes, by function (never by a connector id, which differs per account):
#   "auto"  use a connected connector that offers this function if there is one, else "file"
#   "file"  never call a connector; write a file the user sends or uploads themselves
#   "off"   skip the step
INTEGRATION_MODES = {"auto", "file", "off"}
INTEGRATION_FUNCTIONS = ("job_posting", "email", "calendar", "cv_source")


def defaults() -> dict:
    return json.loads(TEMPLATE.read_text(encoding="utf-8"))


def load() -> dict:
    """Template defaults overlaid with the local file, if any. Never fails on a missing file."""
    cfg = defaults()
    cfg.pop("_comment", None)
    if PATH.exists():
        mine = read_json(PATH)
        for k, v in mine.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k] = {**cfg[k], **v}
            else:
                cfg[k] = v
    return cfg


def problems(cfg: dict) -> list[str]:
    out = []
    for fn in INTEGRATION_FUNCTIONS:
        mode = (cfg.get("integrations") or {}).get(fn)
        if mode not in INTEGRATION_MODES:
            out.append(f"integrations.{fn} = {mode!r}; expected one of {sorted(INTEGRATION_MODES)}")
    if cfg.get("report_language") not in ("vi", "en"):
        out.append("report_language must be 'vi' or 'en'")
    return out


def runs_dir(cfg: dict | None = None) -> Path:
    cfg = cfg or load()
    d = (cfg.get("runs_dir") or "").strip()
    return Path(d).expanduser() if d else REPO / "runs"
