"""Personalized 90-day placement roadmap generator (12 weeks + 6-day final sprint)."""

from __future__ import annotations

import re
from typing import Any, Dict, List

from careerpilot.data.curated_resources import CURATED_RESOURCES, get_resources_for_role
from careerpilot.data.role_templates import ROLE_TEMPLATES, resolve_role_key


def _normalize_year(year: str | None) -> str:
    raw = str(year or "3").strip().lower()
    if raw.startswith("1") or "first" in raw:
        return "1"
    if raw.startswith("2") or "second" in raw:
        return "2"
    if raw.startswith("4") or "final" in raw or "fourth" in raw:
        return "4"
    return "3"


def _skill_matches(user_skills: List[str], candidate: str) -> bool:
    cand_l = candidate.lower().strip()
    for us in user_skills:
        u = us.lower().strip()
        if not u:
            continue
        if len(u) <= 3 or len(cand_l) <= 3:
            if re.search(rf"(?<![a-z0-9]){re.escape(u)}(?![a-z0-9])", cand_l) or re.search(
                rf"(?<![a-z0-9]){re.escape(cand_l)}(?![a-z0-9])", u
            ):
                return True
        elif u in cand_l or cand_l in u:
            return True
    return False


def generate_personalized_roadmap(
    target_role_key: str = "software-developer",
    user_skills: List[str] | None = None,
    year: str = "3",
    is_registered: bool = False,
) -> Dict[str, Any]:
    """Build a 90-day (12 weeks + 6-day sprint) roadmap personalized by role, skills, and year."""
    role_key = resolve_role_key(target_role_key)
    role = ROLE_TEMPLATES[role_key]
    category = role.get("category", "Tech")

    cleaned_skills = [str(s).strip() for s in (user_skills or []) if str(s).strip()]
    norm_year = _normalize_year(year)

    all_role_skills = list(role["primarySkills"]) + list(role["secondarySkills"])
    known_skills = [s for s in all_role_skills if _skill_matches(cleaned_skills, s)]
    missing_primary = [s for s in role["primarySkills"] if not _skill_matches(cleaned_skills, s)]
    missing_secondary = [s for s in role["secondarySkills"] if not _skill_matches(cleaned_skills, s)]
    gap_skills = missing_primary + missing_secondary

    if len(known_skills) >= 4:
        skill_level = "advanced"
    elif len(known_skills) >= 2:
        skill_level = "intermediate"
    else:
        skill_level = "beginner"

    # Prioritize missing skills first so skilled students don't repeat basics unnecessarily
    focus_skill_1 = (gap_skills[0] if gap_skills else role["primarySkills"][0])
    focus_skill_2 = (gap_skills[1] if len(gap_skills) > 1 else (role["secondarySkills"][0] if role["secondarySkills"] else focus_skill_1))
    focus_skill_3 = (gap_skills[2] if len(gap_skills) > 2 else (role["secondarySkills"][1] if len(role["secondarySkills"]) > 1 else focus_skill_2))

    # Pick resources matched to difficulty & role
    role_resources = get_resources_for_role(role["id"], limit=20) or CURATED_RESOURCES
    if skill_level == "beginner":
        ordered_resources = sorted(
            role_resources,
            key=lambda r: (0 if r["difficulty"] == "Beginner" else 1),
        )
    else:
        ordered_resources = sorted(
            role_resources,
            key=lambda r: (0 if r["difficulty"] != "Beginner" else 1),
        )
    fallback_resource = CURATED_RESOURCES[0]

    proj_1 = role["recommendedProjects"][0] if role["recommendedProjects"] else f"{role['title']} Starter Project"
    proj_2 = role["recommendedProjects"][1] if len(role["recommendedProjects"]) > 1 else f"{role['title']} Capstone Project"
    proj_3 = role["recommendedProjects"][2] if len(role["recommendedProjects"]) > 2 else proj_2

    # Year-specific emphasis
    year_labels = {
        "1": "Year 1 · Exploration & Foundations",
        "2": "Year 2 · Core Depth & Early Internships",
        "3": "Year 3 · Internship & Pre-Placement Prep",
        "4": "Final Year · Placement & Full-Time Offer Sprint",
    }
    year_focus = year_labels[norm_year]

    # Phase 1 (Weeks 1-4, Days 1-28) adapted by skill_level and year
    if skill_level == "beginner":
        w1_title = f"Foundations: {focus_skill_1} & Core Workflow"
        w1_desc = f"Build confidence from scratch in {focus_skill_1} and set up your daily practice workspace."
        w1_task = f"Complete core exercises in {focus_skill_1} and document your learning notes."
        w2_title = f"Core Mastery: {focus_skill_2} Basics"
        w2_desc = f"Practice essential concepts in {focus_skill_2} with guided examples and small drills."
        w2_task = f"Solve 8 foundational drills applying {focus_skill_1} and {focus_skill_2}."
    else:
        known_preview = ", ".join(known_skills[:2])
        w1_title = f"Accelerated Bridge: {focus_skill_1} Beyond {known_preview}"
        w1_desc = f"Skip basic syntax you already know ({known_preview}) and close key skill gaps in {focus_skill_1}."
        w1_task = f"Build a focused mini-module demonstrating {focus_skill_1} combined with {known_skills[0]}."
        w2_title = f"Intermediate Patterns in {focus_skill_2}"
        w2_desc = f"Level up from fundamentals into production-grade workflows for {focus_skill_2}."
        w2_task = f"Refactor an existing project or case study to incorporate {focus_skill_2} best practices."

    if norm_year == "1":
        w3_title = f"Academic & Problem-Solving Habits ({focus_skill_3})"
        w3_desc = f"Strengthen first-year fundamentals in {focus_skill_3} and explore {role['title']} real-world work."
        w3_task = f"Spend 1–2 hrs/day completing 6 guided practice problems in {focus_skill_3}."
        w4_title = f"Exploratory Starter Project: {proj_1}"
        w4_desc = "Turn your first month of study into a tangible mini-project for your portfolio."
        w4_task = f"Complete an initial working version of {proj_1} and write a clear summary."
    elif norm_year == "4":
        w3_title = f"Placement-Priority Skill Sprint: {focus_skill_3}"
        w3_desc = f"Close remaining interview-critical gaps in {focus_skill_3} quickly for upcoming campus/off-campus drives."
        w3_task = f"Complete timed practice sets in {focus_skill_3} and review common recruiter pitfalls."
        w4_title = f"Portfolio Milestone 1: {proj_1}"
        w4_desc = "Ship a clean, resume-ready project with measurable outcomes."
        w4_task = f"Finish {proj_1}, measure concrete results, and add 3 quantified bullets to your resume."
    else:
        w3_title = f"Core Depth & Applied Practice: {focus_skill_3}"
        w3_desc = f"Apply {focus_skill_3} to realistic scenarios expected in {role['title']} interviews."
        w3_task = f"Complete 2 hands-on exercises applying {focus_skill_3} to real role workflows."
        w4_title = f"Foundation Milestone Project: {proj_1}"
        w4_desc = "Integrate your Month 1 skills into one complete, demonstrable project."
        w4_task = f"Build and document MVP 1: {proj_1}."

    p1_topics = [
        {
            "title": w1_title,
            "desc": w1_desc,
            "topics": [focus_skill_1, role["primarySkills"][0], "1–2 hrs/day Study Cadence"],
            "task": w1_task,
        },
        {
            "title": w2_title,
            "desc": w2_desc,
            "topics": [focus_skill_2, role["interviewTopics"][0], "Structured Practice"],
            "task": w2_task,
        },
        {
            "title": w3_title,
            "desc": w3_desc,
            "topics": [focus_skill_3, role["interviewTopics"][1] if len(role["interviewTopics"]) > 1 else focus_skill_3, "Applied Drills"],
            "task": w3_task,
        },
        {
            "title": w4_title,
            "desc": w4_desc,
            "topics": ["Project Execution", "Documentation", "Portfolio Proof"],
            "task": w4_task,
        },
    ]

    # Phase 2 (Weeks 5-8, Days 29-56) tailored to category (Tech / Core / Non-Tech) + skill level
    if category == "Tech":
        w5_title = f"Applied Frameworks & Integration ({focus_skill_2})"
        w5_desc = f"Connect components cleanly using {focus_skill_2} and modern {role['title']} tooling."
        w5_task = f"Implement a multi-module workflow using {focus_skill_2} with clean validation."
        w6_title = "Performance, Reliability & Optimization"
        w6_desc = "Profile bottlenecks, handle edge cases, and improve efficiency across your workflow."
        w6_task = f"Benchmark and optimize your {proj_1} implementation for faster response or cleaner output."
        w7_title = "Testing, Edge Cases & Quality Checks"
        w7_desc = "Verify outputs systematically with repeatable checks and clean documentation."
        w7_task = "Add automated tests or verification checklists covering normal and edge-case inputs."
    elif category == "Core":
        w5_title = f"Applied Design & Standards ({focus_skill_2})"
        w5_desc = f"Apply engineering standards, tolerances, and {focus_skill_2} workflows to practical problems."
        w5_task = f"Prepare a complete technical drawing, simulation, or calculation sheet using {focus_skill_2}."
        w6_title = "Simulation, Safety Factors & Process Optimization"
        w6_desc = "Validate designs against load, efficiency, and manufacturing/site constraints."
        w6_task = f"Run verification checks and optimize safety factor / efficiency parameters in {proj_1}."
        w7_title = "Inspection, Costing & Documentation"
        w7_desc = "Practice industry-grade documentation, BOM/estimation, and failure-mode checks."
        w7_task = "Document assumptions, code references, and quality inspection steps for your project."
    else:  # Non-Tech (Digital Marketing / Sales)
        w5_title = f"Applied Campaign & Playbook Execution ({focus_skill_2})"
        w5_desc = f"Turn strategy into real deliverables using {focus_skill_2} and conversion frameworks."
        w5_task = f"Create a structured campaign or outreach playbook featuring {focus_skill_2}."
        w6_title = "Metrics Analysis, Funnels & Optimization"
        w6_desc = "Diagnose funnel drop-offs, refine audience messaging, and measure ROI/ROAS."
        w6_task = "Audit a sample funnel or campaign dataset and propose 3 data-backed optimizations."
        w7_title = "Testing Messaging, Objections & Iteration"
        w7_desc = "Run structured A/B variations or objection-handling scripts with measurable goals."
        w7_task = "Write 3 tested pitch/ad variations and document expected conversion impact."

    w8_title = f"Flagship Portfolio Case Study: {proj_2}"
    w8_desc = f"Deliver a polished flagship {role['title']} showcase ready for recruiters."
    w8_task = f"Complete {proj_2} with measurable outcomes and a concise portfolio walkthrough."

    p2_topics = [
        {"title": w5_title, "desc": w5_desc, "topics": [focus_skill_2, role["atsKeywords"][0], "Hands-on Build"], "task": w5_task},
        {"title": w6_title, "desc": w6_desc, "topics": [role["atsKeywords"][1] if len(role["atsKeywords"]) > 1 else focus_skill_3, "Optimization", "Metrics"], "task": w6_task},
        {"title": w7_title, "desc": w7_desc, "topics": ["Quality Checks", "Edge Cases", "Documentation"], "task": w7_task},
        {"title": w8_title, "desc": w8_desc, "topics": [proj_2, "Portfolio Showcase", "Measurable Impact"], "task": w8_task},
    ]

    # Phase 3 (Weeks 9-12, Days 57-84 + Final 6-Day Sprint Days 85-90)
    if norm_year == "1":
        w11_task = "Complete 2 beginner-friendly CareerPilot Mock Interviews to build speaking confidence."
        w12_task = f"Prepare a summer learning showcase around {proj_3} and apply to 5 early-stage student programs."
        sprint_task = "Review all Month 1–3 projects, publish polished portfolio notes, and set your Year 2 goal."
    elif norm_year == "4":
        w11_task = "Complete 3 full CareerPilot 5-Min Mock Interviews targeting 8+/10 across all pillars."
        w12_task = "Apply to 15 skill-matched fresher roles and send 8 personalized referral/outreach messages."
        sprint_task = "Execute daily interview drills, follow up on active applications, and review company JDs."
    else:
        w11_task = "Complete 2 CareerPilot 5-Min Mock Interviews and review your weakest question feedback."
        w12_task = "Apply to 10 verified fresher/internship openings and send 5 tailored outreach messages."
        sprint_task = f"Final 6-day review: polish {proj_2}, re-audit your resume to 85+, and run 1 final timed mock."

    p3_topics = [
        {
            "title": "Resume & Portfolio ATS Calibration",
            "desc": f"Align your project bullets with {role['title']} keywords and quantified outcomes.",
            "topics": role["atsKeywords"][:3],
            "task": "Run CareerPilot ATS checker and refine bullets until your score reaches 80+ points.",
        },
        {
            "title": f"Technical Deep-Dive & {role['title']} Interview Prep",
            "desc": "Master core role concepts and practice explaining tradeoffs out loud.",
            "topics": role["interviewTopics"][:3],
            "task": "Prepare structured spoken explanations for your top 5 role-specific interview topics.",
        },
        {
            "title": "5-Min Mock Interviews & Behavioral STAR Stories",
            "desc": "Build clear, confident delivery using Situation, Task, Action, and Result.",
            "topics": ["STAR Framework", "Project Ownership", "Conflict & Teamwork"],
            "task": w11_task,
        },
        {
            "title": "Targeted Applications & Outreach Pipeline",
            "desc": "Match your skills to scam-free openings and craft concise, evidence-backed outreach.",
            "topics": ["Skill-Matched Jobs", "Referral Messages", "Application Tracker"],
            "task": w12_task,
        },
    ]

    final_sprint = {
        "title": "Final 6-Day Placement Readiness Sprint",
        "desc": "Consolidate your 90-day prep with rapid revision, final resume polish, and interview readiness.",
        "topics": ["Final Revision", "ATS Check 85+", "Mock Confidence Check"],
        "task": sprint_task,
    }

    phase_groups = [
        ("Foundation", p1_topics),
        ("Build", p2_topics),
        ("Job Ready", p3_topics),
    ]

    weeks: List[Dict[str, Any]] = []
    week_counter = 1
    day_cursor = 1

    for phase_name, items in phase_groups:
        for item in items:
            resource = (
                ordered_resources[(week_counter - 1) % len(ordered_resources)]
                if ordered_resources
                else fallback_resource
            )
            is_locked = (not is_registered) and (week_counter > 2)
            start_day = day_cursor
            end_day = day_cursor + 6
            day_cursor += 7
            weeks.append(
                {
                    "weekNumber": week_counter,
                    "label": f"Week {week_counter}",
                    "dayRange": f"Days {start_day}–{end_day}",
                    "durationDays": 7,
                    "phase": phase_name,
                    "title": item["title"],
                    "description": item["desc"],
                    "topics": item["topics"],
                    "tasks": [
                        {
                            "id": f"task-w{week_counter}-1",
                            "title": item["task"],
                            "completed": False,
                            "estMinutes": 240,  # ~4 hrs applied practice/week
                        },
                        {
                            "id": f"task-w{week_counter}-2",
                            "title": f"Study vetted guide: {resource['title']}",
                            "completed": False,
                            "estMinutes": 180,  # ~3 hrs guided study/week
                        },
                        {
                            "id": f"task-w{week_counter}-3",
                            "title": f"Daily 15-min revision & recap notes ({item['topics'][0]})",
                            "completed": False,
                            "estMinutes": 120,  # ~2 hrs recap/week => 9 hrs/week (~1.3 hrs/day)
                        },
                    ],
                    "resourceId": resource["id"],
                    "resourceTitle": resource["title"],
                    "resourceUrl": resource["url"],
                    "isLocked": is_locked,
                }
            )
            week_counter += 1

    # Final 6-Day Sprint (Days 85-90) -> exact 90 days total (12 * 7 + 6 = 90)
    sprint_resource = ordered_resources[-1] if ordered_resources else fallback_resource
    weeks.append(
        {
            "weekNumber": 13,
            "label": "Final 6-Day Sprint",
            "dayRange": "Days 85–90",
            "durationDays": 6,
            "isFinalSprint": True,
            "phase": "Job Ready",
            "title": final_sprint["title"],
            "description": final_sprint["desc"],
            "topics": final_sprint["topics"],
            "tasks": [
                {
                    "id": "task-w13-1",
                    "title": final_sprint["task"],
                    "completed": False,
                    "estMinutes": 240,
                },
                {
                    "id": "task-w13-2",
                    "title": f"Final revision pass with {sprint_resource['title']}",
                    "completed": False,
                    "estMinutes": 180,  # 420 mins over 6 days (~1.17 hrs/day)
                },
            ],
            "resourceId": sprint_resource["id"],
            "resourceTitle": sprint_resource["title"],
            "resourceUrl": sprint_resource["url"],
            "isLocked": (not is_registered),
        }
    )

    return {
        "role": role["title"],
        "skillLevel": skill_level,
        "academicYear": norm_year,
        "yearFocus": year_focus,
        "knownSkills": known_skills,
        "focusGapSkills": gap_skills[:4],
        "dailyCommitment": "1–2 hrs/day",
        "totalDays": 90,
        "totalWeeks": 12,
        "phaseNames": [
            "Phase 1: Foundation (Days 1–28 · Weeks 1–4)",
            "Phase 2: Build & Production (Days 29–56 · Weeks 5–8)",
            "Phase 3: Job Ready & Final Sprint (Days 57–90 · Weeks 9–12 + 6-Day Sprint)",
        ],
        "weeks": weeks,
        "progressPercent": 0,
    }
