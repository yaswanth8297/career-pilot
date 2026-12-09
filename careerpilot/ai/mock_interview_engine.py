"""4-pillar mock interview evaluator with questionId matching and concept-aware scoring."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from careerpilot.data.interview_questions import (
    CATEGORY_FALLBACK_TECHNICAL,
    INTERVIEW_QUESTIONS,
    get_interview_questions_for_role,
)
from careerpilot.data.role_templates import resolve_role_key

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "do", "does", "for",
    "from", "have", "how", "i", "if", "in", "into", "is", "it", "its", "more", "most",
    "my", "not", "of", "on", "or", "our", "so", "such", "than", "that", "the", "their",
    "them", "then", "there", "these", "they", "this", "to", "use", "used", "using", "vs",
    "was", "we", "what", "when", "where", "which", "while", "who", "why", "with", "you", "your",
}

_OWNERSHIP_SIGNALS = (
    "i built", "i implemented", "i designed", "i created", "i developed", "i tested",
    "i fixed", "i optimized", "i analyzed", "i led", "i managed", "i resolved",
    "i used", "i chose", "i prefer", "i measure", "i check", "i ensure", "my role",
    "we built", "we achieved",
)

_HEDGING_SIGNALS = (
    "i don't know", "dont know", "not sure", "no idea", "maybe", "i guess", "cannot remember",
)

_REASONING_MARKERS = (
    "because", "therefore", "since", "so that", "for example", "such as", "specifically",
    "whereas", "while", "unlike", "compared to", "first", "second", "finally", "result",
    "impact", "reduced", "improved", "achieved", "prevents", "ensures", "means",
)


def _tokenize(text: str) -> List[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _concept_tokens(question: Dict[str, Any]) -> Tuple[List[str], set[str]]:
    expected = [str(kw).lower().strip() for kw in question.get("expectedKeywords", []) if str(kw).strip()]
    ideal = str(question.get("sampleIdealAnswer") or "").lower()
    ideal_terms = {
        tok for tok in _tokenize(ideal)
        if len(tok) >= 4 and tok not in _STOPWORDS
    }
    return expected, ideal_terms


def _score_single_answer(text: str, question: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    cleaned = text.strip()
    lower = cleaned.lower()
    words = _tokenize(lower)

    if not cleaned or lower == "skipped" or len(words) < 3:
        return {
            "answered": False,
            "content": 0.0,
            "clarity": 0.0,
            "confidence": 0.0,
            "communication": 0.0,
            "matchedKeywords": [],
            "missingKeywords": list(question.get("expectedKeywords", [])[:3]) if question else [],
            "hadHedging": False,
            "hadReasoning": False,
            "hadOwnership": False,
        }

    word_set = set(words)
    unique_ratio = len(word_set) / max(1, len(words))

    matched_keywords: List[str] = []
    missing_keywords: List[str] = []
    ideal_overlap = 0

    if question:
        expected_kws, ideal_terms = _concept_tokens(question)
        for kw in expected_kws:
            kw_parts = [p for p in _tokenize(kw) if p not in _STOPWORDS]
            # Match either exact phrase or majority of multi-word concept tokens
            if kw in lower or (
                kw_parts and sum(1 for p in kw_parts if p in lower) >= max(1, len(kw_parts) - (1 if len(kw_parts) > 2 else 0))
            ):
                matched_keywords.append(kw)
            else:
                missing_keywords.append(kw)

        ideal_overlap = sum(1 for term in ideal_terms if term in word_set)

    # 1. Content Accuracy: driven by concept/keyword alignment, not raw length
    kw_count = len(matched_keywords)
    if question and question.get("expectedKeywords"):
        kw_ratio = kw_count / len(question["expectedKeywords"])
    else:
        kw_ratio = 0.0

    # Reward relevant concepts & ideal terminology; penalize long off-topic padding
    concept_pts = min(6.5, kw_ratio * 6.5 + min(2.0, ideal_overlap * 0.45))
    relevance_bonus = 1.5 if (kw_count >= 1 or ideal_overlap >= 3) else 0.0
    if len(words) > 90 and kw_count == 0 and ideal_overlap < 2:
        # Long rambling answer without relevant domain terms stays low
        content_score = 3.0
    elif kw_count == 0 and ideal_overlap == 0:
        content_score = 2.5 if len(words) >= 8 else 2.0
    else:
        content_score = 2.0 + concept_pts + relevance_bonus

    # 2. Clarity: structure, sentence completeness, non-repetitive explanation
    has_reasoning = any(marker in lower for marker in _REASONING_MARKERS)
    sentence_count = len([s for s in re.split(r"[.!?;\n]+", cleaned) if len(s.strip()) >= 8])
    clarity_score = 4.0
    if kw_count >= 1 or ideal_overlap >= 2:
        clarity_score += 2.0
    if has_reasoning:
        clarity_score += 1.5
    if sentence_count >= 2 or len(words) >= 12:
        clarity_score += 1.0
    if unique_ratio >= 0.55:
        clarity_score += 1.0
    if unique_ratio < 0.35 and len(words) > 25:
        clarity_score -= 1.5

    # 3. Confidence: decisive statements, ownership, concrete numbers/examples, low hedging
    had_ownership = any(sig in lower for sig in _OWNERSHIP_SIGNALS)
    had_hedging = any(sig in lower for sig in _HEDGING_SIGNALS)
    has_metrics = bool(re.search(r"\b\d+(?:\.\d+)?(?:%|ms|s|k|x|\+|mpa|mm)?\b", lower))
    confidence_score = 4.5
    if kw_count >= 1 or ideal_overlap >= 2:
        confidence_score += 1.5
    if had_ownership:
        confidence_score += 2.0
    if has_metrics:
        confidence_score += 1.0
    if len(words) >= 10 and not had_hedging:
        confidence_score += 0.5
    if had_hedging:
        confidence_score -= 2.5

    # 4. Communication: examples, contrast/tradeoffs, organized delivery
    has_example_or_outcome = any(
        m in lower for m in ("for example", "such as", "specifically", "result", "outcome", "achieved", "reduced", "improved", "when ")
    )
    comm_score = 4.5
    if kw_count >= 1 or ideal_overlap >= 2:
        comm_score += 1.5
    if has_reasoning:
        comm_score += 1.5
    if has_example_or_outcome:
        comm_score += 1.5
    if sentence_count >= 2 or (8 <= len(words) <= 120):
        comm_score += 0.5

    return {
        "answered": True,
        "content": round(min(10.0, max(1.0, content_score)), 1),
        "clarity": round(min(10.0, max(1.0, clarity_score)), 1),
        "confidence": round(min(10.0, max(1.0, confidence_score)), 1),
        "communication": round(min(10.0, max(1.0, comm_score)), 1),
        "matchedKeywords": matched_keywords,
        "missingKeywords": missing_keywords[:3],
        "hadHedging": had_hedging,
        "hadReasoning": has_reasoning,
        "hadOwnership": had_ownership,
    }


def evaluate_interview_session(
    session_id: str,
    role_id: str = "software-developer",
    answers: List[Dict[str, Any]] | None = None,
) -> Dict[str, Any]:
    """Score answers across Accuracy, Clarity, Confidence, and Communication by questionId."""
    resolved_role = resolve_role_key(role_id)
    expected_questions = get_interview_questions_for_role(resolved_role)
    answers = answers or []

    all_bank: Dict[str, Dict[str, Any]] = {q["id"]: q for q in INTERVIEW_QUESTIONS}
    for fb_list in CATEGORY_FALLBACK_TECHNICAL.values():
        for q in fb_list:
            all_bank[q["id"]] = q
    expected_by_id: Dict[str, Tuple[int, Dict[str, Any]]] = {
        q["id"]: (idx, q) for idx, q in enumerate(expected_questions)
    }

    # Map submitted answers to their matching question (by questionId first, fallback to index)
    answer_by_expected_idx: Dict[int, str] = {}
    extra_pairs: List[Tuple[Optional[Dict[str, Any]], str]] = []

    for pos, ans in enumerate(answers):
        qid = str(ans.get("questionId") or "").strip()
        raw_text = str(ans.get("userAnswer") or "").strip()
        if qid and qid in expected_by_id:
            idx, _ = expected_by_id[qid]
            answer_by_expected_idx[idx] = raw_text
        elif qid and qid in all_bank:
            extra_pairs.append((all_bank[qid], raw_text))
        elif not qid and pos < len(expected_questions):
            answer_by_expected_idx[pos] = raw_text
        else:
            fallback_q = expected_questions[pos] if pos < len(expected_questions) else None
            extra_pairs.append((fallback_q, raw_text))

    # Build evaluation list aligned with expected questions (or submitted extra questions)
    eval_items: List[Tuple[int, Optional[Dict[str, Any]], Dict[str, Any]]] = []
    if expected_questions and (answer_by_expected_idx or not extra_pairs):
        for idx, q in enumerate(expected_questions):
            ans_text = answer_by_expected_idx.get(idx, "")
            eval_items.append((idx, q, _score_single_answer(ans_text, q)))
    for extra_q, ans_text in extra_pairs:
        eval_items.append((len(eval_items), extra_q, _score_single_answer(ans_text, extra_q)))

    answered_items = [item for item in eval_items if item[2]["answered"]]
    skipped_count = len(eval_items) - len(answered_items)

    # Empty or all-skipped submission
    if not answers or not answered_items:
        first_q = expected_questions[0] if expected_questions else None
        return {
            "sessionId": session_id,
            "overallScore": 0.0,
            "contentAccuracyScore": 0.0,
            "clarityScore": 0.0,
            "confidenceScore": 0.0,
            "communicationScore": 0.0,
            "strengths": [
                "No answers were provided in this session yet.",
            ],
            "improvements": [
                "Provide responses to the interview questions before submitting so we can evaluate your technical accuracy and clarity.",
                "Even a concise 2–3 sentence explanation covering key terms and an example earns meaningful feedback.",
                "Use the voice dictation or text box to answer all 5 questions in your next attempt.",
            ],
            "weakestQuestionIndex": 0,
            "idealAnswerForWeakest": (
                first_q["sampleIdealAnswer"]
                if first_q
                else "Focus on clear cause-and-effect reasoning with the STAR framework."
            ),
            "nextRoadmapAction": "Review your Week 10–12 interview prep tasks in your 90-day roadmap before retrying.",
            "questionResults": [
                {
                    "questionId": q["id"],
                    "question": q["question"],
                    "category": q["category"],
                    "answered": False,
                    "isSkipped": True,
                    "score": 0.0,
                    "matchedKeywords": [],
                    "missingKeywords": list(q.get("expectedKeywords", [])[:3]),
                }
                for q in expected_questions
            ],
            "createdAt": datetime.now(timezone.utc).isoformat(),
        }

    total_content = sum(item[2]["content"] for item in eval_items)
    total_clarity = sum(item[2]["clarity"] for item in eval_items)
    total_confidence = sum(item[2]["confidence"] for item in eval_items)
    total_comm = sum(item[2]["communication"] for item in eval_items)

    denom = max(1, len(eval_items))
    avg_content = round(total_content / denom, 1)
    avg_clarity = round(total_clarity / denom, 1)
    avg_confidence = round(total_confidence / denom, 1)
    avg_comm = round(total_comm / denom, 1)
    overall = round((avg_content + avg_clarity + avg_confidence + avg_comm) / 4.0, 1)

    weakest_idx = 0
    lowest_q_avg = 999.0
    weakest_result: Optional[Dict[str, Any]] = None
    weakest_q: Optional[Dict[str, Any]] = None

    for idx, q, res in eval_items:
        q_avg = (res["content"] + res["clarity"] + res["confidence"] + res["communication"]) / 4.0
        if q_avg < lowest_q_avg:
            lowest_q_avg = q_avg
            weakest_idx = idx
            weakest_result = res
            weakest_q = q

    # Honest, data-driven strengths
    strengths: List[str] = []
    matched_concepts_total = sum(len(item[2]["matchedKeywords"]) for item in answered_items)
    if matched_concepts_total >= 3:
        strengths.append(f"Demonstrated solid domain knowledge by addressing {matched_concepts_total} expected technical concepts.")
    elif avg_content >= 6.0:
        strengths.append("Relevant conceptual understanding across the questions you answered.")

    if any(item[2]["hadOwnership"] for item in answered_items):
        strengths.append("Took clear individual ownership using concrete implementation examples.")
    if any(item[2]["hadReasoning"] for item in answered_items):
        strengths.append("Used clear cause-and-effect reasoning and structured explanations.")
    if len(answered_items) == len(eval_items):
        strengths.append(f"Completed all {len(eval_items)} questions without skipping.")
    while len(strengths) < 3:
        fallback_strength = (
            f"Attempted {len(answered_items)} of {len(eval_items)} questions within the 5-minute interview window."
            if len(strengths) == 0
            else "Provided concise, direct responses focused on the question asked."
            if len(strengths) == 1
            else "Consistent terminology across your submitted responses."
        )
        strengths.append(fallback_strength)

    # Specific, actionable improvements
    improvements: List[str] = []
    if skipped_count > 0:
        improvements.append(
            f"You skipped or left {skipped_count} question(s) unanswered—attempting even a brief answer raises your overall rating."
        )
    if weakest_q and weakest_result and weakest_result["missingKeywords"]:
        missing_str = ", ".join(weakest_result["missingKeywords"][:3])
        improvements.append(
            f"On \"{weakest_q['category']}\" ({weakest_q['question'][:55]}...), include key concepts like: {missing_str}."
        )
    if avg_confidence < 7.0 or any(item[2]["hadHedging"] for item in answered_items):
        improvements.append("Avoid hedging phrases and frame project answers with decisive ownership (Situation → Action → Result).")
    if avg_comm < 7.5:
        improvements.append("Back up definitions with a concrete real-world example or measurable outcome.")
    while len(improvements) < 3:
        improvements.append("Compare your response against the sample model answer below to tighten technical depth.")

    question_results = []
    for idx, q, res in eval_items:
        q_avg = round((res["content"] + res["clarity"] + res["confidence"] + res["communication"]) / 4.0, 1)
        question_results.append({
            "questionId": q["id"] if q else f"q-{idx + 1}",
            "question": q["question"] if q else "",
            "category": q["category"] if q else "",
            "answered": res["answered"],
            "isSkipped": not res["answered"],
            "score": q_avg if res["answered"] else 0.0,
            "matchedKeywords": res["matchedKeywords"],
            "missingKeywords": res["missingKeywords"],
        })

    return {
        "sessionId": session_id,
        "overallScore": overall,
        "contentAccuracyScore": avg_content,
        "clarityScore": avg_clarity,
        "confidenceScore": avg_confidence,
        "communicationScore": avg_comm,
        "strengths": strengths[:3],
        "improvements": improvements[:3],
        "weakestQuestionIndex": weakest_idx,
        "idealAnswerForWeakest": (
            weakest_q["sampleIdealAnswer"]
            if weakest_q
            else "Focus on clear cause-and-effect reasoning with the STAR framework."
        ),
        "nextRoadmapAction": "Review your interview prep tasks in the final phase of your 90-day roadmap.",
        "questionResults": question_results,
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }
