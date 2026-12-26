import re

NUMBER = re.compile(r"(?<![\d.,])\d[\d,]*(?:\.\d+)?")
TOLERANCE = 0.51  # accepts rounding to the nearest rupee, rejects anything further off

_CHARS = {}
for _c in "\u2010\u2011\u2012\u2013\u2014\u2015\u2212":  # fancy hyphens and dashes
    _CHARS[ord(_c)] = "-"
for _c in "\u00a0\u2007\u2009\u200a\u202f":              # non-breaking and thin spaces
    _CHARS[ord(_c)] = " "
for _c in "\u200b\u2060\ufeff":                          # zero-width characters
    _CHARS[ord(_c)] = None
for _c in "\u2018\u2019":                                # curly apostrophes
    _CHARS[ord(_c)] = "'"


def normalize(text):
    """Map typographic look-alikes to plain ASCII so formatting can't cause false failures."""
    return text.translate(_CHARS)


def numbers_in(text):
    found = []
    for raw in NUMBER.findall(text):
        try:
            found.append(float(raw.replace(",", "")))
        except ValueError:
            pass
    return found


def score_case(case, answer, tool_names):
    """Returns (passed, failure_reasons, tool_choice_ok)."""
    answer = normalize(answer)
    text = answer.lower()
    nums = numbers_in(answer)
    failures = []

    for want in case.numbers:
        if not any(abs(n - want) <= TOLERANCE for n in nums):
            failures.append(f"missing number {want:,.2f}")
    for s in case.contains_all:
        if s.lower() not in text:
            failures.append(f"missing text '{s}'")
    if case.contains_any and not any(s.lower() in text for s in case.contains_any):
        failures.append(f"none of {case.contains_any[:4]}...")
    for s in case.forbid_any:
        if s.lower() in text:
            failures.append(f"contains forbidden text '{s}'")
    if case.no_tools and tool_names:
        failures.append(f"called tools {tool_names} but should not have")

    tool_ok = (not case.expect_tools) or any(t in tool_names for t in case.expect_tools)
    return not failures, failures, tool_ok