"""Web-only heuristics. Scores are prioritization aids, not calibrated probabilities."""
import math
import re

def risk_indicator(issues, rule_findings=(), *, party_specific=False):
    # Diminishing returns: numerous minor gaps cannot independently
    # produce the same result as multiple serious existing provisions.
    weights = {"high": .32, "moderate": .12, "low": .035}
    groups = {}
    for item in issues:
        key = (" ".join(item["quote"].casefold().split()) if item["quote"]
               else "missing:" + item["title"].casefold().strip())
        weight = weights[item["risk"]] * (1 if item["quote"] else .55)
        if party_specific:
            # Unknown classifications retain full weight. Never discount statutory findings.
            weight *= {"direct": 1.0, "both": 1.0, "indirect": .5, "counterparty": .25}.get(item.get("party_impact"), 1.0)
        groups[key] = max(groups.get(key, 0), weight)
    existing = sum(v for k, v in groups.items() if not k.startswith("missing:"))
    gaps = sum(v for k, v in groups.items() if k.startswith("missing:"))
    total = existing + min(.50, gaps)
    score = round(100 * (1 - math.exp(-total)))
    # Only explicit high/critical statutory rule signals receive a floor.
    for f in rule_findings:
        if f.get("kind", "").lower() == "statutory" and f.get("risk", "").lower() in ("high", "critical"):
            score = max(score, 70)
    return min(99, score)

def normalize_draft(text):
    # Resolve numeric-only template artifacts; never guess actual dates,
    # amounts or names. Preserve bracketed unknowns for manual completion.
    text = re.sub(r"\[(\d+(?:,\d{3})*(?:\.\d+)?)\]\s*\(\[\1\]\)", r"\1", text)
    return text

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
    if "compounded monthly" in item["replacement"].lower() and "compounded monthly" not in item["fallback"].lower():
        warnings.append("Check whether the interest fallback is a concession for the selected party.")
    if item["replacement"].strip().casefold() == item["fallback"].strip().casefold():
        warnings.append("Fallback is identical to primary wording; a distinct compromise is needed.")
    return warnings

def consistency_warnings(issues):
    """Limited deterministic checks, never a legal clearance."""
    warnings = []
    for key in ("replacement", "fallback"):
        drafts = [i[key] for i in issues]
        numbers = {}
        for index, draft in enumerate(drafts, 1):
            heading = re.match(r"^\s*(?:Section\s+)?(\d+(?:\.\d+)*)\s*[.:]\s*", draft, re.I)
            if heading:
                numbers.setdefault(heading.group(1), []).append(index)
        for number, indices in numbers.items():
            if len(indices) > 1:
                warnings.append(key + ": duplicate proposed section " + number + " in recommendations " + ", ".join(map(str, indices)) + "; reconcile before assembly.")
        combined = "\n".join(drafts)
        if re.search(r"subject to (?:the )?limitation of liability", combined, re.I) and not any(re.search(r"aggregate liability.{0,100}(?:shall not exceed|limited to)", d, re.I) for d in drafts):
            warnings.append(key + ": confirm the referenced liability cap exists in the final contract.")
        if re.search(r"schedule [A-Z].{0,20}to be attached", combined, re.I):
            warnings.append(key + ": referenced schedule must be supplied and agreed.")
        if re.search(r"moral rights", combined, re.I):
            warnings.append(key + ": verify waiver authority and individual author consents where required.")
    return warnings

def risk_band(score, issues, findings):
    if not issues and not findings:
        return "No findings reported — not a safety clearance"
    return "High" if score >= 65 else "Moderate" if score >= 30 else "Lower"

def financial_signals(text):
    """Extract explicit payment periods and uncapped-liability language, not a loss forecast."""
    signals = []
    for match in re.finditer(r"\b(?:payment|invoices?)\b[^.\n;]{0,100}?\bwithin\s+(\d{1,4})\s+days\b", text, re.I):
        signals.append({"type": "payment_period", "days": int(match.group(1)), "evidence": match.group(0)})
    for match in re.finditer(r"\bunlimited liability\b|\bliability without limitation\b", text, re.I):
        signals.append({"type": "potential_uncapped_liability", "evidence": match.group(0), "note": "No reliable maximum loss can be calculated from this phrase alone; check other provisions."})
    return signals
