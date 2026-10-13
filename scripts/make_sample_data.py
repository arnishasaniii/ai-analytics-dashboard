"""
Regenerates the bundled demo datasets (data/samples) and the small test
fixtures (tests/fixtures). Deterministic: same seed, same files.

    python scripts/make_sample_data.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data" / "samples"
FIXTURES = ROOT / "tests" / "fixtures"

ACCOUNTS = {
    # name: (region, size multiplier)
    "Arbëria Market": ("Prishtinë", 1.6), "Dardania Fresh": ("Prishtinë", 1.3),
    "Iliria Retail": ("Prizren", 1.1), "Kalaja Store": ("Prizren", 0.7),
    "Drini Hypermarket": ("Pejë", 1.2), "Rugova Mini": ("Pejë", 0.45),
    "Gjakova City": ("Gjakovë", 0.85), "Mitrovica Center": ("Mitrovicë", 0.6),
    "Ferizaj Express": ("Ferizaj", 0.75), "Gjilan Corner": ("Gjilan", 0.55),
}
CAMPAIGNS = ["Summer Refresh", "Back to School", "Winter Bundle", "No campaign"]
PRODUCTS = {"Cola 0.5L": 0.9, "Cola 1.5L": 1.9, "Orange 0.5L": 0.85, "Water 1.5L": 0.45, "Iced Tea 0.5L": 0.95}


def fmcg_demo(rng: np.random.Generator) -> pd.DataFrame:
    dates = pd.date_range("2024-10-01", "2026-09-30", freq="D")
    rows = []
    for d in dates:
        season = 1 + 0.35 * np.sin((d.dayofyear - 100) / 365 * 2 * np.pi)
        trend = 1 + 0.18 * (d - dates[0]).days / 730
        weekday = 1.25 if d.dayofweek >= 4 else 1.0
        month = d.month
        campaign = ("Summer Refresh" if month in (6, 7, 8) else
                    "Back to School" if month == 9 else
                    "Winter Bundle" if month in (12, 1) else "No campaign")
        lift = 1.15 if campaign != "No campaign" else 1.0
        for acc, (region, size) in ACCOUNTS.items():
            for product, price in PRODUCTS.items():
                if rng.random() < 0.55:          # not every product sells every day everywhere
                    continue
                units = max(0, rng.normal(60, 18) * size * season * trend * weekday * lift)
                if acc == "Kalaja Store" and d > pd.Timestamp("2026-04-01"):
                    units *= 0.7                 # a declining account for the insights to find
                units = int(round(units))
                revenue = round(units * price * rng.uniform(0.95, 1.05), 2)
                stock = int(units * rng.uniform(1.0, 1.6)) if acc != "Rugova Mini" else int(units * rng.uniform(0.8, 1.0))
                rows.append((d.date(), acc, region, product, campaign, units, revenue, stock))
    df = pd.DataFrame(rows, columns=["Date", "Account", "Region", "Product", "Campaign",
                                     "Units", "Revenue (€)", "Stock Allocation"])
    # two realistic anomalies for the detector to find:
    # a pre-Christmas order spike, and a week of supply problems in May 2026
    dates = pd.to_datetime(df["Date"])
    for mask, factor in [(dates == pd.Timestamp("2025-12-23"), 4.0),
                         (dates.between(pd.Timestamp("2026-05-11"), pd.Timestamp("2026-05-17")), 0.35)]:
        df.loc[mask, "Units"] = (df.loc[mask, "Units"] * factor).round().astype(int)
        df.loc[mask, "Revenue (€)"] = (df.loc[mask, "Revenue (€)"] * factor).round(2)
    return df


FIRST = ["Arta", "Blerim", "Drita", "Ermal", "Fjolla", "Gent", "Hana", "Ilir", "Jeta", "Kushtrim",
         "Lirie", "Mentor", "Nora", "Oltion", "Qëndresa", "Rina", "Shpend", "Teuta", "Valon", "Zana"]
LAST = ["Berisha", "Krasniqi", "Gashi", "Hoxha", "Shala", "Morina", "Bytyçi", "Kelmendi", "Rexhepi", "Hasani"]
DEPARTMENTS = {"Sales": 1.0, "Operations": 0.9, "Finance": 1.15, "IT": 1.3, "HR": 0.95, "Marketing": 1.05}
LOCATIONS = ["Prishtinë", "Prizren", "Pejë", "Ferizaj"]


def hr_demo(rng: np.random.Generator, n: int = 420) -> pd.DataFrame:
    rows = []
    for i in range(n):
        dept = rng.choice(list(DEPARTMENTS))
        hire = pd.Timestamp("2016-01-01") + pd.Timedelta(days=int(rng.integers(0, 3700)))
        tenure = (pd.Timestamp("2026-09-30") - hire).days / 365
        level = rng.choice(["Junior", "Mid", "Senior", "Lead"], p=[0.35, 0.35, 0.2, 0.1])
        base = {"Junior": 650, "Mid": 950, "Senior": 1400, "Lead": 1900}[level]
        salary = round(base * DEPARTMENTS[dept] * rng.uniform(0.9, 1.15) + tenure * 12, 0)
        left = rng.random() < (0.22 if dept == "Sales" else 0.1)
        exit_date = (hire + pd.Timedelta(days=int(rng.integers(200, 2500)))) if left else pd.NaT
        if left and exit_date > pd.Timestamp("2026-09-30"):
            exit_date, left = pd.NaT, False
        rows.append({
            "Employee ID": f"E{1000 + i}",
            "Name": f"{rng.choice(FIRST)} {rng.choice(LAST)}",
            "Department": dept,
            "Location": rng.choice(LOCATIONS),
            "Level": level,
            "Hire Date": hire.date(),
            "Exit Date": exit_date.date() if pd.notna(exit_date) else None,
            "Status": "Left" if left else "Active",
            "Monthly Salary (€)": salary,
            "Performance Score": round(float(np.clip(rng.normal(3.4, 0.7), 1, 5)), 1),
            "Training Hours": int(rng.integers(0, 60)),
            "Absence Days": int(rng.poisson(6)),
        })
    return pd.DataFrame(rows)


def fixtures(rng: np.random.Generator):
    FIXTURES.mkdir(parents=True, exist_ok=True)

    # small FMCG file: 8 full weeks + 3 days of an incomplete 9th week
    dates = pd.date_range("2026-01-05", periods=59, freq="D")
    rows = []
    for d in dates:
        for acc, camp in [("Arbëria Market", "Summer Refresh"), ("Kalaja Store", "No campaign"),
                          ("Rugova Mini", "Winter Bundle")]:
            units = {"Arbëria Market": 100, "Kalaja Store": 40, "Rugova Mini": 20}[acc]
            rows.append({"Date": d.strftime("%Y-%m-%d"), "Account": acc, "Campaign": camp,
                         "Units": units, "Sales Value": units * 2.0,
                         "Stock Allocation": units if acc != "Rugova Mini" else units // 2})
    pd.DataFrame(rows).to_csv(FIXTURES / "fmcg_sales.csv", index=False)

    hr = hr_demo(np.random.default_rng(7), n=40)
    hr["updated_by"] = rng.choice(["Arta Berisha", "Ilir Gashi", "Nora Shala"], size=len(hr))
    hr.to_csv(FIXTURES / "hr.csv", index=False)

    messy = pd.DataFrame({
        "Order Date": ["2026-03-01", "2026-03-02", "not a date", "2026-03-04", "2026-03-05",
                       "2026-03-06", "2026-03-07", "2026-03-08", "2026-03-09", "2026-03-09"],
        "delivery_time_min": [25, 40, 35, None, 50, 30, 45, 20, 25, 25],
        "updated_by": ["Arta", "Ilir", "Nora", "Arta", None, "Ilir", "Nora", "Arta", "Ilir", "Ilir"],
        "Sales": [100.0, None, 300.0, 250.0, 120.0, 90.0, None, 60.0, 75.0, 75.0],
        "Revenue": [110.0, 220.0, 310.0, 260.0, 130.0, 95.0, 80.0, 65.0, 80.0, 80.0],
        "City": ["Prishtinë", "Prizren", " Pejë ", "Prishtinë", "", "Gjakovë", "Prizren", None, "Ferizaj", "Ferizaj"],
        "Discount Rate": [0.1, None, 0.05, 0.0, 0.2, 0.1, None, 0.0, 0.15, 0.15],
        "Empty": [None] * 10,
    })
    # last two rows are exact duplicates once cleaned
    messy.to_csv(FIXTURES / "messy.csv", index=False)


def main():
    SAMPLES.mkdir(parents=True, exist_ok=True)
    fmcg_demo(np.random.default_rng(42)).to_csv(SAMPLES / "fmcg_sales_demo.csv", index=False)
    hr_demo(np.random.default_rng(11)).to_csv(SAMPLES / "hr_demo.csv", index=False)
    fixtures(np.random.default_rng(3))
    print("written:", *sorted(p.relative_to(ROOT).as_posix() for p in [*SAMPLES.glob("*.csv"), *FIXTURES.glob("*.csv")]))


if __name__ == "__main__":
    main()
