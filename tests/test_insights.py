from core.cleaning import clean_data
from core.insights import OPPORTUNITY, RISK, Labels, fmt_num, generate_insights
from core.metrics import aggregate_periods, period_over_period


def test_fmcg_insights(fmcg_raw):
    df, _ = clean_data(fmcg_raw, fmcg_mode=True)
    cmp = period_over_period(aggregate_periods(df, "date", "revenue", "week"))
    out = generate_insights(df, metric_col="revenue", category_col="account_name", date_col="date",
                            segment_col="campaign", secondary_col="stock", comparison=cmp,
                            labels=Labels(metric="Revenue", category="Account", segment="Campaign",
                                          secondary="Stock"))
    keys = {i.key: i for i in out}
    assert keys["top_category"].params["name"] == "Arbëria Market"
    assert keys["top_category"].headline == "62.5%"          # 100 / (100+40+20)
    assert keys["bottom_category"].params["name"] == "Rugova Mini"
    assert keys["period_change"].headline == "+0.0%"
    assert "incomplete" in keys["period_change"].text
    assert keys["top_segment"].kind == OPPORTUNITY
    for item in out:
        assert item.text and item.headline


def test_ratio_insight_guarded_without_metric(fmcg_raw):
    df, _ = clean_data(fmcg_raw, fmcg_mode=True)
    out = generate_insights(df, metric_col=None, category_col="account_name", secondary_col="stock")
    assert [i.key for i in out] == ["none"]


def test_hr_insights_with_average(hr_raw):
    df, _ = clean_data(hr_raw)
    out = generate_insights(df, metric_col="monthly_salary", category_col="department",
                            date_col="hire_date", agg="mean")
    assert all(i.key != "top_category" for i in out)          # shares of an average make no sense
    assert out


def test_fmt_num():
    assert fmt_num(1_234_567) == "1.23M"
    assert fmt_num(-2_500) == "-2.5K"
    assert fmt_num(3.14159) == "3.14"
    assert fmt_num(None) == "N/A"


def test_ratio_outlier_needs_enough_groups(fmcg_raw):
    df, _ = clean_data(fmcg_raw, fmcg_mode=True)       # only 3 accounts
    out = generate_insights(df, metric_col="revenue", category_col="account_name", secondary_col="stock")
    assert "high_ratio" not in {i.key for i in out}


def test_ratio_outlier_flags_the_outlier():
    import pandas as pd
    df = pd.DataFrame({"store": list("ABCDEF"), "sales": [100, 100, 100, 100, 100, 100],
                       "stock": [100, 110, 95, 105, 100, 40]})
    out = generate_insights(df, metric_col="sales", category_col="store", secondary_col="stock")
    item = next(i for i in out if i.key == "high_ratio")
    assert item.kind == RISK and "F" in item.params["names"] and "A" not in item.params["names"]
