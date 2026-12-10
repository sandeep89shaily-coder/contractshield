"""Render the validated web result without storing files."""
from io import BytesIO
from xml.sax.saxutils import escape

def make_pdf(result):
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    buf = BytesIO()
    styles = getSampleStyleSheet()
    styles["Title"].textColor = colors.HexColor("#234b80")
    styles["Heading2"].textColor = colors.HexColor("#234b80")
    story = []
    def add(value, style="BodyText"):
        story.append(Paragraph(escape(str(value)).replace("\n", "<br/>"), styles[style]))
        story.append(Spacer(1, 6))
    add("ContractShield | Contract review", "Title")
    add("Restricted preview - nonconfidential samples only")
    add("Selected-party risk screening indicator: " + str(result["risk_indicator"]) + "/100", "Heading2")
    if "general_risk_indicator" in result:
        add("General contract imbalance / risk indicator: " + str(result["general_risk_indicator"]) + "/100")
    add(result.get("risk_band", ""))
    add(result["disclaimer"])
    context = result.get("review_context", {})
    if context:
        add("Contract type: " + (context.get("contract_type") or "Uncertain") + " | " + context.get("type_source", ""))
    add("Contract summary", "Heading2")
    add(result["summary"])
    add("Clause recommendations", "Heading2")
    for index, item in enumerate(result["issues"], 1):
        add(f"{index}. {item['title']}", "Heading3")
        add(f"Risk: {item['risk']} | Priority: {item['priority']}")
        add("Selected-party impact: " + item.get("party_impact", "unknown") + " — " + item.get("party_impact_reason", "Not established."))
        for label, key in (("Original provision", "quote"), ("Risk explanation", "explanation"), ("Recommended replacement", "replacement"), ("Rationale", "rationale"), ("Compromise wording", "fallback")):
            add(label, "Heading4")
            add(item[key] or "Proposed addition (no original provision)")
        add("Draft status: " + item.get("release_status", "draft_for_review").replace("_", " "))
        for warning in item.get("quality_warnings", []):
            add("Drafting check: " + warning)
    for warning in result.get("consistency_warnings", []):
        add("Contract-wide check: " + warning)
    add("Rule-based screening findings", "Heading2")
    if not result["rule_findings"]:
        add("No rule-based findings reported. This does not establish legal compliance.")
    for finding in result["rule_findings"]:
        add(finding["issue"])
        if finding["authority"]:
            add("Recovered rule reference (not independently revalidated): " + finding["authority"])
        if finding["quote"]:
            add("Evidence: " + finding["quote"])
        if finding["suggestion"]:
            add("Suggested wording: " + finding["suggestion"])
    add("Drafting quality review", "Heading2")
    add("Correction status: " + result.get("repair", {}).get("status", "not recorded"))
    audit = result.get("second_pass", {})
    if audit.get("status") == "completed":
        if not audit["warnings"]:
            add("No additional concerns reported by the model critique; not a legal clearance.")
        for warning in audit["warnings"]:
            add("Recommendation " + str(warning["issue_index"] + 1) + ": " + warning["concern"])
    elif audit.get("status") == "unavailable":
        add("Second-pass critique unavailable. Recommendations have not received this additional check. Diagnostic: " + audit.get("reason", "unknown").replace("_", " "))
    add("Relevant drafting references", "Heading2")
    from web_authorities import verification_label
    for ref in result.get("drafting_references", []):
        add(ref["authority"] + " | " + verification_label(ref) + " | Review date: " + ref["checked"])
        add(ref["note"])
        add(ref["url"])
    add("Financial terms to review", "Heading2")
    for signal in result.get("financial_signals", []):
        add(signal["evidence"])
        if "days" in signal:
            add("Stated payment period: " + str(signal["days"]) + " days")
        if "note" in signal:
            add(signal["note"])
    for amount in result.get("amount_signals", []):
        add("Stated amount: " + amount["evidence"] + " (" + amount["currency"] + ")")
    from web_consequences import consequence_scenarios
    for scenario in consequence_scenarios(result):
        add(scenario.get("topic",scenario["issue"])+" | "+scenario["source_key"])
        if scenario.get("evidence"):
            add("Source: "+scenario["evidence"])
        add(scenario["scenario"])
        add(scenario["action"])
        add(scenario["note"])
    from web_negotiation import browser_position
    position = browser_position(result)
    from web_negotiation import commercial_guidelines
    guidelines=commercial_guidelines(context.get("contract_type",""))
    if guidelines:
        add("Illustrative commercial negotiation guidelines","Heading2")
        for guideline in guidelines:
            add(guideline["topic"])
            for key,value in guideline["values"].items():
                add(key.title()+": "+value)
            add(guideline["note"])
    add("Negotiation priorities", "Heading2")
    add(position["note"])
    for group, label in (("must_change","Essential changes"),("strongly_prefer","Preferred changes"),("can_accept","Flexible items")):
        add(label, "Heading3")
        for row in position[group]:
            add(row["clause"])
            add(row["ask"])
            if row["fallback"]:
                add("Potential compromise: " + row["fallback"])
    for row in position["statutory_review"]:
        add("Statutory review required: " + row["issue"])
    add("Flagged, repaired or withheld drafts are excluded from this negotiation view.")
    if not any(position[group] for group in ("must_change", "strongly_prefer", "can_accept")):
        add("No wording cleared the draft release gate. See the issue list for discussion topics; no draft is approved.")
    add("Deadlines and obligation candidates", "Heading2")
    obligations=result.get("obligations",{})
    if obligations.get("note"):
        add(obligations["note"])
    if obligations.get("limited"):
        add("Candidate limit reached; review the entire agreement.")
    for row in obligations.get("items",[]):
        add(" / ".join(row["topics"]))
        add(row["evidence"])
        for timing in row["timing"]:
            add(timing["stated"]+" | "+timing["kind"].replace("_"," ")+( " | "+timing["date"] if timing["date"] else ""))
    add("Potential cross-clause inconsistencies", "Heading2")
    conflicts=result.get("conflicts",{})
    if conflicts.get("note"):
        add(conflicts["note"])
    if conflicts.get("limited"):
        add("Screening limit reached; additional candidates may exist.")
    for row in conflicts.get("items",[]):
        add(row["topic"])
        add("First passage: "+row["first_evidence"])
        add("Second passage: "+row["second_evidence"])
    from web_perspectives import dual_perspectives
    perspectives=dual_perspectives(result)
    if perspectives["items"]:
        add("Both parties: commercial discussion", "Heading2")
        add(perspectives["note"])
        for row in perspectives["items"]:
            add(str(row["index"])+". "+row["topic"])
            add("Source: "+row["evidence"])
            add("Seller / supplier interests: "+row["seller"])
            add("Buyer / customer interests: "+row["buyer"])
            add("Balanced discussion: "+row["discussion"])
    add("Questions to resolve", "Heading2")
    for question in result["questions"]:
        add(question)
    add("Limitations", "Heading2")
    add(result["disclaimer"])
    def footer(canvas, doc):
        canvas.setFont("Helvetica", 9)
        canvas.setFillColor(colors.HexColor("#555555"))
        canvas.drawString(54, 30, "ContractShield | Restricted preview")
        canvas.drawRightString(letter[0]-54, 30, str(doc.page))
    SimpleDocTemplate(buf, pagesize=letter, leftMargin=54, rightMargin=54,
                      topMargin=48, bottomMargin=48, title="ContractShield review").build(
                          story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
