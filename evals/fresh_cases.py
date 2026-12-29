from evals import ground_truth as gt
from evals.cases import Case, month_name


def build_fresh_cases():
    c = []

    def add(cid, category, question, **kw):
        c.append(Case(cid, category, question, split="fresh", **kw))

    h2 = ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]
    add("f-transport-h2", "combined_filter",
        "How much did I spend on transport between July and November 2026, inclusive?",
        numbers=[gt.category_total_months("transport", h2)],
        expect_tools=["search_transactions", "monthly_summary"])

    top3 = gt.top_categories(3)
    add("f-top3", "ranking",
        "What are my top three spending categories across the whole statement?",
        contains_all=top3, numbers=[gt.category_total(top3[0])],
        expect_tools=["spending_overview"])

    peak, peak_amt = gt.peak_month("food")
    add("f-food-peak", "peak_by_group",
        "In which month did I spend the most on food, and how much was it?",
        numbers=[peak_amt],
        contains_any=[month_name(peak).split()[0].lower(), peak],
        expect_tools=["search_transactions", "monthly_summary"])

    latest = gt.latest_merchant_debit("uber")
    add("f-uber-latest", "latest_item",
        "What was the amount of my most recent Uber ride?",
        numbers=[-latest["amount"]], expect_tools=["search_transactions"])

    add("f-amazon-flipkart", "two_merchants",
        "How much did I spend at Amazon and Flipkart combined?",
        numbers=[round(gt.merchant_total("amazon") + gt.merchant_total("flipkart"), 2)],
        expect_tools=["search_transactions"])

    add("f-single-day", "single_day",
        "How much did I spend in total on 14 October 2026?",
        numbers=[gt.spend_between("2026-10-14", "2026-10-14")],
        expect_tools=["search_transactions"])

    add("f-debits-1000", "threshold_count",
        "How many spending transactions were Rs 1,000 or more?",
        numbers=[gt.debits_at_least(1000)], expect_tools=["search_transactions"])

    add("f-pct-change", "derived_ratio",
        "By what percentage did my total spending change from September to October 2026?",
        numbers=[gt.pct_change(gt.month_spend("2026-10"), gt.month_spend("2026-09"))],
        expect_tools=["compare_months", "monthly_summary"])

    add("f-per-day", "derived_ratio",
        "On average, how much did I spend per day in October 2026?",
        numbers=[round(gt.month_spend("2026-10") / 31, 2)],
        expect_tools=["monthly_summary"])

    add("f-gym-saving", "hypothetical",
        "How much would I save per year if I cancelled my gym membership?",
        numbers=[18000], expect_tools=["find_subscriptions"])

    add("f-oct-overspend", "sign_flip",
        "Did I spend more than I earned in October 2026? By how much?",
        numbers=[round(gt.month_spend("2026-10") - 30000, 2)],
        contains_any=["yes", "spent more", "more than", "overspent", "exceeded", "deficit"],
        expect_tools=["monthly_summary", "compare_months"])

    add("f-food-average", "average_by_category",
        "What is the average amount of my food transactions?",
        numbers=[gt.food_average()], expect_tools=["search_transactions"])

    return c