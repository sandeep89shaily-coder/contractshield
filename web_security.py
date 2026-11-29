"""Restricted preview transport guard, not an anonymity guarantee."""
import json
from pipeda_compliance import detect_personal_information

def screen_payload(system,user):
    if not isinstance(system,str) or not isinstance(user,str) or len(system)>100000 or len(user)>400000:
        raise ValueError("AI payload exceeds preview limits.")
    # Scan decoded strings individually, including role and model-generated
    # material reintroduced by the critique/repair pathways.
    def walk(value):
        if isinstance(value,str):
            for start in range(0,len(value) or 1,190000):
                if detect_personal_information(value[max(0,start-2000):start+192000]):
                    raise ValueError("Potential personal information detected in AI payload.")
        elif isinstance(value,list):
            for item in value:
                walk(item)
        elif isinstance(value,dict):
            for key,item in value.items():
                walk(key)
                walk(item)
    walk(system)
    try:
        decoded=json.loads(user)
    except (ValueError,TypeError):
        decoded=user
    walk(decoded)

def guarded_caller(caller):
    def send(system,user,budget):
        screen_payload(system,user)
        return caller(system,user,budget)
    return send
