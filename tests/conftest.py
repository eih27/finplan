import pandas as pd
import pytest

from src.config import engine


@pytest.fixture
def make_raw():
    """Build a tiny raw table; unspecified fields get ordinary values."""
    def _make(rows: list[dict]) -> pd.DataFrame:
        base = {"source_sheet": "Year 2010-2011", "invoice_no": "600001", "stock_code": "10001",
                "description": "RED MUG", "quantity": 1, "invoice_ts": "2011-03-01 10:00",
                "unit_price": 2.0, "customer_id": 1, "country": "United Kingdom"}
        df = pd.DataFrame([{**base, **r} for r in rows])
        df["invoice_ts"] = pd.to_datetime(df["invoice_ts"])
        df["customer_id"] = df["customer_id"].astype("Int64")
        df.insert(0, "source_row_id", [f"T{i}" for i in range(len(df))])
        return df
    return _make


@pytest.fixture(scope="session")
def db():
    eng = engine()
    try:
        eng.connect().close()
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"MySQL not running: {exc}")
    return eng


@pytest.fixture(scope="session")
def classified():
    from src.data_processing.clean import CLEAN_PARQUET, load_classified
    if not CLEAN_PARQUET.exists():
        pytest.skip("Run the pipeline first")
    return load_classified()
