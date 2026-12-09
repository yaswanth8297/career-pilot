"""Seeded job listings and fairness-guaranteed skill-based ranking engine."""

from __future__ import annotations

from copy import deepcopy
import re
from typing import Dict, List, Optional

from careerpilot.data.role_templates import ROLE_TEMPLATES, resolve_role_key


DEMO_JOBS: List[Dict] = [
    {
        "id": "job-01",
        "title": "Junior Frontend Developer (React)",
        "company": "ZetaScale Tech",
        "location": "Bengaluru (Hybrid)",
        "isRemote": False,
        "jobType": "Fresher",
        "matchPercent": 92,
        "whyItMatches": "Strong match with React, JavaScript, and HTML/CSS portfolio projects.",
        "matchedSkills": ["React", "JavaScript", "HTML/CSS", "Git"],
        "missingSkills": ["Tailwind CSS", "TypeScript"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://careers.zetascale.example.com/apply/frontend-fresher",
        "postedDate": "2 days ago",
        "salaryRange": "₹4.5 - ₹6.5 LPA",
    },
    {
        "id": "job-02",
        "title": "Web Development Intern",
        "company": "NextWave Cloud Solutions",
        "location": "Remote",
        "isRemote": True,
        "jobType": "Internship",
        "matchPercent": 88,
        "whyItMatches": "Accepts 2nd/3rd year students. Practical React & API knowledge required.",
        "matchedSkills": ["JavaScript", "HTML/CSS", "REST APIs"],
        "missingSkills": ["Next.js"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://nextwave.example.com/internships/web-2026",
        "postedDate": "1 day ago",
        "salaryRange": "₹18,000 - ₹25,000/month",
    },
    {
        "id": "job-03",
        "title": "Software Engineer Trainee",
        "company": "Apex Global Consulting",
        "location": "Hyderabad",
        "isRemote": False,
        "jobType": "Fresher",
        "matchPercent": 84,
        "whyItMatches": "Focuses on computer science fundamentals and basic web programming.",
        "matchedSkills": ["JavaScript", "SQL", "Git"],
        "missingSkills": ["Docker"],
        "minCgpaRequired": 8.5,
        "hasCgpaFilter": True,
        "isScamSuspicious": False,
        "applyUrl": "https://apexconsulting.example.com/careers/trainee",
        "postedDate": "3 days ago",
        "salaryRange": "₹5.0 - ₹7.0 LPA",
    },
    {
        "id": "job-04",
        "title": "Associate Data Analyst",
        "company": "FinMetrics Analytics",
        "location": "Pune / Remote",
        "isRemote": True,
        "jobType": "Fresher",
        "matchPercent": 94,
        "whyItMatches": "Perfect fit for SQL, Excel pivot tables, and dashboard reporting.",
        "matchedSkills": ["SQL", "Excel", "PowerBI"],
        "missingSkills": ["Python (Pandas)"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://finmetrics.example.com/jobs/associate-data-analyst",
        "postedDate": "Just now",
        "salaryRange": "₹4.0 - ₹6.0 LPA",
    },
    {
        "id": "job-05",
        "title": "Business Intelligence Intern",
        "company": "CartPulse E-Commerce",
        "location": "Gurugram",
        "isRemote": False,
        "jobType": "Internship",
        "matchPercent": 89,
        "whyItMatches": "Hands-on role building sales dashboards and data cleaning pipelines.",
        "matchedSkills": ["Excel", "SQL"],
        "missingSkills": ["Tableau"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://cartpulse.example.com/interns/bi-analyst",
        "postedDate": "4 days ago",
        "salaryRange": "₹20,000/month",
    },
    {
        "id": "job-06",
        "title": "Backend Engineer (Python / Flask / FastAPI)",
        "company": "HyperLogic Systems",
        "location": "Bengaluru",
        "isRemote": False,
        "jobType": "Fresher",
        "matchPercent": 91,
        "whyItMatches": "Core Python REST API development and relational database management.",
        "matchedSkills": ["Python", "SQL", "Flask", "FastAPI"],
        "missingSkills": ["PostgreSQL", "Docker"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://hyperlogic.example.com/apply/py-eng",
        "postedDate": "2 days ago",
        "salaryRange": "₹5.5 - ₹8.0 LPA",
    },
    {
        "id": "job-07",
        "title": "Python Automation Intern",
        "company": "DataSprint Labs",
        "location": "Remote",
        "isRemote": True,
        "jobType": "Internship",
        "matchPercent": 86,
        "whyItMatches": "Writing web scraping scripts and background automated tasks.",
        "matchedSkills": ["Python"],
        "missingSkills": ["Selenium", "BeautifulSoup"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://datasprint.example.com/intern/python",
        "postedDate": "5 days ago",
        "salaryRange": "₹15,000/month",
    },
    {
        "id": "job-08",
        "title": "Graduate Engineer Trainee - Java",
        "company": "PayShield Technologies",
        "location": "Chennai",
        "isRemote": False,
        "jobType": "Fresher",
        "matchPercent": 93,
        "whyItMatches": "Core Java OOPs proficiency and familiarity with Spring Boot microservices.",
        "matchedSkills": ["Java", "SQL", "Spring Boot"],
        "missingSkills": ["Hibernate", "Microservices"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://payshield.example.com/trainee/java",
        "postedDate": "3 days ago",
        "salaryRange": "₹4.8 - ₹6.8 LPA",
    },
    {
        "id": "job-09",
        "title": "Backend Java Developer Intern",
        "company": "InfraGrid Solutions",
        "location": "Noida",
        "isRemote": False,
        "jobType": "Internship",
        "matchPercent": 85,
        "whyItMatches": "Supports backend API development and JUnit automated testing.",
        "matchedSkills": ["Java", "SQL"],
        "missingSkills": ["Maven", "Spring Boot"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://infragrid.example.com/careers/java-intern",
        "postedDate": "1 week ago",
        "salaryRange": "₹22,000/month",
    },
    {
        "id": "job-10",
        "title": "QA Automation Engineer (Fresher)",
        "company": "TestCraft Software",
        "location": "Hyderabad / Remote",
        "isRemote": True,
        "jobType": "Fresher",
        "matchPercent": 90,
        "whyItMatches": "Test scenario design, Selenium test scripts, and regression verification.",
        "matchedSkills": ["Manual Testing", "Selenium", "Java", "SQL"],
        "missingSkills": ["Postman", "Cypress"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://testcraft.example.com/openings/qa-fresher",
        "postedDate": "2 days ago",
        "salaryRange": "₹3.8 - ₹5.5 LPA",
    },
    {
        "id": "job-11",
        "title": "Software Quality Analyst Intern",
        "company": "AppVantage Studio",
        "location": "Bengaluru",
        "isRemote": False,
        "jobType": "Internship",
        "matchPercent": 87,
        "whyItMatches": "Writing detailed test cases and bug logging in Jira.",
        "matchedSkills": ["Manual Testing", "Communication"],
        "missingSkills": ["Selenium"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://appvantage.example.com/interns/qa",
        "postedDate": "3 days ago",
        "salaryRange": "₹16,000/month",
    },
    {
        "id": "job-12",
        "title": "SEO & Growth Associate",
        "company": "RankBoost Media",
        "location": "Delhi NCR",
        "isRemote": False,
        "jobType": "Fresher",
        "matchPercent": 92,
        "whyItMatches": "Keyword analysis, on-page SEO audits, and content planning.",
        "matchedSkills": ["SEO", "Content Strategy", "Social Media"],
        "missingSkills": ["Google Ads", "GA4"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://rankboost.example.com/apply/growth",
        "postedDate": "4 days ago",
        "salaryRange": "₹3.5 - ₹5.0 LPA",
    },
    {
        "id": "job-13",
        "title": "Performance Marketing Trainee",
        "company": "ViralVibe Studios",
        "location": "Remote",
        "isRemote": True,
        "jobType": "Internship",
        "matchPercent": 88,
        "whyItMatches": "Hands-on experience managing Google Ads search campaigns and ad copy.",
        "matchedSkills": ["Google Ads", "Social Media"],
        "missingSkills": ["Meta Ads", "A/B Testing"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://viralvibe.example.com/careers/trainee",
        "postedDate": "1 day ago",
        "salaryRange": "₹18,000/month",
    },
    {
        "id": "job-14",
        "title": "Graduate Mechanical Design Trainee",
        "company": "AeroMech Components Ltd",
        "location": "Pune",
        "isRemote": False,
        "jobType": "Fresher",
        "matchPercent": 91,
        "whyItMatches": "CAD drawing preparation and SolidWorks assembly design.",
        "matchedSkills": ["AutoCAD", "SolidWorks", "Thermodynamics"],
        "missingSkills": ["ANSYS", "GD&T"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://aeromech.example.com/jobs/design-trainee",
        "postedDate": "5 days ago",
        "salaryRange": "₹3.6 - ₹5.2 LPA",
    },
    {
        "id": "job-15",
        "title": "Production Planning Engineer Trainee",
        "company": "Bharat Heavy Equipments",
        "location": "Coimbatore",
        "isRemote": False,
        "jobType": "Fresher",
        "matchPercent": 86,
        "whyItMatches": "Shop-floor production workflows and quality inspection.",
        "matchedSkills": ["Manufacturing Processes", "AutoCAD"],
        "missingSkills": ["DFM", "Lean Manufacturing"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://bhe-equipments.example.com/apply/production-trainee",
        "postedDate": "1 week ago",
        "salaryRange": "₹3.2 - ₹4.5 LPA",
    },
    {
        "id": "job-16",
        "title": "Junior Structural Engineer",
        "company": "Infrabuild Consultants",
        "location": "Ahmedabad",
        "isRemote": False,
        "jobType": "Fresher",
        "matchPercent": 89,
        "whyItMatches": "RCC detailing and structural analysis using STAAD.Pro.",
        "matchedSkills": ["AutoCAD", "STAAD.Pro", "Structural Analysis"],
        "missingSkills": ["Revit", "Estimation"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://infrabuild.example.com/careers/jr-structural",
        "postedDate": "3 days ago",
        "salaryRange": "₹3.5 - ₹4.8 LPA",
    },
    {
        "id": "job-17",
        "title": "Site Engineer Trainee",
        "company": "Apex Infra Projects",
        "location": "Kolkata",
        "isRemote": False,
        "jobType": "Fresher",
        "matchPercent": 84,
        "whyItMatches": "Site inspection, concrete mix monitoring, and daily reporting.",
        "matchedSkills": ["Site Supervision", "AutoCAD"],
        "missingSkills": ["Quantity Surveying"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://apexinfra.example.com/jobs/site-trainee",
        "postedDate": "6 days ago",
        "salaryRange": "₹3.0 - ₹4.2 LPA",
    },
    {
        "id": "job-18",
        "title": "Industrial Automation Engineer Trainee",
        "company": "VoltCraft Controls",
        "location": "Vadodara",
        "isRemote": False,
        "jobType": "Fresher",
        "matchPercent": 90,
        "whyItMatches": "PLC programming and electrical control panel wiring.",
        "matchedSkills": ["Circuit Design", "PLC/SCADA", "Power Systems"],
        "missingSkills": ["MATLAB", "Microcontrollers"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://voltcraft.example.com/openings/automation",
        "postedDate": "2 days ago",
        "salaryRange": "₹3.8 - ₹5.4 LPA",
    },
    {
        "id": "job-19",
        "title": "Electrical Maintenance Trainee",
        "company": "SunGrid Energy Power",
        "location": "Jaipur",
        "isRemote": False,
        "jobType": "Fresher",
        "matchPercent": 85,
        "whyItMatches": "Substation equipment maintenance and transformer testing.",
        "matchedSkills": ["Power Systems", "Circuit Design"],
        "missingSkills": ["PLC"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://sungrid.example.com/careers/maintenance",
        "postedDate": "4 days ago",
        "salaryRange": "₹3.2 - ₹4.6 LPA",
    },
    {
        "id": "job-20",
        "title": "Business Development Trainee",
        "company": "GrowthPioneer Edutech",
        "location": "Noida / Gurugram",
        "isRemote": False,
        "jobType": "Fresher",
        "matchPercent": 93,
        "whyItMatches": "High-energy sales prospecting, lead qualification, and product demos.",
        "matchedSkills": ["Communication", "Lead Generation", "Negotiation"],
        "missingSkills": ["CRM Tools"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://growthpioneer.example.com/careers/bdt",
        "postedDate": "1 day ago",
        "salaryRange": "₹4.5 - ₹7.5 LPA (incl. incentives)",
    },
    {
        "id": "job-21",
        "title": "Inside Sales Representative Intern",
        "company": "SaaSLink Global",
        "location": "Remote",
        "isRemote": True,
        "jobType": "Internship",
        "matchPercent": 88,
        "whyItMatches": "Outbound prospect communication and scheduling discovery calls.",
        "matchedSkills": ["Communication"],
        "missingSkills": ["Cold Calling", "HubSpot"],
        "hasCgpaFilter": False,
        "isScamSuspicious": False,
        "applyUrl": "https://saaslink.example.com/interns/inside-sales",
        "postedDate": "3 days ago",
        "salaryRange": "₹20,000/month + bonuses",
    },
    # Scam / Suspicious listings flagged by heuristics
    {
        "id": "job-22-scam",
        "title": "Work From Home Data Entry / Chat Assistant (Immediate Joining)",
        "company": "QuickEarn Global Careers",
        "location": "Remote",
        "isRemote": True,
        "jobType": "Fresher",
        "matchPercent": 40,
        "whyItMatches": "Basic typing and English.",
        "matchedSkills": ["Communication"],
        "missingSkills": ["SQL", "Excel"],
        "hasCgpaFilter": False,
        "isScamSuspicious": True,
        "scamReasons": [
            "Asks for ₹2,500 'Security Deposit' or 'Laptop Processing Fee' before onboarding",
            "Company uses free Gmail address (quickearnhr@gmail.com) instead of corporate domain",
            "Unrealistic salary promise for zero technical qualifications",
        ],
        "applyUrl": "https://suspicious-free-form.example.org/pay-deposit",
        "postedDate": "Today",
        "salaryRange": "₹45,000/month (Fixed upfront deposit required)",
    },
    {
        "id": "job-23-scam",
        "title": "Executive Trainee - 100% Guaranteed Foreign Placement",
        "company": "Global Star Placement Agency",
        "location": "Remote / Overseas",
        "isRemote": True,
        "jobType": "Fresher",
        "matchPercent": 35,
        "whyItMatches": "Any degree fresher.",
        "matchedSkills": [],
        "missingSkills": ["Relevant Core Skills"],
        "hasCgpaFilter": False,
        "isScamSuspicious": True,
        "scamReasons": [
            "Claims 100% foreign placement guarantee on non-verified domain",
            "Requires applicant to purchase mandatory training material worth ₹4,999",
        ],
        "applyUrl": "https://fake-placement-guarantee.example.org/apply",
        "postedDate": "Yesterday",
        "salaryRange": "₹35 LPA (Warning: High scam pattern)",
    },
    # High CGPA sensitive listings (flagged, not hidden)
    {
        "id": "job-24-cgpa",
        "title": "Systems Engineer Trainee",
        "company": "Premier Core Technologies",
        "location": "Bengaluru",
        "isRemote": False,
        "jobType": "Fresher",
        "matchPercent": 86,
        "whyItMatches": "C++ and systems programming requirements match.",
        "matchedSkills": ["C++", "SQL"],
        "missingSkills": ["Operating Systems", "Linux"],
        "minCgpaRequired": 8.5,
        "hasCgpaFilter": True,
        "isScamSuspicious": False,
        "applyUrl": "https://premiercore.example.com/apply/systems",
        "postedDate": "4 days ago",
        "salaryRange": "₹7.0 - ₹9.0 LPA",
    },
    {
        "id": "job-25-cgpa",
        "title": "Associate Product Specialist",
        "company": "Tier 1 Consulting Group",
        "location": "Mumbai",
        "isRemote": False,
        "jobType": "Fresher",
        "matchPercent": 82,
        "whyItMatches": "Analytical thinking and client communication.",
        "matchedSkills": ["Excel", "Communication"],
        "missingSkills": ["Market Modeling"],
        "minCgpaRequired": 9.0,
        "hasCgpaFilter": True,
        "isScamSuspicious": False,
        "applyUrl": "https://tier1consulting.example.com/apply",
        "postedDate": "5 days ago",
        "salaryRange": "₹8.5 - ₹11.0 LPA",
    },
]


_JOB_ROLE_METADATA: Dict[str, Dict[str, object]] = {
    "job-01": {"roleId": "software-developer", "category": "Tech", "keywords": ["frontend", "react", "javascript", "html", "css", "web", "ui"]},
    "job-02": {"roleId": "software-developer", "category": "Tech", "keywords": ["web", "frontend", "react", "javascript", "html", "css", "api"]},
    "job-03": {"roleId": "software-developer", "category": "Tech", "keywords": ["software", "web", "javascript", "sql", "git", "trainee"]},
    "job-04": {"roleId": "data-analyst", "category": "Tech", "keywords": ["data", "analyst", "sql", "excel", "powerbi", "dashboard", "analytics"]},
    "job-05": {"roleId": "data-analyst", "category": "Tech", "keywords": ["business intelligence", "data", "analytics", "dashboard", "sql", "excel", "tableau"]},
    "job-06": {"roleId": "python-developer", "category": "Tech", "keywords": ["python", "flask", "fastapi", "backend", "rest", "api", "sql", "postgresql"]},
    "job-07": {"roleId": "python-developer", "category": "Tech", "keywords": ["python", "automation", "scripting", "selenium", "beautifulsoup"]},
    "job-08": {"roleId": "java-developer", "category": "Tech", "keywords": ["java", "spring boot", "hibernate", "microservices", "sql", "backend"]},
    "job-09": {"roleId": "java-developer", "category": "Tech", "keywords": ["java", "backend", "junit", "maven", "spring boot", "sql"]},
    "job-10": {"roleId": "qa-test-engineer", "category": "Tech", "keywords": ["qa", "automation", "testing", "selenium", "postman", "cypress", "regression"]},
    "job-11": {"roleId": "qa-test-engineer", "category": "Tech", "keywords": ["quality", "qa", "manual testing", "test cases", "jira", "bug"]},
    "job-12": {"roleId": "digital-marketing", "category": "Non-Tech", "keywords": ["seo", "growth", "marketing", "content", "social media", "google ads", "ga4"]},
    "job-13": {"roleId": "digital-marketing", "category": "Non-Tech", "keywords": ["performance marketing", "marketing", "google ads", "meta ads", "social media"]},
    "job-14": {"roleId": "core-mechanical", "category": "Core", "keywords": ["mechanical", "cad", "solidworks", "autocad", "thermodynamics", "ansys", "gd&t"]},
    "job-15": {"roleId": "core-mechanical", "category": "Core", "keywords": ["production", "manufacturing", "mechanical", "autocad", "lean", "dfm"]},
    "job-16": {"roleId": "core-civil", "category": "Core", "keywords": ["structural", "civil", "rcc", "staad.pro", "autocad", "revit"]},
    "job-17": {"roleId": "core-civil", "category": "Core", "keywords": ["site", "civil", "construction", "concrete", "autocad", "surveying"]},
    "job-18": {"roleId": "core-electrical", "category": "Core", "keywords": ["electrical", "automation", "plc", "scada", "circuit", "power systems", "matlab"]},
    "job-19": {"roleId": "core-electrical", "category": "Core", "keywords": ["electrical", "maintenance", "substation", "transformer", "power systems"]},
    "job-20": {"roleId": "sales-bda", "category": "Non-Tech", "keywords": ["business development", "sales", "lead generation", "negotiation", "crm"]},
    "job-21": {"roleId": "sales-bda", "category": "Non-Tech", "keywords": ["inside sales", "sales", "cold calling", "hubspot", "prospecting"]},
    "job-24-cgpa": {"roleId": "software-developer", "category": "Tech", "keywords": ["systems", "c++", "linux", "operating systems", "sql"]},
    "job-25-cgpa": {"roleId": "sales-bda", "category": "Non-Tech", "keywords": ["product", "analytical", "communication", "consulting"]},
}

_ROLE_SIGNAL_TERMS: Dict[str, List[str]] = {
    "software-developer": ["frontend", "front-end", "web", "react", "javascript", "html/css", "typescript", "next.js", "software engineer", "ui"],
    "python-developer": ["python", "flask", "fastapi", "django", "backend", "automation", "rest api"],
    "java-developer": ["java", "spring boot", "hibernate", "microservices", "maven", "junit"],
    "data-analyst": ["data analyst", "analytics", "business intelligence", "bi", "sql", "excel", "powerbi", "tableau", "dashboard", "pandas"],
    "qa-test-engineer": ["qa", "quality", "testing", "manual testing", "selenium", "postman", "cypress", "jira", "regression"],
    "digital-marketing": ["digital marketing", "marketing", "seo", "google ads", "meta ads", "social media", "content strategy", "ga4", "growth"],
    "core-mechanical": ["mechanical", "solidworks", "autocad", "thermodynamics", "manufacturing", "ansys", "gd&t", "production"],
    "core-civil": ["civil", "structural", "staad.pro", "rcc", "site", "concrete", "revit", "surveying"],
    "core-electrical": ["electrical", "power systems", "plc", "scada", "circuit", "transformer", "substation", "matlab", "automation"],
    "sales-bda": ["sales", "business development", "lead generation", "negotiation", "cold calling", "crm", "hubspot"],
}


def _term_in_text(term: str, text: str) -> bool:
    cleaned = term.strip().lower()
    if not cleaned:
        return False
    if len(cleaned) <= 4 or cleaned in {"java", "sql", "seo", "qa", "bi", "ui", "git", "crm"}:
        return bool(re.search(rf"(?<![a-z0-9]){re.escape(cleaned)}(?![a-z0-9])", text))
    return cleaned in text


def filter_and_rank_jobs(
    target_role: Optional[str] = None,
    user_skills: Optional[List[str]] = None,
    job_type: str = "all",
    remote_only: bool = False,
) -> List[Dict]:
    """Rank jobs by target-role alignment and user skills without CGPA/tier bias."""
    filtered = [deepcopy(j) for j in DEMO_JOBS]

    if job_type and job_type != "all":
        filtered = [j for j in filtered if j["jobType"].lower() == job_type.lower()]

    if remote_only:
        filtered = [j for j in filtered if j["isRemote"]]

    raw_role = (target_role or "").strip()
    has_explicit_role = bool(raw_role)
    resolved_role = resolve_role_key(raw_role) if has_explicit_role else ""
    role_template = ROLE_TEMPLATES.get(resolved_role) if resolved_role else None
    normalized_user_skills = [str(s).strip().lower() for s in (user_skills or []) if str(s).strip()]

    role_terms = list(_ROLE_SIGNAL_TERMS.get(resolved_role, []))
    if raw_role:
        for tok in re.split(r"[\s/,()\-]+", raw_role.lower()):
            if len(tok) >= 2 and tok not in {"developer", "engineer", "specialist", "trainee", "associate", "intern", "and", "the"}:
                if tok not in role_terms:
                    role_terms.append(tok)

    role_skill_pool: List[str] = []
    if role_template:
        role_skill_pool = [
            s.lower()
            for s in (role_template["primarySkills"] + role_template["secondarySkills"])
        ]

    scored: List[Dict] = []
    for job in filtered:
        if job["isScamSuspicious"]:
            scored.append(job)
            continue

        meta = _JOB_ROLE_METADATA.get(job["id"], {})
        job_role_id = str(meta.get("roleId", ""))
        job_category = str(meta.get("category", "Tech"))
        job_skills = [str(s).lower() for s in (job.get("matchedSkills", []) + job.get("missingSkills", []))]
        job_title_lower = job.get("title", "").lower()
        job_desc_lower = job.get("whyItMatches", "").lower()
        job_keywords_lower = " ".join(str(k).lower() for k in meta.get("keywords", []))
        combined_text = f"{job_title_lower} {job_desc_lower} {' '.join(job_skills)} {job_keywords_lower} {job_category.lower()}"

        # 1. Role relevance score
        role_score = 0
        if has_explicit_role and role_template:
            if job_role_id == resolved_role:
                role_score += 36
            elif job_category == role_template["category"]:
                role_score += 8

            title_hits = sum(1 for t in role_terms if _term_in_text(t, job_title_lower))
            desc_hits = sum(1 for t in role_terms if _term_in_text(t, combined_text))
            role_skill_hits = sum(
                1 for rs in role_skill_pool if any(_term_in_text(rs, js) or _term_in_text(js, rs) for js in job_skills)
            )
            role_score += min(22, title_hits * 11)
            role_score += min(12, desc_hits * 3)
            role_score += min(12, role_skill_hits * 4)

            # Explicit penalty when frontend vs backend or unrelated domain
            if "frontend" in raw_role.lower() and job_role_id != "software-developer":
                role_score -= 10
            elif job_category != role_template["category"]:
                role_score -= 14

        # 2. User skills overlap
        matched_user_count = sum(
            1
            for s in job.get("matchedSkills", [])
            if any(_term_in_text(us, s.lower()) or _term_in_text(s.lower(), us) for us in normalized_user_skills)
        )
        missing_skill_user_hits = sum(
            1
            for s in job.get("missingSkills", [])
            if any(_term_in_text(us, s.lower()) or _term_in_text(s.lower(), us) for us in normalized_user_skills)
        )
        skill_bonus = min(18, matched_user_count * 6 + missing_skill_user_hits * 3)

        if has_explicit_role:
            # Blend role fit + user skills + modest base job quality
            base_quality = round((job.get("matchPercent", 80) - 75) * 0.3)
            computed = 32 + role_score + skill_bonus + base_quality
        else:
            base_match = job.get("matchPercent", 75)
            computed = base_match + (skill_bonus - 4 if normalized_user_skills else 0)

        job["category"] = job_category
        job["matchPercent"] = min(98, max(25 if has_explicit_role else 55, int(computed)))
        scored.append(job)

    scored.sort(key=lambda j: (1 if j["isScamSuspicious"] else 0, -j["matchPercent"]))
    return scored
