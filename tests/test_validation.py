import pytest

from core.validation import (validate_category, validate_date,
                             validate_limit, validate_month)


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