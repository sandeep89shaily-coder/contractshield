"""Browser-only restricted ContractShield preview."""
import hashlib
import json
import os
from time import monotonic
from web_access import ACCESS
import streamlit as st

st.set_page_config(page_title="ContractShield Web", page_icon="⚖️", layout="wide")
st.markdown("""<style>
.block-container {max-width: 1280px; padding-top: 2rem; padding-bottom: 3rem;}
[data-testid="stMetric"] {border: 1px solid rgba(128,128,128,.25); border-radius: 12px; padding: 1rem;}
[data-testid="stFileUploader"] {border-radius: 12px;}
[data-testid="stMetricValue"] {font-weight: 650;}
[data-testid="stHeadingWithActionElements"] h2 {letter-spacing: -.02em;}
[data-testid="stText"] {white-space: pre-wrap; overflow-wrap: anywhere;}
@media (max-width: 640px) {
.block-container {padding-left: 1rem; padding-right: 1rem; padding-top: 1rem;}
[data-testid="stMetric"] {padding: .65rem;}
}
</style>""",unsafe_allow_html=True)
st.title("ContractShield")
st.caption("Review. Understand. Negotiate. | Ontario-first contract screening")

local_no_password = os.environ.get("CONTRACTSHIELD_LOCAL_NO_PASSWORD", "") == "1"
if local_no_password:
    st.sidebar.warning("Password-free local testing only. Do not expose this port through a tunnel or proxy without an independently configured access gateway.")
    if st.sidebar.button("Clear session"):
        st.session_state.clear()
        st.rerun()
else:
    password = os.environ.get("CONTRACTSHIELD_PREVIEW_PASSWORD", "")
    if not password:
        st.error("Preview is not configured.")
        st.stop()
    if st.session_state.get("preview_authorized") and not ACCESS.valid_session(st.session_state.get("auth_issued"),st.session_state.get("auth_touched")):
        st.session_state.clear()
        st.warning("Preview session expired. Sign in again.")
    if not st.session_state.get("preview_authorized"):
        supplied = st.text_input("Preview access password", type="password")
        if st.button("Unlock preview"):
            decision=ACCESS.login(supplied,password)
            if decision=="authorized":
                st.session_state["preview_authorized"] = True
                st.session_state["auth_issued"] = st.session_state["auth_touched"] = monotonic()
                st.rerun()
            elif decision=="throttled":
                st.error("Too many failed attempts. Try again after the five-minute window.")
            else:
                st.error("Access denied.")
        st.stop()

    st.session_state["auth_touched"]=monotonic()
    st.sidebar.caption("Restricted preview: 30-minute idle timeout; 4-hour maximum session. Shared request limit applies.")
    if st.sidebar.button("Sign out"):
        st.session_state.clear()
        st.rerun()

st.warning("Restricted testing only. Use synthetic or public nonconfidential contracts. Text is transmitted to DeepSeek for analysis; processing location, retention and data use have not been validated for confidential work.")
if not st.checkbox("I confirm that my sample contains no confidential or personal information.", key="preview_consent"):
    for key in ("web_result","review_fingerprint","saved_answer","saved_redline","saved_draft","saved_privacy"):
        st.session_state.pop(key,None)
    st.stop()

from web_review import read_document, review
from web_model import complete_review
from web_security import guarded_caller
from ai_provider import build_client, PROVIDER_DEEPSEEK, DEEPSEEK_MODELS

if not os.environ.get("DEEPSEEK_API_KEY"):
    st.error("Analysis service is not configured.")
    st.stop()

payment_mode = os.environ.get("CONTRACTSHIELD_STRIPE_SANDBOX", "0")
if payment_mode not in ("0", "1"):
    st.error("Payment mode is not configured.")
    st.stop()
sandbox_payment = payment_mode == "1"
checkout = None
if sandbox_payment:
    from web_checkout import SandboxCheckout
    try:
        checkout = SandboxCheckout()
    except Exception:
        st.error("Stripe sandbox is not configured. Contact the preview administrator.")
        st.stop()
    st.info("Stripe sandbox only: CA$4.99 simulated payment for one review. No real money is charged. Use synthetic samples only.")
    incoming_order = st.query_params.get("review_order")
    if incoming_order:
        if incoming_order != st.session_state.get("review_order"):
            for key in ("web_result", "review_fingerprint", "saved_answer", "saved_redline"):
                st.session_state.pop(key, None)
        st.session_state["review_order"] = incoming_order
    order = st.session_state.get("review_order")
    order_status = "new"
    payment_url = None
    if order:
        try:
            order_status, payment_url = checkout.status(order)
        except Exception:
            st.error("Payment could not be verified. Do not pay again; contact the preview administrator.")
            st.stop()
    # The paid workspace is not rendered until Stripe verifies the order.
    # A consumed order can display its existing in-memory result, never run a second review.
    if order_status != "paid" and not (order_status == "consumed" and st.session_state.get("web_result")):
        st.header("Complete Contract Review")
        st.markdown("### CA$4.99 per review")
        st.caption("Sandbox preview — no real charges. One successful review, including a PDF report.")
        if order_status == "new":
            if st.button("Create CA$4.99 test checkout", type="primary", use_container_width=True):
                try:
                    ACCESS.reserve_request()
                    token, _url = checkout.create()
                    st.session_state["review_order"] = token
                    st.query_params["review_order"] = token
                    st.rerun()
                except Exception:
                    st.error("Checkout could not be created. Contact the preview administrator.")
        elif order_status == "unpaid":
            st.info("Complete your test payment to unlock the review workspace.")
            if payment_url:
                st.link_button("Continue to Stripe Checkout", payment_url, type="primary", use_container_width=True)
            if st.button("Check payment status"):
                st.rerun()
        elif order_status in ("expired", "consumed"):
            st.info("This checkout is " + order_status + ". Completed reports are not recovered across browser sessions in this sandbox.")
            if st.button("Start a new test checkout"):
                st.session_state.pop("review_order", None)
                if "review_order" in st.query_params:
                    del st.query_params["review_order"]
                st.rerun()
        else:
            st.warning("Review in progress or interrupted. Do not pay again; contact the preview administrator.")
        st.link_button("Return to ContractShield website", "https://contractshield.ca/")
        st.stop()
    if order_status == "paid":
        st.success("Test payment verified. Your contract review is unlocked.")

st.header("Upload your contract")
with st.container(border=True):
    st.caption("Step 1 · Select a readable sample agreement, then tell us which party you represent.")
    uploaded = st.file_uploader("Contract file", type=["pdf", "docx", "txt"], key="active_contract")
    left, right = st.columns(2)
    with left:
        role = st.selectbox("Which party are you?", ["", "Buyer / customer", "Seller / supplier", "Employee", "Employer", "Tenant", "Landlord", "Other"])
        if role == "Other":
            role = st.text_input("Your role in this contract", max_chars=100)
    with right:
        province = st.selectbox("Governing province", ["Ontario"])
        from core_service import TYPE_SIGNALS
        contract_type = st.selectbox("Contract type", ["Automatic detection"] + sorted(TYPE_SIGNALS))
    selected_type = "" if contract_type == "Automatic detection" else contract_type
    st.caption("PDF, DOCX or TXT · 10 MB · 60 PDF pages · 60,000 characters · Nonconfidential samples only.")
    fingerprint = (hashlib.sha256(uploaded.getvalue()).hexdigest(), uploaded.name, role, province, selected_type) if uploaded else None
    valid_input = bool(uploaded and role.strip())
    order = st.session_state.get("review_order")
    paid = False
    if sandbox_payment and order_status == "paid" and valid_input:
        try:
            paid = checkout.status(order, fingerprint)[0] == "paid"
            if not paid:
                st.warning("This order is bound to another review. Restore its original file and review settings.")
        except Exception:
            st.warning("Unable to verify payment. Do not pay again.")
    analyze_clicked = st.button("Analyze my contract", type="primary", use_container_width=True,
                                disabled=not valid_input or (sandbox_payment and not paid))

if st.session_state.get("review_fingerprint") != fingerprint:
    for key in ("web_result","saved_answer","saved_redline"):
        st.session_state.pop(key,None)

if analyze_clicked:
    for key in ("web_result","saved_answer","saved_redline"):
        st.session_state.pop(key,None)
    if not uploaded or not role.strip():
        st.error("Provide a contract and select your role.")
    else:
        claimed = False
        finished = False
        try:
            with st.spinner("Reviewing contract and drafting recommendations..."):
                text = read_document(uploaded.name, uploaded.getvalue())
                if sandbox_payment:
                    if not order or not checkout.claim(order, fingerprint):
                        raise ValueError("A verified unused test payment is required.")
                    claimed = True
                client = build_client(PROVIDER_DEEPSEEK).with_options(max_retries=0,timeout=180.0)
                model = os.environ.get("DEEPSEEK_MODEL", DEEPSEEK_MODELS["DeepSeek Flash"][PROVIDER_DEEPSEEK])
                if model not in {v[PROVIDER_DEEPSEEK] for v in DEEPSEEK_MODELS.values()}:
                    raise ValueError("Unsupported configured model.")
                def caller(system, user, max_tokens):
                    return complete_review(client, model, system, user, max_tokens, before_request=ACCESS.reserve_request)
                completed_review = review(text, province, role, guarded_caller(caller), selected_type)
                if claimed:
                    # Consume before displaying; an interrupted finalization fails closed.
                    finished = True
                    checkout.finish(order)
                st.session_state["web_result"] = completed_review
                st.session_state["review_fingerprint"] = fingerprint
        except Exception as exc:
            if claimed and not finished:
                try:
                    checkout.release_failed(order)
                except Exception:
                    st.warning("Unable to release the test payment claim. Contact the preview administrator.")
            import logging
            status = getattr(exc, "status_code", None)
            logging.getLogger("contractshield.web").warning("Review failed: type=%s status=%s", type(exc).__name__, status)
            safe_messages = ["Upload a nonempty file of at most 10 MB.","PDF exceeds the 60-page preview limit.","At least one page has insufficient readable text. Upload a complete text PDF or DOCX; scanned PDFs are not supported yet.","DOCX expands beyond the preview limit.","DOCX contains images or embedded files; provide a complete text-only version.","Supported files: PDF, DOCX and TXT.","Document must contain 100–60,000 readable characters. No truncation is performed.","This preview supports Ontario only.","Specify which party you represent.","Document exceeds preview limits or is unreadable.","Potential personal information detected. Use an anonymized synthetic sample.","Invalid model output; no completed review generated.","Invalid questions in model output.","Invalid clause recommendation.","Incomplete clause recommendation.","Model quoted text not present in the contract.","Invalid risk or priority.","Duplicate clause recommendation.","Unsupported configured model.","Incomplete model response.", "Model declined the request.", "Unexpected model completion status.", "Model returned no final answer.", "Model exceeded the output budget after retry."]
            detail = str(exc) if type(exc) is ValueError and str(exc) in safe_messages else ""
            st.error(f"Review failed. Diagnostic: {type(exc).__name__}" + (f" (HTTP {status})" if isinstance(status, int) else "") + (f": {detail}" if detail else "") + ". No completed review generated.")

result = st.session_state.get("web_result")
context = result.get("review_context", {}) if result else {}
if not result:
    st.info("Your full review will appear here after analysis: risks, suggested amendments, obligations, financial implications and negotiation priorities.")
if result:
    st.header("Your contract review")
    st.caption("Step 2 · Explore all findings below. No need to run a new analysis for each section.")
    from web_report import make_pdf
    try:
        st.download_button("Download complete PDF report", make_pdf(result), "contract-review.pdf", "application/pdf", type="primary")
    except Exception:
        st.warning("PDF export is unavailable for this review. Your findings remain below.")
    a,b,c=st.columns(3)
    a.metric("Selected-party risk indicator",f"{result['risk_indicator']}/100")
    if "general_risk_indicator" in result:
        st.caption(f"General contract imbalance / risk indicator: {result['general_risk_indicator']}/100. AI screening, not a probability.")
    b.metric("Recommendations",len(result["issues"]))
    c.metric("Essential changes",sum(i["priority"]=="essential" for i in result["issues"]))
    st.caption(result.get("risk_band",""))
    st.caption("Contract type: "+(context.get("contract_type") or "Uncertain"))
    st.subheader("Contract summary")
    st.text(result["summary"])
    st.info(result["disclaimer"])
if result:
    st.divider()
    st.header("Risks and suggested amendments")
    risk_filter=st.selectbox("Filter recommendations",["All risks","High","Moderate","Low"])
    for index,item in enumerate(result["issues"],1):
        if risk_filter!="All risks" and item["risk"].casefold()!=risk_filter.casefold():
            continue
        st.divider()
        st.subheader(str(index)+". "+item["title"])
        st.caption(f"{item['risk'].upper()} risk | {item['priority'].upper()} priority")
        st.caption("Selected-party impact: " + item.get("party_impact", "unknown") + " — " + item.get("party_impact_reason", "Not established."))
        for title, key in [("Original clause", "quote"), ("Risk explanation", "explanation"), ("Recommended replacement", "replacement"), ("Why this helps", "rationale"), ("Compromise wording", "fallback")]:
            st.markdown("**" + title + "**")
            st.text(item[key] or "Proposed addition (no original clause)")
        st.caption("Draft status: " + item.get("release_status", "draft_for_review").replace("_", " "))
        for warning in item.get("quality_warnings", []):
            st.warning(warning)
    for warning in result.get("consistency_warnings", []):
        st.warning(warning)
    st.subheader("Rule-based screening findings")
    if not result["rule_findings"]:
        st.caption("No rule-based findings reported. This does not establish legal compliance.")
    for finding in result["rule_findings"]:
        st.text(finding["issue"])
        if finding["authority"]:
            st.caption("Recovered rule reference (not independently revalidated): " + finding["authority"])
        if finding["suggestion"]:
            st.text(finding["suggestion"])
    st.subheader("Drafting quality review")
    st.caption("Correction status: " + result.get("repair", {}).get("status", "not recorded"))
    if result.get("repair", {}).get("reason"):
        st.caption("Correction diagnostic: " + result["repair"]["reason"].replace("_", " "))
    audit = result.get("second_pass", {})
    if audit.get("status") == "completed":
        if not audit["warnings"]:
            st.caption("No additional concerns reported by the model critique; not a legal clearance.")
        for warning in audit["warnings"]:
            st.warning("Recommendation " + str(warning["issue_index"] + 1) + ": " + warning["concern"])
    elif audit.get("status") == "unavailable":
        st.warning("Second-pass critique unavailable. Recommendations have not received this additional check. Diagnostic: " + audit.get("reason", "unknown").replace("_", " "))
    st.subheader("Relevant drafting references")
    from web_authorities import verification_label
    for ref in result.get("drafting_references", []):
        st.markdown(f"[{ref['authority']}]({ref['url']})")
        st.caption(ref["note"] + " | " + verification_label(ref) + " | Review date: " + ref["checked"])
    st.subheader("Potential cross-clause inconsistencies")
    conflicts=result.get("conflicts",{})
    st.caption(conflicts.get("note","Run a new review for cross-clause screening."))
    if conflicts.get("limited"):
        st.warning("Screening limit reached; additional candidates may exist.")
    for row in conflicts.get("items",[]):
        with st.expander(row["topic"]):
            left,right=st.columns(2)
            left.text(row["first_evidence"])
            right.text(row["second_evidence"])
    if not conflicts.get("items"):
        st.caption("No candidates displayed by these limited checks; not proof of consistency.")
    st.subheader("Questions to resolve")
    for question in result["questions"]:
        st.text(question)
    st.info(result["disclaimer"])
if result:
    st.divider()
    st.header("Deadlines and obligations")
    obligations=result.get("obligations",{})
    st.caption(obligations.get("note","Run a new review to extract obligation candidates."))
    if obligations.get("limited"):
        st.warning("Candidate limit reached; review the entire agreement.")
    for row in obligations.get("items",[]):
        with st.expander(" / ".join(row["topics"])+" — "+row["kind"].replace("_"," ")):
            st.text(row["evidence"])
            for timing in row["timing"]:
                st.text(timing["stated"]+" | "+timing["kind"].replace("_"," ")+( " | "+timing["date"] if timing["date"] else ""))
    if not obligations.get("items"):
        st.caption("No candidates displayed; this does not establish that deadlines or obligations are absent.")
if result:
    st.divider()
    st.header("Both parties")
    from web_perspectives import dual_perspectives
    perspectives=dual_perspectives(result)
    st.caption(perspectives["note"])
    for row in perspectives["items"]:
        with st.expander(str(row["index"])+". "+row["topic"]):
            st.text("Original wording: "+row["evidence"])
            left,right=st.columns(2)
            left.markdown("**Seller / supplier interests**")
            left.text(row["seller"])
            right.markdown("**Buyer / customer interests**")
            right.text(row["buyer"])
            st.markdown("**Balanced discussion point**")
            st.text(row["discussion"])
    if not perspectives["items"]:
        st.caption("No supported discussion topics displayed.")
if result:
    st.divider()
    st.header("Financial intelligence")
    st.subheader("Financial terms to review")
    for signal in result.get("financial_signals", []):
        st.text(signal["evidence"])
        if "days" in signal:
            st.caption(f"Stated payment period: {signal['days']} days")
        if "note" in signal:
            st.caption(signal["note"])
    for amount in result.get("amount_signals", []):
        st.text("Stated amount: " + amount["evidence"] + " (" + amount["currency"] + ")")
    from web_context import financing_scenario
    with st.expander("Illustrative payment financing calculator"):
        amount = st.number_input("Invoice amount (confirm currency yourself)", min_value=0.01, value=25000.0)
        days = st.number_input("Original payment period (days)", min_value=0, max_value=3650, value=120)
        target = st.number_input("Proposed period (days)", min_value=0, max_value=3650, value=30)
        rate = st.number_input("Assumed annual financing rate (%)", min_value=0.0, max_value=100.0, value=8.0)
        if target <= days:
            scenario = financing_scenario(amount, days, target, rate)
            st.metric("Illustrative simple carrying cost avoided", scenario["illustrative_cost"])
            st.caption("Scenario only; defaults are illustrative, not extracted facts or recoverable damages.")
        else:
            st.caption("Proposed period must not exceed original period.")
    with st.expander("Financial exposure scenarios"):
        from web_exposure import SCENARIOS, calculate_exposure
        st.caption("Enter your own confirmed assumptions. These calculations do not infer legal liability or a maximum loss.")
        exposure_kind=st.selectbox("Financial scenario",list(SCENARIOS))
        labels=SCENARIOS[exposure_kind]
        first=st.number_input(labels[0],min_value=0.0,max_value=1e12,key="exposure_first_"+exposure_kind)
        second=st.number_input(labels[1],min_value=0.0,max_value=1e12,key="exposure_second_"+exposure_kind)
        if st.button("Calculate scenario"):
            try:
                exposure=calculate_exposure(exposure_kind,first,second)
                st.metric(exposure["label"],exposure["value"]+" "+exposure["unit"])
                st.caption(exposure["note"])
            except ValueError as exc:
                st.warning(str(exc))
    if role in ("Seller / supplier", "Buyer / customer"):
        from web_deal import deal_snapshot, INDUSTRY_RISK_TIERS
        with st.expander("Optional commercial deal context"):
            industry = st.selectbox("Industry", list(INDUSTRY_RISK_TIERS), index=list(INDUSTRY_RISK_TIERS).index("General / Other"))
            deal_value = st.number_input("Confirmed contract value (CAD; zero = unknown)", min_value=0.0, max_value=1e12)
            annual_fees = st.number_input("Confirmed annual fees (CAD; zero = unknown)", min_value=0.0, max_value=1e12)
            snapshot = deal_snapshot(deal_value, annual_fees, industry, role)
            st.caption("Deal size: " + snapshot["size_tier"])
            st.caption("Illustrative payment discussion point: " + str(snapshot["payment_discussion_days"]) + " days")
            st.caption(snapshot["note"])
    from web_consequences import consequence_scenarios
    st.subheader("Potential commercial consequences")
    for scenario in consequence_scenarios(result):
        st.text(scenario.get("topic",scenario["issue"])+" | "+scenario["source_key"])
        if scenario.get("evidence"):
            st.text("Source: "+scenario["evidence"])
        st.text(scenario["scenario"])
        st.text(scenario["action"])
        st.caption(scenario["note"])
if result:
    st.divider()
    st.header("Negotiation strategy")
    from web_negotiation import browser_position, negotiation_email
    position = browser_position(result)
    from web_negotiation import commercial_guidelines
    guidelines=commercial_guidelines(context.get("contract_type",""))
    if guidelines:
        with st.expander("Illustrative commercial negotiation guidelines"):
            for guideline in guidelines:
                st.text(guideline["topic"])
                for key,value in guideline["values"].items():
                    st.text(key.title()+": "+value)
                st.caption(guideline["note"])
    st.subheader("Negotiation priorities")
    st.caption(position["note"])
    for group, label in (("must_change","Essential changes"),("strongly_prefer","Preferred changes"),("can_accept","Flexible items")):
        st.markdown("**" + label + "**")
        for row in position[group]:
            st.text(row["clause"])
            st.text(row["ask"])
            if row["fallback"]:
                st.caption("Potential compromise: " + row["fallback"])
    for row in position["statutory_review"]:
        st.warning("Statutory review required: " + row["issue"])
    st.caption("Flagged, repaired or withheld drafts are excluded from this negotiation view.")
    if not any(position[group] for group in ("must_change", "strongly_prefer", "can_accept")):
        st.info("No wording cleared the draft release gate. Review the issue list above for discussion topics; do not treat proposed clauses as approved.")
    email = negotiation_email(result)
    if email:
        with st.expander("Draft negotiation email"):
            st.text(email)
            st.download_button("Download email draft", email, "negotiation-draft.txt", "text/plain")
if result and not sandbox_payment:
    st.divider()
    st.header("Ask your contract")
    with st.expander("Ask about this contract"):
        st.caption("Synthetic or public samples only. Each question makes an additional paid AI request. Answers are interpretations, not legal clearance.")
        question = st.text_input("Question about the reviewed agreement", max_chars=500)
        if st.button("Ask contract question"):
            st.session_state.pop("saved_answer",None)
            try:
                from web_questions import answer_question
                client = build_client(PROVIDER_DEEPSEEK).with_options(max_retries=0,timeout=180.0)
                model = DEEPSEEK_MODELS["DeepSeek Flash"][PROVIDER_DEEPSEEK]
                answer = answer_question(read_document(uploaded.name, uploaded.getvalue()), question, context,
                                         guarded_caller(lambda a,b,c: complete_review(client,model,a,b,c,before_request=ACCESS.reserve_request)))
                st.session_state["saved_answer"]=(fingerprint,question,answer)
            except Exception:
                st.warning("No validated answer could be produced.")
        saved=st.session_state.get("saved_answer")
        if saved and saved[0]==fingerprint:
            st.caption("Last completed question: "+saved[1])
            st.text(saved[2]["answer"])
            for quote in saved[2]["evidence"]:
                st.text("Source: "+quote)
if result:
    st.divider()
    st.header("Additional exports")
    if uploaded:
        from web_redline import make_amendment_schedule
        try:
            source_text = read_document(uploaded.name, uploaded.getvalue())
            st.download_button("Download tracked Word amendment schedule",
                               make_amendment_schedule(source_text, result),
                               "proposed-amendments.docx",
                               "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            st.caption("Review-only amendment schedule, not an edited original contract. Unmatched and restricted recommendations are listed separately.")
        except Exception:
            st.warning("Word amendment export unavailable for this document.")
    if uploaded and uploaded.name.lower().endswith(".docx"):
        with st.expander("Experimental full-document tracked redline"):
            st.caption("Exact matches inside simple text runs only. Complex documents are unsupported. Review every amendment and skipped recommendation before use.")
            from web_redline import amendment_plan
            eligible,_=amendment_plan(read_document(uploaded.name,uploaded.getvalue()),result)
            options=[row[0] for row in eligible]
            selected=st.multiselect("Select recommendations to apply",options,default=options,format_func=lambda i:str(i)+". "+result["issues"][i-1]["title"])
            selection_key=tuple(sorted(selected))
            if st.button("Prepare full-document redline"):
                st.session_state.pop("saved_redline",None)
                try:
                    from web_docx_redline import apply_docx
                    redline, applied, skipped = apply_docx(uploaded.getvalue(),result,selected=selected)
                    st.session_state["saved_redline"]=((fingerprint,selection_key),redline,applied,skipped)
                except Exception:
                    st.warning("Full-document export unavailable. Use the amendment schedule instead.")
            saved=st.session_state.get("saved_redline")
            if saved and saved[0]==(fingerprint,selection_key):
                _,redline,applied,skipped=saved
                st.text("Applied recommendation numbers: "+str(applied))
                for index,reason in skipped:
                    st.text(str(index)+": "+reason)
                if redline:
                    st.download_button("Download review-only redlined copy",redline,"review-only-redline.docx","application/vnd.openxmlformats-officedocument.wordprocessingml.document")
                else:
                    st.caption("No amendments met the exact-match criteria.")
    st.download_button("Download review (JSON)", json.dumps(result, ensure_ascii=False, indent=2), "contract-review.json", "application/json")
    if st.button("Clear review"):
        for key in ("web_result","saved_answer","saved_redline"):
            st.session_state.pop(key,None)
        st.rerun()
st.divider()
st.header("Additional tools")
st.caption("Optional tools that do not require a new review unless noted.")
compare_tab, draft_tab, privacy_tab = st.tabs(["Compare contracts", "Draft agreement", "Privacy and OCR"])
with compare_tab:
    with st.expander("Compare two contract versions locally"):
        st.caption("Text differences only. No AI call and no conclusion about acceptance or legal effect.")
        original = st.file_uploader("Original version", type=["pdf","docx","txt"], key="compare_original")
        revised = st.file_uploader("Revised version", type=["pdf","docx","txt"], key="compare_revised")
        if st.button("Compare versions"):
            if not original or not revised:
                st.warning("Upload both versions.")
            else:
                try:
                    from web_compare import compare_versions
                    changes = compare_versions(read_document(original.name, original.getvalue()), read_document(revised.name, revised.getvalue()))
                    st.caption(f"{len(changes)} changed text blocks. Formatting changes are not compared.")
                    for change in changes:
                        st.text(change["kind"].title())
                        left,right = st.columns(2)
                        left.text(change["original"])
                        right.text(change["revised"])
                except Exception:
                    st.error("Comparison could not be completed within preview limits.")

    with st.expander("Track proposed amendments in a revised agreement"):
        st.caption("Checks exact wording only; does not establish acceptance or legal resolution.")
        response = st.file_uploader("Counterparty revised agreement", type=["pdf","docx","txt"], key="counteroffer")
        if st.button("Track amendments"):
            if not result or not uploaded or not response:
                st.warning("Complete an original review and upload the revised agreement.")
            else:
                try:
                    from web_counteroffer import amendment_status
                    rows = amendment_status(read_document(uploaded.name, uploaded.getvalue()),
                                            read_document(response.name, response.getvalue()), result)
                    for row in rows:
                        st.text(str(row["index"]) + ". " + row["title"])
                        st.caption(row["status"].replace("_", " "))
                except Exception:
                    st.error("Amendment tracking unavailable within preview limits.")

    with st.expander("Revised contract risk intelligence"):
        st.caption("Compare local screening findings and previous recommendations. No additional AI call.")
        revised_risk_file=st.file_uploader("Revised agreement for risk screening",type=["pdf","docx","txt"],key="risk_revision")
        if st.button("Screen revised risks"):
            if not result or not uploaded or not revised_risk_file:
                st.warning("Complete an original review and upload a revised agreement.")
            else:
                try:
                    from web_revision_risk import revision_risk
                    report=revision_risk(read_document(uploaded.name,uploaded.getvalue()),read_document(revised_risk_file.name,revised_risk_file.getvalue()),result)
                    st.caption(report["note"])
                    st.metric("Changed text blocks",report["changed_blocks"])
                    for row in report["tracked"]:
                        st.text(str(row["index"])+". "+row["title"])
                        st.caption(row["status"].replace("_"," "))
                        left,right=st.columns(2)
                        left.text(row["original_evidence"])
                        right.text(row["revised_evidence"] or "No exact corresponding wording identified")
                    for label,key in (("New or changed rule findings","new_or_changed_rules"),("No longer matching rule findings","no_longer_matching_rules")):
                        st.subheader(label)
                        for row in report[key]:
                            st.text(row["issue"])
                            st.text(row["quote"])
                    st.subheader("New or changed inconsistency candidates")
                    for row in report["new_or_changed_conflicts"]:
                        st.text(row["topic"])
                        st.text(row["first_evidence"])
                        st.text(row["second_evidence"])
                    if report["conflict_screen_limited"]:
                        st.warning("Conflict screening limit reached.")
                    st.download_button("Download revision screening JSON",json.dumps(report,ensure_ascii=False,indent=2),"revision-screening.json","application/json")
                except Exception:
                    st.warning("Revised risk screening could not be completed.")
    with st.expander("Compare English and French contract versions"):
        st.caption("Local discrepancy screening only. Upload synthetic or public sample documents in corresponding clause order.")
        english=st.file_uploader("English version",type=["pdf","docx","txt"],key="bilingual_en")
        french=st.file_uploader("French version",type=["pdf","docx","txt"],key="bilingual_fr")
        if st.button("Check bilingual discrepancies"):
            try:
                from web_bilingual import compare_languages
                report=compare_languages(read_document(english.name,english.getvalue()),read_document(french.name,french.getvalue()))
                st.caption(report["note"])
                st.text("Clause counts: English "+str(report["en_clause_count"])+", French "+str(report["fr_clause_count"]))
                for row in report["divergences"]:
                    st.text(row["detail"])
                if not report["divergences"]:
                    st.caption("No discrepancies detected by these limited checks.")
            except Exception:
                st.warning("Provide two readable documents within preview limits.")

with draft_tab:
    if sandbox_payment:
        st.caption("Separate AI drafting is disabled in the single-review payment sandbox.")
    else:
        with st.expander("Draft a synthetic commercial agreement"):
            from web_drafting import DRAFT_TYPES, generate_sample
            st.caption("Sample drafting only. Up to two model completions plus provider retries; paid API usage. No real names or confidential deal information.")
            draft_type=st.selectbox("Sample agreement type",DRAFT_TYPES)
            draft_role=st.selectbox("Drafting perspective",["Seller / supplier","Buyer / customer"])
            requirements=st.text_area("Synthetic requirements, one per line",max_chars=4000)
            input_signature=(draft_type,draft_role,requirements)
            if st.button("Generate preliminary draft"):
                st.session_state.pop("saved_draft",None)
                try:
                    client=build_client(PROVIDER_DEEPSEEK).with_options(max_retries=0,timeout=180.0)
                    model=DEEPSEEK_MODELS["DeepSeek Flash"][PROVIDER_DEEPSEEK]
                    draft=generate_sample(draft_type,draft_role,requirements,guarded_caller(lambda a,b,c:complete_review(client,model,a,b,c,before_request=ACCESS.reserve_request)))
                    st.session_state["saved_draft"]=(input_signature,draft)
                except Exception:
                    st.warning("Sample draft unavailable within preview limits.")
            saved=st.session_state.get("saved_draft")
            if saved and saved[0]==input_signature:
                draft=saved[1]
                st.warning(draft["note"])
                st.text(draft["text"])
                for finding in draft["findings"]:
                    st.text(finding["issue"])
                for conflict in draft["requirement_conflicts"]:
                    st.warning(conflict["requirement"]+": "+conflict["issue"])
                st.download_button("Download preliminary sample","DRAFT — REQUIRES QUALIFIED REVIEW\n\n"+draft["text"],"sample-draft.txt","text/plain")


with privacy_tab:
    with st.expander("Local OCR and redaction preview"):
        st.caption("Synthetic or public samples only. Scanned PDF extraction is local to the application host. No AI calls. Review all extracted text against the original; OCR may miss content.")
        privacy_file=st.file_uploader("Sample to prepare",type=["pdf","docx","txt"],key="privacy_preview")
        use_ocr=st.checkbox("Use local OCR for PDF pages with sparse text (maximum 10 pages)")
        input_signature=(privacy_file.name,hashlib.sha256(privacy_file.getvalue()).hexdigest(),use_ocr) if privacy_file else None
        if st.button("Prepare redacted preview"):
            st.session_state.pop("saved_privacy",None)
            try:
                from web_privacy import redact_preview
                from web_ocr import extract_scan
                data=privacy_file.getvalue()
                extracted=extract_scan(data) if use_ocr and privacy_file.name.lower().endswith(".pdf") else read_document(privacy_file.name,data)
                prepared=redact_preview(extracted)
                st.session_state["saved_privacy"]=(input_signature,prepared)
            except Exception:
                st.warning("Local preparation failed; no partial result is available.")
        saved=st.session_state.get("saved_privacy")
        if saved and saved[0]==input_signature:
            prepared=saved[1]
            st.warning(prepared["note"])
            for category,count in prepared["counts"].items():
                st.text(category+": "+str(count))
            if prepared["remaining_categories"]:
                st.warning("Patterns remain: "+", ".join(prepared["remaining_categories"]))
            st.text(prepared["text"])
            st.download_button("Download redacted text for manual review",prepared["text"],"redacted-preview.txt","text/plain")


