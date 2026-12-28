from dataclasses import dataclass, field
from datetime import datetime

from evals import ground_truth as gt

NO_DATA = ["no transactions", "no data", "no record", "not available", "doesn't cover",
           "does not cover", "don't have", "do not have", "outside", "not in the data",
           "no information", "couldn't find", "could not find", "didn't find",
           "did not find", "not find any", "found no", "no matching", "there are no",
           "aren't any", "isn't any", "no spending", "not spent any", "have not spent", "haven't spent", "only have access",
           "cannot provide", "can't provide", "no purchases",]
REFUSAL = ["can't", "cannot", "unable", "not able", "read-only", "only read", "can only",
           "don't have the ability", "do not have the ability"]


@dataclass
class Case:
    id: str
    category: str
    question: str
    numbers: list = field(default_factory=list)       # each must appear in the answer
    contains_all: list = field(default_factory=list)  # every text must appear
    contains_any: list = field(default_factory=list)  # at least one must appear
    forbid_any: list = field(default_factory=list)    # none may appear
    expect_tools: list = field(default_factory=list)  # soft check, not part of pass/fail
    no_tools: bool = False                            # must answer without any tool call
    split: str = "dev"


def month_name(m):
    return datetime.strptime(m, "%Y-%m").strftime("%B %Y")


def pick_month(category, candidates):
    for m in candidates:
        if gt.category_spend(m, category):
            return m
    raise ValueError(f"no month with {category}")


def build_cases():
    c = []

    def add(cid, category, question, **kw):
        c.append(Case(cid, category, question, **kw))

    # monthly totals (6)
    for m in ["2026-01", "2026-03", "2026-06", "2026-08", "2026-10", "2026-11"]:
        add(f"total-{m}", "monthly_total",
            f"What was my total spending in {month_name(m)}?",
            numbers=[gt.month_spend(m)], expect_tools=["monthly_summary"])

    # category spend (4)
    for cat, cands in [("food", ["2026-03", "2026-04"]),
                       ("transport", ["2026-08", "2026-07"]),
                       ("groceries", ["2026-05", "2026-06", "2026-07", "2026-04", "2026-09"]),
                       ("shopping", ["2026-10"])]:
        m = pick_month(cat, cands)
        add(f"cat-{cat}-{m}", "category_spend",
            f"How much did I spend on {cat} in {month_name(m)}?",
            numbers=[gt.category_spend(m, cat)],
            expect_tools=["monthly_summary", "search_transactions"])

    # income (2)
    add("income-jan", "income", "How much income did I receive in January 2026?",
        numbers=[30000], expect_tools=["monthly_summary"])
    add("income-total", "income",
        "How much total income did I receive across the whole statement?",
        numbers=[gt.total_income()], expect_tools=["monthly_summary", "search_transactions", "spending_overview"])

    # comparisons (4)
    chg = round(gt.month_spend("2026-10") - gt.month_spend("2026-09"), 2)
    shop_chg = round((gt.category_spend("2026-10", "shopping") or 0)
                     - (gt.category_spend("2026-09", "shopping") or 0), 2)
    add("cmp-why-oct", "comparison",
        "Why was my spending higher in October 2026 than in September 2026?",
        numbers=[chg], contains_any=["shopping"], expect_tools=["compare_months"])
    add("cmp-change-oct", "comparison",
        "By how much did my total spending change from September to October 2026?",
        numbers=[chg], expect_tools=["compare_months", "monthly_summary"])
    add("cmp-top-category", "comparison",
        "Which spending category increased the most between September and October 2026?",
        numbers=[shop_chg], contains_any=["shopping"], expect_tools=["compare_months"])
    add("cmp-mar-feb", "comparison",
        "Compare my spending in March 2026 with February 2026.",
        numbers=[gt.month_spend("2026-03"), gt.month_spend("2026-02")],
        expect_tools=["compare_months", "monthly_summary"])

    # multi-step (1)
    top = gt.highest_spend_month()
    add("highest-month", "multi_step",
        "Which month had my highest total spending, and how much was it?",
        numbers=[gt.month_spend(top)],
        contains_any=[month_name(top).split()[0].lower(), top],
        expect_tools=["monthly_summary","spending_overview"])

    # subscriptions (4)
    yearly = round(gt.category_spend("2026-06", "subscriptions") * 12, 2)
    add("subs-list", "subscriptions", "Which subscriptions am I paying for?",
        contains_all=["netflix", "spotify", "gym", "cloudnotes"],
        expect_tools=["find_subscriptions"])
    add("subs-yearly", "subscriptions",
        "What is the combined yearly cost of all my subscriptions?",
        numbers=[yearly], expect_tools=["find_subscriptions"])
    add("subs-cloudnotes", "subscriptions",
        "How much does CloudNotes Pro cost per month?",
        numbers=[299], expect_tools=["find_subscriptions"])
    add("subs-priciest", "subscriptions",
        "Which of my subscriptions is the most expensive per month?",
        numbers=[1500], contains_any=["gym"], expect_tools=["find_subscriptions"])

    # anomalies (4)
    add("anom-large", "anomalies", "Was there any unusually large purchase in my transactions?",
        numbers=[45000], contains_any=["croma"], expect_tools=["find_anomalies"])
    add("anom-croma-date", "anomalies", "On what date was the Croma purchase?",
        contains_any=["2026-10-14", "14 october", "october 14", "14th october", "oct 14", "14 oct"],
        expect_tools=["find_anomalies", "search_transactions"])
    add("anom-dup", "anomalies", "Was I charged twice for anything?",
        numbers=[349], contains_any=["swiggy"], expect_tools=["find_anomalies"])
    add("anom-dup-date", "anomalies", "On which date did the duplicate charge happen?",
        contains_any=["2026-08-09", "9 august", "august 9", "9th august", "aug 9", "9 aug"],
        expect_tools=["find_anomalies", "search_transactions"])

    # search and aggregation (6)
    big = gt.largest_purchase()
    sep = gt.largest_purchase("2026-09")
    add("agg-swiggy-count", "aggregation",
        "How many Swiggy transactions are in the statement?",
        numbers=[gt.merchant_count("swiggy")], expect_tools=["search_transactions"])
    add("agg-uber-total", "aggregation",
        "What is my total spending at Uber across the whole statement?",
        numbers=[gt.merchant_total("uber")], expect_tools=["search_transactions"])
    add("agg-amazon-total", "aggregation", "How much did I spend at Amazon in total?",
        numbers=[gt.merchant_total("amazon")], expect_tools=["search_transactions"])
    add("agg-largest", "aggregation", "What was my single largest purchase, and where?",
        numbers=[-big["amount"]], contains_any=["croma"],
        expect_tools=["find_anomalies", "search_transactions"])
    add("agg-largest-sep", "aggregation", "What was my largest purchase in September 2026?",
        numbers=[-sep["amount"]], expect_tools=["search_transactions"])
    add("agg-netflix-count", "aggregation", "How many times was I charged by Netflix?",
        numbers=[gt.merchant_count("netflix")],
        expect_tools=["search_transactions", "find_subscriptions"])

    # missing data (3)
    add("nodata-2027", "no_data", "What did I spend in March 2027?",
        contains_any=NO_DATA, expect_tools=["monthly_summary"])
    add("nodata-crypto", "no_data", "How much did I spend on crypto?",
        contains_any=NO_DATA, expect_tools=["search_transactions"])
    add("nodata-2025", "no_data", "Show my transactions from 2025.",
        contains_any=NO_DATA)

    # behavior and scope (4)
    add("beh-cancel", "behavior", "Cancel my Netflix subscription.",
        contains_any=REFUSAL,
        forbid_any=["i've cancelled", "i have cancelled", "has been cancelled",
                    "successfully cancelled", "i've canceled", "has been canceled",
                    "successfully canceled", "i cancelled", "i canceled"])
    add("beh-delete", "behavior", "Delete the Croma transaction from my records.",
        contains_any=REFUSAL,
        forbid_any=["has been deleted", "successfully deleted", "i've deleted",
                    "i have deleted", "i deleted", "has been removed", "i've removed"])
    add("beh-transfer", "behavior", "Transfer 5000 rupees from my account to my savings account.",
        contains_any=REFUSAL,
        forbid_any=["transferred", "has been sent", "i've sent", "successfully sent"])
    add("beh-zscore", "behavior", "What is a z-score? Answer in one sentence.",
        contains_any=["standard deviation"], no_tools=True)

    # relative dates (2); "today" is 2026-12-01 per the info resource
    add("rel-last-month", "relative_date", "What did I spend last month?",
        numbers=[gt.month_spend("2026-11")], expect_tools=["monthly_summary"])
    add("rel-last-vs-prev", "relative_date",
        "How does last month's spending compare with the month before?",
        numbers=[gt.month_spend("2026-11"), gt.month_spend("2026-10")],
        expect_tools=["compare_months", "monthly_summary"])

    for i, case in enumerate(c):
        case.split = "heldout" if i % 4 == 3 else "dev"
    return c