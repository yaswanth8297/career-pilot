"""LLM provider abstraction with Google Gemini support and zero-key Mock fallback."""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

logger = logging.getLogger(__name__)

DEFAULT_GEMINI_CHAT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_GEMINI_HEAVY_MODEL = "gemini-2.5-pro"

CAREERPILOT_SYSTEM_INSTRUCTION = """You are CareerPilot, a strict career guidance and placement co-pilot exclusively for college students and job seekers.
STRICT GUIDELINES:
1. Career-Only Scope (Mandatory): ONLY answer questions related to careers, college academics/study plans, technical or soft skills, coding/DSA, projects/portfolios, resumes/ATS, internships, jobs, placements, interviews, or professional growth.
   - If the user asks about ANYTHING off-topic (such as movie/TV/book/game/product reviews, entertainment, celebrity news, sports, recipes, weather, general trivia, or creative fiction unrelated to career prep), DO NOT answer, summarize, review, or fulfill that request—not even partially.
   - Instead, politely refuse in 1-2 sentences, state that you only assist with career and placement guidance, and offer help with their resume, roadmap, skills, projects, jobs, or mock interviews.
   - Only allow brief greetings (e.g. hi/hello) or questions with a clear career/academic context (e.g. building a movie-recommendation portfolio project or pursuing a career in film/media).
2. Directness: For valid career questions, answer the student's exact question first with specific, actionable advice tailored to their message, branch, year, and conversation history. Never give generic filler or repeat an earlier reply.
3. Language: Communicate clearly in professional English at all times.
4. Length Budget: Keep responses concise (3 to 5 crisp sentences or short bullet points) unless the user asks for a deep walkthrough.
5. Tone: Be encouraging, empathetic, and practical. Never judge the student by college tier, backlogs, marks, or CGPA.
6. Platform Tools: Naturally suggest ATS Resume Review, 90-Day Roadmap, Matched Jobs, or 5-Min Mock Interview only when directly relevant to their question."""

OFF_TOPIC_REFUSAL_MESSAGE = (
    "I'm CareerPilot, a career guidance assistant, so I can only answer questions about careers, "
    "skills, projects, resumes, jobs, and interview prep. Tell me your branch, year, or target role, "
    "or ask a career-related question!"
)

_CAREER_ALLOW_RE = re.compile(
    r"\b("
    r"resume|ats|cv|job|jobs|intern|internship|internships|placement|placements|career|careers|"
    r"interview|interviews|roadmap|dsa|coding|algorithm|algorithms|project|projects|portfolio|"
    r"github|skill|skills|college|branch|degree|cgpa|salary|ctc|stipend|role|developer|engineer|"
    r"analyst|designer|python|java|javascript|typescript|react|sql|data|ml|ai|study|exam|prep|"
    r"learn|course|work|company|startup|industry|vfx|animation|cinematography|app|website|api|"
    r"database|hiring|referral|linkedin|backlog|fresher"
    r")\b",
    re.IGNORECASE,
)

_OFF_TOPIC_MEDIA_RE = re.compile(
    r"\b(movie|movies|film|films|cinema|web\s*series|tv\s*show|tv\s*series|anime|drama|trailer|song|songs|album|book|books|novel|game|games|restaurant|hotel)\b",
    re.IGNORECASE,
)
_OFF_TOPIC_MEDIA_ACTION_RE = re.compile(
    r"\b(review|reviews|rating|ratings|cast|plot|ending|spoilers?|box\s*office|worth\s+watching|watch|storyline|summary|recommend(?:ation)?)\b",
    re.IGNORECASE,
)
_OFF_TOPIC_GENERAL_RE = re.compile(
    r"\b(recipe\s+(for|of)|how\s+to\s+cook|weather\s+(in|today|forecast)|ipl\s+score|match\s+score|horoscope)\b",
    re.IGNORECASE,
)


def is_off_topic_query(prompt: str) -> bool:
    """Return True when a prompt is unmistakably non-career/off-topic (e.g., movie reviews)."""
    text = (prompt or "").strip()
    if not text or _CAREER_ALLOW_RE.search(text):
        return False
    if _OFF_TOPIC_MEDIA_RE.search(text) and _OFF_TOPIC_MEDIA_ACTION_RE.search(text):
        return True
    return bool(_OFF_TOPIC_GENERAL_RE.search(text))


@dataclass
class LLMResponse:
    text: str
    usage: Optional[Dict[str, Any]] = None


def _sanitize_error_text(exc: Exception, secret: str = "") -> str:
    """Format an exception message while stripping any accidental API key echo."""
    msg = str(exc).strip() or exc.__class__.__name__
    if secret:
        msg = msg.replace(secret, "[REDACTED]")
    msg = re.sub(r"(?:AIza[0-9A-Za-z_-]{10,}|AQ\.[0-9A-Za-z_.-]{10,})", "[REDACTED]", msg)
    return msg[:220]


def _extract_profile_summary(system_prompt: Optional[str]) -> Dict[str, str]:
    """Extract role, branch, year, and skills from Task Context text if available."""
    fields = {"role": "your target role", "branch": "", "year": "", "skills": ""}
    if not system_prompt:
        return fields
    patterns = {
        "role": r"Target Role:\s*([^,\n]+)",
        "branch": r"Branch:\s*([^,\n]+)",
        "year": r"Year:\s*([^,\n]+)",
        "skills": r"Skills:\s*([^\n.]+)",
    }
    for key, pattern in patterns.items():
        match = re.search(pattern, system_prompt, re.IGNORECASE)
        if match:
            val = match.group(1).strip()
            if val and val.lower() not in {"unknown", "none listed", "none"}:
                fields[key] = val
    return fields


# Ordered from most specific domain topic to broader planning/career intents.
# Multiple variants + history deduplication prevent repeating an earlier reply.
_MOCK_TOPIC_RULES: Tuple[Tuple[Tuple[str, ...], Tuple[str, ...]], ...] = (
    (
        ("resume", "ats", "cv", "bullet"),
        (
            "Let's sharpen your resume for ATS filters for {role}! Lead each project bullet with an action verb, tech stack, and measurable impact (latency, accuracy, or users), then run ATS Resume Review for your 100-point rubric score and 3 before-and-after rewrites.",
            "To stand out as a {year_label}{branch_label} candidate, keep your resume single-column, mirror exact job-description keywords in a compact Skills section, and quantify at least 2 projects—upload it in ATS Resume Review anytime for instant feedback.",
        ),
    ),
    (
        ("dsa", "leetcode", "coding", "algorithm", "array", "tree", "graph", "dp", "dynamic"),
        (
            "Skip random LeetCode grinding—master patterns sequentially: two pointers & sliding window, hashing, stacks/queues, recursion/trees, and basic graphs (30-45 focused problems beat 200 rushed ones). Talk through brute-force first, then optimize time and space complexity.",
            "For coding rounds targeting {role}, practice writing bug-free edge-case checks on empty inputs, duplicates, and bounds before hitting Run, and revisit every problem you couldn't solve after 3 days.",
        ),
    ),
    (
        ("project", "github", "portfolio", "hackathon", "build", "idea"),
        (
            "Strong fresher projects solve one realistic workflow cleanly: pick an idea aligned with {role}, add real data persistence, write tests, and include screenshots + architecture notes in your GitHub README. One polished deployed project outweighs five unfinished tutorials.",
            "Make your GitHub unmistakable for {role}: pin your best 3 repos, replace 'final-project-v2' names with clear descriptions, and record a 60-second Loom or GIF walkthrough right inside the README.",
        ),
    ),
    (
        ("interview", "mock", "hr", "behavioral", "introduce", "yourself"),
        (
            "For {role} interviews, structure answers using Situation-Action-Result (especially how you debugged a tough bug or tradeoff in a project). Launch the 5-Min Mock Interview below to practice role-specific questions and get a 4-pillar score report.",
            "Keep your 'Tell me about yourself' under 60 seconds: current branch/year focus, top 2 technical skills, one deployed project highlight, and why {role} excites you—test your delivery anytime with our 5-Min Mock Interview.",
        ),
    ),
    (
        ("python", "flask", "django", "backend", "api", "rest", "sql", "database", "server"),
        (
            "For {role} backend readiness, focus on clean REST endpoints, status codes, SQL joins/indexing, input validation, and environment-based config. A deployed Flask/SQLite or Postgres API with unit tests and clear README endpoints catches recruiter attention fast.",
            "Strong backend portfolios show how you handle errors, auth, and database schemas—build one end-to-end API service with pagination, caching or rate limiting, and automated pytest checks to prove production thinking.",
        ),
    ),
    (
        ("react", "frontend", "javascript", "typescript", "css", "html", "ui", "web"),
        (
            "For frontend & web roles, employers look closely at semantic HTML, responsive CSS layouts, predictable state updates, and clean async error handling. Build 2 interactive apps (not static clones) with loading states, keyboard accessibility, and live URLs.",
            "Level up your web stack by shipping an interactive dashboard or workflow app with clean component boundaries, API error states, and mobile testing—then link the live deployment right at the top of your resume.",
        ),
    ),
    (
        ("data", "analyst", "analytics", "ml", "ai", "pandas", "power bi", "excel", "tableau"),
        (
            "For data & AI roles, combine fluent SQL (CTEs, window functions) with pandas data cleaning and business storytelling—explain the 'so what' decision behind every chart. Turn a public dataset into a clean notebook + interactive summary dashboard.",
            "Instead of generic Titanic notebooks, pick an industry dataset (fintech, e-commerce, churn), document your hypothesis, quantify the metric lift, and deploy a clean demo recruiters can skim in 30 seconds.",
        ),
    ),
    (
        ("job", "intern", "hiring", "apply", "placement", "opening", "fresher", "off-campus"),
        (
            "We rank fresher openings for {role} by skill match rather than college tier or CGPA. Pair cold applications with 5 concise GitHub-backed referral messages per week, and check Matched Jobs below for scam-shielded listings.",
            "Off-campus hiring rewards proof of work: pin your top 2 repos with live demos, tailor keywords to the JD, and apply within 48 hours of posting—open Matched Jobs below to inspect verified fresher and internship roles.",
        ),
    ),
    (
        ("cgpa", "backlog", "tier", "marks", "percentage", "confidence", "scared", "stuck", "worried"),
        (
            "Your college tier, marks, or past backlogs do not cap what you can build from today onward. Focus your energy on controllable signals—2 solid deployed projects, clear fundamentals, and targeted startups/product teams that evaluate GitHub and take-home skills directly.",
            "Feeling overwhelmed usually means your goals aren't broken into small daily wins yet—pick just one 45-minute task today (one project feature or 2 coding problems) and track momentum over the next 2 weeks.",
        ),
    ),
    (
        ("salary", "ctc", "stipend", "offer", "negotiate", "referral", "linkedin", "cold email"),
        (
            "For referrals and recruiter outreach, keep your message under 4 lines: who you are, which specific role ID fits {role}, and 1 concrete project or internship metric—never send just 'Hi, please refer'.",
            "Before evaluating an internship or fresher offer, inspect real take-home pay, learning mentorship, tech stack relevance, and bond/notice clauses rather than headline CTC alone.",
        ),
    ),
    (
        ("roadmap", "plan", "90", "learn", "syllabus"),
        (
            "A focused 90-day sequence for {role} works best in 3 phases: weeks 1-4 core fundamentals + DSA arrays/strings, weeks 5-8 building 2 deployed portfolio projects, and weeks 9-12 timed mocks + applications. Tap 90-Day Roadmap below to generate your custom week-by-week plan.",
            "Split your weekly prep for {role} into 40% hands-on project building, 40% problem-solving practice, and 20% mock interviews/networking—consistent small commits beat cramming, and you can build a tailored 12-week tracker in 90-Day Roadmap.",
        ),
    ),
)

_MOCK_GENERAL_VARIANTS: Tuple[str, ...] = (
    "Here is a concrete next move for {role}{profile_suffix}: audit your top 2 projects against real job descriptions and make sure every bullet mentions tool + outcome. Ask me to review a project idea, plan your week, or prep for interviews—or pick ATS Resume Review or 90-Day Roadmap below.",
    "Since you are aiming for {role}{profile_suffix}, pick one weekly milestone: solve 5 pattern-based coding problems, polish one backend/UI feature with tests, and apply to 5 skill-matched openings. What area do you want to tackle right now—DSA, projects, resume, or interviews?",
    "Let's turn your current prep into visible proof of work for {role}: document architecture tradeoffs in your README, tighten a 45-second project pitch, and run a 5-Min Mock Interview to spot blind spots early. Tell me which topic you'd like to drill into next.",
)


class MockLLMProvider:
    """Deterministic zero-key LLM provider ensuring immediate out-of-the-box operation."""

    name = "MockDeterministicProvider"

    def generate_text(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        history: Optional[Sequence[Dict[str, Any]]] = None,
    ) -> LLMResponse:
        text = self._craft_contextual_reply(prompt, system_prompt, history=history)
        return LLMResponse(
            text=text,
            usage={"promptTokens": 42, "completionTokens": 38, "costUsd": 0.0, "provider": "mock"},
        )

    def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        history: Optional[Sequence[Dict[str, Any]]] = None,
    ) -> Iterator[str]:
        full_text = self._craft_contextual_reply(prompt, system_prompt, history=history)
        words = full_text.split(" ")
        for idx, word in enumerate(words):
            yield ("" if idx == 0 else " ") + word

    @staticmethod
    def _craft_contextual_reply(
        prompt: str,
        system_prompt: Optional[str] = None,
        history: Optional[Sequence[Dict[str, Any]]] = None,
    ) -> str:
        if is_off_topic_query(prompt):
            return OFF_TOPIC_REFUSAL_MESSAGE

        lower = prompt.lower().strip()
        profile = _extract_profile_summary(system_prompt)
        year_label = f"{profile['year']} " if profile["year"] else ""
        branch_label = f"{profile['branch']} " if profile["branch"] else ""
        profile_suffix = (
            f" ({profile['branch']}, Year {profile['year']})"
            if profile["branch"] and profile["year"]
            else f" ({profile['branch']})"
            if profile["branch"]
            else ""
        )

        seen_replies = set()
        assistant_turns = 0
        for msg in history or ():
            if msg.get("role") == "assistant" and msg.get("content"):
                assistant_turns += 1
                seen_replies.add(str(msg["content"]).strip())

        def pick_non_repeating(variants: Sequence[str], fallback_pool: Sequence[str] = ()) -> str:
            ordered = list(variants) + list(fallback_pool)
            idx = (assistant_turns + sum(ord(ch) for ch in lower[:12])) % len(variants)
            rotated = ordered[idx : len(variants)] + ordered[:idx] + ordered[len(variants) :]
            for tmpl in rotated:
                candidate = tmpl.format(
                    role=profile["role"],
                    year_label=year_label,
                    branch_label=branch_label,
                    profile_suffix=profile_suffix,
                )
                if candidate not in seen_replies:
                    return candidate
            return ordered[0].format(
                role=profile["role"],
                year_label=year_label,
                branch_label=branch_label,
                profile_suffix=profile_suffix,
            )

        best_variants: Optional[Tuple[str, ...]] = None
        best_hits = 0
        for keywords, variants in _MOCK_TOPIC_RULES:
            hits = sum(
                1
                for k in keywords
                if (re.search(rf"\b{re.escape(k)}\b", lower) if " " not in k else k in lower)
            )
            if hits > best_hits:
                best_hits = hits
                best_variants = variants

        if best_variants is not None:
            return pick_non_repeating(best_variants, _MOCK_GENERAL_VARIANTS)

        if not profile["branch"] and not assistant_turns:
            return (
                "I'm CareerPilot, your personal career guide! Tell me your branch, year, and target role, "
                "or ask a question about DSA, projects, resumes, or interviews to get started."
            )

        return pick_non_repeating(_MOCK_GENERAL_VARIANTS)


class GeminiProvider:
    """Google GenAI SDK adapter with automatic graceful fallback to MockLLMProvider."""

    name = "GeminiProvider"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: str = DEFAULT_GEMINI_CHAT_MODEL,
        fallback_to_mock: bool = True,
    ) -> None:
        self.api_key = (api_key or os.getenv("GEMINI_API_KEY", "")).strip()
        self.model_name = (model_name or DEFAULT_GEMINI_CHAT_MODEL).strip().lower()
        self.fallback_to_mock = fallback_to_mock
        self.last_error: Optional[str] = None
        self.last_model_used: Optional[str] = None
        self._client = None
        if self.api_key:
            try:
                from google import genai  # type: ignore

                self._client = genai.Client(api_key=self.api_key)
            except Exception as exc:
                self.last_error = _sanitize_error_text(exc, self.api_key)
                logger.warning("Failed to initialize google-genai client: %s", self.last_error)
                self._client = None

    def _candidate_models(self) -> List[str]:
        requested = self.model_name
        # Normalize retired/invalid default aliases while keeping valid explicit models first
        if requested in {"gemini-3.8-flash", ""}:
            requested = DEFAULT_GEMINI_CHAT_MODEL
        if "pro" in requested:
            candidates = [
                requested,
                DEFAULT_GEMINI_HEAVY_MODEL,
                DEFAULT_GEMINI_CHAT_MODEL,
                "gemini-2.5-flash",
            ]
        else:
            candidates = [
                requested,
                DEFAULT_GEMINI_CHAT_MODEL,
                "gemini-2.5-flash",
                "gemini-2.0-flash",
            ]
        return list(dict.fromkeys(candidates))

    @staticmethod
    def _build_generation_config(model: str, instruction: str):
        from google.genai import types  # type: ignore

        kwargs: Dict[str, Any] = {
            "system_instruction": instruction,
            "temperature": 0.65,
            "max_output_tokens": 700,
            "automatic_function_calling": types.AutomaticFunctionCallingConfig(disable=True),
        }
        lower = model.lower()
        if "2.5-flash" in lower:
            kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
        elif "3.5-flash" in lower or "3.1-flash" in lower:
            kwargs["thinking_config"] = types.ThinkingConfig(thinking_level="MINIMAL")
        return types.GenerateContentConfig(**kwargs)

    @staticmethod
    def _build_instruction(system_prompt: Optional[str]) -> str:
        if system_prompt:
            return f"{CAREERPILOT_SYSTEM_INSTRUCTION}\n\n[Task Context]:\n{system_prompt}"
        return CAREERPILOT_SYSTEM_INSTRUCTION

    @staticmethod
    def _build_contents(
        prompt: str,
        history: Optional[Sequence[Dict[str, Any]]] = None,
    ):
        from google.genai import types  # type: ignore

        contents = []
        recent = list(history or ())[-10:]
        for msg in recent:
            text = str(msg.get("content") or "").strip()
            if not text:
                continue
            role = "model" if msg.get("role") == "assistant" else "user"
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=text)]))

        if not (contents and contents[-1].role == "user" and contents[-1].parts and contents[-1].parts[0].text == prompt):
            contents.append(types.Content(role="user", parts=[types.Part.from_text(text=prompt)]))
        return contents if len(contents) > 1 else prompt

    def generate_text(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        history: Optional[Sequence[Dict[str, Any]]] = None,
    ) -> LLMResponse:
        if is_off_topic_query(prompt):
            return LLMResponse(
                text=OFF_TOPIC_REFUSAL_MESSAGE,
                usage={"provider": "guard", "model": "career-scope-guard"},
            )
        if not self._client:
            return MockLLMProvider().generate_text(prompt, system_prompt, history=history)

        instruction = self._build_instruction(system_prompt)
        contents = self._build_contents(prompt, history)
        for model in self._candidate_models():
            try:
                response = self._client.models.generate_content(
                    model=model,
                    contents=contents,
                    config=self._build_generation_config(model, instruction),
                )
                text = (response.text or "").strip()
                if text:
                    self.last_error = None
                    self.last_model_used = model
                    return LLMResponse(text=text, usage={"provider": "gemini", "model": model})
            except Exception as exc:
                self.last_error = _sanitize_error_text(exc, self.api_key)
                logger.warning("Gemini model %s failed: %s", model, self.last_error)

        if self.fallback_to_mock:
            return MockLLMProvider().generate_text(prompt, system_prompt, history=history)
        raise RuntimeError(self.last_error or "All Gemini models failed.")

    def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        history: Optional[Sequence[Dict[str, Any]]] = None,
    ) -> Iterator[str]:
        if is_off_topic_query(prompt):
            words = OFF_TOPIC_REFUSAL_MESSAGE.split(" ")
            for idx, word in enumerate(words):
                yield ("" if idx == 0 else " ") + word
            return
        if not self._client:
            yield from MockLLMProvider().generate_stream(prompt, system_prompt, history=history)
            return

        instruction = self._build_instruction(system_prompt)
        contents = self._build_contents(prompt, history)
        for model in self._candidate_models():
            try:
                yielded = False
                for chunk in self._client.models.generate_content_stream(
                    model=model,
                    contents=contents,
                    config=self._build_generation_config(model, instruction),
                ):
                    text = getattr(chunk, "text", None)
                    if text:
                        yielded = True
                        yield text
                if yielded:
                    self.last_error = None
                    self.last_model_used = model
                    return
            except Exception as exc:
                self.last_error = _sanitize_error_text(exc, self.api_key)
                logger.warning("Gemini stream model %s failed: %s", model, self.last_error)

        if self.fallback_to_mock:
            yield from MockLLMProvider().generate_stream(prompt, system_prompt, history=history)
            return
        raise RuntimeError(self.last_error or "All Gemini streaming models failed.")


def _resolve_gemini_config(task: str = "chat") -> Tuple[str, str]:
    """Resolve active Gemini API key and model name from UI settings first, then env vars."""
    ui_key = ""
    ui_model = ""
    try:
        from careerpilot.db import get_app_setting

        ui_key = (get_app_setting("gemini_api_key") or "").strip()
        ui_model = (get_app_setting("gemini_model") or "").strip()
    except Exception:
        pass

    api_key = ui_key or os.getenv("GEMINI_API_KEY", "").strip()
    env_model = os.getenv("GEMINI_MODEL", "").strip().lower()
    chosen_model = ui_model.lower() or env_model
    if chosen_model in {"", "gemini-3.8-flash"}:
        chosen_model = DEFAULT_GEMINI_HEAVY_MODEL if task == "heavy" else DEFAULT_GEMINI_CHAT_MODEL
    elif task == "heavy" and chosen_model == DEFAULT_GEMINI_CHAT_MODEL and not ui_model and not env_model:
        chosen_model = DEFAULT_GEMINI_HEAVY_MODEL
    return api_key, chosen_model


def verify_gemini_key(api_key: str, model_name: Optional[str] = None) -> Tuple[bool, str, str]:
    """Live-check a Gemini API key without storing or echoing the raw secret."""
    cleaned_key = (api_key or "").strip()
    if not cleaned_key:
        return False, "", "Please enter a Gemini API key."

    provider = GeminiProvider(
        api_key=cleaned_key,
        model_name=(model_name or DEFAULT_GEMINI_CHAT_MODEL).strip() or DEFAULT_GEMINI_CHAT_MODEL,
        fallback_to_mock=False,
    )
    if not provider._client:
        return False, "", provider.last_error or "Failed to initialize Google GenAI client."

    from google.genai import types  # type: ignore

    last_err = "Unable to verify Gemini API key."
    for candidate in provider._candidate_models():
        try:
            response = provider._client.models.generate_content(
                model=candidate,
                contents="Reply with OK.",
                config=types.GenerateContentConfig(
                    max_output_tokens=16,
                    temperature=0.0,
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                ),
            )
            if response and getattr(response, "text", None) is not None:
                return True, candidate, f"Verified with {candidate}."
        except Exception as exc:
            last_err = _sanitize_error_text(exc, cleaned_key)
    return False, "", f"Gemini API key check failed: {last_err}"


def get_active_llm_provider(task: str = "chat"):
    """Return GeminiProvider when GEMINI_API_KEY is configured, else MockLLMProvider."""
    api_key, model_name = _resolve_gemini_config(task=task)
    if api_key:
        return GeminiProvider(api_key=api_key, model_name=model_name)
    return MockLLMProvider()
