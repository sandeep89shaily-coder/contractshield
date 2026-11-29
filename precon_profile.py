# Pre-construction clause checklist, appended to contract_profiles.
# Kept in its own file so the resale and pre-construction lists stay
# visibly separate; mixing them is how a builder agreement ends up
# being asked for a requisition date it will never have.
from __future__ import annotations

import contract_profiles
import rules_engine

PRECON_CLAUSES = [
    "purchase_price", "deposit_schedule", "deposit_protection",
    "tarion_addendum", "critical_dates", "occupancy", "hst_rebate",
    "adjustments_cap", "assignment", "finishes_specifications",
    "changes_substitutions", "warranty", "cooling_off",
    "disclosure_statement", "mortgage_condition", "notices",
]

PRECON_LABELS = {
    "purchase_price":          "Purchase Price",
    "deposit_schedule":        "Deposit Schedule (staged payments)",
    "deposit_protection":      "Deposit Protection (ONHWP / excess insurance)",
    "tarion_addendum":         "Tarion Addendum & Precedence",
    "critical_dates":          "Statement of Critical Dates",
    "occupancy":               "Interim Occupancy & Occupancy Fee",
    "hst_rebate":              "HST & New Housing Rebate Assignment",
    "adjustments_cap":         "Cap on Closing Adjustments & Levies",
    "assignment":              "Assignment Rights, Consent & Fee",
    "finishes_specifications": "Finishes & Specifications Schedule",
    "changes_substitutions":   "Builder's Change & Substitution Rights",
    "warranty":                "Tarion Warranty Coverage",
    "cooling_off":             "Rescission Period (condominium, s.73)",
    "disclosure_statement":    "Disclosure Statement (condominium)",
    "mortgage_condition":      "Financing / Mortgage Approval",
    "notices":                 "Notices & Delivery Method",
}

PRECON_KEYWORDS = {
    "purchase_price":          ["purchase price", "the price of"],
    "deposit_schedule":        ["deposit", "on signing", "days of signing",
                                "further deposit", "second deposit"],
    "deposit_protection":      ["deposit protection", "excess deposit",
                                "held in trust", "deposit insurance",
                                "new home warranties"],
    "tarion_addendum":         ["tarion addendum", "addendum", "tarion"],
    "critical_dates":          ["critical dates", "firm occupancy",
                                "outside occupancy", "tentative occupancy"],
    "occupancy":               ["interim occupancy", "occupancy fee",
                                "occupancy date"],
    "hst_rebate":              ["hst", "new housing rebate", "rebate"],
    # The keyword is the CAP, not the charge. Matching on "development
    # charge" marked the clause present on an agreement that levies
    # uncapped charges, which is the opposite of what it checks for.
    "adjustments_cap":         ["capped at", "shall not exceed",
                                "maximum of $", "cap on adjustments",
                                "aggregate of all adjustments"],
    "assignment":              ["assignment", "assign"],
    "finishes_specifications": ["schedule of finishes", "specifications",
                                "features and finishes"],
    "changes_substitutions":   ["substitute", "substitution", "change the plans",
                                "alter the"],
    "warranty":                ["warranty", "tarion", "new home warranty"],
    "cooling_off":             ["rescind", "rescission", "ten day", "10 day",
                                "cooling-off"],
    "disclosure_statement":    ["disclosure statement", "budget statement",
                                "proposed declaration"],
    "mortgage_condition":      ["mortgage", "financing", "approval"],
    "notices":                 ["notice", "delivered", "deemed received"],
}

PROFILE = {
    "Pre-Construction Purchase Agreement": {
        "clauses": PRECON_CLAUSES,
        "labels": PRECON_LABELS,
        "keywords": PRECON_KEYWORDS,
    },
}


def register():
    rules_engine.CONTRACT_TYPE_PROFILES.update(PROFILE)
    contract_profiles.PROFILES.update(PROFILE)
    return sorted(PROFILE)


register()
