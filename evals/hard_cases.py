from evals import ground_truth as gt
from evals.cases import Case, month_name


def build_hard_cases():
    c = []

    def add(cid, category, question, **kw):
        c.append(Case(cid, category, question, **kw))

    # exact merchant totals and counts over the whole statement (many rows each)
    for name, label in [("zomato", "Zomato"), ("flipkart", "Flipkart"),
                        ("bigbasket", "BigBasket"), ("fuel station", "Fuel Station")]:
        add(f"h-total-{name.replace(' ', '-')}", "merchant_total",
            f"How much did I spend at {label} in total across the whole statement?",
            numbers=[gt.merchant_total(name)], expect_tools=["search_transactions"])
    add("h-count-zomato", "counting",
        "How many transactions do I have with Zomato in the whole statement?",
        numbers=[gt.merchant_count("zomato")], expect_tools=["search_transactions"])

    # totals over date ranges and groups of months
    add("h-between-aug-sep", "date_range",
        "How much did I spend in total, across all categories, from 15 August 2026 "
        "to 15 September 2026, inclusive?",
        numbers=[gt.spend_between("2026-08-15", "2026-09-15")],
        expect_tools=["search_transactions"])
    add("h-between-mar-may", "date_range",
        "How much did I spend in total, across all categories, from 10 March 2026 "
        "to 20 May 2026, inclusive?",
        numbers=[gt.spend_between("2026-03-10", "2026-05-20")],
        expect_tools=["search_transactions"])
    add("h-q1", "date_range",
        "How much did I spend in total in the first quarter of 2026 "
        "(January, February and March)?",
        numbers=[gt.spend_months(["2026-01", "2026-02", "2026-03"])],
        expect_tools=["search_transactions", "monthly_summary"])
    add("h-q3", "date_range",
        "How much did I spend in total in the third quarter of 2026 "
        "(July, August and September)?",
        numbers=[gt.spend_months(["2026-07", "2026-08", "2026-09"])],
        expect_tools=["search_transactions", "monthly_summary"])

    # whole-period questions
    low = gt.lowest_spend_month()
    add("h-avg-month", "whole_period",
        "What was my average monthly spending over the 11 months from January "
        "to November 2026?",
        numbers=[gt.average_month_spend()], expect_tools=["spending_overview"])
    add("h-lowest-month", "whole_period",
        "Which month had my lowest total spending, and how much was it?",
        numbers=[gt.month_spend(low)],
        contains_any=[month_name(low).split()[0].lower(), low],
        expect_tools=["spending_overview"])
    add("h-savings", "whole_period",
        "How much did I save in total across the whole statement, meaning total "
        "income minus total spending?",
        numbers=[round(gt.total_income() - gt.total_spend(), 2)],
        expect_tools=["spending_overview"])
    top = max(gt.all_categories(), key=gt.category_total)
    add("h-top-category", "whole_period",
        "Which spending category did I spend the most on across the whole statement, "
        "and how much was it?",
        numbers=[gt.category_total(top)], contains_any=[top],
        expect_tools=["spending_overview"])

    add("h-pct-shopping", "percentage",
        "What percentage of my total spending went to shopping?",
        numbers=[round(gt.category_total("shopping") / gt.total_spend() * 100, 1)],
        expect_tools=["spending_overview"])
    add("h-cat-food-total", "category_total",
        "How much did I spend on food in total across the whole statement?",
        numbers=[gt.category_total("food")],
        expect_tools=["spending_overview", "search_transactions"])
    add("h-cat-transport-total", "category_total",
        "How much did I spend on transport in total across the whole statement?",
        numbers=[gt.category_total("transport")],
        expect_tools=["spending_overview", "search_transactions"])

    add("h-debit-count-sep", "counting",
        "How many spending (debit) transactions did I make in September 2026?",
        numbers=[gt.debit_count("2026-09")], expect_tools=["search_transactions"])

    # comparisons, averages, extremes
    a, b = gt.merchant_total("swiggy"), gt.merchant_total("zomato")
    more, less = ("Swiggy", "Zomato") if a > b else ("Zomato", "Swiggy")
    add("h-more-swiggy-zomato", "comparison_agg",
        f"How much more did I spend at {more} than at {less} in total?",
        numbers=[round(abs(a - b), 2)], expect_tools=["search_transactions"])
    add("h-avg-swiggy", "average",
        "What was the average amount of my Swiggy orders?",
        numbers=[gt.merchant_average("swiggy")], expect_tools=["search_transactions"])
    add("h-largest-food", "extremes",
        "What was the amount of my single largest food transaction?",
        numbers=[gt.largest_food()], expect_tools=["search_transactions"])

    for i, case in enumerate(c):
        case.split = "heldout" if i % 4 == 3 else "dev"
    return c