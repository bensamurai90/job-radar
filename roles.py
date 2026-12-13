"""Job-title validation. A custom role is accepted only if it looks like a job title:

1. 2-60 characters, letters/digits and the punctuation job titles use (& + / . , ( ) # -), at most 6 words.
2. No blocked word (sexual, abusive or profane terms).
3. At least one recognised role word (Manager, Analyst, Engineer, Intern, ...) or a standard abbreviation
   (PM, SDE, QA, ...). This is what stops names of people and random phrases.

The same rules are sent to the browser (client_rules) so the page rejects bad input before searching,
and the server re-checks every search request.
"""
import re

MAX_LEN, MAX_WORDS = 60, 6
ALLOWED = re.compile(r"^[A-Za-z0-9 &+/.,()#-]+$")

ROLE_WORDS = {
    # core role nouns
    "manager", "analyst", "engineer", "developer", "designer", "associate", "lead", "leader", "head", "director",
    "intern", "trainee", "apprentice", "consultant", "specialist", "executive", "officer", "owner", "architect",
    "scientist", "researcher", "administrator", "admin", "coordinator", "strategist", "programmer", "tester",
    "accountant", "auditor", "advisor", "adviser", "recruiter", "writer", "editor", "marketer", "representative",
    "partner", "president", "founder", "technician", "operator", "supervisor", "controller", "planner",
    "assistant", "secretary", "receptionist", "clerk", "banker", "economist", "statistician", "actuary",
    "underwriter", "agent", "broker", "buyer", "merchandiser", "copywriter", "illustrator", "animator",
    "photographer", "videographer", "producer", "journalist", "reporter", "teacher", "tutor", "trainer",
    "instructor", "lecturer", "professor", "coach", "mentor", "nurse", "doctor", "physician", "pharmacist",
    "therapist", "psychologist", "counsellor", "counselor", "lawyer", "counsel", "paralegal", "chef", "cook",
    "driver", "mechanic", "electrician", "plumber", "technologist", "investigator", "generalist", "evangelist",
    "advocate", "fellow", "graduate", "fresher", "principal", "staff", "worker", "member", "steward", "expert",
    "manager", "management", "sales", "marketing", "operations", "devops", "support",
    # abbreviations
    "pm", "apm", "tpm", "gpm", "sde", "swe", "sre", "qa", "ba", "bi", "hr", "hrbp", "vp", "svp", "avp", "ceo", "cto",
    "cfo", "coo", "cpo", "cmo", "ux", "ui", "ml",
}

BLOCKED_WORDS = {
    "sex", "sexy", "sexual", "porn", "porno", "pornstar", "nude", "nudes", "naked", "xxx", "nsfw", "escort",
    "hooker", "prostitute", "stripper", "erotic", "fetish", "onlyfans", "camgirl", "addict", "slut", "whore",
    "fuck", "fucker", "fucking", "shit", "bitch", "bastard", "cunt", "dick", "cock", "pussy", "boobs", "tits",
    "rape", "rapist", "pedo", "pedophile", "nazi",
}


def _words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def _singular(w):
    return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w


def validate_role(role):
    """Returns (cleaned_role, None) if acceptable, or (None, reason) if not."""
    role = re.sub(r"\s+", " ", (role or "")).strip()
    if len(role) < 2:
        return None, "Job title is too short."
    if len(role) > MAX_LEN:
        return None, f"Keep job titles under {MAX_LEN} characters."
    if not ALLOWED.match(role):
        return None, "Use letters, numbers and normal job-title punctuation only."
    words = _words(role)
    if len(role.split()) > MAX_WORDS:
        return None, f"Keep job titles to {MAX_WORDS} words or fewer."
    if any(w in BLOCKED_WORDS or _singular(w) in BLOCKED_WORDS for w in words):
        return None, "That isn't a job title we can search for."
    if not any(w in ROLE_WORDS or _singular(w) in ROLE_WORDS for w in words):
        return None, ("That doesn't look like a job title. Include a role word such as Manager, Analyst, "
                      "Engineer, Designer, Associate or Intern.")
    return role, None


def client_rules():
    return {"maxLen": MAX_LEN, "maxWords": MAX_WORDS, "allowed": ALLOWED.pattern,
            "roleWords": sorted(ROLE_WORDS), "blocked": sorted(BLOCKED_WORDS)}
