# ══════════════════════════════════════════════════════════════
# REMAINING CONTRACT FAMILIES — CLAUSE CHECKLISTS
#
# Covers the families that generate real review demand in Canada
# but have little non-waivable law to encode: commercial services,
# equity, technology, distribution, franchise, lending and business
# purchase. For these the deterministic layer has almost nothing to
# say, and pretending otherwise would be worse than silence — so
# what they get is a checklist written for the document type plus
# the AI review, and the coverage report says exactly that.
#
# A checklist here lists what SHOULD be in that document. It is not
# a generic list of contract clauses, because a list written for
# something else is what made an agreement of purchase and sale get
# asked for an indemnity clause.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import contract_profiles
import rules_engine


def _profile(clauses_labels_keywords):
    clauses = list(clauses_labels_keywords)
    labels = {k: v[0] for k, v in clauses_labels_keywords.items()}
    keywords = {k: v[1] for k, v in clauses_labels_keywords.items()}
    return {"clauses": clauses, "labels": labels, "keywords": keywords}


# ── Master services / consulting / service agreements ────────
SERVICES = {
    "scope_services":    ("Scope of Services / Statement of Work",
                          ["statement of work", "scope of services",
                           "the services", "deliverables"]),
    "fees_payment":      ("Fees & Payment Terms",
                          ["fees", "invoice", "payment terms", "net 30"]),
    "term_renewal":      ("Term & Renewal",
                          ["term of this agreement", "renew", "initial term"]),
    "termination":       ("Termination Rights",
                          ["terminate", "termination for convenience",
                           "for cause"]),
    "ip_ownership":      ("IP Ownership & Licence",
                          ["intellectual property", "work product",
                           "deliverables shall", "licence", "license"]),
    "confidentiality":   ("Confidentiality",
                          ["confidential"]),
    "limitation":        ("Limitation of Liability",
                          ["limitation of liability", "aggregate liability",
                           "shall not exceed", "consequential damages"]),
    "indemnity":         ("Indemnity",
                          ["indemnif", "hold harmless"]),
    "insurance":         ("Insurance",
                          ["insurance", "certificate of insurance"]),
    "warranties":        ("Warranties & Service Levels",
                          ["warrant", "service level", "sla"]),
    "data_protection":   ("Data Protection & Privacy",
                          ["personal information", "privacy", "pipeda",
                           "data protection"]),
    "subcontracting":    ("Subcontracting & Assignment",
                          ["subcontract", "assign"]),
    "dispute":           ("Dispute Resolution & Governing Law",
                          ["governed by the laws", "governing law", "arbitration",
                           "dispute resolution", "courts of"]),
    "force_majeure":     ("Force Majeure",
                          ["force majeure", "beyond the reasonable control"]),
}

# ── Shareholder / partnership agreements ─────────────────────
EQUITY = {
    "capital":           ("Capital Contributions",
                          ["capital contribution", "subscription",
                           "shares issued"]),
    "ownership_split":   ("Ownership & Profit Allocation",
                          ["percentage interest", "profit", "distribution",
                           "shareholding"]),
    "governance":        ("Governance & Board Composition",
                          ["board of directors", "quorum", "voting",
                           "management committee"]),
    "reserved_matters":  ("Reserved Matters / Supermajority",
                          ["unanimous", "special resolution",
                           "reserved matters", "supermajority"]),
    "transfer_restrict": ("Share Transfer Restrictions & ROFR",
                          ["right of first refusal", "transfer of shares",
                           "pre-emptive"]),
    "shotgun":           ("Shotgun / Buy-Sell Mechanism",
                          ["shotgun", "buy-sell", "compulsory purchase"]),
    "drag_tag":          ("Drag-Along & Tag-Along",
                          ["drag-along", "tag-along", "piggyback"]),
    "valuation":         ("Valuation Method",
                          ["fair market value", "valuation", "appraiser"]),
    "exit_death":        ("Death, Disability & Departure",
                          ["death", "disability", "insurance funded",
                           "departing shareholder"]),
    "deadlock":          ("Deadlock Resolution",
                          ["deadlock", "impasse", "casting vote"]),
    "non_compete_equity": ("Restrictive Covenants (owners)",
                           ["non-compete", "shall not compete",
                            "non-solicitation"]),
    "dividend_policy":   ("Dividend / Distribution Policy",
                          ["dividend", "distribution policy",
                           "retained earnings"]),
    "dispute":           ("Dispute Resolution & Governing Law",
                          ["governed by the laws", "governing law", "arbitration"]),
}

# ── SaaS / software / licensing ──────────────────────────────
TECH = {
    "licence_grant":     ("Licence Grant & Restrictions",
                          ["grants", "licence", "license", "right to use"]),
    "fees_payment":      ("Fees, Renewal Pricing & Payment",
                          ["fees", "subscription", "invoice", "renewal price"]),
    "service_levels":    ("Service Levels & Credits",
                          ["service level", "uptime", "sla", "service credit"]),
    "support":           ("Support & Maintenance",
                          ["support", "maintenance", "response time"]),
    "data_ownership":    ("Customer Data Ownership",
                          ["customer data", "your data", "owns all right"]),
    "data_protection":   ("Privacy, PIPEDA & Data Location",
                          ["personal information", "pipeda", "privacy",
                           "data residency", "stored in canada"]),
    "security":          ("Security Obligations & Breach Notification",
                          ["security", "encryption", "breach notification",
                           "soc 2"]),
    "ip_ownership":      ("IP Ownership & Feedback",
                          ["intellectual property", "retains all right",
                           "feedback"]),
    "limitation":        ("Limitation of Liability",
                          ["limitation of liability", "aggregate liability",
                           "shall not exceed"]),
    "indemnity_ip":      ("IP Infringement Indemnity",
                          ["indemnif", "infringement"]),
    "term_termination":  ("Term, Auto-Renewal & Termination",
                          ["term", "automatically renew", "terminate"]),
    "data_return":       ("Data Export & Deletion on Exit",
                          ["export", "return of data", "deletion",
                           "transition assistance"]),
    "suspension":        ("Suspension Rights",
                          ["suspend", "suspension"]),
    "dispute":           ("Governing Law & Dispute Resolution",
                          ["governed by the laws", "governing law", "arbitration"]),
}

# ── Distribution / supply / vendor ───────────────────────────
SUPPLY = {
    "products_scope":    ("Products & Territory",
                          ["products", "territory", "exclusive",
                           "non-exclusive"]),
    "pricing":           ("Pricing & Price Changes",
                          ["price", "price list", "price increase"]),
    "minimum_purchase":  ("Minimum Purchase Commitments",
                          ["minimum purchase", "minimum order",
                           "annual volume"]),
    "delivery_risk":     ("Delivery, Title & Risk of Loss",
                          ["delivery", "risk of loss", "fob", "incoterms",
                           "title passes"]),
    "payment_terms":     ("Payment Terms & Credit",
                          ["payment terms", "net 30", "credit limit"]),
    "warranties":        ("Product Warranties & Recall",
                          ["warrant", "recall", "defective"]),
    "ip_trademark":      ("Trademark & Branding Use",
                          ["trademark", "trade-mark", "branding", "logo"]),
    "term_termination":  ("Term & Termination Notice",
                          ["term of this agreement", "terminate",
                           "notice of termination"]),
    "post_termination":  ("Post-Termination Inventory & Sell-Off",
                          ["sell-off", "remaining inventory", "repurchase"]),
    "limitation":        ("Limitation of Liability",
                          ["limitation of liability", "shall not exceed"]),
    "compliance":        ("Regulatory & Import Compliance",
                          ["compliance with", "customs", "import",
                           "cfia", "health canada"]),
    "dispute":           ("Governing Law & Dispute Resolution",
                          ["governed by the laws", "governing law", "arbitration"]),
}

# ── Franchise ────────────────────────────────────────────────
FRANCHISE = {
    "disclosure_document": ("Franchise Disclosure Document (Arthur Wishart Act)",
                            ["disclosure document", "wishart",
                             "franchise disclosure"]),
    "franchise_fee":     ("Initial Franchise Fee",
                          ["franchise fee", "initial fee"]),
    "royalties":         ("Royalties & Advertising Fund",
                          ["royalty", "advertising fund", "marketing fund",
                           "percentage of gross"]),
    "territory":         ("Territory & Exclusivity",
                          ["territory", "protected area", "exclusive"]),
    "term_renewal":      ("Term & Renewal Conditions",
                          ["initial term", "renewal term", "right to renew"]),
    "training_support":  ("Training & Ongoing Support",
                          ["training", "support", "operations manual"]),
    "supply_obligations": ("Required Suppliers & Purchase Obligations",
                           ["approved supplier", "designated supplier",
                            "purchase from"]),
    "standards":         ("Brand Standards & Inspection",
                          ["standards", "inspection", "audit",
                           "operations manual"]),
    "transfer":          ("Transfer & Sale of the Franchise",
                          ["transfer", "assign", "right of first refusal"]),
    "termination_rights": ("Termination & Default",
                           ["terminate", "default", "cure period"]),
    "post_term_covenants": ("Post-Termination Covenants",
                            ["non-compete", "shall not compete",
                             "de-identif"]),
    "personal_guarantee": ("Personal Guarantee",
                           ["personal guarantee", "guarantor"]),
    "dispute":           ("Dispute Resolution & Governing Law",
                          ["governed by the laws", "governing law", "arbitration",
                           "mediation"]),
}

# ── Loan / financing / guarantee ─────────────────────────────
LENDING = {
    "principal_rate":    ("Principal Amount & Interest Rate",
                          ["principal", "interest rate", "per annum"]),
    "apr_disclosure":    ("Cost of Borrowing Disclosure",
                          ["annual percentage rate", "apr",
                           "cost of borrowing", "total interest"]),
    "repayment":         ("Repayment Schedule",
                          ["repayment", "instalment", "monthly payment",
                           "amortization"]),
    "prepayment":        ("Prepayment Rights & Penalties",
                          ["prepay", "prepayment", "early repayment"]),
    "default_events":    ("Events of Default",
                          ["event of default", "default"]),
    "acceleration":      ("Acceleration & Demand",
                          ["accelerat", "immediately due and payable",
                           "on demand"]),
    "security":          ("Security & Collateral",
                          ["security interest", "collateral", "gsa",
                           "mortgage", "charge"]),
    "guarantee":         ("Guarantee & Guarantor Obligations",
                          ["guarantee", "guarantor", "surety"]),
    "covenants":         ("Financial & Operating Covenants",
                          ["covenant", "financial statements",
                           "debt service coverage"]),
    "fees_charges":      ("Fees, Charges & Default Interest",
                          ["fee", "charge", "default interest",
                           "administration fee"]),
    "governing_law":     ("Governing Law",
                          ["governed by the laws", "governing law"]),
}

# ── Business purchase: asset and share ───────────────────────
BUSINESS_PURCHASE = {
    "purchased_assets":  ("Purchased Assets / Shares & Excluded Items",
                          ["purchased assets", "excluded assets",
                           "the shares", "issued and outstanding"]),
    "purchase_price":    ("Purchase Price & Allocation",
                          ["purchase price", "allocation", "consideration"]),
    "payment_structure": ("Payment Structure, Holdback & Earn-Out",
                          ["holdback", "earn-out", "earnout", "promissory note",
                           "vendor take-back"]),
    "working_capital":   ("Working Capital Adjustment",
                          ["working capital", "adjustment", "closing balance"]),
    "reps_warranties":   ("Representations & Warranties",
                          ["represents and warrants", "representations and "
                           "warranties"]),
    "survival_limits":   ("Survival Periods & Liability Caps",
                          ["survive", "survival", "cap on liability",
                           "de minimis", "basket"]),
    "indemnification":   ("Indemnification",
                          ["indemnif", "hold harmless"]),
    "conditions_closing": ("Conditions of Closing",
                           ["conditions of closing", "condition precedent",
                            "closing conditions"]),
    "employees":         ("Employee Transfer & ESA Continuity",
                          ["employees", "employment standards",
                           "continuity of employment", "successor employer"]),
    "tax_matters":       ("Tax Matters & Elections",
                          ["tax", "section 85", "s.22 election",
                           "gst/hst election"]),
    "non_compete_sale":  ("Vendor Non-Compete & Non-Solicit",
                          ["non-compete", "shall not compete",
                           "non-solicitation"]),
    "bulk_sales":        ("Creditor & Bulk Sales Considerations",
                          ["creditor", "bulk sales", "notice to creditors"]),
    "transition":        ("Transition Assistance",
                          ["transition", "consulting period",
                           "training period"]),
    "dispute":           ("Dispute Resolution & Governing Law",
                          ["governed by the laws", "governing law", "arbitration"]),
}

# ── Consumer / home renovation ───────────────────────────────
CONSUMER = {
    "supplier_details":  ("Supplier Name, Address & Contact",
                          ["business address", "telephone", "contact"]),
    "work_description":  ("Description of Goods or Services",
                          ["scope of work", "description of", "the work"]),
    "total_price":       ("Itemised Price & Total Amount Payable",
                          ["total price", "total cost", "contract price"]),
    "payment_schedule":  ("Payment Schedule & Deposit",
                          ["deposit", "payment schedule", "instalment",
                           "progress payment"]),
    "start_completion":  ("Start & Completion Dates",
                          ["commence", "completion date", "start date",
                           "substantially complete"]),
    "cancellation":      ("Cancellation Rights & Procedure",
                          ["cancel", "cooling-off", "rescind",
                           "notice of cancellation"]),
    "change_orders":     ("Change Orders in Writing",
                          ["change order", "extras", "additional work"]),
    "permits":           ("Permits & Inspections",
                          ["permit", "building permit", "inspection"]),
    "holdback":          ("Construction Act Holdback",
                          ["holdback", "lien", "construction act"]),
    "insurance_wsib":    ("Insurance & WSIB Coverage",
                          ["insurance", "wsib", "liability insurance",
                           "clearance certificate"]),
    "warranty_work":     ("Workmanship Warranty",
                          ["warrant", "guarantee the work", "deficienc"]),
    "cleanup_disposal":  ("Site Cleanup & Disposal",
                          ["clean", "debris", "disposal", "remove all"]),
    "dispute":           ("Dispute Resolution",
                          ["dispute", "mediation", "arbitration"]),
}


PROFILES = {
    "Master Services Agreement":       _profile(SERVICES),
    "Consulting Agreement":            _profile(SERVICES),
    "Service Agreement":               _profile(SERVICES),
    "Shareholder Agreement":           _profile(EQUITY),
    "Partnership Agreement":           _profile(EQUITY),
    "SaaS Agreement":                  _profile(TECH),
    "Software License Agreement":      _profile(TECH),
    "Distribution Agreement":          _profile(SUPPLY),
    "Supply Agreement":                _profile(SUPPLY),
    "Franchise Agreement":             _profile(FRANCHISE),
    "Loan Agreement":                  _profile(LENDING),
    "Guarantee":                       _profile(LENDING),
    "Asset Purchase Agreement":        _profile(BUSINESS_PURCHASE),
    "Share Purchase Agreement":        _profile(BUSINESS_PURCHASE),
    "Consumer Agreement":              _profile(CONSUMER),
    "Home Renovation Contract":        _profile(CONSUMER),
}


def register():
    rules_engine.CONTRACT_TYPE_PROFILES.update(PROFILES)
    contract_profiles.PROFILES.update(PROFILES)
    return sorted(PROFILES)


register()
