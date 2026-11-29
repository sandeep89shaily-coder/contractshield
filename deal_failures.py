# ══════════════════════════════════════════════════════════════
# DEAL FAILURES — WHAT ACTUALLY GOES WRONG
#
# A statute tells you what the law requires. It does not tell you
# which clause blew up someone's closing. This file holds the
# second kind of knowledge, in the shape that makes it buildable:
#
#   deal problem -> clause -> Ontario legal issue -> financial
#   consequence -> detection -> recommended action
#
# It is deliberately a DATA file, not prose, because it does three
# jobs at once:
#
#   1. It is the specification for new rules. Every entry marked
#      NOT_DETECTED is a rule waiting to be written, and the entry
#      already says what it must find and what it must say.
#   2. It is the backlog. Counting by status gives an honest
#      picture of coverage that no feature list can fake.
#   3. It is the explanation text. A finding that can say what this
#      costs in practice is worth more than one that cites a
#      section number.
#
# PROVENANCE MATTERS HERE MORE THAN ANYWHERE
#
# Every entry carries `confidence`. STATUTE means it follows from
# legislation and can be stated flatly. PRACTICE means it is drawn
# from how these deals are conducted and needs a practitioner's
# confirmation before the product asserts it. DRAFT means it is my
# reading and has not been checked by anyone.
#
# Nothing in here is legal advice, and nothing marked DRAFT should
# reach a customer-facing finding until a licensed reviewer has
# passed it.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

from dataclasses import dataclass

# Detection status — this is the backlog.
DETECTED = "DETECTED"           # a rule exists and fires
PARTIAL = "PARTIAL"             # detected in some forms only
NOT_DETECTED = "NOT_DETECTED"   # no rule yet
AI_ONLY = "AI_ONLY"             # only the model can judge it

# Confidence in the entry itself.
STATUTE = "STATUTE"             # follows from legislation
PRACTICE = "PRACTICE"           # how these deals actually run
DRAFT = "DRAFT"                 # unverified reading, needs review

SEV_CRITICAL = "CRITICAL"
SEV_HIGH = "HIGH"
SEV_MODERATE = "MODERATE"


@dataclass
class DealFailure:
    key: str
    family: str                 # aps | precon | lease | assignment | ...
    problem: str                # what goes wrong, in a sentence
    clause: str                 # where it lives in the document
    legal_issue: str            # the Ontario point
    consequence: str            # what it costs, in money or position
    detection: str = NOT_DETECTED
    rule: str = ""              # the rule that catches it, if any
    action: str = ""            # what the reviewer should do
    severity: str = SEV_HIGH
    confidence: str = DRAFT
    authority: str = ""

    def to_dict(self):
        return {k: getattr(self, k) for k in
                ("key", "family", "problem", "clause", "legal_issue",
                 "consequence", "detection", "rule", "action", "severity",
                 "confidence", "authority")}


# ══════════════════════════════════════════════════════════════
# RESIDENTIAL AGREEMENT OF PURCHASE AND SALE
# ══════════════════════════════════════════════════════════════
APS = [
    DealFailure(
        key="deposit_not_in_trust",
        family="aps",
        problem="The agreement names a deposit but never says who holds it "
                "or that it is held in trust.",
        clause="Deposit",
        legal_issue="A deposit received by a brokerage is trust money under "
                    "TRESA and O. Reg. 536/23 and must sit in the brokerage's "
                    "real estate trust account.",
        consequence="If the deal falls apart there is no identified party "
                    "accountable for the money, and recovery becomes a claim "
                    "rather than a request.",
        detection=DETECTED, rule="TRESA / O. Reg. 536/23 (deposit trust)",
        action="Name the deposit holder and state the trust terms.",
        severity=SEV_CRITICAL, confidence=STATUTE,
        authority="TRESA 2002 / O. Reg. 536/23"),

    DealFailure(
        key="deposit_holder_line_blank",
        family="aps",
        problem="The trust wording is present in the printed form but the "
                "line naming the holder is left blank.",
        clause="Deposit",
        legal_issue="The obligation attaches to nobody. The boilerplate still "
                    "says 'in trust', so a reader skimming for the phrase is "
                    "reassured by wording that has no subject.",
        consequence="Found on a real executed OREA Form 100. Nothing detected "
                    "it before, because the trust rule passed.",
        detection=DETECTED, rule="Deposit holder not named",
        action="Name the brokerage or solicitor holding the deposit.",
        severity=SEV_HIGH, confidence=STATUTE),

    DealFailure(
        key="deposit_delivery_missed",
        family="aps",
        problem="The deposit is not delivered within the time the agreement "
                "requires, commonly 24 hours of acceptance.",
        clause="Deposit",
        legal_issue="Late delivery is a breach. Whether it is fatal depends "
                    "on the wording, and on whether time is of the essence.",
        consequence="The seller may have a right to terminate at a moment "
                    "when the market has moved. This is a live risk on a "
                    "24-hour clause signed on a Friday.",
        detection=DETECTED, rule="Deposit delivery deadline",
        action="Confirm the deadline is workable before signing, and diarise "
               "it on acceptance.",
        severity=SEV_HIGH, confidence=PRACTICE),

    DealFailure(
        key="nominal_deposit",
        family="aps",
        problem="The deposit is nominal relative to the price — $1.00 on a "
                "$20,471.71 purchase, in the form we tested.",
        clause="Deposit",
        legal_issue="Not unlawful. But a deposit is the seller's practical "
                    "security and its forfeiture is the main deterrent "
                    "against a buyer walking.",
        consequence="A buyer with nothing at risk can abandon the deal at no "
                    "cost, leaving the seller to prove damages.",
        detection=DETECTED, rule="Nominal deposit",
        action="Where the deposit is under a normal proportion of the price, "
               "say so and ask whether it was deliberate.",
        severity=SEV_MODERATE, confidence=PRACTICE),

    DealFailure(
        key="requisition_after_completion",
        family="aps",
        problem="The requisition date falls on or after the completion date.",
        clause="Title Search",
        legal_issue="Requisitions must be raised in time for the seller to "
                    "answer them before closing.",
        consequence="No time to answer title objections. Either the buyer "
                    "waives real problems or the deal misses its date.",
        detection=DETECTED, rule="Requisition date after completion",
        action="Move the requisition date meaningfully before completion.",
        severity=SEV_CRITICAL, confidence=PRACTICE),

    DealFailure(
        key="requisition_too_close",
        family="aps",
        problem="The requisition date is technically before closing but "
                "leaves no working time — one day, in the form we tested.",
        clause="Title Search",
        legal_issue="Coherent on its face, useless in practice. A title "
                    "search, a requisition letter and an answer do not fit "
                    "into a day.",
        consequence="Title problems surface too late to be fixed, and the "
                    "buyer closes on a title they have not really examined.",
        detection=DETECTED, rule="Requisition period too short",
        action="Flag any requisition date within a short window of closing "
               "and state the practical minimum.",
        severity=SEV_HIGH, confidence=PRACTICE),

    DealFailure(
        key="incomplete_date_field",
        family="aps",
        problem="A date field is part-filled: the day written, the month or "
                "year left blank.",
        clause="Any dated provision",
        legal_issue="A date that cannot be calculated cannot be enforced, and "
                    "any period measured from it is undefined.",
        consequence="Found on a real executed form: 'the 27 day of ......, "
                    "20......'. The single most consequential defect in that "
                    "agreement, and invisible to both a date parser and a "
                    "blank checker.",
        detection=DETECTED, rule="Incomplete date field",
        action="Complete the field before signature.",
        severity=SEV_CRITICAL, confidence=PRACTICE),

    DealFailure(
        key="condition_no_waiver",
        family="aps",
        problem="A condition has no waiver or notice of fulfilment mechanism.",
        clause="Conditions",
        legal_issue="There is no way to remove the condition, so the "
                    "agreement cannot become firm.",
        consequence="The most litigated defect in residential agreements. "
                    "Neither party knows whether they are in a deal.",
        detection=DETECTED, rule="Condition without waiver mechanism",
        action="Add the standard waiver and notice provision, naming to whom "
               "and how notice is delivered.",
        severity=SEV_CRITICAL, confidence=PRACTICE),

    DealFailure(
        key="condition_notice_delivery_undefined",
        family="aps",
        problem="A waiver mechanism exists but the agreement does not say "
                "how notice is delivered or when it is deemed received.",
        clause="Conditions / Notices",
        legal_issue="A waiver delivered by a method the agreement does not "
                    "recognise may not count, and the deadline passes.",
        consequence="A buyer who waives on time by the wrong method loses "
                    "the deal and the argument.",
        detection=DETECTED, rule="Notice of waiver — delivery undefined",
        action="Confirm the notice clause names the permitted methods and the "
               "deemed-receipt rule, and that they match the waiver clause.",
        severity=SEV_HIGH, confidence=PRACTICE),

    DealFailure(
        key="financing_condition_lender_undefined",
        family="aps",
        problem="A financing condition does not say what counts as "
                "satisfactory financing — amount, rate, or lender.",
        clause="Conditions",
        legal_issue="A condition the buyer can satisfy at will, or escape at "
                    "will, depending on how it reads.",
        consequence="Disputes about whether the buyer tried hard enough to "
                    "obtain financing. Expensive and fact-heavy.",
        detection=AI_ONLY,
        action="State the amount and the type of financing that satisfies "
               "the condition.",
        severity=SEV_MODERATE, confidence=PRACTICE),

    DealFailure(
        key="hst_silent_or_ambiguous",
        family="aps",
        problem="The agreement is silent on HST, or the "
                "'included in / in addition to' election is not made.",
        clause="HST",
        legal_issue="On resale residential HST is usually not exigible, but "
                    "on new build, on bare land, and where the seller is an "
                    "HST registrant it can be.",
        consequence="A five-figure surprise on closing, argued between "
                    "parties who each assumed the other bore it.",
        detection=PARTIAL, rule="HST treatment (silent)",
        action="Make the election expressly, and where the property may be "
               "exigible, obtain the seller's certificate.",
        severity=SEV_HIGH, confidence=PRACTICE),

    DealFailure(
        key="residency_declaration_absent",
        family="aps",
        problem="No representation that the seller is not a non-resident.",
        clause="Residency",
        legal_issue="Income Tax Act s.116: a buyer purchasing from a "
                    "non-resident can be personally liable for the vendor's "
                    "tax unless a clearance certificate is delivered or funds "
                    "are withheld.",
        consequence="The buyer's own money, after closing, for someone else's "
                    "tax.",
        detection=DETECTED, rule="Income Tax Act s.116 (residency)",
        action="Add the declaration, with a holdback if it cannot be given.",
        severity=SEV_HIGH, confidence=STATUTE,
        authority="Income Tax Act (Canada) s.116"),

    DealFailure(
        key="legal_description_incomplete",
        family="aps",
        problem="The property is identified by municipal address only, or "
                "the legal description depends on a reference plan that does "
                "not yet exist.",
        clause="Real Property",
        legal_issue="A parcel that cannot be described cannot be conveyed, "
                    "and the Planning Act consent may turn on the exact "
                    "parcel.",
        consequence="Seen in the tested form: a road allowance with the "
                    "survey still to be created. Closing depends on a plan "
                    "nobody has registered yet.",
        detection=AI_ONLY,
        action="Where the description depends on an unregistered plan, make "
               "the agreement conditional on registration by a stated date.",
        severity=SEV_HIGH, confidence=PRACTICE),

    DealFailure(
        key="planning_act_consent",
        family="aps",
        problem="A part-lot conveyance with no Planning Act consent condition.",
        clause="Planning Act",
        legal_issue="A conveyance contravening the subdivision control "
                    "provisions does not create an interest in land.",
        consequence="The transfer does not work. This is the defect that "
                    "voids a closing rather than merely complicating it.",
        detection=DETECTED, rule="Planning Act s.50 (consent to sever)",
        action="Where the parcel is part of a lot, require consent as a "
               "condition and state who obtains it at whose expense.",
        severity=SEV_CRITICAL, confidence=STATUTE,
        authority="Planning Act s.50"),

    DealFailure(
        key="chattels_not_defined",
        family="aps",
        problem="Chattels included and fixtures excluded are blank or vague.",
        clause="Chattels / Fixtures",
        legal_issue="Whether an item is a fixture is a question of degree and "
                    "purpose of annexation, and the parties rarely agree "
                    "after the fact.",
        consequence="Arguments on the day of closing about appliances, "
                    "mirrors, and light fittings. Small money, large delay.",
        detection=PARTIAL,
        action="List them, and say expressly where there are none.",
        severity=SEV_MODERATE, confidence=PRACTICE),

    DealFailure(
        key="adjustments_uncapped",
        family="aps",
        problem="Adjustments are left to the standard clause with no cap.",
        clause="Adjustments",
        legal_issue="Realty taxes, fuel, utilities and local improvement "
                    "rates are apportioned on closing.",
        consequence="A buyer who budgeted the purchase price meets a larger "
                    "number on the statement of adjustments.",
        detection=PARTIAL,
        action="On new build especially, cap the aggregate.",
        severity=SEV_MODERATE, confidence=PRACTICE),

    DealFailure(
        key="irrevocable_expired_or_absent",
        family="aps",
        problem="No irrevocable date, or one that has already passed when "
                "the offer is presented.",
        clause="Irrevocability",
        legal_issue="Without one the offer may be revoked at any time before "
                    "acceptance; with an expired one there is nothing to "
                    "accept.",
        consequence="A seller signs an offer that is no longer open and "
                    "believes there is a deal.",
        detection=PARTIAL, rule="Irrevocable date (missing)",
        action="State the date and time, and check it against the day the "
               "offer is actually presented.",
        severity=SEV_HIGH, confidence=PRACTICE),

    DealFailure(
        key="schedule_contradicts_body",
        family="aps",
        problem="A schedule adds a term that contradicts the pre-printed "
                "body of the form.",
        clause="Schedules",
        legal_issue="The OREA form provides that an added provision "
                    "supersedes the pre-set portion to the extent of the "
                    "conflict — but only where the conflict is recognised.",
        consequence="Two clauses each look right on their own page. Nobody "
                    "reads them side by side until there is a dispute.",
        detection=DETECTED, rule="Schedules reviewed as a set",
        action="Review schedules against the body as one document.",
        severity=SEV_HIGH, confidence=PRACTICE),
]


# ══════════════════════════════════════════════════════════════
# PRE-CONSTRUCTION
# ══════════════════════════════════════════════════════════════
PRECON = [
    DealFailure(
        key="hst_rebate_assignment",
        family="precon",
        problem="The price assumes the buyer qualifies for the new housing "
                "rebate and assigns it, and the buyer will not occupy.",
        clause="HST",
        legal_issue="The rebate is available to a purchaser who occupies as a "
                    "principal residence, or to a landlord under the rental "
                    "rebate on different terms.",
        consequence="The most common unpleasant surprise in pre-construction: "
                    "a five-figure adjustment on closing for an investor who "
                    "was quoted an all-in price.",
        detection=DETECTED, rule="HST new housing rebate",
        action="State who bears the rebate amount if the buyer does not "
               "qualify, before the deposit is paid.",
        severity=SEV_HIGH, confidence=PRACTICE),

    DealFailure(
        key="uncapped_levies",
        family="precon",
        problem="Development charges, education levies, utility connections "
                "and enrolment fees are payable on closing with no cap.",
        clause="Adjustments",
        legal_issue="Open-ended by design. The builder passes through what "
                    "the municipality charges at the time.",
        consequence="Routinely adds five figures to a closing the buyer "
                    "budgeted for years earlier.",
        detection=DETECTED, rule="Uncapped closing adjustments and levies",
        action="Negotiate a stated maximum on each adjustment. This is the "
               "single most valuable thing to ask for at signing.",
        severity=SEV_HIGH, confidence=PRACTICE),

    DealFailure(
        key="cooling_off_missed",
        family="precon",
        problem="The ten-day rescission period passes without the buyer "
                "knowing it existed.",
        clause="Rescission",
        legal_issue="Condominium Act s.73: ten days from the later of "
                    "receiving the executed agreement or the disclosure "
                    "statement.",
        consequence="The most valuable right the buyer has, and it expires "
                    "quickly. After it, the buyer is committed for years.",
        detection=DETECTED, rule="Condominium Act s.73 (10-day rescission)",
        action="Record the right and the date it runs from, and diarise the "
               "deadline on delivery.",
        severity=SEV_CRITICAL, confidence=STATUTE,
        authority="Condominium Act, 1998 s.73"),

    DealFailure(
        key="occupancy_fee_misunderstood",
        family="precon",
        problem="Interim occupancy runs for months and the buyer believes "
                "the occupancy fee is a mortgage payment.",
        clause="Interim Occupancy",
        legal_issue="The fee covers interest on the unpaid balance, taxes "
                    "and common expenses. It buys no equity.",
        consequence="Months of payments that reduce nothing, on a unit the "
                    "buyer does not yet own.",
        detection=DETECTED, rule="Interim occupancy terms (condominium)",
        action="State the basis of the fee and the longest occupancy may run "
               "before registration.",
        severity=SEV_HIGH, confidence=PRACTICE),

    DealFailure(
        key="assignment_blocked_or_expensive",
        family="precon",
        problem="Assignment is prohibited, or permitted only at the builder's "
                "sole discretion with a substantial fee.",
        clause="Assignment",
        legal_issue="Contractual. But it decides whether an investor buyer "
                    "has any exit before closing.",
        consequence="A buyer whose circumstances change must complete or "
                    "default. On a unit bought years earlier this is the "
                    "difference between an inconvenience and a loss.",
        detection=DETECTED, rule="Assignment terms",
        action="Pin down consent standard and fee before signing.",
        severity=SEV_HIGH, confidence=PRACTICE),

    DealFailure(
        key="deposit_above_protection_limit",
        family="precon",
        problem="Deposits exceed the statutory protection limit with no "
                "excess deposit insurance stated.",
        clause="Deposit",
        legal_issue="Ontario New Home Warranties Plan Act protects deposits "
                    "to a limit; above it, a condominium purchase requires "
                    "excess deposit insurance or trust treatment.",
        consequence="If the project fails, recovery is limited to the "
                    "protected amount. The rest depends on the builder.",
        detection=DETECTED, rule="Deposit protection not stated",
        action="Confirm the protection in place and the amount exposed above "
               "the limit.",
        severity=SEV_CRITICAL, confidence=STATUTE,
        authority="ONHWP Act"),

    DealFailure(
        key="closing_delayed_repeatedly",
        family="precon",
        problem="Occupancy and closing are moved repeatedly under the "
                "addendum's extension mechanics.",
        clause="Critical Dates",
        legal_issue="The Tarion Addendum controls how and how often dates "
                    "may move, and what compensation follows.",
        consequence="Buyers carry financing commitments, rate holds and "
                    "rental arrangements against dates that keep moving.",
        detection=PARTIAL, rule="Statement of Critical Dates (missing)",
        action="Confirm the Statement of Critical Dates is completed, and "
               "calculate the outside date.",
        severity=SEV_HIGH, confidence=PRACTICE),

    DealFailure(
        key="spec_substitution_downgrade",
        family="precon",
        problem="Finishes and materials are substituted for cheaper items.",
        clause="Substitutions",
        legal_issue="Substitution rights are ordinary; unrestricted ones are "
                    "not.",
        consequence="The unit delivered is not the unit sold, and the buyer "
                    "has no recourse without an equal-or-better floor.",
        detection=DETECTED, rule="Unilateral change of materials or plans",
        action="Require equal or better quality and value, and consent for "
               "material changes.",
        severity=SEV_HIGH, confidence=PRACTICE),

    DealFailure(
        key="mortgage_approval_stale_at_closing",
        family="precon",
        problem="Financing approved at signing is no longer available years "
                "later at closing, on different rates and different rules.",
        clause="Financing",
        legal_issue="Contractual. Most builder agreements are not conditional "
                    "on financing at all.",
        consequence="The buyer must close without the funds, or default and "
                    "lose the deposit and face a claim for the shortfall on "
                    "resale.",
        detection=DETECTED, rule="Financing risk (agreement is unconditional)",
        action="Where the agreement is unconditional as to financing, say so "
               "prominently. It is the risk buyers understand least.",
        severity=SEV_CRITICAL, confidence=PRACTICE),
]


# ══════════════════════════════════════════════════════════════
# ASSIGNMENT
# ══════════════════════════════════════════════════════════════
ASSIGNMENT = [
    DealFailure(
        key="assignment_hst_on_profit",
        family="assignment",
        problem="HST on the assignment premium is not addressed.",
        clause="Consideration",
        legal_issue="An assignment of a new home purchase can attract HST on "
                    "the assignment amount, and the treatment differs "
                    "depending on the assignor's intention.",
        consequence="The assignor's profit is smaller than expected, or the "
                    "assignee pays more than the quoted price.",
        detection=NOT_DETECTED,
        action="State who bears HST on the assignment consideration.",
        severity=SEV_HIGH, confidence=DRAFT),

    DealFailure(
        key="assignment_builder_consent_missing",
        family="assignment",
        problem="The assignment proceeds without the builder's written "
                "consent, or before the fee is paid.",
        clause="Consent",
        legal_issue="Most builder agreements make consent a condition, and "
                    "purported assignment without it is ineffective.",
        consequence="The assignee has paid for nothing enforceable against "
                    "the builder.",
        detection=NOT_DETECTED,
        action="Make the assignment conditional on written consent.",
        severity=SEV_CRITICAL, confidence=PRACTICE),

    DealFailure(
        key="original_liability_survives",
        family="assignment",
        problem="The assignor remains liable to the builder after assignment.",
        clause="Release",
        legal_issue="Without an express release, assignment transfers "
                    "benefits but not obligations.",
        consequence="The assignor is exposed if the assignee fails to close, "
                    "on a unit they no longer have any interest in.",
        detection=NOT_DETECTED,
        action="Obtain a release from the builder, or price the residual "
               "risk.",
        severity=SEV_HIGH, confidence=PRACTICE),
]


ALL = APS + PRECON + ASSIGNMENT

FAMILIES = ("aps", "precon", "assignment")


def by_status(status: str) -> list:
    return [f for f in ALL if f.detection == status]


def by_family(family: str) -> list:
    return [f for f in ALL if f.family == family]


def find(key: str):
    for f in ALL:
        if f.key == key:
            return f
    return None


def backlog() -> list:
    """Entries with no rule yet, worst first. This is the build queue."""
    order = {SEV_CRITICAL: 0, SEV_HIGH: 1, SEV_MODERATE: 2}
    pending = [f for f in ALL if f.detection in (NOT_DETECTED, PARTIAL)]
    return sorted(pending, key=lambda f: (order.get(f.severity, 3), f.family))


def coverage() -> dict:
    """Honest coverage, by count. A feature list can be written to
    flatter; this cannot."""
    out = {"total": len(ALL)}
    for status in (DETECTED, PARTIAL, NOT_DETECTED, AI_ONLY):
        out[status.lower()] = len([f for f in ALL if f.detection == status])
    out["needs_review"] = len([f for f in ALL if f.confidence == DRAFT])
    return out


def explanation_for(rule_name: str) -> str:
    """The 'what this costs in practice' line for a finding.

    A finding that cites a section number tells a reviewer what the
    law says. This tells them why it matters, which is the part they
    repeat to their client.
    """
    for f in ALL:
        if f.rule and f.rule == rule_name:
            return f.consequence
    return ""
