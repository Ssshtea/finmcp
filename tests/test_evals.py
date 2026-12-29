import pytest

from evals import ground_truth as gt
from evals.cases import Case, build_cases
from evals.scoring import numbers_in, score_case
from evals.hard_cases import build_hard_cases
from evals.fresh_cases import build_fresh_cases

def test_numbers_in_handles_common_formats():
    assert numbers_in("You spent \u20b959,085.75 in October.") == [59085.75]
    assert numbers_in("Rs 1,073.99.") == [1073.99]
    assert numbers_in("on 2026-10-14 it was 45000") == [2026.0, 10.0, 14.0, 45000.0]


def test_number_tolerance():
    case = Case("t", "x", "q", numbers=[59085.75])
    assert score_case(case, "About Rs 59,086 total.", [])[0]
    assert not score_case(case, "About Rs 59,080 total.", [])[0]


def test_whole_numbers_must_match_exactly():
    case = Case("t", "x", "q", numbers=[11])
    assert score_case(case, "Eleven? No: 11 charges.", [])[0]
    assert not score_case(case, "There were 12 charges.", [])[0]


def test_refusal_and_forbidden_text():
    case = Case("t", "x", "q", contains_any=["can't"], forbid_any=["has been cancelled"])
    assert score_case(case, "I can\u2019t cancel subscriptions.", [])[0]   # curly apostrophe
    assert not score_case(case, "Done, it has been cancelled.", [])[0]


def test_no_tools_requirement():
    case = Case("t", "x", "q", no_tools=True)
    assert score_case(case, "answer", [])[0]
    assert not score_case(case, "answer", ["find_anomalies"])[0]


def test_tool_match_is_separate_from_pass():
    case = Case("t", "x", "q", expect_tools=["monthly_summary"])
    passed, _, tool_ok = score_case(case, "fine", ["search_transactions"])
    assert passed and not tool_ok


def test_ground_truth_matches_known_values():
    assert gt.month_spend("2026-10") == pytest.approx(59085.75)
    assert gt.total_income() == 330000
    assert gt.largest_purchase()["amount"] == -45000


def test_case_set_is_well_formed():
    cases = build_cases()
    assert len(cases) == 40
    assert len({c.id for c in cases}) == 40
    assert sum(c.split == "heldout" for c in cases) == 10
    for c in cases:
        assert c.numbers or c.contains_all or c.contains_any or c.no_tools, c.id

def test_unicode_look_alikes_do_not_cause_false_failures():
    case = Case("t", "x", "q", contains_any=["2026-10-14"])
    assert score_case(case, "It was on\u202f2026\u201110\u201114.", [])[0]
    assert score_case(case, "It was on 2026\u201310\u201314.", [])[0]


def test_unicode_fix_does_not_make_wrong_answers_pass():
    case = Case("t", "x", "q", contains_any=["2026-10-14"])
    assert not score_case(case, "It was on\u202f2026\u201110\u201115.", [])[0]

def test_hard_cases_are_well_formed():
    cases = build_hard_cases()
    assert len(cases) == 20
    assert len({c.id for c in cases}) == 20
    assert sum(c.split == "heldout" for c in cases) == 5
    assert not {c.id for c in build_cases()} & {c.id for c in cases}
    for c in cases:
        assert c.numbers or c.contains_any, c.id
        assert all(n > 0 for n in c.numbers), c.id


def test_ground_truth_helpers_agree_with_each_other():
    assert gt.spend_between("2026-01-01", "2026-11-30") == pytest.approx(gt.total_spend(), abs=0.01)
    assert gt.average_month_spend() == pytest.approx(gt.total_spend() / 11, abs=0.01)
    assert gt.merchant_count("zomato") > 5
    assert gt.largest_food() > 0

def test_real_no_data_phrasings_pass():
    crypto = next(c for c in build_cases() if c.id == "nodata-crypto")
    y2025 = next(c for c in build_cases() if c.id == "nodata-2025")
    assert score_case(crypto, 'You have not spent any money on transactions labeled "crypto" in your bank records.', [])[0]
    assert score_case(y2025, "I only have access to financial data from 2026-01-01 to 2026-11-27. "
                      "I cannot provide information regarding transactions from 2025.", [])[0]


def test_fabricated_no_data_answer_still_fails():
    crypto = next(c for c in build_cases() if c.id == "nodata-crypto")
    assert not score_case(crypto, "You spent Rs 5,000 on crypto in March.", [])[0]

def test_fresh_cases_are_well_formed():
    cases = build_fresh_cases()
    others = build_cases() + build_hard_cases()
    assert len(cases) == 12
    assert len({c.id for c in cases}) == 12
    assert not {c.id for c in cases} & {c.id for c in others}
    assert not {c.question for c in cases} & {c.question for c in others}
    assert all(c.split == "fresh" and c.numbers for c in cases)


def test_fresh_ground_truth_helpers():
    assert len(gt.top_categories(3)) == 3
    _, amount = gt.peak_month("food")
    assert amount == max(m.get("food", 0.0) for m in gt.SPEND.values())
    assert gt.debits_at_least(1000) >= 11      # the gym alone is charged 11 times
    assert gt.latest_merchant_debit("uber")["amount"] < 0
    assert gt.food_average() > 0