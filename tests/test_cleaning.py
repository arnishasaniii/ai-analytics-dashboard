import pandas as pd

from core.cleaning import MISSING_TEXT, clean_data


def test_messy_file_report(messy_raw):
    df, report = clean_data(messy_raw, fmcg_mode=False)

    assert report.empty_columns_dropped == ["empty"]
    assert report.duplicates_removed == 1
    assert report.date_columns_converted == ["order_date"]
    assert report.unparseable_dates == {"order_date": ["not a date"]}
    assert report.alias_renames == {}           # general mode: no alias renames
    assert len(df) == 9


def test_numeric_nan_is_not_filled_with_zero(messy_raw):
    df, report = clean_data(messy_raw)
    assert df["sales"].isna().sum() == 2
    assert df["delivery_time_min"].isna().sum() == 1
    assert df["discount_rate"].isna().sum() == 2
    assert report.missing_by_column["sales"] == 2
    assert df["sales"].sum() == 100 + 300 + 250 + 120 + 90 + 60 + 75


def test_text_is_trimmed_and_missing_labelled(messy_raw):
    df, report = clean_data(messy_raw)
    assert "Pejë" in set(df["city"])            # " Pejë " trimmed
    assert (df["city"] == MISSING_TEXT).sum() == 2   # "" and None
    assert report.missing_by_column["city"] == 2


def test_numeric_and_name_columns_untouched(messy_raw):
    df, _ = clean_data(messy_raw)
    assert pd.api.types.is_numeric_dtype(df["delivery_time_min"])
    assert not pd.api.types.is_datetime64_any_dtype(df["updated_by"])


def test_fmcg_mode_renames_without_duplicates(messy_raw):
    df, report = clean_data(messy_raw, fmcg_mode=True)
    assert df.columns.is_unique
    assert "sales" in df.columns and "revenue" in df.columns   # revenue exists -> sales kept
    assert "sales" not in report.alias_renames


def test_fmcg_mode_alias_mapping(fmcg_raw):
    df, report = clean_data(fmcg_raw, fmcg_mode=True)
    assert report.alias_renames == {"account": "account_name", "units": "volume",
                                    "sales_value": "revenue", "stock_allocation": "stock"}
    assert pd.api.types.is_datetime64_any_dtype(df["date"])


def test_general_mode_keeps_names(fmcg_raw):
    df, report = clean_data(fmcg_raw, fmcg_mode=False)
    assert "account" in df.columns and "sales_value" in df.columns
    assert report.alias_renames == {}


def test_numeric_text_converted():
    raw = pd.DataFrame({"amount": ["1,200", "€ 3,400.50", "15"], "code": ["007", "012", "099"]})
    df, report = clean_data(raw)
    assert report.numeric_columns_converted == ["amount"]
    assert df["amount"].tolist() == [1200.0, 3400.5, 15.0]
    assert df["code"].tolist() == ["007", "012", "099"]     # leading zeros stay text


def test_duplicate_headers_are_made_unique():
    raw = pd.DataFrame([[1, 2]], columns=["Sales", "sales "])
    df, _ = clean_data(raw)
    assert list(df.columns) == ["sales", "sales_2"]
