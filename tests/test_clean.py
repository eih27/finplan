"""Cleaning rules, each checked on a tiny made-up example."""
import pytest

from src.config import rules
from src.data_processing.clean import categorise, classify

RATE = rules()["currency"]["gbp_usd_rate"]


def classes(make_raw, rows):
    return classify(make_raw(rows))["record_class"].tolist()


def test_sale_and_return(make_raw):
    rows = [{}, {"invoice_no": "C600002", "quantity": -1, "invoice_ts": "2011-03-09 10:00"}]
    assert classes(make_raw, rows) == ["SALE", "RETURN"]


@pytest.mark.parametrize("code,expected", [
    ("POST", "SHIPPING"), (" m ", "MANUAL_ADJ"), ("D", "DISCOUNT"), ("AMAZONFEE", "MARKETPLACE_FEE"),
    ("B", "BAD_DEBT"), ("TEST001", "TEST"), ("gift_0001_20", "GIFT_VOUCHER"), ("PADS", "SALE"),
])
def test_special_codes(make_raw, code, expected):
    assert classes(make_raw, [{"stock_code": code}]) == [expected]


def test_zero_price_is_logged_not_sold(make_raw):
    out = classify(make_raw([{"unit_price": 0.0, "quantity": -50}]))
    assert out["record_class"].tolist() == ["ZERO_PRICE"] and not out["is_included"].any()


def test_second_identical_line_is_duplicate(make_raw):
    assert classes(make_raw, [{}, {}, {"quantity": 2}]) == ["SALE", "DUPLICATE_LINE", "SALE"]


def test_duplicates_match_when_customer_is_missing(make_raw):
    assert classes(make_raw, [{"customer_id": None}] * 2) == ["SALE", "DUPLICATE_LINE"]


def test_sheet_overlap_keeps_later_sheet(make_raw):
    rows = [{"source_sheet": "Year 2009-2010"}, {"source_sheet": "Year 2010-2011"}]
    assert classes(make_raw, rows) == ["DUPLICATE_SHEET", "SALE"]


def test_same_day_full_cancellation_is_removed(make_raw):
    rows = [{"quantity": 500}, {"invoice_no": "C600002", "quantity": -500, "invoice_ts": "2011-03-01 10:05"}]
    assert classes(make_raw, rows) == ["REVERSED_ORDER"] * 2


def test_partial_or_later_or_earlier_cancellation_is_a_return(make_raw):
    for change in ({"quantity": -400, "invoice_ts": "2011-03-01 11:00"},
                   {"quantity": -500, "invoice_ts": "2011-03-02 10:00"},
                   {"quantity": -500, "invoice_ts": "2011-03-01 09:00"}):
        rows = [{"quantity": 500}, {"invoice_no": "C600002", **change}]
        assert classes(make_raw, rows) == ["SALE", "RETURN"]


def test_one_cancellation_cannot_cancel_two_sales(make_raw):
    rows = [{"invoice_no": "600001"}, {"invoice_no": "600002", "invoice_ts": "2011-03-01 10:30"},
            {"invoice_no": "C600003", "quantity": -1, "invoice_ts": "2011-03-01 11:00"}]
    assert classes(make_raw, rows) == ["REVERSED_ORDER", "SALE", "REVERSED_ORDER"]


def test_linked_correction(make_raw):
    rows = [{"invoice_no": "556444", "stock_code": "22502", "quantity": 60, "unit_price": 649.5},
            {"invoice_no": "C556445", "stock_code": "M", "quantity": -1, "unit_price": 38970.0}]
    out = classify(make_raw(rows))
    assert set(out["record_class"]) == {"REVERSED_ORDER"} and out["amount_usd"].sum() == pytest.approx(0)


def test_amount_is_converted_to_usd(make_raw):
    out = classify(make_raw([{"quantity": 3, "unit_price": 2.5}]))
    assert out["amount_usd"].item() == pytest.approx(7.5 * RATE)


def test_rate_is_the_mean_of_its_published_reference():
    ref = list(rules()["currency"]["monthly_reference"].values())
    assert len(ref) == 24 and RATE == round(sum(ref) / 24, 4)


def test_categories():
    assert categorise("VINTAGE CHRISTMAS BAG") == "Seasonal & Christmas"  # first match wins
    assert categorise("QWERTY") == rules()["default_category"]
