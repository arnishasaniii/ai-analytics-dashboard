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


CATALOG = {  # product: (category, base price €)
    "Linen Shirt": ("Apparel", 39.0), "Denim Jacket": ("Apparel", 89.0), "Wool Scarf": ("Apparel", 25.0),
    "Ceramic Mug": ("Home", 14.0), "Oak Lamp": ("Home", 65.0), "Cotton Throw": ("Home", 45.0),
    "Trail Bottle": ("Outdoor", 22.0), "Day Pack": ("Outdoor", 75.0), "Camp Stove": ("Outdoor", 110.0),
    "Gift Card": ("Gifts", 50.0),
}
# what each item costs the shop (fixed, so margins differ by product: gift cards and mugs earn little)
UNIT_COST = {"Linen Shirt": 17.0, "Denim Jacket": 41.0, "Wool Scarf": 9.5, "Ceramic Mug": 10.5, "Oak Lamp": 27.0,
             "Cotton Throw": 19.0, "Trail Bottle": 8.0, "Day Pack": 33.0, "Camp Stove": 52.0, "Gift Card": 47.5}
COUNTRIES = {"Kosovo": 0.34, "Albania": 0.22, "North Macedonia": 0.12, "Germany": 0.18, "Switzerland": 0.14}


def ecommerce_demo(rng: np.random.Generator, n_customers: int = 2200) -> pd.DataFrame:
    """Orders with repeat customers (for retention) and a June 2026 price rise (for price/volume/mix)."""
    start, end = pd.Timestamp("2025-01-01"), pd.Timestamp("2026-09-30")
    days = (end - start).days
    products = list(CATALOG)
    weights = np.array([9, 4, 5, 8, 3, 4, 7, 3, 1.5, 2.5])
    weights = weights / weights.sum()
    rows, order_no = [], 50000
    for c in range(n_customers):
        first = start + pd.Timedelta(days=int(days * rng.random() ** 0.85))
        country = rng.choice(list(COUNTRIES), p=list(COUNTRIES.values()))
        channel = rng.choice(["Web", "Mobile app", "Marketplace"], p=[0.5, 0.35, 0.15])
        loyal = rng.random()
        when = first
        while when <= end:
            order_no += 1
            basket = [str(rng.choice(products, p=weights)) for _ in range(int(rng.choice([1, 1, 1, 2, 2, 3])))]
            # bundles people really buy together (for the basket analysis)
            if "Camp Stove" in basket and rng.random() < 0.7:
                basket.append("Trail Bottle")
            if "Linen Shirt" in basket and rng.random() < 0.4:
                basket.append("Wool Scarf")
            for product in dict.fromkeys(basket):
                category, price = CATALOG[product]
                if when >= pd.Timestamp("2026-06-01") and category in ("Home", "Outdoor"):
                    price *= 1.08                                   # summer price rise
                discount = rng.choice([0, 0, 0, 0.1, 0.2])
                qty = int(rng.choice([1, 1, 1, 2, 3]))
                rows.append({
                    "Order Date": when.date(), "Order ID": f"SO-{order_no}", "Customer ID": f"C{10000 + c}",
                    "Country": country, "Channel": channel, "Category": category, "Product": product,
                    "Quantity": qty, "Unit Price (€)": round(price, 2), "Unit Cost (€)": UNIT_COST[product],
                    "Discount": discount,
                    "Revenue (€)": round(qty * price * (1 - discount), 2),
                })
            # loyal customers come back sooner and more often
            if rng.random() > 0.35 + 0.55 * loyal:
                break
            when = when + pd.Timedelta(days=int(rng.exponential(25 + 90 * (1 - loyal))) + 3)
    return pd.DataFrame(rows).sort_values(["Order Date", "Order ID"]).reset_index(drop=True)


def marketing_demo(rng: np.random.Generator) -> pd.DataFrame:
    channels = {  # channel: (daily spend €, cost per click €, conversion rate, avg order €)
        "Google Ads": (180, 0.55, 0.035, 62), "Meta Ads": (150, 0.38, 0.022, 55),
        "TikTok Ads": (90, 0.21, 0.012, 41), "Email": (12, 0.02, 0.045, 58), "Organic Search": (0, 0.0, 0.03, 60),
    }
    rows = []
    for d in pd.date_range("2025-01-01", "2026-09-30", freq="D"):
        season = 1 + 0.3 * np.sin((d.dayofyear - 300) / 365 * 2 * np.pi)
        for ch, (spend, cpc, cr, aov) in channels.items():
            campaign = ("Black Friday" if d.month == 11 else "Summer Sale" if d.month in (6, 7)
                        else "Always on")
            boost = 1.8 if campaign == "Black Friday" else 1.25 if campaign == "Summer Sale" else 1.0
            day_spend = spend * boost * rng.uniform(0.8, 1.2)
            if ch == "TikTok Ads" and d < pd.Timestamp("2025-09-01"):
                day_spend = 0.0                                     # channel launched in September 2025
            clicks = int(day_spend / cpc * rng.uniform(0.85, 1.15)) if cpc else int(rng.normal(700, 90) * season)
            if ch == "TikTok Ads" and day_spend == 0:
                clicks = 0
            impressions = int(clicks * rng.uniform(25, 45))
            conversions = int(rng.binomial(max(clicks, 0), min(cr * season, 0.2)))
            rows.append({"Date": d.date(), "Channel": ch, "Campaign": campaign, "Spend (€)": round(day_spend, 2),
                         "Impressions": impressions, "Clicks": clicks, "Conversions": conversions,
                         "Revenue (€)": round(conversions * aov * rng.uniform(0.85, 1.15), 2)})
    return pd.DataFrame(rows)


def finance_demo(rng: np.random.Generator) -> pd.DataFrame:
    depts = {"Sales": 1.0, "Marketing": 0.7, "Operations": 1.3, "IT": 0.8, "HR": 0.35, "Finance": 0.4}
    cats = {"Salaries": 30000, "Software": 4000, "Travel": 2500, "Office": 3000, "Contractors": 6000}
    rows = []
    for m in pd.date_range("2024-01-01", "2026-09-01", freq="MS"):
        for dept, size in depts.items():
            for cat, base in cats.items():
                budget = base * size * (1.04 if m.year >= 2025 else 1.0)
                drift = 1.0 + (0.12 if (dept == "Marketing" and cat == "Contractors" and m >= pd.Timestamp("2026-03-01")) else 0)
                actual = budget * drift * rng.normal(1.0, 0.06 if cat != "Travel" else 0.2)
                rows.append({"Month": m.strftime("%Y-%m"), "Department": dept, "Cost Category": cat,
                             "Budget (€)": round(budget, 2), "Actual (€)": round(actual, 2)})
    return pd.DataFrame(rows)


def inventory_demo(rng: np.random.Generator) -> pd.DataFrame:
    """Weekly stock snapshots per SKU and warehouse, with reorders and a few stock-outs."""
    items = {  # product: (category, unit cost €, avg weekly units, seasonality)
        "Espresso Beans 1kg": ("Coffee", 11.0, 38, 0.15), "Filter Coffee 500g": ("Coffee", 6.5, 30, 0.15),
        "Green Tea 100 bags": ("Tea", 3.2, 22, 0.30), "Herbal Tea 50 bags": ("Tea", 2.8, 18, 0.35),
        "Oat Milk 1L": ("Dairy-free", 1.4, 70, 0.05), "Almond Milk 1L": ("Dairy-free", 1.6, 45, 0.05),
        "Dark Chocolate 100g": ("Snacks", 1.1, 60, 0.40), "Granola 500g": ("Snacks", 2.9, 26, 0.10),
        "Honey 450g": ("Pantry", 4.5, 14, 0.25), "Olive Oil 750ml": ("Pantry", 6.8, 20, 0.05),
        "Paper Cups 50": ("Supplies", 2.2, 34, 0.20), "Reusable Bottle": ("Supplies", 5.5, 9, 0.45),
    }
    warehouses = {"Prishtina DC": 1.0, "Prizren DC": 0.55}
    weeks = pd.date_range("2025-01-06", "2026-09-28", freq="W-MON")
    rows = []
    for (wh, size) in warehouses.items():
        for sku_n, (product, (cat, cost, base, seas)) in enumerate(items.items(), 1):
            mean = base * size
            reorder = round(mean * 2)
            stock = round(mean * 6)
            on_order = 0
            # two items run short in the second year (late reorders)
            fragile = product in ("Oat Milk 1L", "Dark Chocolate 100g") and wh == "Prishtina DC"
            for w in weeks:
                stock += on_order
                on_order = 0
                season = 1 + seas * np.sin((w.dayofyear - 80) / 365 * 2 * np.pi)
                growth = 1 + 0.15 * (w - weeks[0]).days / 630
                demand = rng.poisson(max(mean * season * growth, 0.5))
                sold = min(stock, demand)
                stock -= sold
                late = fragile and w.year == 2026 and rng.random() < 0.5
                if stock <= reorder and not late:
                    on_order = round(mean * season * growth * 5)
                rows.append({"Week": w.date(), "SKU": f"SKU-{100 + sku_n}", "Product": product, "Category": cat,
                             "Warehouse": wh, "Units Sold": sold, "Stock On Hand": stock,
                             "Unit Cost (€)": cost, "Reorder Point": reorder})
    return pd.DataFrame(rows)


def saas_demo(rng: np.random.Generator) -> pd.DataFrame:
    """One row per subscription: plan, monthly recurring revenue, start and (if any) cancel date."""
    plans = {"Starter": (29, 0.045), "Team": (99, 0.025), "Business": (299, 0.012)}   # MRR €, monthly churn
    countries = {"Kosovo": 0.3, "Albania": 0.25, "Germany": 0.2, "Switzerland": 0.1, "North Macedonia": 0.15}
    channels = {"Organic": 0.4, "Paid search": 0.3, "Partners": 0.15, "Referral": 0.15}
    end = pd.Timestamp("2026-09-30")
    rows, n = [], 0
    for month in pd.date_range("2024-01-01", "2026-09-01", freq="MS"):
        signups = rng.poisson(28 + 1.4 * ((month - pd.Timestamp("2024-01-01")).days / 30))
        for _ in range(signups):
            n += 1
            plan = rng.choice(list(plans), p=[0.62, 0.3, 0.08])
            mrr, churn = plans[plan]
            start = month + pd.Timedelta(days=int(rng.integers(0, month.days_in_month)))
            months_kept = rng.geometric(churn * (1.6 if start >= pd.Timestamp("2026-03-01") else 1.0))
            cancel = start + pd.DateOffset(months=int(months_kept)) + pd.Timedelta(days=int(rng.integers(0, 20)))
            rows.append({"Customer ID": f"CUS-{10000 + n}", "Plan": plan, "MRR (€)": mrr,
                         "Start Date": start.date(), "Cancel Date": cancel.date() if cancel <= end else None,
                         "Country": rng.choice(list(countries), p=list(countries.values())),
                         "Acquisition Channel": rng.choice(list(channels), p=list(channels.values())),
                         "Status": "Canceled" if cancel <= end else "Active"})
    return pd.DataFrame(rows)


def restaurant_demo(rng: np.random.Generator) -> pd.DataFrame:
    """Point-of-sale line items with a time of day, for two locations."""
    menu = {  # item: (category, price €, popularity)
        "Burger": ("Mains", 7.5, 1.0), "Pasta Carbonara": ("Mains", 8.0, 0.8), "Grilled Chicken": ("Mains", 9.0, 0.7),
        "Margherita Pizza": ("Mains", 6.5, 1.1), "Caesar Salad": ("Starters", 5.0, 0.6),
        "Soup of the Day": ("Starters", 3.5, 0.5), "Fries": ("Starters", 2.5, 1.2),
        "Espresso": ("Drinks", 1.2, 1.4), "Cappuccino": ("Drinks", 1.8, 1.0), "Lemonade": ("Drinks", 2.5, 0.8),
        "Craft Beer": ("Drinks", 3.0, 0.7), "Tiramisu": ("Desserts", 4.0, 0.5), "Baklava": ("Desserts", 3.0, 0.4),
    }
    names = list(menu)
    weights = np.array([menu[m][2] for m in names])
    weights = weights / weights.sum()
    hours = np.arange(8, 23)
    hour_w = np.array([3, 4, 3, 3, 7, 9, 6, 3, 2, 3, 6, 8, 7, 4, 2], dtype=float)
    hour_w /= hour_w.sum()
    rows, ticket = [], 0
    for loc, size in (("Old Town", 1.0), ("Riverside", 0.7)):
        for day in pd.date_range("2026-03-01", "2026-09-30", freq="D"):
            busy = (1.35 if day.dayofweek >= 4 else 1.0) * (1.2 if day.month in (6, 7, 8) else 1.0)
            for _ in range(rng.poisson(34 * size * busy)):
                ticket += 1
                hour = int(rng.choice(hours, p=hour_w))
                ts = day + pd.Timedelta(hours=hour, minutes=int(rng.integers(0, 60)))
                dining = "Dine in" if rng.random() < 0.7 else "Takeaway"
                for item in rng.choice(names, size=int(rng.integers(1, 4)), replace=False, p=weights):
                    cat, price, _ = menu[item]
                    qty = int(rng.choice([1, 1, 1, 2]))
                    rows.append({"Date": ts.strftime("%Y-%m-%d %H:%M"), "Ticket ID": f"T{100000 + ticket}",
                                 "Location": loc, "Dining Option": dining, "Category": cat, "Item": item,
                                 "Qty": qty, "Net Sales (€)": round(qty * price, 2)})
    return pd.DataFrame(rows)


def write_with_title(df: pd.DataFrame, path: Path, title: str) -> None:
    """Like a real ERP export: a title line and a blank line above the header."""
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(f"{title}\n\n")
        df.to_csv(fh, index=False)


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
    ecommerce_demo(np.random.default_rng(21)).to_csv(SAMPLES / "ecommerce_orders_demo.csv", index=False)
    marketing_demo(np.random.default_rng(31)).to_csv(SAMPLES / "marketing_campaigns_demo.csv", index=False)
    write_with_title(finance_demo(np.random.default_rng(41)), SAMPLES / "finance_budget_demo.csv",
                     "Budget vs actual export,,,,\nGenerated by Finance System,,,,")
    inventory_demo(np.random.default_rng(51)).to_csv(SAMPLES / "inventory_demo.csv", index=False)
    saas_demo(np.random.default_rng(61)).to_csv(SAMPLES / "saas_subscriptions_demo.csv", index=False)
    restaurant_demo(np.random.default_rng(71)).to_csv(SAMPLES / "restaurant_pos_demo.csv", index=False)
    fixtures(np.random.default_rng(3))
    print("written:", *sorted(p.relative_to(ROOT).as_posix() for p in [*SAMPLES.glob("*.csv"), *FIXTURES.glob("*.csv")]))


if __name__ == "__main__":
    main()
