# ══════════════════════════════════════════════════════════════
# NEW SURFACES — X-Ray, Draft, English/French
#
# Each of these is a *view* of the core, not a second analysis.
# None of them calls the rule engine or reads the raw AI JSON
# directly; they read Finding objects. That is the whole point of
# the core, and the reason these three tabs took a day rather than
# a week each.
#
# This is a real importable module with real imports rather than
# code exec'd inside app.py, so the pyflakes gate can see it. That
# gate exists because v8 shipped with two missing imports; a new
# 400-line file invisible to it would reopen exactly that hole.
# app.py passes in the tab handles and the service factories.
# ══════════════════════════════════════════════════════════════
import json

import streamlit as st
from html import escape as html_escape

import bilingual as bilingual_mod
import core_schema
import drafting as drafting_mod
import negotiation as negotiation_mod
import xray as xray_mod
from rules_engine import PROVINCE_RULES

_RISK_COLOUR = {
    "CRITICAL": "#a4262c",
    "HIGH":     "#c9500a",
    "MODERATE": "#7a6a1f",
    "LOW":      "#16603c",
    "NONE":     "#5b6270",
}

_PROV_LABEL = {
    "DETERMINISTIC": ("Verified against statute", "#a4262c"),
    "HYBRID":        ("Statute + AI analysis",    "#a4262c"),
    "POLICY":        ("Your firm's position",     "#2a4b8d"),
    "INFERRED":      ("AI analysis",              "#5b6270"),
}


def _render_finding(f, show_fix=True):
    """One finding, rendered the same way everywhere it appears."""
    colour = _RISK_COLOUR.get(f.risk, "#5b6270")
    prov_label, prov_colour = _PROV_LABEL.get(f.provenance,
                                              ("AI analysis", "#5b6270"))
    auth = ""
    if f.authority and f.authority != f.clause_label:
        auth = (f"<code style='color:#2a4b8d;font-size:11px;'>"
                f"{html_escape(f.authority)}</code>")
    st.markdown(
        f"<div style='border-left:3px solid {colour};padding:6px 0 6px 10px;"
        f"margin-bottom:10px;'>"
        f"<span style='font-size:10px;letter-spacing:.06em;color:{colour};"
        f"border:1px solid {colour};padding:1px 5px;border-radius:2px;'>"
        f"{f.risk}</span> "
        f"<span style='font-size:10px;letter-spacing:.06em;color:{prov_colour};"
        f"border:1px solid {prov_colour};padding:1px 5px;border-radius:2px;'>"
        f"{prov_label}</span><br>"
        f"<strong>{html_escape(f.clause_label)}</strong> {auth}<br>"
        f"<span style='font-size:13px;'>{html_escape(f.finding)}</span>"
        f"</div>", unsafe_allow_html=True)

    quote = f.primary_quote
    if quote:
        st.caption(f"“{quote[:400]}”")
    if f.business_consequence:
        st.caption(f"What it costs: {f.business_consequence}")
    if f.recommended_position:
        st.markdown(f"**Ask:** {f.recommended_position}")
    if f.fallback_position:
        st.caption(f"Fallback if refused: {f.fallback_position}")
    if show_fix and f.alternative_language:
        with st.expander("Replacement language"):
            st.code(f.alternative_language, language=None)
    if f.authority_url:
        st.caption(f"[Read the provision]({f.authority_url})")


def _load_core():
    d = st.session_state.get("core_analysis")
    if not d:
        return None
    return core_schema.ContractAnalysis.from_dict(d)




def render(ctx):
    """Render the X-Ray, Draft and English/French tabs.

    ctx carries what app.py owns: the three tab handles, a service
    factory, the firm policy store, the model caller (which knows
    about the provider, credentials and cost tracking) and the file
    text extractor. Passing them explicitly keeps this module
    importable and testable on its own.
    """
    # ══════════════════════════════════════════════════════════════
    # TAB: CONTRACT X-RAY
    # ══════════════════════════════════════════════════════════════
    with ctx['tab_xray']:
        st.subheader("Contract X-Ray")
        st.caption("The signing decision on one screen. Runs off the same "
                   "findings as the full report, so the two can never disagree.")

        _analysis = _load_core()

        _xr_col1, _xr_col2 = st.columns([2, 1])
        with _xr_col2:
            _quick_text = st.session_state.get("analysis_result", {}).get(
                "contract_text", "")
            if _quick_text and st.button("Re-scan without AI (free, local)",
                                         help="Statutory and checklist findings "
                                              "only. No model call, no cost."):
                _svc = ctx['get_service']()
                _res = _svc.scan(
                    _quick_text,
                    contract_type=st.session_state.get("analysis_result", {}).get("ctype", ""),
                    province=st.session_state.get("analysis_result", {}).get("province", ""),
                    client_role=st.session_state.get("analysis_result", {}).get("client_role", ""))
                st.session_state.core_analysis = _res.to_dict()
                _analysis = _res

        if not _analysis:
            st.info("Run an analysis on the Contract Analysis tab. The X-Ray "
                    "builds from its findings.")
        else:
            _x = xray_mod.build_xray(_analysis)
            _verdict_colour = ("#a4262c" if _x.signing_recommendation in
                               (xray_mod.SIGN_DO_NOT, xray_mod.SIGN_REVIEW)
                               else "#7a6a1f" if _x.signing_recommendation ==
                               xray_mod.SIGN_NEGOTIATE else "#16603c")
            st.markdown(
                f"<div style='border-left:4px solid {_verdict_colour};"
                f"background:#fafafa;padding:12px 16px;margin-bottom:14px;'>"
                f"<div style='font-size:15px;font-weight:600;letter-spacing:.03em;'>"
                f"{_x.banner} {_x.signing_recommendation}</div>"
                f"<div style='color:#5b6270;font-size:12px;margin-top:2px;'>"
                f"Overall risk {_x.risk_score}/100 &middot; {_x.risk_level}</div>"
                f"<div style='margin-top:8px;font-size:13px;'>"
                f"{html_escape(_x.headline)}</div></div>",
                unsafe_allow_html=True)

            _m1, _m2, _m3, _m4 = st.columns(4)
            _m1.metric("Critical", len(_x.critical))
            _m2.metric("Negotiable", len(_x.negotiable))
            _m3.metric("Missing", len(_x.missing))
            _m4.metric("Statutory", _x.statutory_count)

            st.caption(
                f"{_x.deterministic_count} findings verified against statute or "
                f"your firm policy, {_x.inferred_count} from AI analysis. The "
                f"first group is reproducible and cites the provision; the second "
                f"is model judgement and should be read before you rely on it.")

            if _x.critical:
                st.markdown("### Critical")
                for _f in _x.critical:
                    _render_finding(_f)
            if _x.negotiable:
                st.markdown("### Negotiable")
                for _f in _x.negotiable:
                    _render_finding(_f)
            if _x.missing:
                st.markdown("### Missing protections")
                for _f in _x.missing:
                    _render_finding(_f, show_fix=False)

            st.divider()
            st.markdown("### Negotiation position")
            _pos = negotiation_mod.build_position(_analysis)
            if _pos.non_negotiable_note:
                st.warning(_pos.non_negotiable_note)
            _lad1, _lad2, _lad3 = st.columns(3)
            for _col, _items, _label in (
                    (_lad1, _pos.must_change, "MUST CHANGE"),
                    (_lad2, _pos.strongly_prefer, "STRONGLY PREFER"),
                    (_lad3, _pos.can_accept, "CAN ACCEPT")):
                with _col:
                    st.markdown(f"**{_label}** ({len(_items)})")
                    for _f in _items:
                        st.markdown(f"- {html_escape(_f.clause_label)}")
                        if _f.fallback_position:
                            st.caption(f"  Fallback: {_f.fallback_position[:80]}")

            st.download_button(
                "Download X-Ray (text)", xray_mod.render_text(_x),
                file_name="contract_xray.txt", mime="text/plain")


    # ══════════════════════════════════════════════════════════════
    # TAB: DRAFT
    # ══════════════════════════════════════════════════════════════
    with ctx['tab_draft']:
        st.subheader("Draft a contract")
        st.caption("The draft is reviewed by the same statutory engine that "
                   "reviews the other side's paper, before you ever see it.")

        _d1, _d2 = st.columns(2)
        with _d1:
            _draft_type = st.selectbox(
                "Contract type",
                ["Consulting Agreement", "Master Services Agreement",
                 "Independent Contractor Agreement", "Residential Tenancy Agreement",
                 "Commercial Lease", "Non-Disclosure Agreement",
                 "Employment Agreement", "Construction Contract",
                 "Purchase Agreement", "Partnership Agreement"],
                key="draft_type")
            _draft_province = st.selectbox(
                "Jurisdiction", list(PROVINCE_RULES.keys()), key="draft_province")
            _draft_role = st.text_input(
                "Drafting for", placeholder="e.g. the Supplier", key="draft_role")
            _draft_lang = st.radio("Language", ["English", "Français"],
                                   horizontal=True, key="draft_lang")
        with _d2:
            _draft_parties = st.text_input("Parties", placeholder="Acme Inc. and BrightWeb Ltd.")
            _draft_value = st.text_input("Value", placeholder="$100,000")
            _draft_term = st.text_input("Term", placeholder="six months")
            _draft_use_policy = st.checkbox(
                "Apply my firm's standard positions", value=True,
                help="Uses the positions stored locally in your policy library.")

        _draft_reqs = st.text_area(
            "Requirements, one per line",
            placeholder="IP transfers to the client after final payment\n"
                        "Liability capped at fees paid\n"
                        "Either party may terminate on 30 days notice",
            height=110)

        if st.button("Draft and self-review", type="primary", key="btn_draft"):
            _spec = drafting_mod.DraftSpec(
                contract_type=_draft_type, province=_draft_province,
                client_role=_draft_role, parties=_draft_parties,
                value=_draft_value, term=_draft_term,
                requirements=[r.strip() for r in _draft_reqs.splitlines() if r.strip()],
                language="fr" if _draft_lang == "Français" else "en")
            _policy_block = (ctx['get_policy_store']().prompt_block()
                             if _draft_use_policy else "")
            with st.spinner("Drafting, then reviewing the draft…"):
                _result = drafting_mod.draft_and_review(
                    _spec, ctx['get_service'](), ai_caller=ctx['ai_caller'],
                    policy_block=_policy_block)
            st.session_state.draft_result = _result

        _result = st.session_state.get("draft_result")
        if _result:
            if _result.passed:
                st.success("Self-review passed: no statutory contraventions, and "
                           "every stated requirement is addressed in the draft.")
            else:
                st.warning("Self-review found problems. They are listed below, "
                           "and the draft has already been through one automatic "
                           "repair pass.")
            st.text(drafting_mod.render_review_summary(_result))

            if _result.xray:
                st.caption(f"Draft risk score: {_result.xray.risk_score}/100 "
                           f"({_result.iterations} review round(s) run)")

            if _result.text:
                st.text_area("Draft", _result.text, height=420, key="draft_output")
                st.download_button("Download draft (TXT)", _result.text,
                                   file_name="draft_agreement.txt",
                                   mime="text/plain")
                if st.button("Send this draft to the X-Ray tab"):
                    _rev = ctx['get_service']().scan(
                        _result.text, contract_type=_result.review.contract_type,
                        province=_result.review.province)
                    st.session_state.core_analysis = _rev.to_dict()
                    st.success("Loaded into the X-Ray tab.")


    # ══════════════════════════════════════════════════════════════
    # TAB: WORD
    # ══════════════════════════════════════════════════════════════
    with ctx['tab_word']:
        st.subheader("ContractShield in Word")
        st.caption("The pane reads the document Word has open and calls this "
                   "app on your own machine. Nothing on that path crosses "
                   "the network.")

        st.caption(
            "The review service runs in the background and starts with "
            "Windows. There is nothing to open each morning, and the pane "
            "works whether or not this app is running.")

        _status = ctx.get("core_status") or {}
        _api, _pane = _status.get("api"), _status.get("pane")

        _s1, _s2 = st.columns(2)
        with _s1:
            if _api:
                st.success(f"Review service running\n\n`{_api}`")
            else:
                st.error("Review service is not running. The pane will show "
                         "no findings.")
        with _s2:
            if _pane:
                st.success(f"Pane host running\n\n`{_pane}`")
            else:
                st.warning("Pane host is not running. Word cannot load the "
                           "pane until it is.")

        for _err in _status.get("errors", []):
            st.caption(f"Startup note: {_err}")

        if not _api or not _pane:
            st.info("The usual cause is another program holding port 8733 or "
                    "8734, or a second copy of ContractShield already "
                    "running. Close the other copy and restart this one.")

        st.divider()
        st.markdown("### Reviewing a PDF")
        st.markdown(
            "Word add-ins can only read the document Word has open, so a PDF "
            "has to be converted before Word will release its text. "
            "Right-clicking the file gives you both routes:")
        st.markdown(
            "- **Review with ContractShield** reads it here directly, scans "
            "included, with no conversion.\n"
            "- **Convert and review in Word** converts a PDF that contains "
            "real text and opens it in Word, so findings appear beside the "
            "text and replacements can go in as tracked changes.")
        st.info(
            "A scanned PDF is never converted, whichever you choose. Word's "
            "converter would produce a document holding a picture of the "
            "contract and no text at all, and every rule would then report a "
            "clean document. Scans are read here instead.")
        if ctx.get("shell_menu_registered") is False:
            st.caption("The right-click menu is not installed yet. Run this "
                       "once from the ContractShield folder:")
            st.code("powershell -ExecutionPolicy Bypass -File "
                    "installer\\register_shell_menu.ps1", language=None)
        elif ctx.get("shell_menu_registered"):
            st.success("The right-click menu is installed. On Windows 11 it "
                       "may sit under 'Show more options'.")

        st.divider()
        st.markdown("### Setup")
        _installed = ctx.get("addin_registered")
        if _installed is True:
            st.success("The add-in is registered with Word on this PC. Open "
                       "Word, then Home tab, ContractShield, Review contract.")
        elif _installed is False:
            st.warning("The add-in is not registered with Word yet.")
            st.markdown(
                "The installer normally does this. If you installed by "
                "copying files, run this once from the ContractShield folder:")
            st.code("powershell -ExecutionPolicy Bypass -File "
                    "installer\\register_word_addin.ps1", language=None)
        else:
            st.caption("Registration status is only checked on Windows.")

        st.divider()
        st.markdown("### The certificate, and why there is one")
        st.markdown(
            "Office will not load a task pane over plain HTTP, so "
            "ContractShield issues its own certificate for `127.0.0.1` and "
            "trusts it for your Windows account only. It covers loopback "
            "addresses and nothing else, it cannot sign other certificates, "
            "and its private key never leaves this machine. Uninstalling "
            "removes it.")
        _fp = ctx.get("cert_fingerprint")
        if _fp:
            st.caption("Certificate in use (SHA-256):")
            st.code(_fp, language=None)
            st.caption("You can compare this against what Windows shows under "
                       "Manage user certificates, Trusted Root Certification "
                       "Authorities.")

        st.divider()
        st.markdown("### Removing it")
        st.code("powershell -ExecutionPolicy Bypass -File "
                "installer\\unregister_word_addin.ps1", language=None)
        st.caption("Removes the ribbon button, untrusts the certificate and "
                   "deletes its private key. Your matter history and firm "
                   "policy library are left alone.")


    # ══════════════════════════════════════════════════════════════
    # TAB: ENGLISH / FRENCH
    # ══════════════════════════════════════════════════════════════
    with ctx['tab_bilingual']:
        st.subheader("English and French")
        st.info(bilingual_mod.disclosure("en"))

        _bl_mode = st.radio(
            "What do you need?",
            ["Translate the analysis", "Compare two language versions"],
            horizontal=True, key="bilingual_mode")

        if _bl_mode == "Translate the analysis":
            _analysis = _load_core()
            if not _analysis:
                st.info("Run an analysis first. Translation applies to the "
                        "findings it produced.")
            else:
                st.caption(f"{len(_analysis.findings)} findings ready to translate. "
                           f"Statute names and section numbers are left in their "
                           f"original form so they stay citable.")
                if st.button("Translate findings to French", type="primary"):
                    _sys, _usr = bilingual_mod.build_translation_prompt(_analysis, "fr")
                    with st.spinner("Translating…"):
                        try:
                            _raw = ctx['ai_caller'](_sys, _usr, 12000)
                            _clean = _raw.strip()
                            if _clean.startswith("```"):
                                _clean = _clean.split("```")[1]
                                if _clean.lstrip().lower().startswith("json"):
                                    _clean = _clean.lstrip()[4:]
                            _first, _last = _clean.find("["), _clean.rfind("]")
                            _rows = json.loads(_clean[_first:_last + 1])
                            bilingual_mod.apply_translations(_analysis, _rows, "fr")
                            st.session_state.core_analysis = _analysis.to_dict()
                            st.success("Traduction terminée.")
                        except Exception as _tr_err:
                            st.error(f"Translation failed: {_tr_err}")

                _show_lang = st.radio("Show", ["English", "Français"],
                                      horizontal=True, key="bilingual_view")
                _lang_code = "fr" if _show_lang == "Français" else "en"
                if _lang_code == "fr":
                    st.caption(bilingual_mod.disclosure("fr"))
                for _f in _analysis.sorted_findings()[:40]:
                    _v = bilingual_mod.view(_f, _lang_code)
                    st.markdown(f"**{html_escape(_v['clause_label'])}** "
                                f"({_v['risk']}) — {html_escape(_v['finding'])}")
                    if _v.get("recommended_position"):
                        st.caption(_v["recommended_position"])

        else:
            st.caption("Upload or paste both versions of the same agreement. "
                       "Numbers, amounts and clause counts are compared on this "
                       "machine with no model call.")
            _bc1, _bc2 = st.columns(2)
            with _bc1:
                _en_file = st.file_uploader("English version", type=["pdf", "docx", "txt"],
                                            key="bl_en")
                _en_text = st.text_area("or paste the English text", height=180,
                                        key="bl_en_text")
            with _bc2:
                _fr_file = st.file_uploader("Version française", type=["pdf", "docx", "txt"],
                                            key="bl_fr")
                _fr_text = st.text_area("ou collez le texte français", height=180,
                                        key="bl_fr_text")

            if st.button("Compare the two versions", type="primary",
                         key="btn_equiv"):
                try:
                    if _en_file:
                        _en_text = ctx['extract_text'](_en_file)[0]
                    if _fr_file:
                        _fr_text = ctx['extract_text'](_fr_file)[0]
                except Exception as _ex_err:
                    st.error(f"Could not read a file: {_ex_err}")

                if not (_en_text and _fr_text):
                    st.warning("Both versions are needed to compare them.")
                else:
                    _rep = bilingual_mod.check_equivalence(_en_text, _fr_text)
                    st.markdown(
                        f"**{_rep.en_clause_count}** clauses in English, "
                        f"**{_rep.fr_clause_count}** in French. "
                        f"{_rep.checked} pairs compared.")
                    if not _rep.divergences:
                        st.success("No numeric or structural divergence found "
                                   "between the two versions.")
                    else:
                        st.error(f"{len(_rep.divergences)} divergence(s) found.")
                        for _d in _rep.divergences:
                            _c = _RISK_COLOUR.get(_d.severity, "#7a6a1f")
                            _where = (f"Clause {_d.clause_index}"
                                      if _d.clause_index > 0 else "Document level")
                            st.markdown(
                                f"<div style='border-left:3px solid {_c};"
                                f"padding-left:10px;margin:8px 0;'>"
                                f"<strong>{_where} &middot; {_d.kind}</strong><br>"
                                f"{html_escape(_d.detail)}</div>",
                                unsafe_allow_html=True)
                            if _d.en_text:
                                with st.expander("Compare the wording"):
                                    st.text(bilingual_mod.diff_preview(
                                        _d.en_text, _d.fr_text))

                        _findings = bilingual_mod.divergences_to_findings(_rep)
                        if st.button("Add these to the X-Ray as findings"):
                            _base = _load_core() or core_schema.ContractAnalysis()
                            _base.findings = core_schema.merge_findings(
                                _base.findings, _findings)
                            st.session_state.core_analysis = _base.to_dict()
                            st.success("Added. Open the Contract X-Ray tab.")
