import pandas as pd

from core.detection import dedupe_names, detect_date_columns, map_to_canonical


def test_numeric_and_name_columns_are_never_dates(messy_raw):
    df = messy_raw.rename(columns={"Order Date": "order_date"})
    found = detect_date_columns(df)
    assert "delivery_time_min" not in found
    assert "updated_by" not in found
    assert found == ["order_date"]          # 9/10 values parse -> above the 80% bar


def test_name_hint_alone_does_not_convert():
    df = pd.DataFrame({"time_slot": ["morning", "evening", "night"], "day_count": [1, 2, 3]})
    assert detect_date_columns(df) == []


def test_below_threshold_is_rejected():
    df = pd.DataFrame({"x": ["2026-01-01", "foo", "bar", "baz", "2026-01-02"]})
    assert detect_date_columns(df) == []


def test_name_hint_raises_priority():
    df = pd.DataFrame({"created": ["2026-01-01"] * 3, "order_date": ["2026-01-02"] * 3})
    assert detect_date_columns(df) == ["order_date", "created"]


def test_hr_dates_detected_but_names_untouched(hr_raw):
    df = hr_raw.copy()
    df.columns = [c.lower().replace(" ", "_") for c in df.columns]
    found = detect_date_columns(df)
    assert "hire_date" in found
    assert "updated_by" not in found and "name" not in found


def test_map_to_canonical_never_duplicates():
    cols = ["sales", "revenue", "units", "account"]
    mapping = map_to_canonical(cols)
    assert "sales" not in mapping                # 'revenue' already exists
    renamed = [mapping.get(c, c) for c in cols]
    assert len(renamed) == len(set(renamed))
    assert mapping == {"units": "volume", "account": "account_name"}


def test_map_to_canonical_one_alias_per_canonical():
    mapping = map_to_canonical(["sales", "amount"])
    assert list(mapping.values()).count("revenue") == 1


def test_dedupe_names():
    assert dedupe_names(["a", "a", "b", "a"]) == ["a", "a_2", "b", "a_3"]


def test_guess_category_prefers_low_cardinality(hr_raw):
    from core.cleaning import clean_data
    from core.detection import guess_category_columns
    df, _ = clean_data(hr_raw)
    text = [c for c in df.columns if pd.api.types.is_string_dtype(df[c]) or df[c].dtype == object]
    ranked = guess_category_columns(df, text)
    assert ranked[0] in {"department", "location", "level", "status", "updated_by"}
    assert ranked[-1] == "employee_id"
