"""AmberX hiring plan of one requisition: 03-config/hiring-plan.json.

opened_at, target_date, headcount and the approved salary band. The user states them; the job post,
the offer check and the recruiting report read them from this one place.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

BASES = ("gross", "net")
CURRENCY = "VND"


def path(run: Path) -> Path:
    return run / "03-config" / "hiring-plan.json"


def load(run: Path) -> dict:
    p = path(run)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def date(text: str, what: str = "date") -> dt.date:
    try:
        return dt.date.fromisoformat(str(text))
    except ValueError:
        raise ValueError(f"{what} must look like 2027-01-15") from None


def money(n) -> str:
    return f"{round(n):,}".replace(",", ".") + " đồng"


def money_range(low, high) -> str:
    return money(high) if low == high else f"{money(low).removesuffix(' đồng')} – {money(high)}"


class VND(int):
    """An amount: reads as "3.500.000 đồng" in text, and stays a number in Excel."""

    def __str__(self) -> str:
        return money(int(self))


def update(run: Path, opened=None, target=None, headcount=None, low=None, high=None, basis=None) -> dict:
    d = load(run)
    if opened:
        if date(opened, "--opened") > dt.date.today():
            raise ValueError("--opened is in the future")
        d["opened_at"] = opened
    if target:
        d["target_date"] = date(target, "--target").isoformat()
    if d.get("opened_at") and d.get("target_date") and d["target_date"] < d["opened_at"]:
        raise ValueError("the target date is before the opening date")
    if headcount is not None:
        if headcount < 1:
            raise ValueError("--headcount must be at least 1")
        d["headcount"] = headcount
    if low is not None or high is not None or basis:
        b = dict(d.get("salary_band") or {"basis": "gross"})
        b.update({k: v for k, v in (("min", low), ("max", high), ("basis", basis)) if v is not None})
        if not (b.get("min") and b.get("max")) or not 0 < b["min"] <= b["max"]:
            raise ValueError("the salary band needs --salary-min and --salary-max, with min <= max")
        if b["min"] < 1_000_000:
            raise ValueError("the salary band is monthly, in full VND (45 million = 45000000)")
        d["salary_band"] = {**b, "currency": CURRENCY}
    p = path(run)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return d
