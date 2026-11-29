# ContractShield v9 — Contract Intelligence Core

This release is an architecture change with four new surfaces sitting on top
of it. Nothing was removed. Everything that worked in v8.3 still works the
same way.

## What changed underneath

Every surface now reads one result shape, `Finding`, defined in
`core_schema.py`. Before this, the heatmap, the DOCX renderer, the AI schema
validator and the partner checklist each carried their own copy of the
category logic, and the first residential lease made all four disagree at
once. `ACTIVE_LABELS` patched that. The core removes the possibility.

Each finding carries **provenance**: whether it came from the deterministic
statutory engine, from your firm's policy library, from the model, or from a
combination. That distinction is the product's defensible position and it is
now a field rather than a presentation detail. A finding marked
*Verified against statute* cites the provision, links to it, and arrives with
compliant replacement language attached. A finding marked *AI analysis* says
so plainly.

`core_service.py` is a service layer, not a Streamlit page. That is what
makes the Word add-in possible: Word calls the same code the app runs.

## New surfaces

**Contract X-Ray.** The signing decision on one screen: a recommendation,
a risk score, and findings grouped as critical, negotiable and missing, each
with its evidence quote and its replacement clause. It also renders the
negotiation ladder (must change, strongly prefer, can accept) with fallback
positions. There is a free local re-scan button that runs the deterministic
layer with no model call and no cost.

**Draft.** Draft an agreement from structured instructions, then the draft is
run straight back through the same statutory engine that reviews the other
side's paper, plus a check that every requirement you stated actually appears.
If a contravention is found, one automatic repair pass runs with the problems
named before you see the output. A drafting tool that cannot catch its own
illegal deposit clause is a liability.

**English / French.** Two capabilities. Translation of the findings into
Canadian legal French, keeping statute names and section numbers in their
original form so citations stay citable. And bilingual equivalence checking:
give it both language versions of the same agreement and it finds clauses
where the two say substantively different things. Numbers, amounts and clause
counts are compared locally with no model call, which catches the failure
that actually causes litigation, a term that changed in translation.

**Word add-in.** A task pane that reads the open document, calls the local
service, and inserts compliant replacement clauses as tracked changes. See
`word_addin/README.md`.

## Privacy changes worth knowing about

**Scanned documents are now read locally by default.** The OCR ladder is text
layer, then PaddleOCR, then Tesseract, then Claude Vision. Vision used to run
automatically when Tesseract struggled, which meant page images of a client's
lease left the machine. A page image cannot be redacted before it goes. Vision
is now opt-in per document, with a checkbox and a plain statement of what
happens if you tick it. There is a test that fails if this ever regresses.

**Firm policy and negotiation memory are local and encrypted.** Same key
custody as the matter database: OS vault first, keyfile fallback. Negotiation
outcomes are recorded from today so a pattern can eventually be described, but
the summary refuses to report a percentage until it has twenty data points.

## Boundaries held on purpose

French output is a language capability, not a jurisdictional one. Quebec is
civil law and there is no Civil Code rule pack, so the disclosure to that
effect appears wherever French appears, in both languages. Remove it when a
CCQ pack exists and is tested, not before.

Statutory findings carry no fallback position. There is no negotiated version
of a void term, and offering one would be advice you could not give.

## Correction

The precedent library holds 35 clauses. The marketing copy said 40+. Fixed in
both places, with a test asserting the number matches the library.

## Test gates

180 tests. The static analysis gate now covers all eight new modules plus
`surfaces.py`. A new wiring gate checks statically that the keys `app.py`
passes to `surfaces.render()` are exactly the keys `surfaces.py` reads, because
the boot test stops at the credential gate and would never reach a mismatch —
which is precisely how v8 shipped broken.

`build_installer.bat` runs the whole suite before it freezes anything, and
stops the build on failure.

## Installing over v8.3

Copy every `.py` file plus `requirements.txt`, `run_app.bat`,
`build_installer.bat` and the `tests` and `word_addin` folders into your
`C:\ContractShield` folder, overwriting. Then, one time:

```
pip install -r requirements.txt
```

PaddleOCR and paddlepaddle are large downloads. The app works without them,
falling back to Tesseract, so install them when convenient rather than before
the first run.

---

# v9.1 — the Word add-in installs itself

v9 shipped a pane that worked and an installation that did not. Getting it
into Word needed npm, a dev-certificate tool, a local HTTPS server and a Trust
Center visit. That is a developer's setup, not something you hand a solo
practitioner, and calling the feature done was wrong.

## What changed

**ContractShield now serves the pane itself.** A second loopback listener on
`https://127.0.0.1:8734` serves `taskpane.html`, the manifest and the ribbon
icons. The JSON API stays on `http://127.0.0.1:8733`. Both start with the app
and stop with it. The npm dev server is gone.

**ContractShield issues its own certificate.** Office refuses to load a task
pane over plain HTTP, so `local_tls.py` issues a certificate for `127.0.0.1` at
first run, stores it in the user's own AppData with the private key
owner-readable only, and reuses it until it nears expiry. It covers loopback
addresses only, it is explicitly not a certificate authority, and it goes into
the current user's root store rather than the machine store. Tests assert every
one of those constraints, because the narrowness of what the user is trusting
is the entire justification for asking them to trust it.

**The installer registers the add-in silently.** `register_word_addin.ps1`
trusts the certificate for the current user, writes one per-user registry
value using Office's supported developer sideload key, and then checks the pane
actually serves before reporting success. Registering a manifest that points at
a dead endpoint produces a button that fails silently inside Word, which is
worse than no button. Nothing is written machine-wide, so no elevation prompt.

**The uninstaller takes it back out.** `uninstall_word_addin.ps1` unregisters
the manifest, removes the certificate from the trust store, deletes its private
key and clears Word's cache. It deliberately does not touch the matter database
or the firm policy library: those are the user's work product and their
clients' information, and a lawyer may be required to retain them.

**New Word tab in the app.** Shows whether each listener came up, whether the
add-in is registered with Word, the certificate fingerprint so it can be
compared against what Windows shows, and the one-line command to remove
everything.

**Installer script sections** are in `installer/ContractShield_additions.iss`,
to be merged into your existing `.iss` rather than replacing it. The Word task
only appears if Word is actually installed. The build script's bundle audit now
fails if the pane files are missing, since PyInstaller will not pick up data
files on its own.

## Test gates

198 tests, up from 180. The new ones cover the certificate's scope, that it is
reused rather than reissued on every launch, that the pane host serves only the
allow-listed files and refuses path traversal, that one busy port does not take
the other listener down, that every asset the manifest references is actually
served, and that the uninstaller removes the trust it added.

## Still not verified by me

Windows-side behaviour: the registry write, the certificate store, and Word
actually loading the pane. Those are asserted by reading the scripts, not by
running them, because this was built on Linux. The first real test is your PC.

---

# v9.3 — general-purpose review

v9.2 identified an Agreement of Purchase and Sale correctly and then
measured it against a commercial checklist, so it demanded an indemnity
clause and a limitation of liability clause and reported nothing useful. The
engine only had two checklists: residential tenancy, and a commercial set
everything else fell back to.

## What changed

**A checklist per contract type.** `contract_profiles.py` adds seven, built
around what actually goes wrong in each document rather than around a generic
list of contract clauses:

- **Agreement of Purchase and Sale (Ontario residential)** — deposit and the
  trust obligation, irrevocable date, completion and requisition dates,
  condition waiver mechanism, title and permitted encumbrances, chattels and
  fixtures, HST treatment, adjustments, inspection, status certificate, UFFI,
  notices, survey delivery, s.116 residency
- Commercial lease, employment agreement, independent contractor agreement,
  construction contract, non-disclosure agreement

**Unknown types now get silence, not a wrong list.** If no checklist exists
for a document, no missing-clause findings are produced and the reason is
stated. Measuring a settlement and release against a services-agreement
checklist is worse than saying nothing, because it teaches the reviewer to
ignore the output.

**The Word pane can now run the full AI review.** It previously ran only the
deterministic layer, which is why an APS came back looking empty. There is now
a **Full AI review** button that calls the same analysis the desktop app runs.
The free local scan is still the default and still costs nothing; the AI review
is a deliberate second press.

**Coverage is stated honestly.** Every result now carries a coverage report,
and the pane shows it. "0 statutory findings" means one of two completely
different things — the contract is clean, or nobody has written rules for this
document type yet — and the pane now says which.

**The app's contract type dropdown was rebuilt** to match the registry exactly.
It previously offered "Employment Contract" while the engine knew
"Employment Agreement", so picking it silently lost the checklist. A test now
fails if any dropdown option, or anything the detector can return, has no
checklist behind it.

## Where the statutory engine actually reaches

Deterministic, citable findings exist for: Ontario residential tenancies (nine
RTA checks), Criminal Code s.347 interest, Ontario Bill 27 non-competes,
Ontario ESA minimums, and Construction Act prompt payment. Everything else gets
the clause checklist plus the AI review, and is told so plainly.

The purchase agreement statutory pack — REBBA deposit and trust timing,
irrevocable date coherence, requisition versus completion ordering, condition
waiver mechanics — is the obvious next one and needs a broker's eye on the
content before it is written.

## Test gates

226 tests. The new ones assert that an APS is never asked for commercial
clauses, that clauses actually present are not reported missing, that unknown
types produce no checklist at all, that every profile's clause list, labels and
keywords agree with each other, and that the app dropdown and the type detector
both resolve to real checklists.

---

# v9.4 — Ontario agreement of purchase and sale rule pack

The gap identified in v9.3: purchase agreements had a clause checklist but no
statutory rules, so the deterministic layer had nothing to say about the
document type that matters most in Ontario residential practice. Twelve rules
now close it.

## The rules

**Trust money.** Deposits are trust funds under the Trust in Real Estate
Services Act, 2002 and O. Reg. 536/23. A deposit named with no trust-holder
provision is CRITICAL. Also checked: whether the deposit has a delivery
deadline at all, whether that window is longer than five banking days, and
whether a deposit is described as non-refundable while conditions remain
outstanding — a contradiction, since a failed condition ends the agreement and
returns the deposit.

**Date coherence.** An irrevocable date on or after the completion date, or a
requisition date on or after the completion date, makes the agreement
internally impossible. Both are arithmetic, which is precisely what a language
model reads past and what a rule engine should never miss. The finding names
both dates so the reviewer can verify it without reopening the agreement.
Missing irrevocable and requisition dates are flagged separately.

**Conditions.** A condition with no waiver or notice of fulfilment mechanism
cannot be removed, so the agreement can never become firm. A condition with no
deadline never expires. These are the most litigated defects on these
agreements.

**Disclosures.** Status certificate absent on what reads as a condominium
purchase. Silence on HST. No residency representation, which under s.116 of
the Income Tax Act can leave a buyer personally liable for a non-resident
vendor's tax.

Ten of the twelve ship with drop-in replacement language.

## Scope, stated plainly

Ontario residential resale. Not new construction, where the Tarion addendum
changes the analysis, and not commercial. Everything outside that scope goes to
the AI layer and the pane says so.

## Two bugs found while building it

The v9.3 dropdown rename broke the employment rules. They were gated to
"Employment Contract" while the UI and detector now say "Employment
Agreement", so Bill 27 and the ESA check would never have fired. Both gates
widened.

The deposit-timing rule fired on a correctly drafted agreement because the
regex stopped at the period in the brokerage's name ("King Kay Realty Inc.").
Caught by the clean-agreement test, which exists for exactly this: a rule that
flags good drafting costs the reviewer time on every file and teaches them to
skim the output.

## Coverage reporting sharpened

The interest-rate cap applies to every contract, so counting it made an NDA
look covered when nothing NDA-specific is checked. Coverage now reports
whether a document type has a pack of its own.

## Test gates

242 tests. Half the new ones assert silence: that a properly drafted agreement
produces no statutory findings, that the pack does not fire in Alberta, that it
does not fire on a tenancy, and that a missing date never produces a false
comparison.

---

# v9.5 — Ontario pre-construction rule pack

Fifteen rules for builder agreements, freehold and condominium. This is the
pack that covers the #HOMEisKING lane, and it exists as its own pack rather
than an extension of the resale one because four resale rules give wrong
answers on a builder agreement: deposits go to statutory protection rather than
a brokerage trust account, closing dates are tentative by design, HST is
genuinely payable with a rebate assignment, and there is no requisition
convention.

## The organising idea

The Tarion Addendum takes precedence over the agreement wherever they conflict.
Most of the real damage in these deals comes from a body clause that quietly
contradicts the Addendum and a buyer who does not know the Addendum wins. So
the checks are mostly about contradiction and omission.

## The rules

**The Addendum.** Missing entirely. Precedence reversed, meaning a clause
claiming the agreement prevails over the Addendum — void, and a reliable signal
that other body terms contradict it too. Precedence not stated at all.

**Critical dates and closing.** No Statement of Critical Dates, so the tentative,
firm and outside dates that limit the builder's delay are absent. A right to
extend occupancy at the builder's sole discretion. Any waiver of delayed
closing or delayed occupancy compensation, which is a statutory entitlement
and cannot be waived.

**Deposits.** No statement of how deposits are protected under the Ontario New
Home Warranties Plan Act, or of excess deposit insurance for amounts above the
statutory limits on a condominium. Deposits released to the builder for
construction, which is a materially different risk from money held in trust.

**Condominium.** No reference to the ten-day rescission right under s.73 of the
Condominium Act, 1998 — the most valuable right the buyer has and it expires
quickly. No disclosure statement provision, which matters because the
rescission clock runs from its delivery. No interim occupancy terms, where the
occupancy fee buys no equity and can run for months.

**Money on closing.** The HST new housing rebate assignment unaddressed. This is
the most common unpleasant surprise in pre-construction: an investor who will
not occupy does not qualify, and the rebate becomes payable on closing.
Uncapped development charges, education levies and connection fees, which
routinely add five figures to a closing budgeted years earlier.

**Assignment.** Prohibited, silent, or permitted with no stated fee or consent
standard. This decides whether an investor buyer has an exit before closing.

**Specifications.** An unrestricted right to substitute materials or change
plans with no equal-or-better floor.

## Two bugs the tests caught

The HST rule fired on a fairly drafted agreement that dealt with the rebate but
never used the letters HST. The rebate is itself an HST provision, so silence
is only silence when neither appears.

The levies checklist matched on "development charge", which meant an agreement
charging uncapped levies was recorded as having a cap clause — the exact
inverse of what it checks. The keyword is now the cap, not the charge.

## Statutory coverage now

Pre-construction 15 rules, purchase agreements 12, residential tenancies 9,
employment 2, construction 1. NDAs and the general commercial types have no
dedicated pack and the coverage report says so.

## Test gates

259 tests. The first tests in the new file prove the separation holds in both
directions: no resale rule fires on a builder agreement, and no builder rule
fires on a resale one. As with the resale pack, half assert silence on a fairly
drafted agreement.

---

# v9.6 — employment, consumer protection, and the remaining families

Covers the contract families that actually generate review demand in Canada.
Twenty-five contract types now carry a checklist written for that document, and
six carry a deterministic statutory pack.

## Ontario employment — 11 new rules

Employment is the highest-volume review category in the country and Ontario
employment law is unusually bright-line, so two rules was leaving the strongest
deterministic ground uncovered.

The organising doctrine is Waksdale: the courts read the termination provisions
as a whole, so ONE invalid termination clause voids ALL of them and the
employee gets common law reasonable notice. That all-or-nothing rule is exactly
what a deterministic engine should carry, and it is why termination drafting is
the most consequential thing in an Ontario employment agreement.

Rules: just cause denying entitlements without preserving the ESA's wilful
misconduct standard; fixed notice with no statutory floor; severance not
addressed where it is a separate entitlement; benefits ending on the last day
worked contrary to s.61; temporary layoff with no contractual right, which is a
constructive dismissal at common law; vacation below two weeks or 4%; overtime
excluded, which is non-waivable regardless of salary; hours averaging without
the prescribed agreement; non-solicitation reaching clients the employee never
dealt with; electronic monitoring asserted with no written policy;
probationary period beyond three months denying notice.

## Ontario consumer protection — 8 new rules

The Consumer Protection Act, 2002 and O. Reg. 17/05 are among the most
encodable law in the province, and this pack matters commercially for two
reasons. A renovation contract signed at the consumer's home is a DIRECT
AGREEMENT and carries a ten-day cooling-off period whether or not the
contractor knows it. And a consumer agreement missing prescribed content can be
cancelled within one year — a remedy most parties on both sides do not know
exists, sitting open for twelve months.

Rules: direct agreement with no cancellation notice; cancellation right stated
with no procedure; missing prescribed content; price escalation beyond the 10%
s.42 limit; waiver of non-waivable rights; arbitration or class action waiver
against a consumer; large upfront renovation deposit; no Construction Act
holdback, where a homeowner who pays in full can be liable twice if subtrades
register liens.

## Sixteen new clause checklists

Commercial services and consulting, shareholder and partnership, SaaS and
software licensing, distribution and supply, franchise, lending and guarantees,
asset and share purchase, and consumer and renovation. Written for the document
type: a shareholder agreement is checked for shotgun and drag-along mechanics,
a franchise agreement for the Wishart disclosure document and post-term
covenants, a share purchase agreement for survival periods and working capital
adjustment.

These families have little non-waivable law to encode, so the deterministic
layer stays quiet and the coverage report says so plainly rather than implying
a clean bill of health.

## Three bugs found while building

**Legal number style defeated every numeric rule.** Drafting writes "six (6)
months" and "two (2) weeks", so the digits sit inside brackets the patterns did
not expect. Numbers are now normalised before any numeric rule reads them.

**The merge silently dropped statutory findings.** Findings were keyed on
clause plus kind, so a probationary-period rule and a notice-period rule — both
attaching to the termination clause — collapsed into one and the second
vanished without trace. Statutory findings are now keyed on the statute as
well, because two different statutes are two different findings.

**Three Ontario rules had no province gate.** The ESA minimums check, Bill 27
and Construction Act prompt payment carried a contract-type gate but no
jurisdiction, so they fired on an Alberta employment agreement — where there is
no ESA and no non-compete ban at all. Confidently wrong in the province where
the answer differs most.

## Coverage now

Pre-construction 15 rules, employment 13, purchase agreements 12, residential
tenancies 9, consumer and renovation 8, construction 1. Nineteen further types
carry a dedicated checklist and the AI review.

## Test gates

284 tests.

---

# v9.7 — read-only documents and unfilled templates

Two failures found by running real documents through the Word pane.

## A read-only document looked like a broken tool

A PDF opened in Word, or an emailed attachment in Protected View, hands an
add-in an empty string. The pane answered "Not enough text to review" while the
user was looking at four pages of contract. That names the symptom and sends
them hunting for a fault in the product.

The pane now inspects the document state and says what is actually wrong, with
the fix: switch the menu at the top right from Viewing to Editing, or Save As a
Word document. It also survives Word refusing body access outright, which
throws rather than returning empty and previously left the pane silent.

## An unfilled template read as a clean contract

This is the more serious one. Every rule in this product reasons about what a
clause says. A blank says nothing, so every rule stays silent, and a blank
template comes back with no findings — indistinguishable from a well-drafted
agreement.

`completeness.py` now runs on every contract type before any other rule.
Underscore runs, dotted lines, [SQUARE BRACKET] placeholders, TBD, angle
brackets and "to be determined" are all recognised. What matters is where the
blank sits: a blank purchase price, deposit amount, closing date or rent is
CRITICAL, because until it is filled there is no agreement on the term and no
automated check of that term can report anything. A blank notice address is
not.

Where a document is mostly blank it is reported once as an unexecuted template
rather than as forty separate gaps, and the pane shows the blank count in the
coverage panel.

Tested against a real Ontario purchase and sale template: ten blanks found,
three critical.

## Test gates

298 tests.

---

# v9.8 — right-click a PDF

Most contracts arrive as PDFs. Until now the only good path into this product
was an upload box or a Word document, and the Word add-in could not help at all
with a PDF because Office add-ins can only read the document Word has open.

That limitation is not unique to us. Spellbook, the market leader, is a Word
add-in that works only on .docx: opening a .doc greys its icon out, and a PDF
in a lawyer's inbox is outside what it can touch. That is a reasonable choice
for their buyer, a transactional lawyer drafting in Word. It is the wrong
choice for a solo or a paralegal who receives a signed lease as a scan.

## What changed

**Right-click any contract in File Explorer and choose "Review with
ContractShield".** PDF, DOCX, DOC, TXT or RTF. The file is queued, the app
starts if it is not already running, and the document is read — scans included,
locally, through the OCR ladder. No Word, no conversion, no upload box.

Registration is per-user under HKCU, so no elevation and no effect on other
accounts, and it is removed on uninstall. The installer offers it as a ticked
task alongside the Word add-in.

**The front page now states the three ways in** rather than leaving them to be
discovered: right-click, upload, or the Word pane.

**The Word tab explains PDFs properly.** Instead of telling the user to convert
the file, it explains why an add-in cannot read a PDF and points at the shorter
route, with the one-line command if the menu is not installed yet.

## Design notes

The queue stores the file PATH and never the contents, so no client material is
copied into a second place on disk. A `DiskFile` adapter presents a file the way
a Streamlit upload presents one, so both paths run through a single extractor —
two extraction routines would drift, and the OCR ladder and its privacy
disclosure live in only one of them.

A file moved since it was queued is dropped rather than reported, and entries
expire after six hours.

## Two bugs the tests caught

Queue ordering came from the filename, which carried a whole-second timestamp,
so two contracts queued in the same second came back in whichever order their
random ids sorted. Ordering now comes from the recorded time.

The PowerShell balance gate could not parse here-strings, which are needed for
the Explorer refresh call. The gate now understands them rather than the script
avoiding a legitimate construct.

## Test gates

316 tests.

---

# v9.9 — PDF to Word, routed by what the PDF actually is

Converting a PDF so Word can read it is the obvious fix for the add-in's
blindness to PDFs. It also hides a serious failure, and the routing here
matters more than the conversion.

## The two kinds of PDF

**Text-layer PDF.** The characters are in the file. Word's own converter
produces a genuinely editable document that can be redlined and sent.

**Scanned PDF.** The page is an image. Word's converter produces a .docx
containing a PICTURE of the contract and no text at all. It opens, it looks
converted, and every rule in the engine then finds nothing — so the document
reads as clean when nothing was read. That is the same failure the completeness
check was built to prevent, arriving through a new door.

## What was built

`pdf_to_word.py` decides which kind it has before anything else happens, by
sampling the first few pages for extractable text. Then:

- text layer, Word asked for → convert with the installed Word, open it, review
  in the pane
- text layer, Word not asked for → review here
- scan → never converted, whatever was asked for; read locally with PaddleOCR
  and reviewed in the app

A second right-click verb, **Convert and review in Word**, is registered for
PDFs only. If Word is not installed or the conversion fails, the document falls
back to the ordinary review path rather than being lost.

Where a scan needs to become an editable document, `build_docx_from_text`
writes the OCR'd text into a .docx with a warning on its first page that the
text is reconstructed, may contain character errors, and should not be executed.
A machine-assembled document that looks authoritative has to say what it is.

## A fragility found while testing

The type registry is populated by importing `core_service`, which is where
every pack and profile registers. Tests importing `rules_engine` alone saw an
empty registry and passed or failed depending on import order. There is now a
test asserting `core_service` is the single registration point, so a new pack
added without being wired in there fails the suite rather than becoming a
detectable type with no checklist behind it.

## Test gates

336 tests. The most important one asserts a scan is never converted even when
the Word route is explicitly requested.

---

# v9.10 — four false positives on a real agreement

The first completed Ontario purchase and sale agreement run through the Word
pane produced six findings. Four were wrong. Each had a distinct cause, and
they are all the same class of error: a rule that could not read the form the
document was actually written in, reporting a term as missing when it was
there.

Four wrong out of six is not a tuning problem. It is the difference between a
tool a reviewer trusts and one they skim.

## The four

**"Blank: the purchase price" on a price of $1,250,000.00.** The blank check
worked by proximity: find a gap, ask which term is nearest. A signature rule
sat inside the window. Worse, text recovered from a converted PDF's frames
arrives out of reading order, so proximity proves nothing at all there. The
test is now "this term has no value", not "a blank is nearby": every material
term declares what a filled value looks like — money, a date, a name — and a
term with a value is never reported blank whatever sits near it.

**"Blank: the completion or closing date" on a date of September 30, 2026.**
Same proximity fault, plus a second one: the phrase appears again as a
defined-term reference, `(the "Completion Date")`, with no date beside it, and
that mention was being judged instead of the one that had the date. A term
filled at any mention is now filled.

**Signature rules counted as blanks.** A line of nothing but underscores is a
rule someone drew; a genuine blank sits mid-sentence with words either side.
The earlier keyword test was asymmetric — of two signature lines side by side,
the second was skipped and the first was not, because only one had the word
"Vendor" within reach.

**"Deposit delivery deadline" on a deposit due within 24 hours of acceptance.**
The rule only recognised days. An hours deadline is tighter than any day-based
form and was reported as no deadline at all.

**"Condition without deadline" on conditions with five and seven business day
deadlines.** Legal drafting writes "five (5) business days", putting the digits
inside brackets the pattern did not expect. The same failure the employment
pack hit, in a pack written before that fix existed. Numbers are now normalised
before any numeric rule in this pack reads them.

## After the fixes

The same agreement produces two statutory findings, and both are real: there is
no irrevocable date and no residency representation under s.116. Nothing else
fires.

## Test gates

350 tests. The new ones assert silence on the completed agreement while a
genuinely blank template still reports its purchase price, deposit and
completion date as critical — the fixes must not buy quiet at the cost of the
finding that matters.

---

# v10.0 — the fact layer

## Why

Fifty-eight rules each ran their own regex against raw document text. That
guarantees one repeating failure: a rule looking for one written form of a
thing, and failing on a different written form of the same thing.

On the first real completed Ontario purchase agreement, four of six findings
were wrong for exactly that reason. A deposit due "within 24 hours" was
reported as having no deadline, because the rule only knew days. A condition
with "five (5) business days" was reported as having no deadline, because the
digits sat inside brackets. A purchase price of $1,250,000.00 was reported
blank, because a signature rule sat near the clause. A stated completion date
was reported blank, because the phrase appears again as a defined-term
reference with nothing beside it.

Two of those four had already been found and fixed separately in the employment
pack. That is the proof that patching does not converge: the same bug arrives
in each pack independently, and each fix teaches only one pack.

## What replaces it

`contract_facts.py` and `fact_extraction.py`. The document is read ONCE into
facts: money attributed to the term it belongs to, dates attributed to their
labels, durations normalised to hours so that 24 hours and 5 business days are
the same kind of thing, defined terms distinguished from later references,
clause boundaries, blanks, and the signature zone.

Rules then ask questions — `facts.duration_near("deposit")`,
`facts.has_value_for("completion")` — and get answers. None of them reads
English.

Attribution looks BACKWARD from a value to its nearest label, because contracts
are written "the completion date shall be June 1", label before value. The
forward reach is deliberately short. Looking forward with a wide window is
precisely how a signature rule came to be attributed to a purchase price.

## The APS pack, ported

`aps_facts.py` is the same twelve rules reading facts. On the real agreement it
produces two findings, and both are real: no irrevocable date, no s.116
residency representation. Nothing else fires. On a deliberately broken
agreement it produces seven, including the requisition-after-completion
arithmetic that names both dates.

The service suppresses the text-based versions of ported rules, so a reviewer
never sees one finding twice.

## A bug the first fixture caught

The normalisation pattern was greedy: it swallowed "this offer is conditional
upon the Purchaser obtaining financing within five (5)" and replaced the whole
phrase with "5", destroying the label the duration belonged to. Normalisation
must change how a number is written and nothing else. Caught within minutes,
because a fact layer can be inspected directly in a way fifty-eight regexes
cannot.

## Not yet ported

RTA, pre-construction, employment and consumer packs still run on text. They
are unchanged and untouched, so nothing regresses; they carry the same latent
class of bug until they are ported, which is the next work.

## Test gates

390 tests. The fact-layer suite states each of the four false positives as a
question about facts rather than about a rule, because the layer exists to make
the class impossible rather than to fix four instances of it.

---

# v10.1 — Word's own structure

## Why

Word knows where every paragraph, table, row and cell begins, because it reads
that from the file. The pane flattened all of it into one string, and the fact
layer then re-derived clause boundaries by regex on numbering — inferring, from
text, something the host had already told us.

That inference is worst exactly where documents are hardest: a converted PDF
whose frames arrive out of reading order, and any contract that puts its
liability cap, payment schedule or service levels in a table. Flattened, a
table becomes a run of fragments with no relationship to each other, and a rule
reading backward to the nearest label finds whichever cell happened to
serialise before it.

## What changed

The pane now sends BLOCKS with their indices: every paragraph with its
paragraph index and style, every table cell with its table, row and cell index.
`doc_structure.py` assembles them, joining cells in a row with a tab so a
schedule reads as a schedule, and groups them into clauses.

Precedence is explicit and the numbering parser is kept, not discarded:

1. Word structure — authoritative, comes from the file
2. Numbering — groups real blocks into clauses within that structure
3. Text search — fallback only, for documents with no host

Word says where a block ends. It does not say that blocks 17 to 23 are all
clause 12; numbering still supplies that, but it now groups real blocks instead
of inventing boundaries in a string.

A table cell never starts a clause. A cell beginning "12.5" is a figure in a
schedule, not a new section, and treating it as one fragments every table in
the document.

## What it buys

Every fact carries a locator, so a finding knows the paragraph or the
table/row/cell it came from. The pane's **Go to clause** now selects the actual
range instead of searching for a quoted sentence — which failed whenever
extraction altered the text even slightly. **Insert replacement** replaces the
paragraph the finding came from, where search silently replaced the wrong text
whenever the same words appeared twice.

A liability cap of $500 sitting in a schedule now resolves to clause 12,
Limitation of Liability. Before, it belonged to nothing.

The pane stands aside when blocks are empty: a converted PDF hides its text in
frames, so the paragraph list comes back empty and the OOXML string is still
the better source.

## A bug the first table fixture found

The money pattern allowed generic whitespace inside an amount, so "$500" at the
end of a table row ran straight into the next line and produced "500\n13",
which failed to parse and silently dropped the figure. A cap in a schedule
always sits at the end of a row, so this would have missed every one of them.

## Test gates

409 tests.

---

# v10.2 — money locked, French and Compare in the pane

Three of the five "do it now" items. The other two — packaging and putting it
in front of lawyers — are not code.

## Money regression suite

Financial figures are the highest-risk facts in a contract. A reviewer who
misses a descriptive sentence has missed a sentence; a reviewer who misses a
liability cap has missed the deal. And the failure mode is silent: a dropped
figure produces no error and no finding, so the contract simply reads as though
it has no cap.

19 tests covering every written form, both boundary cases that caused the
original bug, things that are NOT money (percentages, clause numbers, dates,
bare durations), attribution to the right term, and damaged text from OCR.

**A second bug found while writing them.** The pattern only looked for a
LEADING currency marker. Canadian French writes fifty thousand as "50 000 $",
marker after the figure — so a French contract had no amounts at all. That
would have quietly hollowed out the bilingual feature: every French lease
reviewed with no rent, no deposit, no cap. Both conventions are now read,
including the French decimal comma.

## French in the pane

Clause-level, not document-level. A lawyer wants the French of the term being
negotiated, inserted after the English as a tracked change — not a translated
copy of the whole agreement. Statute names, section numbers, defined terms and
amounts stay in their original form.

Inserted AFTER the clause, never replacing it: a bilingual agreement carries
both versions, and replacing the English is the opposite of what a bilingual
practice needs. The Quebec disclosure travels with every translation, so the
pane cannot show one without the other.

## Compare in the pane

Answers the question a reviewer actually has in front of a clause: is this what
we usually accept, and if not, what do we normally say instead?

The statutory and firm-policy halves are deterministic and need no model, so a
reviewer with nothing configured still gets the answer that matters most. The
model is only asked to explain the difference, and is given the verified
findings with instructions not to contradict them. Each part of the answer is
labelled with where it came from.

## Test gates

440 tests.

---

# v10.3 — a real executed OREA Form 100

Ten pages, scanned, handwritten entries on printed lines. The standard form used
for every residential resale in Ontario, and exactly what this product's buyer
handles all day.

Run against it, ContractShield produced two findings and both were wrong. Six
bugs were responsible and every one of them was invisible on a typed agreement.

## Four extraction bugs

**The purchase price was not read at all.** The form writes "Dollars (CDN$)
20,471.71" — the currency marker is inside brackets, so a pattern expecting "$"
immediately before the digits sees ") " and gives up. The price and the $1.00
deposit were both invisible.

**Every date came out as 2020.** The form prints "20" and the year is
handwritten after it: "25th day of April 20 17". The pattern took the printed
"20" as the year, so every date on every executed OREA form was wrong —
including the completion date the arithmetic rules compare against.

**"the 28 day of April" was read as a duration of 28 days.** A day-of-month is
not a period. This invented deadlines that are not in the document, which is
the worst kind of false fact: a rule looking for a missing deadline then finds
one.

**A status certificate was demanded of vacant land.** The checklist required it
of every purchase agreement. It belongs to a condominium sale, and asking for
one on a road allowance in South Dumfries is the kind of wrong question that
teaches a reviewer to skim the list. Conditional clauses now exist: a clause
can be required only when the document says it applies.

## Two defects the product could not see

Both are real, and both are in the executed agreement.

**The requisition date is half-completed.** It reads "the 27 day of ..........,
20........" — day written, month and year blank. Nothing detected it: a date
rule sees no date and stays silent, a blank checker sees one dotted line among
forty. A requisition deadline that cannot be calculated cannot be enforced, and
it is the single most consequential defect in the agreement.

**The deposit holder is not named.** The form prints "by negotiable cheque
payable to .................... 'Deposit Holder'" and the line is blank. The
boilerplate around it still says the deposit is held in trust, so the trust
rule passes and the gap goes unreported. The trust obligation attaches to
nobody.

## Label attribution, corrected twice

A forward label now counts only within its own sentence. Without the limit, the
irrevocable date in one clause was labelled from the completion clause that
followed it, and the arithmetic compared the wrong two dates. The sentence
boundary is deliberately neither a bare newline (that is line wrapping, and
cutting there loses "being the requisition date" on the next line) nor a bare
period (a printed form's dotted leader is full of them, and cutting there loses
the "(Requisition Date)" label that follows).

## The blank check defers to the fact layer

It kept its own idea of what a filled value looks like, so once the fact layer
read $20,471.71 as the purchase price the two components disagreed about
whether the term was stated. One document, two answers — the exact failure the
fact layer was built to end.

## After the fixes

Two findings, and both are real defects in the executed agreement rather than
artefacts of reading it.

## Test gates

452 tests. The form is now a permanent fixture.

---

# v10.4 — what actually goes wrong on deals

A statute tells you what the law requires. It does not tell you which clause
blew up someone's closing. `deal_failures.py` holds the second kind of
knowledge in the shape that makes it buildable:

    deal problem -> clause -> Ontario legal issue -> financial consequence
    -> detection -> recommended action

Thirty failure modes across purchase agreements, pre-construction and
assignment. It is a data file rather than prose because it does three jobs:
it is the specification for new rules, it is the backlog, and it supplies the
"what this costs" line that findings now carry. A finding that cites a section
number tells a reviewer what the law says; the consequence is the part they
repeat to the client.

Every entry carries a confidence flag. STATUTE follows from legislation.
PRACTICE is how these deals run and wants a practitioner's confirmation. DRAFT
is unverified, and a test fails if anything marked DRAFT is being asserted as a
finding.

## Six new rules, all for defects that are LAWFUL

These are the ones a statute reader would not look for, because the clause is
valid and the problem is what it does in practice.

**Planning Act s.50.** A part-lot conveyance with no consent condition. This
voids a closing rather than delaying it: a conveyance contravening the
subdivision control provisions does not create an interest in land. The
boilerplate clause on the OREA form makes the agreement effective only if the
seller complies — it obliges nobody to obtain the consent, and the rule says so
when only the boilerplate is present.

**Requisition period too short.** The arithmetic rule catches a requisition
date on or after completion. One day before is legal and just as unusable: a
search, a requisition letter and an answer do not fit into a day.

**Nominal deposit.** $1.00 against $20,471.71 on the real form. Perfectly
lawful, and it leaves the seller with no practical security — a buyer with
nothing at risk can walk at no cost.

**Notice of waiver, delivery undefined.** A waiver clause that never says how
notice travels. A buyer who waives on time by an unrecognised method loses the
deal on a technicality.

**Schedules reviewed as a set.** An added provision supersedes the pre-printed
portion to the extent of a conflict — but only where the conflict has been
noticed.

**Pre-construction financing risk.** Deliberately MODERATE, not critical.
Almost every builder agreement is unconditional as to financing, so this is a
standing characteristic of the class rather than a defect in one document.
Flagged higher it would put a red banner on every pre-construction review,
which is how a reviewer learns to ignore red banners.

## The real form now yields five findings, all real

Planning Act consent on a road allowance, a $1.00 deposit, Schedules A and B to
be read against the body, a requisition date with no month or year, and a blank
deposit holder line. Two of those were invisible to the product yesterday.

## Coverage, honestly

20 of 30 failure modes detected, 5 partial, 3 with no rule, 2 the AI must
judge. The three open ones are all assignment, which needs its own contract
type and pack.

## Test gates

471 tests.

---

# v10.5 — the buttons

Reported: the pane's buttons look flat, and Find in document and Insert
replacement do nothing. Both were real, and the second was two separate bugs.

## Why nothing happened

**Find in document threw and took the handler with it.** Word's search treats
^ [ ] ? * as wildcards and rejects a string over 255 characters. The quotes
this product carries come from scanned forms and are full of dotted leaders,
underscore rules and stray OCR marks. The call threw, there was no catch, the
exception killed the entire click handler, and no message appeared. Search text
is now stripped of wildcards, dotted leaders and underscore rules, and trimmed
to a short distinctive phrase, because Word matches literally and a long
fragment is likelier to miss than a short one.

**Go to clause swallowed every error and claimed success anyway.** An empty
catch, then "Selected in the document" regardless of whether anything was
selected. A failure and a success were indistinguishable from the outside.

Now every action reports what it did or why it could not, no action claims a
success it did not achieve, and a Word error is shown rather than discarded.
Where a finding cannot be located, the message says why — the text was read
from a scan, so the wording may not match the page.

**Insert replacement no longer guesses.** The locator is tried first, then a
sanitised search, and if neither finds the clause the replacement goes in at
the cursor with a message saying so. A wrong replacement is worse than none.

## Why they looked flat

The buttons are the whole interface: a 320px column beside a page of legal
text, used by someone who is reading rather than exploring. They now have a
border and a shadow so they read as pressable, a hover and a pressed state, a
disabled state, and a focus ring. The toolbar is a two-column grid instead of a
ragged wrap.

And every action shows that it was pressed: the button disables and reads
"Working…" until it finishes, then comes back — including when it fails. Without
that, a slow action and a dead one look the same.

## Test gates

479 tests.

---

# v10.6 — install once, never think about it again

Asked: how would this be installed in a lawyer's office, and does someone have
to start it every day?

Until now the honest answer was no, it is not ready for that. The local service
lived inside the Streamlit app, so using it meant a black console window open
all day. Close that window and the Word pane stops working, reporting a
Microsoft error about internet connectivity that has nothing to do with what
actually went wrong. Reboot and nothing comes back until someone runs a batch
file. That is a demo setup.

## The service now runs on its own

`contractshield_service.py` hosts both listeners as a background process with a
tray icon, and `register_autostart.ps1` sets it to start at sign-in. The Word
add-in no longer depends on the app being open. The app becomes what it should
be: a door you open to review a document in the browser, not a thing that must
be running for something else to work.

Per-user throughout: HKCU only, no elevation, no effect on other accounts. That
also keeps the privacy claim intact, since each person's contract text stays on
their own machine.

## Decisions worth naming

**No console window.** The autostart entry uses pythonw, or the frozen exe
where present. A black box on the taskbar all day gets closed by someone tidying
up, and then Word breaks with a misleading message.

**The lock is a held socket, not a file.** A lock file survives a crash and then
blocks every later start until someone deletes it. A socket is released by the
operating system when the process dies.

**The background service makes no paid calls.** It runs the free deterministic
layer only. Anything that costs money happens in the app, where the user chose
the provider and can see the spend. A tray process quietly spending is the wrong
default in a law office.

**It starts immediately on install**, not on next reboot. Otherwise the first
thing a new user does to make the product work is restart their computer.

**It degrades rather than refusing.** No pystray still runs the service; it
simply has no icon. Refusing to start because an optional decoration is missing
would be the wrong trade.

**A failure is visible.** The tray icon turns amber, and Status says which
listener did not come up and that the usual cause is a port conflict or a second
copy running. A pane that mysteriously does not work is the worst outcome.

## For a law office, the install is now

Run Setup.exe. Tick the two integration boxes, which are on by default. That is
the whole thing: the service starts with Windows, the Word button is on the
ribbon, and right-clicking a PDF offers a review.

## Test gates

494 tests.

---

# v10.7 — the build

You sent `contractshield.spec` and `contractshield.iss` from the August build.
Both are updated, and the spec had a real fault in it.

## The spec's local module list had gone stale

It hard-coded eight local modules so the import scanner would not mistake them
for third-party packages. The application now has thirty-five, and every module
added since that list was written was being declared as a hidden third-party
import that does not exist. PyInstaller warns and carries on, so it was silent —
and the way it eventually shows up is an installer that launches and then fails
on the first review.

The list is now derived from the files in `APP_SRC`, so it cannot go stale.

## One executable, two modes

`ContractShield.exe --service` runs the background service; without the flag it
opens the app. Two separate binaries would have needed a MERGE across two
Analysis passes to avoid shipping Python and every library twice — several
hundred megabytes of duplication and a build that fails in ways that are hard to
read.

`launcher.py` is new and handles both. It also brings the service up when
someone opens the app first, so that user is not left with a dead Word pane, and
it shows a message box if it cannot start: a windowed exe that dies silently is
indistinguishable from one that never launched.

## The pane and the scripts ship at the top of the bundle

`register_word_addin.ps1` looks for `{app}\word_addin\manifest.xml` and
`register_autostart.ps1` for `{app}\installer\*.ps1`. The application's own
files live under `app/` because Streamlit runs from a file path, but one level
of nesting on those two folders would produce an add-in that installs and then
serves nothing.

## The installer script is now one file

`installer/ContractShield.iss`, rather than a base file plus a fragments file to
merge by hand. A second file of fragments is a trap: the next person merges it
twice or not at all. Per-user throughout, three integration tasks on by default,
the Word task hidden when Word is not installed, and everything registered is
also unregistered on removal.

The service is registered BEFORE the Word add-in, because registering a manifest
that points at a dead endpoint produces a ribbon button that fails silently
inside Word.

## Two guards added to the build

The spec refuses to build when a required application file is missing from
`APP_SRC`, naming the files. The build script refuses to compile without
`LICENSE.txt`, because Inno otherwise fails with a message about a missing file
rather than a missing licence.

`BUILD.md` documents the whole thing.

## Test gates

512 tests, including seventeen on the build files themselves.

---

# v10.8 — do not charge for reviewing nothing

A PDF opened in Word arrived with three pages and twelve words: four party
names. The page is an image, or the converter left the text in shapes an add-in
cannot reach.

The model answered honestly — no consideration clause, no subject matter, no
execution block, fundamentally incomplete — and every one of those findings is a
correct description of twelve words. But the user paid for them, and the result
reads as a broken product rather than an empty input.

## The check now runs before the call

`readability()` measures words and words per page and refuses the paid review
below the floor. What little text there is still goes through the deterministic
layer, because that costs nothing and there is no reason to withhold it.

The refusal appears at the top of the pane, not among the findings, and it says
two things: why, and what to do instead. Right-click the original PDF and choose
Review with ContractShield — it is read here with OCR, on this machine. Telling
someone their document is empty is half an answer.

The status line says plainly that no AI call was made and no charge incurred.
Silence about cost after a refused review invites the assumption that money was
spent anyway.

## A selection is not a document

The floor applies to whole documents. Reviewing one clause is a legitimate ask,
and a word count that would be alarming for a contract is ordinary for a
paragraph.

## Test gates

524 tests.

---

# v10.9 — a well-drafted agreement

Typed, complete, properly executed, named deposit holder, coherent dates, full
chattels list. The opposite of the scanned OREA form: everything a rule could
want is present, so every finding has to be genuinely absent from the document.

Three bugs, and the first is the dangerous kind.

## HST: a false negative

The agreement never addresses HST against the purchase price — the only
question that matters on closing, and the one that produces a five-figure
argument between parties who each assumed the other bore it. The product said
NOTHING, because the words "+ HST" appear in a line about a rented water heater
at $48.50 a month.

A false negative is worse than a false positive. A reviewer told nothing
concludes the point is covered. The rule now requires HST to be addressed in
relation to the price, and where HST appears only incidentally it says so
explicitly rather than staying silent.

## One gap reported twice

The statutory rule reports "Income Tax Act s.116 (residency)" and the clause
checklist reports "Residency (Income Tax Act s.116)". One gap, two entries, two
severities. The ported-pack suppression handles text-based twins; it did not
know a checklist item could name a clause a statutory rule already covered.

The two layers name the same clause differently — "residency" against
"residency_declaration" — so the map is explicit. Prefix matching would quietly
swallow unrelated clauses that share a stem.

## A correct clause reported missing

"Buyer shall not call for the production of any title deed, abstract, or proof
of title, save as in Seller's possession" IS the documents-and-discharge clause.
The keywords wanted "deeds" plural and "in THE seller's possession" with the
article.

## What it finds now

Four findings, all real: no waiver mechanism for the conditions (the condition
expires into nullity but the Buyer has no right to waive it and make the
agreement firm), no residency representation, no UFFI warranty, and HST never
addressed against the price.

Nothing false: the named deposit holder passes, the 4.2% deposit is not called
nominal, September 30 to October 15 is a workable requisition period, a whole
lot on a registered plan is not a severance, and a freehold house needs no
status certificate.

## Test gates

539 tests. The agreement is now a permanent fixture, alongside the scanned OREA
form and the deliberately broken one.

---

# v10.10 — the right-click menu that was never going to appear

The registration script reported success. The registry key existed, with the
right label and the right command. The menu item never appeared, not even under
Show more options.

## Why

`HKCU\Software\Classes\.pdf\shell` looks like the obvious home for a verb on
PDFs and is not. Explorer resolves a file through the program ASSOCIATED with
it — Adobe for a PDF, Word for a .docx — and reads verbs from that program's
key. The extension's own shell subkey is skipped whenever an association
exists, which in practice is always.

`SystemFileAssociations` exists precisely for verbs that should appear for a
file type regardless of which program opens it. That branch is the difference
between a registry key that exists and a menu item a user can see.

Both are now written, in that order, each in its own try block so a failure on
the fallback cannot discard the registration that matters.

## Worth noting about the failure mode

Every check said this worked. The script printed OK for five file types, the
tests asserted the keys were created, and a registry query confirmed the key
with the correct command. All of it was true and none of it was the question,
which was whether Explorer reads that branch.

## Test gates

543 tests.

---

# v10.11 — the queued file that sat there

The right-click menu worked, the app opened, and the contract still had to be
uploaded by hand.

## Why

Streamlit reads the intake queue when its script RUNS, and the script only runs
on a page load. Opening a URL the browser already has open just focuses that
tab — no navigation, no reload, no script run. So the file was queued
correctly, the app was told to open, and the user was shown an upload box as
though nothing had happened.

A changing query string makes it a different URL, so the browser navigates and
the script runs. The marker is the queued file's own id, because a constant
query string is the same URL twice — the original problem with extra steps.

## And a second net

A file sent from File Explorer while the tab is already open is still only seen
on the next script run. The Contract Analysis tab now offers a check for it
rather than leaving the user to work out that a refresh is needed.

## Test gates

546 tests.

---

# v10.12 — one gap, one finding

A .docx purchase agreement produced three entries for a single missing
residency clause: one from the statutory rule, and two more from the model
under different headings at a higher severity. The irrevocable date appeared
twice.

Three entries for one gap is worse than two, and two is worse than one. A
reviewer working down a list cannot tell whether the third item is a new
problem or the first one wearing a hat.

## Prompting did not solve it

The instruction not to repeat the supplied findings has been in the prompt from
the beginning. The model repeats them anyway. So the prompt asks, and
`dedupe_across_layers()` guarantees.

## They merge rather than one winning

The model's version is not worthless. The rule says a residency representation
is missing and cites s.116; the model works out that the exposure is 25% of
$1,250,000 and names the figure. That is the sentence a lawyer repeats to a
client.

So the deterministic finding keeps its citation and its severity, and takes the
model's quantified consequence where it has one. Six findings became three on
the real set.

Matching is on the SUBJECT — the statute or clause both are about — not on the
text, because the two layers write differently by design.

## Agreement is shown, not multiplied

Where both methods reached the same conclusion the finding is tagged "AI
agrees". Two different methods agreeing is worth showing. Two entries for one
conclusion is not.

## What only the model found survives untouched

That is the half of the product the rule engine cannot do, and nothing about
this change reduces it.

## Test gates

559 tests.

---

# v10.13 — the installer, as one double-click

`MAKE_SETUP_EXE.bat` in the application folder. Nothing to type, no environment
variable to set, no folder to find. It produces
`Output\ContractShieldSetup.exe`, the single file that installs ContractShield
with the Word add-in, the right-click menu and the background service on a
computer that has never had Python.

## What it does, in order

Checks for Python and Inno Setup, naming where to get either one. Checks that
every application file is present, because a missing module produces an
installer that launches and then fails on the first review. Installs
PyInstaller and the libraries if absent. Runs the tests. Freezes. Normalises
the `.iss` to CRLF — Inno mis-parses the LF version and the error does not say
so. Compiles. Opens the output folder.

The tests run BEFORE the build, not after. Shipping a build and then
discovering it was broken is how a bad installer reaches someone else's
machine.

Every failure stops the run and names the step, and nothing is produced. A
compiler that reports success and creates nothing is a real outcome, so the
script verifies the output exists rather than trusting the exit code.

## The name

It is MAKE_SETUP_EXE and not BUILD_INSTALLER because a file called
build_installer.bat used to sit beside INSTALL.bat and got double-clicked three
times in a row instead of it. There is now a test that fails if two top-level
scripts share a confusable stem — the original mistake was not carelessness, it
was two files whose names both contained "install".

## The licence

`LICENSE.txt`, shown during install. It says what the product is and is not,
what "Verified against statute" and "AI analysis" each mean, that a review
reporting nothing does not mean a contract is sound, and exactly where
documents go under each provider — local for the statutory layer, transmitted
to the configured provider for the AI layer. It also says that professional
obligations are unchanged by using it.

Read it before shipping. It makes claims on your behalf.

## Test gates

574 tests, including fourteen on the build script and the licence.

---

# v10.14 — the test that could only pass on an idle machine

The build stopped at the tests and shipped nothing, which is what it is for. But
the failure was mine, not the product's.

`test_the_service_starts_and_reports_both_listeners` called `start_service()` on
the real ports, 8733 and 8734. On a machine where ContractShield is already
running — which is the machine of anyone who has been using it — those ports
are held, the service correctly refuses to bind a second copy, and the test
reads that as a failure.

So the suite could only pass where the product was NOT running. That is every
developer machine except the one where it matters, and it blocked a build for a
service that was working perfectly.

## Fixed properly

`start_service()` now accepts ports, and the test asks the operating system for
free ones. The behaviour under test is unchanged: both listeners come up and
the state says so.

A second test was added for the case the first one was accidentally producing.
A port already in use is a real scenario — a second copy, or another program on
8733 — and the state has to name it rather than coming back empty. That is what
turns a silent dead pane into a message a user can act on.

Verified by holding 8733, 8734 and 8501 and running the whole suite: 575 pass
with the ports held and 575 with them free.

## Test gates

575 tests.

---

# v10.15 — the compile, and a broken uninstaller found on the way

Tests passed, the program built, and Inno aborted: "No files found matching
installer\dist\ContractShield\*".

## Why

Inno resolves every relative Source path against the folder the `.iss` lives
in, which is `installer\`. The build output is at the project root. Without
`SourceDir` it looked for `installer\dist\` and reported the path it invented
rather than the assumption it made.

One line: `SourceDir=..`. The build script no longer copies the licence beside
the `.iss` to work around it either — a second copy is just a file that drifts
out of date.

## And a worse bug found while checking

Resolving the paths, rather than reading them, turned up a script the
installer runs that does not exist. The Word add-in's removal script was called
`uninstall_word_addin.ps1` while every other one was called `unregister_`. The
`.iss` asked for the name that matched the pattern.

Inno would have compiled — it does not check `[UninstallRun]` targets — and
shipped an uninstaller that silently left a trusted certificate and a
registered Word add-in behind on every machine. Nobody would have noticed for
months.

The file is renamed rather than the reference changed, because consistency is
what stops it recurring, and there is now a test that every script the
installer runs exists and that all three removal scripts share one prefix.

## What the earlier tests missed

They read the `.iss` and asserted its contents. They never resolved a path.
Fourteen tests on the build files, all passing, and both of these went straight
through.

## Test gates

581 tests.

---

# v10.16 — a pilot key, and a cap that refuses rather than warns

A pilot tester should press Full AI review and have it work. Not open an AWS
account, request model access, create an IAM user and paste two keys into a
settings page. Every step between the installer and the first result is a place
a pilot dies, and the thing being tested is whether they prefer the product —
not whether they can configure it.

So `SET_PILOT_KEY.bat` puts credentials into the build, once, and
`MAKE_SETUP_EXE.bat` carries them.

## What it costs, said plainly and in the product

A key inside a PyInstaller executable is not encrypted. Anyone with the
installer can extract it. That is not a flaw in the packaging; it is what
packaging is.

So the protection is blast radius, not secrecy: a separate IAM user with
Bedrock invoke only, a hard cap enforced per installation, and a key deleted
the day the pilot ends. The setup script says all three before it asks for
anything, and the build script says it again before building.

**The cap refuses the call.** An AWS budget alert tells you after the money is
gone. At the cap the product declines to spend and points at the statutory
review, which costs nothing and always works.

## A tester's own credentials always win

The bundled key is a floor, not a ceiling. Someone who has decided to buy
should be spending their own money from that moment, and a product that quietly
kept using the vendor's key after they configured their own would be taking a
decision away from them.

## An ordinary build carries nothing

The key file has to be created deliberately, is absent by default, and is
excluded from version control. A build must never carry a key by accident.

## The secret is never echoed

The setup script reads it through a PowerShell secure prompt. A key in a
console history or a screenshot has already leaked.

## PILOT.md

How to build with the key, how to send a 300 MB installer, what to tell someone
about the unsigned-publisher warning, and what a pilot is actually testing:
whether they used it a second time unprompted, what they opened it on, which
findings they acted on, and whether anything it said turned out to be wrong.
That last one matters most — a single confidently wrong finding on a real file
costs more trust than ten correct ones earn.

## Test gates

599 tests.

---

# v10.17 — the two claims most likely to be relied on

Both were wrong, and both are the kind a lawyer relies on in a retainer.

## Redaction existed on one surface

It lived in the Streamlit app. The Word pane and the right-click path called
the service directly and sent documents unredacted — while the site said
personal information was detected and automatically redacted before any AI
analysis.

A privacy control that exists on one surface is not a privacy control. It now
lives in the service, at the point the text leaves the machine, so every
surface is covered.

## Three of the four categories did not work

**Date of birth** matched only 12/03/1985. It missed ISO dates and every
written month, both ordinary in Canadian documents, so the claim was false most
of the time.

**Bank and card numbers** needed the word "account" against the digits. A bare
card number — which is how they actually appear — went straight through.

**Names** came back as regex tuples. `findall` returns a tuple for any pattern
with more than one group, and those tuples were then used as the text to
redact. A name arrived as `('', 'John Smith', '')`, which matches nothing in
the document, so it was never removed.

## And health redaction made things worse

It matched the label only, so it removed "diagnosis" and left "diabetes". The
word signalling sensitivity gone, the sensitive fact still there, and the
output looking redacted. The pattern now captures the condition.

## What is NOT removed is now stated

Party names are still kept, and that is a real trade rather than an oversight:
the rules reason about who owes what to whom, and redacting the parties
degrades the analysis. Doing it silently while claiming personal information is
removed is not defensible. Every review now reports what was removed AND what
was left in, and the pane shows it.

A document where nothing is detected is told that detection is pattern based
and to check it themselves. "Nothing found" is not "nothing there".

## Residency is determined, not assumed

The region a request enters does not decide where it is inferred. The model
identifier does:

    us.anthropic....       United States
    ca.anthropic....       Canada
    global.anthropic....   anywhere

The product used `us.anthropic.claude-sonnet-4-6`. Requests entered AWS at
ca-central-1 and inference ran in the United States.

`data_residency.py` classifies the configured model, and `discover_profiles()`
asks the account what it actually has rather than shipping an assumption that
was true on the day it was written. Availability changes — no Canada-locked
Anthropic profile existed on 9 August 2026, and AWS has since listed CA
cross-region inference for ca-central-1.

There are three states, not two. "We do not know" never collapses into the
reassuring answer: it is reported as unconfirmed and says to treat the text as
cross-border until confirmed.

`CHECK_CANADA_ROUTING.bat` answers it for your account in one double-click.

## Test gates

619 tests.
