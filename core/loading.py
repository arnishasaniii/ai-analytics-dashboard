"""Reading uploaded files, Google Sheets links and the bundled demo datasets."""

from __future__ import annotations

import csv
import io
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

MAX_FILE_MB = 25
MAX_ROWS = 500_000
MAX_COLS = 200
HEADER_SCAN_ROWS = 25


class LoadError(ValueError):
    """A problem the user can fix (too big, not shared, empty...). `code` maps to a UI message."""

    def __init__(self, code: str, **params):
        super().__init__(code)
        self.code = code
        self.params = params


@dataclass(frozen=True)
class Sample:
    key: str
    path: Path
    fmcg: bool


SAMPLES = {
    "fmcg": Sample("fmcg", ROOT / "data/samples/fmcg_sales_demo.csv", True),
    "ecommerce": Sample("ecommerce", ROOT / "data/samples/ecommerce_orders_demo.csv", False),
    "marketing": Sample("marketing", ROOT / "data/samples/marketing_campaigns_demo.csv", False),
    "finance": Sample("finance", ROOT / "data/samples/finance_budget_demo.csv", False),
    "hr": Sample("hr", ROOT / "data/samples/hr_demo.csv", False),
    "inventory": Sample("inventory", ROOT / "data/samples/inventory_demo.csv", False),
    "saas": Sample("saas", ROOT / "data/samples/saas_subscriptions_demo.csv", False),
    "restaurant": Sample("restaurant", ROOT / "data/samples/restaurant_pos_demo.csv", False),
}


def is_excel(file_name: str) -> bool:
    return file_name.lower().endswith((".xlsx", ".xlsm", ".xls"))


def list_sheets(file_bytes: bytes, file_name: str) -> list:
    if not is_excel(file_name):
        return []
    with pd.ExcelFile(io.BytesIO(file_bytes)) as xl:
        return [str(s) for s in xl.sheet_names]


def detect_header_row(raw: pd.DataFrame) -> int:
    """
    Index of the row that holds the column names. Exports often start with a
    title, a date line or blank rows: the header is the first row that is
    (almost) as wide as the table, mostly text, and followed by data rows.
    """
    top = raw.head(HEADER_SCAN_ROWS)
    if top.empty:
        return 0
    filled = top.notna().sum(axis=1)
    width = int(filled.max())
    if width <= 1:
        return 0
    for i, row in top.iterrows():
        values = row.dropna()
        if len(values) < max(2, 0.8 * width):
            continue
        texts = values.map(lambda v: isinstance(v, str) and not _looks_number(v))
        if texts.mean() >= 0.7 and values.astype(str).str.strip().nunique() == len(values):
            return int(i)
    return 0


def _looks_number(text: str) -> bool:
    return bool(re.fullmatch(r"\s*[-+]?[\d.,\s€$£%]+\s*", text))


def _apply_header(raw: pd.DataFrame) -> pd.DataFrame:
    h = detect_header_row(raw)
    header = raw.iloc[h].tolist()
    body = raw.iloc[h + 1:].reset_index(drop=True)
    names = [str(c).strip() if pd.notna(c) and str(c).strip() else f"column_{j + 1}" for j, c in enumerate(header)]
    body.columns = names
    body = body.dropna(axis=1, how="all")
    # let pandas re-infer types now that the title/header rows are gone
    return body.infer_objects().apply(_retype)


def _retype(col: pd.Series) -> pd.Series:
    if not (pd.api.types.is_object_dtype(col) or pd.api.types.is_string_dtype(col)):
        return col
    converted = pd.to_numeric(col, errors="coerce")
    return converted if converted.notna().sum() == col.notna().sum() and col.notna().any() else col


def _read_csv(file_bytes: bytes) -> pd.DataFrame:
    last_error = None
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = file_bytes.decode(encoding)
            break
        except UnicodeDecodeError as e:
            last_error = e
    else:
        raise last_error
    sample = text[:20000]
    try:
        sep = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        sep = ","
    # fast C parser; the column count comes from the widest of the first rows, so title lines
    # above the real header (which are narrower) don't decide the table's width
    try:
        width = max((len(r) for r in csv.reader(io.StringIO(sample), delimiter=sep)), default=1)
        raw = pd.read_csv(io.StringIO(text), sep=sep, header=None, names=range(width), dtype=str,
                          keep_default_na=True, skip_blank_lines=True, on_bad_lines="skip", engine="c")
    except (pd.errors.ParserError, ValueError, csv.Error):
        raw = pd.read_csv(io.StringIO(text), sep=sep, header=None, dtype=str, keep_default_na=True,
                          skip_blank_lines=True, on_bad_lines="skip", engine="python")
    return _apply_header(raw)


ALL_SHEETS = "__all__"


def combine_sheets(file_bytes: bytes) -> pd.DataFrame:
    """Every sheet of a workbook stacked into one table, with a Sheet column saying where each row came from.
    Sheets are matched by column name (e.g. one sheet per month or per store with the same layout)."""
    frames = []
    for name, raw in pd.read_excel(io.BytesIO(file_bytes), sheet_name=None, header=None).items():
        if raw.dropna(how="all").empty:
            continue
        part = _apply_header(raw)
        if part.empty:
            continue
        part.insert(0, "Sheet", str(name))
        frames.append(part)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True, sort=False)


def read_table(file_bytes: bytes, file_name: str, sheet: str | None = None) -> pd.DataFrame:
    """Read CSV or Excel, finding the real header row. Raises LoadError for user-fixable problems."""
    size_mb = len(file_bytes) / 1_048_576
    if size_mb > MAX_FILE_MB:
        raise LoadError("too_big", mb=round(size_mb, 1), limit=MAX_FILE_MB)
    if is_excel(file_name) and sheet == ALL_SHEETS:
        df = combine_sheets(file_bytes)
    elif is_excel(file_name):
        raw = pd.read_excel(io.BytesIO(file_bytes), sheet_name=sheet or 0, header=None)
        df = _apply_header(raw)
    else:
        df = _read_csv(file_bytes)
    if df.empty or df.shape[1] == 0:
        raise LoadError("empty")
    if len(df) > MAX_ROWS:
        raise LoadError("too_many_rows", rows=len(df), limit=MAX_ROWS)
    if df.shape[1] > MAX_COLS:
        raise LoadError("too_many_cols", cols=df.shape[1], limit=MAX_COLS)
    return df


def read_sample(key: str) -> tuple[bytes, str]:
    sample = SAMPLES[key]
    return sample.path.read_bytes(), sample.path.name


# --- Google Sheets (public "anyone with the link" sheets only, no API key needed)

_SHEET_URL = re.compile(r"^https://docs\.google\.com/spreadsheets/d/([A-Za-z0-9_-]{20,})(?:/[^?#]*)?(?:[?#].*)?$")
_GID = re.compile(r"[#?&]gid=(\d+)")


def google_sheet_csv_url(url: str) -> str:
    """Turn a normal Google Sheets link into its CSV export link. Only docs.google.com is accepted."""
    url = (url or "").strip()
    m = _SHEET_URL.match(url)
    if not m:
        raise LoadError("bad_sheet_url")
    gid = _GID.search(url)
    export = f"https://docs.google.com/spreadsheets/d/{m.group(1)}/export?format=csv"
    return export + (f"&gid={gid.group(1)}" if gid else "")


def fetch_google_sheet(url: str, timeout: float = 15.0) -> bytes:
    export = google_sheet_csv_url(url)
    request = urllib.request.Request(export, headers={"User-Agent": "TesseraAnalysis/1.0"})
    limit = MAX_FILE_MB * 1_048_576
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:      # noqa: S310 (host is fixed above)
            final_host = urllib.parse.urlparse(resp.geturl()).netloc
            content_type = resp.headers.get("Content-Type", "")
            data = resp.read(limit + 1)
    except urllib.error.HTTPError as e:
        raise LoadError("sheet_not_shared" if e.code in (401, 403, 404) else "sheet_failed") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise LoadError("sheet_failed") from e
    if len(data) > limit:
        raise LoadError("too_big", mb=f">{MAX_FILE_MB}", limit=MAX_FILE_MB)
    # a private sheet redirects to the Google sign-in page (HTML), not CSV
    trusted_host = final_host.endswith(".google.com") or final_host.endswith(".googleusercontent.com")
    if "text/html" in content_type or not trusted_host:
        raise LoadError("sheet_not_shared")
    return data
