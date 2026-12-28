import pytest

from core.validation import (validate_category, validate_date,
                             validate_limit, validate_month, validate_amount,validate_choice)


@pytest.mark.parametrize("bad", ["October", "2026-13", "2026-1", "26-10", "2026-10-01", ""])
def test_month_rejects_bad_input(bad):
    with pytest.raises(ValueError):
        validate_month(bad)


def test_month_accepts_good_input():
    assert validate_month("2026-10") == "2026-10"


@pytest.mark.parametrize("bad", ["2026-02-30", "20261014", "14-10-2026", 20261014])
def test_date_rejects_bad_input(bad):
    with pytest.raises(ValueError):
        validate_date(bad)


def test_date_accepts_good_input_and_none():
    assert validate_date("2026-10-14") == "2026-10-14"
    assert validate_date(None) is None


def test_category_validation():
    assert validate_category("food") == "food"
    assert validate_category(None) is None
    with pytest.raises(ValueError):
        validate_category("crypto")


@pytest.mark.parametrize("bad", [0, 201, "5", True, 2.5])
def test_limit_rejects_bad_input(bad):
    with pytest.raises(ValueError):
        validate_limit(bad)


def test_limit_accepts_bounds():
    assert validate_limit(1) == 1
    assert validate_limit(200) == 200

@pytest.mark.parametrize("bad", [-1, "5000", True])
def test_amount_rejects_bad_input(bad):
    with pytest.raises(ValueError):
        validate_amount(bad)


def test_amount_accepts_good_input():
    assert validate_amount(0) == 0
    assert validate_amount(5000.5) == 5000.5
    assert validate_amount(None) is None

def test_choice_validation():
    assert validate_choice("debit", ("debit", "credit"), "transaction_type") == "debit"
    assert validate_choice(None, ("debit", "credit"), "transaction_type") is None
    with pytest.raises(ValueError):
        validate_choice("refund", ("debit", "credit"), "transaction_type")