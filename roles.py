"""Job-title allowlist. Searches accept ONLY the job titles in ALLOWED_ROLES.

Matching ignores letter case, spacing and punctuation, so "sde 2", "Full-stack developer" and
"founders office" match "SDE 2", "Full Stack Developer" and "Founder's Office". A match is replaced by
the canonical title from the list. Anything else is rejected with up to 3 "did you mean" titles.
The same list is sent to the page (client_rules) and /api/search re-checks every request.
"""
import re

ALLOWED_ROLES = [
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


def _norm(text):
    text = (text or "").lower().replace("\u2019", "").replace("'", "")
    text = re.sub(r"(?<=[a-z])(?=[0-9])|(?<=[0-9])(?=[a-z])", " ", text)   # "sde2" == "sde 2"
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


_BY_KEY = {_norm(r): r for r in ALLOWED_ROLES}


def closest(role, n=3):
    """Allowed titles sharing the most words with `role` (used for 'did you mean')."""
    words = set(_norm(role).split())
    if not words:
        return []
    scored = sorted(((len(words & set(k.split())), -len(k), r) for k, r in _BY_KEY.items()), reverse=True)
    return [r for score, _, r in scored if score > 0][:n]


def validate_role(role):
    """Returns (canonical_title, None) if the title is on the list, or (None, reason) if not."""
    role = re.sub(r"\s+", " ", (role or "")).strip()
    if not role:
        return None, "Enter a job title."
    match = _BY_KEY.get(_norm(role))
    if match:
        return match, None
    hints = closest(role)
    tip = f" Did you mean: {', '.join(hints)}?" if hints else " Try titles like Product Manager, SDE or Data Scientist."
    return None, "That job title isn't on the supported list." + tip


def client_rules():
    return {"roles": ALLOWED_ROLES}
