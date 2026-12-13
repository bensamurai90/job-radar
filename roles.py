"""Job-title validation. A custom role is accepted only if it looks like a job title:

1. 2-60 characters, letters/digits and the punctuation job titles use (& + / . , ( ) # ' -), at most 6 words.
2. No blocked word (sexual, abusive or profane terms).
3. At least one recognised role word (Manager, Analyst, Engineer, Intern, ...) or a standard abbreviation
   (PM, SDE, QA, ...). This is what stops names of people and random phrases.

The same rules are sent to the browser (client_rules) so the page rejects bad input before searching,
and the server re-checks every search request.
"""
import re

MAX_LEN, MAX_WORDS = 60, 6
ALLOWED = re.compile(r"^[A-Za-z0-9 &+/.,()#'\u2019-]+$")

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
    "management", "sales", "marketing", "operations", "devops", "support", "master", "marketer", "quant",
    "cofounder",
    # abbreviations
    "pm", "apm", "tpm", "gpm", "sde", "swe", "sre", "qa", "ba", "bi", "hr", "hrbp", "vp", "svp", "avp", "ceo", "cto",
    "cfo", "coo", "cpo", "cmo", "cxo", "cio", "ciso", "ux", "ui", "ml", "mlops", "sdet", "dba", "gm", "bde", "bdm",
    "kam", "sdr", "bdr", "ae",
}

# Shown as type-ahead suggestions under "Add another job title". Every entry must pass validate_role
# (checked by the test suite). Grouped only for readability.
SUGGESTED_ROLES = [
    # Product & program
    "Associate Product Manager", "APM", "Product Manager", "PM", "Senior Product Manager", "Group Product Manager",
    "Principal Product Manager", "Technical Product Manager", "AI Product Manager", "Growth Product Manager",
    "Platform Product Manager", "Product Owner", "Product Analyst", "Product Associate", "Product Operations Manager",
    "Product Marketing Manager", "Director of Product", "Head of Product", "VP Product", "Chief Product Officer",
    "Program Manager", "Technical Program Manager", "Project Manager", "Scrum Master", "Founder's Office",
    "Chief of Staff", "Business Analyst", "Strategy Analyst", "Strategy Manager", "Business Operations Manager",
    # Engineering
    "Software Engineer", "SDE", "SDE 1", "SDE 2", "SDE 3", "Senior Software Engineer", "Staff Engineer",
    "Principal Engineer", "Engineering Manager", "Frontend Developer", "Backend Developer", "Full Stack Developer",
    "Mobile Developer", "Android Developer", "iOS Developer", "React Developer", "Java Developer", "Python Developer",
    "Node.js Developer", "DevOps Engineer", "Site Reliability Engineer", "SRE", "Cloud Engineer", "Platform Engineer",
    "Security Engineer", "Cybersecurity Analyst", "Network Engineer", "Embedded Engineer", "Firmware Engineer",
    "Game Developer", "Blockchain Developer", "Solutions Architect", "Software Architect", "Head of Engineering",
    "VP Engineering", "CTO",
    # Quality
    "QA Engineer", "QA", "Software Tester", "Tester", "Automation Test Engineer", "SDET", "Manual Tester",
    "Performance Test Engineer", "QA Lead",
    # Data & AI
    "Data Scientist", "Senior Data Scientist", "Data Analyst", "Senior Data Analyst", "Data Engineer",
    "Senior Data Engineer", "Lead Data Engineer", "Analytics Engineer", "Machine Learning Engineer", "ML Engineer",
    "AI Engineer", "Generative AI Engineer", "Prompt Engineer", "Applied Scientist", "Research Scientist",
    "NLP Engineer", "Computer Vision Engineer", "MLOps Engineer", "BI Analyst", "Business Intelligence Developer",
    "Data Architect", "Database Administrator", "Statistician", "Quantitative Analyst",
    # Design
    "Product Designer", "UX Designer", "UI Designer", "UI/UX Designer", "UX Researcher", "Visual Designer",
    "Interaction Designer", "Graphic Designer", "Motion Designer", "Design Lead",
    # Leadership & founders
    "CEO", "COO", "CFO", "CMO", "Founder", "Co-founder", "General Manager",
    # Business, sales & customer
    "Operations Manager", "Operations Executive", "Business Development Manager", "Business Development Executive",
    "Sales Executive", "Account Executive", "Account Manager", "Key Account Manager", "Inside Sales Representative",
    "Sales Engineer", "Solutions Engineer", "Pre-Sales Consultant", "Customer Success Manager",
    "Customer Support Executive", "Implementation Consultant", "Category Manager", "Supply Chain Manager",
    "Procurement Manager",
    # Marketing & content
    "Marketing Manager", "Digital Marketing Executive", "Performance Marketing Manager", "Growth Marketer",
    "Growth Manager", "Brand Manager", "SEO Specialist", "Social Media Manager", "Content Writer", "Copywriter",
    "Technical Writer",
    # People, finance, consulting & legal
    "HR Manager", "HR Business Partner", "HR Executive", "Talent Acquisition Specialist", "Recruiter",
    "Technical Recruiter", "Financial Analyst", "Finance Manager", "Chartered Accountant", "Accountant",
    "Investment Banking Analyst", "Investment Analyst", "Equity Research Analyst", "Venture Capital Associate",
    "Risk Analyst", "Compliance Officer", "Legal Counsel", "Management Consultant", "Strategy Consultant",
    "Associate Consultant", "Business Consultant",
    # IT
    "IT Support Engineer", "System Administrator",
    # Early career
    "Management Trainee", "Graduate Engineer Trainee", "Product Management Intern", "Software Engineering Intern",
    "Data Science Intern", "Business Analyst Intern",
]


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
