"""Web-only heuristics. Scores are prioritization aids, not calibrated probabilities."""
import math
import re

def risk_indicator(issues, rule_findings=()):
    # Diminishing returns: numerous minor gaps cannot independently
    # produce the same result as multiple serious existing provisions.
    weights = {"high": .32, "moderate": .12, "low": .035}
    groups = {}
    for item in issues:
        key = (" ".join(item["quote"].casefold().split()) if item["quote"]
               else "missing:" + item["title"].casefold().strip())
        weight = weights[item["risk"]] * (1 if item["quote"] else .55)
        groups[key] = max(groups.get(key, 0), weight)
    total = sum(groups.values())
    score = round(100 * (1 - math.exp(-total)))
    # Only explicit high/critical statutory rule signals receive a floor.
    for f in rule_findings:
        if f.get("kind") == "statutory" and f.get("risk", "").lower() in ("high", "critical"):
            score = max(score, 70)
    return min(99, score)

def normalize_draft(text):
    # Resolve numeric-only template artifacts; never guess actual dates,
    # amounts or names. Preserve bracketed unknowns for manual completion.
    text = re.sub(r"\[(\d+(?:,\d{3})*(?:\.\d+)?)\]\s*\(\[\1\]\)", r"\1", text)
    return re.sub(r"\[(\d+(?:,\d{3})*(?:\.\d+)?)\]", r"\1", text)

def inspect_draft(item):
    warnings = []
    for key in ("replacement", "fallback"):
        text = item[key]
        if re.search(r"\[[^\]\n]+\]", text):
            warnings.append(key + ": unresolved fields require completion before signing.")
        if re.search(r"upon creation and upon full payment", text, re.I):
            warnings.append(key + ": ambiguous IP transfer timing; clarify the single effective event.")
        if re.search(r"compounded\s+monthly", text, re.I) and re.search(r"per annum", text, re.I):
            warnings.append(key + ": verify effective annual interest and compounding disclosure.")
    if item["replacement"].strip().casefold() == item["fallback"].strip().casefold():
        warnings.append("Fallback is identical to primary wording; a distinct compromise is needed.")
    return warnings
