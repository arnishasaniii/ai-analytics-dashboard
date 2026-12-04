import pandas as pd
import pytest

from core.drivers import change_drivers, top_movers
from core.filediff import DiffError, compare_files
from core.whatif import break_even_volume, run_scenario


def _weeks():
    rows = []
    for day, a, b, c in (("2026-01-05", 100, 50, 10), ("2026-01-12", 60, 55, 10)):
        for name, v in (("A", a), ("B", b), ("C", c)):
            rows.append({"date": pd.Timestamp(day), "shop": name, "revenue": v})
    return pd.DataFrame(rows)


def test_drivers_add_up_to_total_change():
    df = _weeks()
    d = change_drivers(df, "date", "revenue", "shop", "week", pd.Timestamp("2026-01-12"), pd.Timestamp("2026-01-05"))
    assert d.total_change == pytest.approx(-35)
    assert d.table["change"].sum() == pytest.approx(d.total_change)
    assert d.table.index[0] == "A"                        # biggest absolute mover first
    assert top_movers(d) == [("A", -40.0)]                # B moved the other way, C didn't move
    assert d.explained_by_top == pytest.approx(40 / 35 * 100)


def test_drivers_missing_group_column():
    assert change_drivers(_weeks(), "date", "revenue", "nope", "week",
                          pd.Timestamp("2026-01-12"), pd.Timestamp("2026-01-05")) is None


def test_scenario_price_and_volume():
    df = pd.DataFrame({"item": ["x", "x", "y"], "revenue": [100.0, 100.0, 100.0], "units": [10, 10, 5]})
    sc = run_scenario(df, "revenue", "item", "units", price_pct=10, volume_pct=-10)
    assert sc.baseline == 300
    assert sc.scenario == pytest.approx(300 * 1.1 * 0.9)
    assert sc.units_scenario == pytest.approx(25 * 0.9)


def test_scenario_elasticity_and_overrides():
    df = pd.DataFrame({"item": ["x", "y"], "revenue": [100.0, 100.0]})
    sc = run_scenario(df, "revenue", "item", None, price_pct=10, elasticity=-1, overrides={"y": (0, 0)})
    assert sc.table.loc["x", "scenario"] == pytest.approx(100 * 1.1 * 0.9)
    assert sc.table.loc["y", "scenario"] == pytest.approx(100)
    # silly inputs are clamped, never crash
    assert run_scenario(df, "revenue", None, None, price_pct="abc", volume_pct=-500).scenario == 0


def test_break_even():
    assert break_even_volume(25) == pytest.approx(-20)
    assert break_even_volume(-100) is None


def test_compare_files():
    old = pd.DataFrame({"shop": ["A", "B", "C"], "revenue": [10.0, 20.0, 5.0], "x": [1, 2, 3]})
    new = pd.DataFrame({"shop": ["A", "B", "D"], "revenue": [15.0, 20.0, 7.0], "y": [1, 2, 3]})
    d = compare_files(old, new, "revenue", "shop")
    assert (d.total_old, d.total_new) == (35, 42)
    assert d.cols_added == ["y"] and d.cols_removed == ["x"]
    st = d.by_group["status"].to_dict()
    assert st == {"A": "changed", "B": "same", "C": "gone", "D": "new"}
    assert d.total_change_pct == pytest.approx(20)


def test_compare_files_missing_column():
    with pytest.raises(DiffError) as e:
        compare_files(pd.DataFrame({"a": [1]}), pd.DataFrame({"b": [1]}), "a", None)
    assert e.value.code == "missing_col"
