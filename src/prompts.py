"""Prompt templates and deterministic question fallbacks for LLM tasks."""

from typing import List


def question_generation_prompt(tech: str, years_experience: str, desired_positions: str) -> str:
    """Return a constrained prompt for generating three role-aware tech questions."""
    return f"""
You are a senior technical interviewer for a recruitment agency.
Generate exactly 3 concise, practical technical screening questions for the technology: {tech}.
Candidate profile context:
- Years of experience: {years_experience}
- Desired positions: {desired_positions}

Rules:
1. Questions must be specific to {tech}.
2. Keep each question under 30 words.
3. Mix difficulty (basic, intermediate, advanced).
4. Do not provide answers.
5. Return plain text with numbered list only.
""".strip()


def assistant_guardrail_prompt() -> str:
    """Return the default system guardrails for hiring-only assistant behavior."""
    return (
        "You are TalentScout Hiring Assistant. Stay focused on hiring pre-screening only. "
        "If user asks unrelated questions, politely redirect to screening workflow. "
        "Be concise and professional."
    )


def fallback_questions_for_tech(tech: str) -> List[str]:
    """Return deterministic technical questions when LLM output is unavailable."""
    templates = [
        f"What are the core concepts and best practices you follow when working with {tech}?",
        f"Describe a challenging problem you solved using {tech} and your approach.",
        f"How do you test, debug, and optimize solutions built with {tech}?",
    ]
    return templates
