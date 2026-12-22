RULES = {
    "food": ["swiggy", "zomato", "chai point", "local dhaba"],
    "groceries": ["bigbasket", "d-mart"],
    "transport": ["uber", "ola", "fuel station"],
    "shopping": ["amazon", "flipkart", "croma electronics"],
    "bills": ["airtel recharge", "electricity board"],
}


def categorize(description: str, tx_type: str) -> str:
    d = description.lower()
    if tx_type == "credit":
        return "income"
    if "subscription" in d:
        return "subscriptions"
    for category, merchants in RULES.items():
        if any(f"/{m}/" in d for m in merchants):
            return category
    return "other"