# ContractShield Web — product boundary

The recovered-v10-17 branch is the preserved enterprise baseline. Do not remove or simplify its professional features. The public web product must have a separate entry point, not expose the enterprise Streamlit application or loopback services.

## Web MVP
- PDF, DOCX, TXT intake with explicit size and readability checks; never silently truncate.
- Plain-language summary, material risks, potentially unfair clauses, practical questions and suggested next steps.
- Advanced clause-specific recommendations: quote the source provision accurately, explain legal and commercial exposure, provide complete copy-ready replacement wording, rationale, fallback compromise, priority, and verified jurisdiction-specific authority where available. Preserve defined terms, parties, cross-references and commercial intent; flag missing facts and never fabricate citations. Reuse vetted precedents and drafting logic internally, without exposing the professional library or editing workflows.
- Selected jurisdiction-aware legal checks using reviewed rules; do not imply exhaustive legal coverage.
- Downloadable plain-language report, with limitations and professional-review advice.
- DeepSeek server-side credentials; no client keys or secrets in browser.
- Initially password-restricted preview using only synthetic or public nonconfidential samples.

## Enterprise-only
Keep professional redlining, Word integration, full statutory review workflows, precedent library management, firm policies, negotiation history, matter management, bilingual professional comparison, enterprise compliance workflows, and private deployment separate from the web interface. Do not start Word or desktop listeners in web mode. Reuse vetted engine components privately where appropriate; no enterprise tabs, routes or downloadable source assets exposed by the public app.

## Non-negotiable for both editions
Authentication appropriate to deployment, confidentiality safeguards, accurate provider disclosures, tenant isolation if any persistent storage is added, safe document intake, evidence-grounded findings, no false claims of data residency or legal accuracy. Consumer simplicity is not permission to weaken security.

## Implementation sequence
1. New independent web entry point, no import of enterprise app.py.
2. Stateless analysis with selected reviewed core functions and a narrow output schema.
3. Disable raw image transmission and persistent matter storage.
4. Mocked provider and intake tests, then live synthetic smoke test.
5. Deploy restricted preview only after tests pass.

The enterprise source currently resides in a public repository; interface separation does not protect source-code intellectual property. No repository visibility change is authorized by this document.
