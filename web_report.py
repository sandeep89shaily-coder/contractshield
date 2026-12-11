"""Render the validated web result without storing files."""
from io import BytesIO
from xml.sax.saxutils import escape

def make_pdf(result):
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
    buf = BytesIO()
    styles = getSampleStyleSheet()
    ink = colors.HexColor("#10251E")
    green = colors.HexColor("#0F5132")
    pale = colors.HexColor("#EEF3EC")
    line = colors.HexColor("#D9DED4")
    styles["Title"].textColor = green
    styles["Title"].fontSize = 26
    styles["Title"].leading = 30
    styles["Title"].alignment = 0
    styles["Heading2"].textColor = green
    styles["Heading2"].spaceBefore = 14
    styles["Heading3"].textColor = ink
    styles["Heading4"].textColor = green
    styles["BodyText"].fontSize = 10
    styles["BodyText"].leading = 14
    from reportlab.lib.styles import ParagraphStyle
    styles.add(ParagraphStyle(name="TableText", parent=styles["BodyText"], fontSize=9, leading=12, spaceBefore=0, spaceAfter=0))
    styles.add(ParagraphStyle(name="TableHead", parent=styles["TableText"], textColor=colors.white, fontName="Helvetica-Bold"))
    styles.add(ParagraphStyle(name="Metric", parent=styles["BodyText"], fontSize=20, leading=24, textColor=green, fontName="Helvetica-Bold", spaceBefore=0, spaceAfter=0))
    styles.add(ParagraphStyle(name="Small", parent=styles["BodyText"], fontSize=8, leading=11, textColor=colors.HexColor("#58645C")))
    story = []
    def add(value, style="BodyText"):
        story.append(Paragraph(escape(str(value)).replace("\n", "<br/>"), styles[style]))
        story.append(Spacer(1, 6))
    def para(value, style="TableText"):
        return Paragraph(escape(str(value)).replace("\n", "<br/>"), styles[style])
    def short(value, limit):
        value = " ".join(str(value).split())
        return value if len(value) <= limit else value[:limit].rsplit(" ", 1)[0] + "..."
    def table(headers, rows, widths, severity_col=None):
        cells = [[para(h, "TableHead") for h in headers]]
        cells.extend([[para(v) for v in row] for row in rows])
        t = Table(cells, colWidths=widths, repeatRows=1, hAlign="LEFT")
        commands = [("BACKGROUND",(0,0),(-1,0),green), ("VALIGN",(0,0),(-1,-1),"TOP"),
                    ("LEFTPADDING",(0,0),(-1,-1),8), ("RIGHTPADDING",(0,0),(-1,-1),8),
                    ("TOPPADDING",(0,0),(-1,-1),7), ("BOTTOMPADDING",(0,0),(-1,-1),7),
                    ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,pale]),
                    ("LINEBELOW",(0,0),(-1,0),0.5,green), ("LINEBELOW",(0,-1),(-1,-1),0.5,line)]
        if severity_col is not None:
            shades = {"high":"#F8DFDA", "moderate":"#FFF1CF", "low":"#E4F0E5"}
            for i, row in enumerate(rows, 1):
                shade = shades.get(str(row[severity_col]).lower())
                if shade:
                    commands.append(("BACKGROUND",(severity_col,i),(severity_col,i),colors.HexColor(shade)))
        t.setStyle(TableStyle(commands))
        story.append(t)
        story.append(Spacer(1, 8))
    context = result.get("review_context", {})
    issues = result["issues"]
    audit = result.get("second_pass", {})
    repair = result.get("repair", {})
    priority_order = {"essential":0, "recommended":1, "optional":2}
    impact_order = {"direct":0, "both":0, "unknown":1, "indirect":2, "counterparty":3}
    risk_order = {"high":0, "moderate":1, "low":2}
    ranked = sorted(enumerate(issues, 1), key=lambda row: (impact_order.get(row[1].get("party_impact","unknown"),1),priority_order.get(row[1]["priority"],3),risk_order.get(row[1]["risk"],3),row[0]))
    add("CONTRACTSHIELD  /  REVIEW REPORT", "Small")
    add("Executive summary", "Title")
    add("Restricted preview - nonconfidential samples only", "Small")
    add("Perspective: " + short(context.get("role") or "Not specified", 100) + "  |  " + short(context.get("province") or "Not specified", 60))
    add("Contract type: " + short(context.get("contract_type") or "Uncertain", 100) + "  |  " + short(context.get("type_source", ""), 40), "Small")
    metrics = Table([[para(str(result["risk_indicator"]) + "/100","Metric"), para(str(len(issues)),"Metric"), para(str(sum(i["priority"]=="essential" for i in issues)),"Metric")],
                     [para("Selected-party indicator"),para("Recommendations"),para("Essential priorities")]],
                    colWidths=[164,164,164], hAlign="LEFT")
    metrics.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),pale),("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),12),("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),8),("LINEAFTER",(0,0),(1,-1),1,colors.white)]))
    story.append(metrics)
    story.append(Spacer(1, 6))
    add("Risk band: " + str(result.get("risk_band","Not recorded")) + ("  |  General findings indicator: " + str(result["general_risk_indicator"]) + "/100" if "general_risk_indicator" in result else ""), "Small")
    add("Contract summary", "Heading2")
    add(short(result["summary"], 650))
    add("Top priorities before signing", "Heading2")
    if ranked:
        table(["Ref.", "Discussion priority", "Risk", "Impact"], [[n,short(item["title"],100),item["risk"].title(),item.get("party_impact","unknown").title()] for n,item in ranked[:4]], [38,246,80,128], severity_col=2)
    else:
        add("No AI recommendations reported. This is not a signing clearance.")
    correction_label = repair.get("status","not recorded")
    if audit.get("status") == "unavailable" and correction_label == "not_needed":
        correction_label = "not attempted because critique unavailable"
    add("Review status: critique " + audit.get("status","not recorded").replace("_"," ") + "; correction " + correction_label.replace("_"," ") + ". All drafts require human review.", "Small")
    add(short(result["disclaimer"],500), "Small")
    story.append(PageBreak())
    add("Risk matrix & negotiation checklist", "Title")
    add("Priorities are screening suggestions, not legal findings. Ref. numbers match the full clause recommendations.", "Small")
    if ranked:
        table(["Ref.","Issue","Risk","Priority","Draft status"], [[n,short(i["title"],110),i["risk"].title(),i["priority"].title(),i.get("release_status","draft_for_review").replace("_"," ")] for n,i in ranked], [34,194,60,80,124], severity_col=2)
    else:
        add("No AI recommendations to list.")
    add("Financial terms from the original contract", "Heading2")
    money = [a["evidence"] + " (" + a["currency"] + ")" for a in result.get("amount_signals",[])]
    periods = [str(s["days"]) + " days" for s in result.get("financial_signals",[]) if "days" in s]
    add("Stated amounts: " + (short("; ".join(dict.fromkeys(money)), 300) if money else "None extracted"))
    add("Stated payment periods: " + (short("; ".join(dict.fromkeys(periods)), 150) if periods else "None extracted"))
    add("Amounts are not automatically contract values, liability caps or loss forecasts; confirm their purpose in the source.", "Small")
    add("See the detailed questions to resolve for negotiation preparation.", "Small")
    story.append(PageBreak())
    add("Detailed analysis", "Title")
    if result["questions"]:
        add("Questions to take into negotiation", "Heading2")
        for question in result["questions"][:4]:
            add("- " + short(question,180))
        if len(result["questions"]) > 4:
            add("All questions are reproduced at the end of this report.", "Small")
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
    add("Correction status: " + correction_label.replace("_"," "))
    if result.get("repair", {}).get("reason"):
        add("Correction diagnostic: " + result["repair"]["reason"].replace("_", " "))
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
        canvas.setStrokeColor(line)
        canvas.line(54, 43, letter[0]-54, 43)
        canvas.setFont("Helvetica", 9)
        canvas.setFillColor(green)
        canvas.drawString(54, 30, "ContractShield | Restricted preview")
        canvas.drawRightString(letter[0]-54, 30, str(doc.page))
    SimpleDocTemplate(buf, pagesize=letter, leftMargin=54, rightMargin=54,
                      topMargin=48, bottomMargin=48, title="ContractShield review").build(
                          story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
