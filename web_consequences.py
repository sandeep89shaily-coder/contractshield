"""Only surface practice scenarios tied to an actual recovered rule finding."""
from deal_failures import ALL, DETECTED, PRACTICE, STATUTE

def consequence_scenarios(result):
    rows=[]
    for finding in result.get("rule_findings",[]):
        issue=finding.get("issue","")
        authority=finding.get("authority","")
        for failure in ALL:
            if failure.detection!=DETECTED or failure.confidence not in (PRACTICE,STATUTE):
                continue
            if not failure.rule or failure.rule not in (issue,authority):
                continue
            rows.append(dict(issue=issue,scenario=failure.consequence,
                             action=failure.action,source_key=failure.key,
                             note="Recovered conditional scenario; not independently validated or a quantified loss. Confirm applicability with a qualified reviewer."))
    return rows
