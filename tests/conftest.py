from pathlib import Path

import pandas as pd
import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def fmcg_raw():
    return pd.read_csv(FIXTURES / "fmcg_sales.csv")


@pytest.fixture
def hr_raw():
    return pd.read_csv(FIXTURES / "hr.csv")


@pytest.fixture
def messy_raw():
    return pd.read_csv(FIXTURES / "messy.csv")
