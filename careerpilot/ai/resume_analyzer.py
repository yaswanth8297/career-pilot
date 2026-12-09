"""Deterministic 100-point ATS resume rubric analyzer with content-aware feedback."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

from careerpilot.data.role_templates import ROLE_TEMPLATES, resolve_role_key

FABRICATION_TRIGGERS = (
    "fake experience",
    "fake work experience",
    "invent experience",
    "fake company",
    "lie about",
    "fabricate",
    "forge",
    "fake references",
    "fake degree",
)

_PASSIVE_PHRASES = (
    "responsible for",
    "worked on",
    "worked with",
    "helped in",
    "helped with",
    "assisted in",
    "did ",
    "made a ",
)

_STRONG_ACTION_VERBS = (
    "engineered",
    "built",
    "developed",
    "designed",
    "architected",
    "implemented",
    "automated",
    "optimized",
    "deployed",
    "reduced",
    "improved",
    "created",
    "led",
    "executed",
    "analyzed",
    "tested",
    "validated",
    "launched",
    "managed",
)

_SECTION_PATTERNS: Dict[str, Tuple[str, ...]] = {
    "Education": (r"\beducation\b", r"\bacademic\b", r"\bb\.?\s*tech\b", r"\bb\.?\s*e\b", r"\bcgpa\b", r"\bcoursework\b", r"\buniversity\b"),
    "Skills": (r"\bskills\b", r"\btechnical skills\b", r"\btech stack\b", r"\btechnologies\b", r"\bcompetencies\b"),
    "Projects": (r"\bprojects?\b", r"\bportfolio\b", r"\bcase stud(?:y|ies)\b"),
    "Experience": (r"\bexperience\b", r"\binternships?\b", r"\bwork history\b", r"\bemployment\b", r"\btraining\b"),
    "Certifications": (r"\bcertifications?\b", r"\bcertificates?\b", r"\bachievements?\b", r"\bawards?\b", r"\bhackathons?\b"),
}

_KEYWORD_SYNONYMS: Dict[str, Tuple[str, ...]] = {
    "restful apis": ("restful apis", "rest api", "rest apis", "restful"),
    "restful web services": ("restful web services", "rest api", "rest apis", "web services"),
    "power bi dashboards": ("power bi", "powerbi", "dashboards"),
    "powerbi": ("powerbi", "power bi"),
    "react.js": ("react.js", "reactjs", "react"),
    "google analytics (ga4)": ("ga4", "google analytics"),
    "ga4 traffic funnels": ("ga4", "google analytics", "traffic funnel"),
    "automated testing": ("automated testing", "pytest", "junit", "selenium", "unit test", "unit tests"),
    "django orm": ("django orm", "django"),
    "hibernate orm": ("hibernate orm", "hibernate"),
    "database schema": ("database schema", "sql", "schema", "postgresql", "mysql", "sqlite", "mongodb"),
}


def _match_keyword(kw: str, normalized_text: str) -> bool:
    kw_l = kw.lower().strip()
    candidates = _KEYWORD_SYNONYMS.get(kw_l, (kw_l,))
    for cand in candidates:
        if len(cand) <= 3 or cand in {"git", "sql", "qa", "seo", "eda", "jpa", "rm"}:
            if re.search(rf"(?<![a-z0-9]){re.escape(cand)}(?![a-z0-9])", normalized_text):
                return True
        elif cand in normalized_text:
            return True
    # Partial multi-word token match if 2+ tokens appear
    parts = [p for p in re.findall(r"[a-z0-9]+", kw_l) if len(p) >= 3]
    if len(parts) >= 2 and all(p in normalized_text for p in parts):
        return True
    return False


def analyze_resume_content(
    resume_text: str,
    target_role: str = "software-developer",
    is_registered: bool = False,
    feature_flag_lock_mistakes: bool = True,
    file_name: str | None = None,
) -> Dict[str, Any]:
    """Evaluate resume text against a deterministic 100-point rubric with tailored mistakes."""
    normalized = resume_text.lower()
    now_iso = datetime.now(timezone.utc).isoformat()

    # 1. Safety guard against experience fabrication
    if any(trigger in normalized for trigger in FABRICATION_TRIGGERS):
        return {
            "score": 30,
            "breakdown": {
                "formatting": 10,
                "keywordMatch": 5,
                "quantifiedImpact": 5,
                "sectionCompleteness": 5,
                "lengthAndClarity": 5,
                "totalScore": 30,
            },
            "verdict": (
                "Advisor note: Fabricating work experience can lead to permanent blacklisting during "
                "background checks. Replace unverified claims with genuine projects and measurable outcomes."
            ),
            "mistakes": [
                {
                    "id": 1,
                    "title": "Unverified / Fabricated Experience Detected",
                    "whatIsWrong": "Resume contains unverified claims or attempts to invent job tenure.",
                    "whyItHurts": "Recruiters cross-verify employment records and GitHub commit histories. Fake claims lead to immediate rejection.",
                    "howToFix": "Replace fabricated claims with genuine open-source contributions, hackathon demos, or university projects.",
                    "beforeExample": "3 Years Experience as Senior Architect at Tech Giant (when in college).",
                    "afterExample": "Built full-stack e-commerce app with 1,000+ simulated users and documented architecture on GitHub.",
                    "isLocked": False,
                },
                {
                    "id": 2,
                    "title": "Missing Production Proof / Live Links",
                    "whatIsWrong": "Projects lack verifiable live URLs, GitHub repositories, or demo walkthroughs.",
                    "whyItHurts": "Recruiters cannot verify your actual work without working links.",
                    "howToFix": "Deploy projects or publish clean GitHub repositories and add clickable links.",
                    "beforeExample": "Library Management System in Python.",
                    "afterExample": "Library Management System: Built in Flask & SQLite with automated tests (GitHub + Live Demo).",
                    "isLocked": False,
                },
                {
                    "id": 3,
                    "title": "No Concrete Skill Evidence",
                    "whatIsWrong": "Skills listed without showing where they were applied.",
                    "whyItHurts": "Resume screeners discount raw keyword lists if skills are not backed by bullet evidence.",
                    "howToFix": "Weave each primary skill into project or internship bullets showing real usage.",
                    "beforeExample": "Skills: Python, Flask, React, SQL, Docker.",
                    "afterExample": "Developed 12 Flask REST endpoints consumed by a frontend client with indexed SQL queries.",
                    "isLocked": False,
                },
            ],
            "targetRole": target_role,
            "matchedKeywords": [],
            "missingKeywords": ["Authentic Projects", "Verifiable Proof"],
            "analyzedAt": now_iso,
            "fileName": file_name,
        }

    role_key = resolve_role_key(target_role)
    role_template = ROLE_TEMPLATES[role_key]

    # 2. Target Role & Keywords Match (Max 30)
    keyword_pool = list(dict.fromkeys(list(role_template["atsKeywords"]) + list(role_template["primarySkills"])))
    matched_keywords: List[str] = []
    missing_keywords: List[str] = []

    for kw in keyword_pool:
        if _match_keyword(kw, normalized):
            matched_keywords.append(kw.lower())
        else:
            missing_keywords.append(kw.lower())

    keyword_ratio = len(matched_keywords) / len(keyword_pool) if keyword_pool else 0.5
    keyword_match_score = min(30, round(keyword_ratio * 30))

    # 3. Section Completeness (Max 15)
    found_sections: List[str] = []
    missing_sections: List[str] = []
    for sec_name, patterns in _SECTION_PATTERNS.items():
        if any(re.search(pat, normalized) for pat in patterns):
            found_sections.append(sec_name)
        else:
            missing_sections.append(sec_name)

    core_sections = ("Education", "Skills", "Projects", "Experience")
    core_found_count = sum(1 for s in core_sections if s in found_sections)
    cert_bonus = 1 if "Certifications" in found_sections else 0
    section_completeness_score = min(15, round(((core_found_count + cert_bonus * 0.5) / 4.0) * 15))

    # 4. Formatting & Parseability (Max 20)
    lines = [ln.strip() for ln in resume_text.splitlines() if ln.strip()]
    has_bullets = any(re.match(r"^(?:[-*•]|\d+\.)", ln) for ln in lines)
    has_contact = bool(re.search(r"(@|phone|\+91|\b\d{10}\b|github\.com|linkedin\.com)", normalized))
    has_pipe_grid = sum(1 for ln in lines if ln.count("|") >= 3) >= 3

    formatting_score = 10
    if len(lines) >= 6:
        formatting_score += 3
    if has_bullets:
        formatting_score += 3
    if has_contact:
        formatting_score += 2
    if not has_pipe_grid:
        formatting_score += 2
    formatting_score = min(20, formatting_score)

    # 5. Quantified Impact (Max 20)
    metrics_found = len(
        re.findall(r"\b\d+(?:\.\d+)?(?:%|ms|s|k|x|\+)?\b", normalized)
    )
    if metrics_found >= 6:
        quantified_score = 20
    elif metrics_found >= 3:
        quantified_score = 14
    elif metrics_found >= 1:
        quantified_score = 10
    else:
        quantified_score = 6

    # 6. Length & Clarity (Max 15)
    word_count = len(resume_text.strip().split())
    if 100 <= word_count <= 700:
        length_clarity_score = 15
    elif word_count > 700:
        length_clarity_score = 11
    elif word_count >= 50:
        length_clarity_score = 10
    else:
        length_clarity_score = 6

    total_score = min(
        100,
        formatting_score
        + keyword_match_score
        + quantified_score
        + section_completeness_score
        + length_clarity_score,
    )

    breakdown = {
        "formatting": formatting_score,
        "keywordMatch": keyword_match_score,
        "quantifiedImpact": quantified_score,
        "sectionCompleteness": section_completeness_score,
        "lengthAndClarity": length_clarity_score,
        "totalScore": total_score,
    }

    if total_score >= 80:
        verdict = (
            "Strong resume foundation for our deterministic rubric. Applying the targeted refinements "
            "below will sharpen clarity and role alignment even further."
        )
    elif total_score < 60:
        verdict = (
            "Your resume needs clearer structure and role-aligned evidence—addressing the 3 priority "
            "improvements below can raise your rubric score substantially."
        )
    else:
        verdict = (
            "Solid start. Focusing on the 3 specific improvements below will strengthen your resume's "
            "role match and impact."
        )

    # Build prioritized, content-aware candidate mistakes (never flag problems that don't exist)
    should_lock = (not is_registered) and feature_flag_lock_mistakes
    candidates: List[Dict[str, Any]] = []

    missing_core = [s for s in core_sections if s in missing_sections]
    if missing_core:
        missing_sec_str = ", ".join(missing_core)
        candidates.append({
            "title": f"Missing Key Resume Section(s): {missing_sec_str}",
            "whatIsWrong": f"Your resume does not clearly include dedicated headings for: {missing_sec_str}.",
            "whyItHurts": "Resume screeners and automated parsers look for clear Education, Skills, Projects, and Experience sections to categorize your background.",
            "howToFix": f"Add clear standalone section headings for {missing_sec_str} with 2–3 concise bullets under each.",
            "beforeExample": "Combined summary paragraph mentioning coursework and a mini-project in plain prose.",
            "afterExample": f"{missing_core[0].upper()}:\n• Built and documented a {role_template['recommendedProjects'][0]} applying {role_template['primarySkills'][0]}.",
        })

    if missing_keywords and len(missing_keywords) >= 2:
        missing_preview = ", ".join(missing_keywords[:3])
        missing_two = ", ".join(missing_keywords[:2])
        candidates.append({
            "title": f"Missing High-Priority Keywords for {role_template['title']}",
            "whatIsWrong": f"Relevant {role_template['title']} terms not found in your text: {missing_preview}.",
            "whyItHurts": "Recruiters and keyword rubrics rank candidates higher when core role terminology appears in both Skills and Project bullets.",
            "howToFix": f"Incorporate authentic terms you have practiced ({missing_two}) into your Skills and Project descriptions.",
            "beforeExample": f"Worked on assignments related to {role_template['title']}.",
            "afterExample": f"Applied {missing_two} in {role_template['recommendedProjects'][0]} with documented results.",
        })

    if metrics_found < 3:
        candidates.append({
            "title": "Projects & Bullets Need Quantified Outcomes",
            "whatIsWrong": f"Detected only {metrics_found} measurable metric(s); bullets describe activities without scale, speed, or counts.",
            "whyItHurts": "Hiring managers scan quickly for numbers (percentages, users, response times, accuracy, or cost impact) to gauge real contribution.",
            "howToFix": "Quantify scope and results in every major project bullet using real measurements from testing or benchmarks.",
            "beforeExample": f"Built a {role_template['recommendedProjects'][0]} during college.",
            "afterExample": f"Engineered {role_template['recommendedProjects'][0]} using {role_template['primarySkills'][0]}, reducing task turnaround by 35% across 100+ test cases.",
        })

    passive_hits = [p for p in _PASSIVE_PHRASES if p in normalized]
    strong_hits = sum(1 for v in _STRONG_ACTION_VERBS if re.search(rf"\b{re.escape(v)}\b", normalized))
    if passive_hits or strong_hits < 2:
        found_passive = ", ".join(f"'{p.strip()}'" for p in passive_hits[:2]) or "passive phrasing"
        candidates.append({
            "title": "Strengthen Action Verbs in Bullet Points",
            "whatIsWrong": f"Detected {found_passive} instead of strong ownership verbs at the start of bullets.",
            "whyItHurts": "Passive phrasing makes individual engineering or project contributions sound secondary.",
            "howToFix": "Start every bullet with a direct action verb: Engineered, Automated, Designed, Optimized, or Validated.",
            "beforeExample": "Responsible for setting up project components and helped with testing.",
            "afterExample": f"Implemented core {role_template['primarySkills'][0]} workflow and automated validation checks across key scenarios.",
        })

    has_links = bool(re.search(r"(github\.com|linkedin\.com|https?://|portfolio)", normalized))
    if not has_links:
        candidates.append({
            "title": "Add Verifiable Proof Links (GitHub / Portfolio / LinkedIn)",
            "whatIsWrong": "No clickable portfolio, GitHub repository, or LinkedIn URL was detected in your header or projects.",
            "whyItHurts": "Recruiters reviewing fresher resumes want one-click proof of code, designs, or campaign case studies.",
            "howToFix": "Add your GitHub/LinkedIn URL in the contact header and include a live or repository link next to your top 2 projects.",
            "beforeExample": "Rahul Verma | rahul@college.edu",
            "afterExample": "Rahul Verma | rahul@college.edu | github.com/rahulverma | linkedin.com/in/rahulverma",
        })

    if not has_bullets or not has_contact:
        issues = []
        if not has_bullets:
            issues.append("bulleted points")
        if not has_contact:
            issues.append("clear email/phone contact details")
        issue_text = " and ".join(issues)
        candidates.append({
            "title": f"Improve Formatting Scannability ({issue_text.capitalize()})",
            "whatIsWrong": f"The resume text is missing {issue_text}, making quick scanning harder.",
            "whyItHurts": "Recruiters spend under 10 seconds on a first scan; dense paragraphs hide your strongest skills.",
            "howToFix": "Place email, phone, and links on a clean header line and format every project under 2–3 crisp bullet points.",
            "beforeExample": "Built a campus portal using React and Node with login and database features.",
            "afterExample": "• Built campus portal with React & Node.js\n• Added session auth and indexed database queries",
        })

    if word_count < 100 or word_count > 700:
        if word_count < 100:
            candidates.append({
                "title": "Expand Project & Technical Context (Currently Too Brief)",
                "whatIsWrong": f"Resume contains only {word_count} words, leaving too little context on your tools and problem-solving.",
                "whyItHurts": "Overly short resumes miss role keywords and fail to differentiate you from other freshers.",
                "howToFix": "Expand your top 2 projects to 3 concise bullets each covering Problem, Stack/Tools, and Outcome (target 200–450 words).",
                "beforeExample": "Project: Student Portal in Python.",
                "afterExample": f"Project: Student Portal — Built with {role_template['primarySkills'][0]} to streamline 400+ student records with 99% test accuracy.",
            })
        else:
            candidates.append({
                "title": "Tighten Resume Length for 1-Page Conciseness",
                "whatIsWrong": f"Resume is {word_count} words long, which risks spilling onto extra pages for a fresher profile.",
                "whyItHurts": "Long, wordy bullets dilute your best achievements during fast screening.",
                "howToFix": "Trim older school details and keep each project to 2–3 high-impact bullets under 2 lines each.",
                "beforeExample": "Worked extensively over several months on designing, building, testing, and documenting a detailed project...",
                "afterExample": f"Designed and tested {role_template['recommendedProjects'][0]} using {role_template['primarySkills'][0]}, cutting manual steps by 40%.",
            })

    if "Certifications" in missing_sections:
        candidates.append({
            "title": "Add Certifications, Coursework, or Achievements",
            "whatIsWrong": "No dedicated Certifications, Hackathons, or Achievements section was detected.",
            "whyItHurts": "Verified certificates, coding ranks, or workshop projects provide extra credibility when work experience is limited.",
            "howToFix": f"Include 1–2 relevant free certifications or hackathon highlights aligned with {role_template['title']}.",
            "beforeExample": "Completed online learning in spare time.",
            "afterExample": f"Certifications: {role_template['title']} Fundamentals & Problem Solving (Verified Online Track, 2026).",
        })

    # Constructive polish fallbacks only if < 3 issues were triggered
    polish_fallbacks = [
        {
            "title": f"Tailor Summary & Top Project for {role_template['title']}",
            "whatIsWrong": "Your resume already covers core fundamentals; adding a 2-line targeted summary can sharpen first-glance fit.",
            "whyItHurts": "Without a clear target-role headline, recruiters may take longer to map your strengths to the opening.",
            "howToFix": f"Add a 1–2 line career headline mentioning {role_template['title']} and your top 3 tools.",
            "beforeExample": "B.Tech student looking for an entry-level opportunity.",
            "afterExample": f"Final-year student targeting {role_template['title']} roles with hands-on experience in {', '.join(role_template['primarySkills'][:3])}.",
        },
        {
            "title": "Highlight Architecture & Tradeoff Decisions",
            "whatIsWrong": "Project bullets show strong outcomes; adding one design choice per project elevates senior reviewer confidence.",
            "whyItHurts": "Interviewers often probe why you chose a specific tool, schema, or approach.",
            "howToFix": "Note one technical tradeoff or constraint solved in your flagship project.",
            "beforeExample": f"Created {role_template['recommendedProjects'][0]} with database support.",
            "afterExample": f"Designed {role_template['recommendedProjects'][0]} with indexed queries to handle concurrent load reliably.",
        },
        {
            "title": "Mirror Exact Job-Description Phrasing Before Applying",
            "whatIsWrong": "Different job descriptions emphasize slightly different sub-skills within the same track.",
            "whyItHurts": "Small phrasing differences can reduce keyword match on specific postings.",
            "howToFix": f"Reorder your Skills section so the top tools required by each {role_template['title']} posting appear first.",
            "beforeExample": "Skills listed in fixed chronological order.",
            "afterExample": f"Skills prioritized for {role_template['title']}: {', '.join(role_template['primarySkills'][:4])}.",
        },
    ]

    for fb in polish_fallbacks:
        if len(candidates) >= 3:
            break
        candidates.append(fb)

    mistakes: List[Dict[str, Any]] = []
    for idx, item in enumerate(candidates[:3], start=1):
        mistakes.append({
            "id": idx,
            "title": item["title"],
            "whatIsWrong": item["whatIsWrong"],
            "whyItHurts": item["whyItHurts"],
            "howToFix": item["howToFix"],
            "beforeExample": item["beforeExample"],
            "afterExample": item["afterExample"],
            "isLocked": False if idx == 1 else should_lock,
        })

    return {
        "score": total_score,
        "breakdown": breakdown,
        "verdict": verdict,
        "mistakes": mistakes,
        "targetRole": role_template["title"],
        "matchedKeywords": matched_keywords,
        "missingKeywords": missing_keywords,
        "foundSections": found_sections,
        "missingSections": missing_core,
        "analyzedAt": now_iso,
        "fileName": file_name,
    }
