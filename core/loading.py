"""Reading uploaded files and the bundled demo datasets."""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Sample:
    key: str
    title: str
    description: str
    path: Path
    fmcg: bool


SAMPLES = {
    "fmcg": Sample("fmcg", "FMCG sales", "Two years of daily sell-in across 10 retail accounts, "
                   "5 products and seasonal campaigns.", ROOT / "data/samples/fmcg_sales_demo.csv", True),
    "hr": Sample("hr", "HR workforce", "420 employees with departments, salaries, "
                 "performance scores and hire/exit dates.", ROOT / "data/samples/hr_demo.csv", False),
}


def read_table(file_bytes: bytes, file_name: str) -> pd.DataFrame:
    """Read CSV (utf-8, utf-8 with BOM, then latin-1; delimiter sniffed) or Excel."""
    name = file_name.lower()
    if name.endswith((".xlsx", ".xlsm", ".xls")):
        return pd.read_excel(io.BytesIO(file_bytes))
    last_error = None
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(io.BytesIO(file_bytes), encoding=encoding, sep=None, engine="python")
        except UnicodeDecodeError as e:
            last_error = e
    raise last_error


def read_sample(key: str) -> tuple[bytes, str]:
    sample = SAMPLES[key]
    return sample.path.read_bytes(), sample.path.name
