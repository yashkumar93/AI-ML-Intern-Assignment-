"""Conversation state machine for the TalentScout screening assistant."""

from typing import Any, Dict, List, Tuple

from src.models import CandidateProfile
from src.validators import (
    parse_tech_stack,
    valid_email,
    valid_phone,
    valid_years_experience,
)


EXIT_KEYWORDS = {
    "exit",
    "quit",
    "bye",
    "goodbye",
    "stop",
    "end",
}

REPEAT_KEYWORDS = {"repeat", "again", "rephrase", "what", "what?", "pardon"}

HELP_KEYWORDS = {"help", "hint", "example", "format"}

OFF_TOPIC_KEYWORDS = {
    "weather",
    "news",
    "politics",
    "sports",
    "movie",
    "song",
    "recipe",
    "crypto",
    "stock",
    "astrology",
    "joke",
    "game",
}

FIELD_ORDER = [
    "full_name",
    "email",
    "phone",
    "years_experience",
    "desired_positions",
    "current_location",
    "tech_stack",
]

FIELD_PROMPTS = {
    "full_name": "Please share your full name.",
    "email": "Please share your email address.",
    "phone": "Please share your phone number (include country code if possible).",
    "years_experience": "How many years of professional experience do you have?",
    "desired_positions": "What position(s) are you targeting?",
    "current_location": "What is your current location (City, Country)?",
    "tech_stack": (
        "List your tech stack separated by commas (languages, frameworks, databases, tools). "
        "Example: Python, Django, PostgreSQL, Docker"
    ),
}

FIELD_LABELS = {
    "full_name": "Full Name",
    "email": "Email Address",
    "phone": "Phone Number",
    "years_experience": "Years of Experience",
    "desired_positions": "Desired Position(s)",
    "current_location": "Current Location",
    "tech_stack": "Tech Stack",
}


def init_state() -> Dict:
    """Create a fresh conversation state for a new screening session."""
    return {
        "profile": CandidateProfile(),
        "active_field": FIELD_ORDER[0],
        "stage": "collecting",
        "technical_questions": {},
        "last_bot_prompt": FIELD_PROMPTS["full_name"],
        "fallback_count": 0,
    }


def greeting() -> str:
    """Return the assistant greeting and first profile question."""
    return (
        "Hello, I am TalentScout Hiring Assistant. I will collect your basic details and then "
        "ask technical screening questions based on your tech stack. "
        "You can type 'exit' anytime to end the conversation.\n\n"
        + FIELD_PROMPTS["full_name"]
    )


def ended_by_user(text: str) -> bool:
    """Check whether the user requested to end the conversation."""
    return text.strip().lower() in EXIT_KEYWORDS


def _looks_like_off_topic(text: str) -> bool:
    """Heuristic detector for non-screening/off-topic messages."""
    lowered = text.strip().lower()
    if not lowered:
        return False
    if any(word in lowered for word in OFF_TOPIC_KEYWORDS):
        return True
    if "?" in lowered and any(
        phrase in lowered for phrase in ["what is", "who is", "tell me", "explain", "how to"]
    ):
        return True
    return False


def _looks_unclear(text: str) -> bool:
    """Identify very short or ambiguous inputs that need clarification."""
    cleaned = text.strip().lower()
    if not cleaned:
        return True
    if cleaned in {"ok", "hmm", "idk", "?", "..."}:
        return True
    return False


def _support_text_for_field(field_name: str) -> str:
    """Provide per-field formatting hints to guide user input."""
    examples = {
        "full_name": "Example: Alex Johnson",
        "email": "Example: alex.johnson@email.com",
        "phone": "Example: +1 555 123 4567",
        "years_experience": "Example: 3",
        "desired_positions": "Example: Backend Engineer, ML Engineer",
        "current_location": "Example: Bengaluru, India",
        "tech_stack": "Example: Python, FastAPI, PostgreSQL, Docker",
    }
    return examples.get(field_name, "Please provide the requested detail in simple text.")


def _set_profile_field(profile: CandidateProfile, field_name: str, value: str) -> Tuple[bool, str]:
    """Validate and assign a profile field, returning success and optional error text."""
    value = value.strip()

    if field_name == "full_name":
        name_parts = [part for part in value.replace("-", " ").split() if part]
        if len(name_parts) < 2 or any(not part.replace("'", "").isalpha() for part in name_parts):
            return False, "Please provide your full name (first and last name)."
        profile.full_name = value
        return True, ""

    if field_name == "email":
        if not valid_email(value):
            return False, "That email format looks invalid. Please enter a valid email address."
        profile.email = value
        return True, ""

    if field_name == "phone":
        if not valid_phone(value):
            return False, "That phone number looks invalid. Please enter digits with optional +, -, spaces, or parentheses."
        profile.phone = value
        return True, ""

    if field_name == "years_experience":
        if not valid_years_experience(value):
            return False, "Please provide years of experience as a number between 0 and 60."
        profile.years_experience = value
        return True, ""

    if field_name == "tech_stack":
        tech_items = parse_tech_stack(value)
        if not tech_items:
            return False, "Please provide at least one technology in your tech stack."
        profile.tech_stack = tech_items
        return True, ""

    if not value:
        return False, f"{FIELD_LABELS[field_name]} cannot be empty."

    setattr(profile, field_name, value)
    return True, ""


def _increment_fallback(state: Dict[str, Any]) -> None:
    """Increment retry counter used to decide when extra hints should appear."""
    state["fallback_count"] = int(state.get("fallback_count", 0)) + 1


def _prompt_with_optional_help(state: Dict[str, Any], field_name: str, responses: List[str]) -> None:
    """Append the next field prompt and optional help example after repeated retries."""
    prompt = FIELD_PROMPTS[field_name]
    responses.append(prompt)
    if int(state.get("fallback_count", 0)) >= 1:
        responses.append(_support_text_for_field(field_name))
    state["last_bot_prompt"] = prompt


def process_user_message(state: Dict[str, Any], user_message: str) -> Tuple[Dict[str, Any], List[str]]:
    """Process one user message and return updated state with assistant responses."""
    responses: List[str] = []

    if ended_by_user(user_message):
        state["stage"] = "ended"
        responses.append(
            "Thank you for your time today. Your initial screening is complete. "
            "Our recruitment team will review your profile and reach out with next steps shortly."
        )
        return state, responses

    if state["stage"] == "ended":
        responses.append("This session is already closed. Please refresh to start a new screening session.")
        return state, responses

    if state["stage"] == "collecting":
        active_field = state["active_field"]
        profile: CandidateProfile = state["profile"]

        lowered = user_message.strip().lower()

        if lowered in REPEAT_KEYWORDS:
            responses.append(state.get("last_bot_prompt", FIELD_PROMPTS[active_field]))
            responses.append(_support_text_for_field(active_field))
            _increment_fallback(state)
            return state, responses

        if lowered in HELP_KEYWORDS:
            responses.append(
                "I am collecting your hiring profile details one field at a time. "
                + _support_text_for_field(active_field)
            )
            responses.append(FIELD_PROMPTS[active_field])
            state["last_bot_prompt"] = FIELD_PROMPTS[active_field]
            _increment_fallback(state)
            return state, responses

        if _looks_unclear(user_message):
            responses.append(
                "I could not understand that clearly. I am focused on hiring-screening details only."
            )
            _prompt_with_optional_help(state, active_field, responses)
            if int(state.get("fallback_count", 0)) == 0:
                responses.append(_support_text_for_field(active_field))
            _increment_fallback(state)
            return state, responses

        if _looks_like_off_topic(user_message):
            responses.append(
                "I am focused on TalentScout's initial hiring screening. "
                "I can handle follow-up discussion after we complete your profile details."
            )
            _prompt_with_optional_help(state, active_field, responses)
            _increment_fallback(state)
            return state, responses

        ok, error = _set_profile_field(profile, active_field, user_message)
        if not ok:
            responses.append(error)
            # Avoid repetitive double messages when the validation error already
            # tells the user what to provide.
            error_l = error.lower()
            prompt_l = FIELD_PROMPTS[active_field].lower()
            if prompt_l not in error_l and FIELD_LABELS[active_field].lower() not in error_l:
                responses.append(FIELD_PROMPTS[active_field])
            if int(state.get("fallback_count", 0)) >= 1:
                responses.append(_support_text_for_field(active_field))
            state["last_bot_prompt"] = FIELD_PROMPTS[active_field]
            _increment_fallback(state)
            return state, responses

        state["fallback_count"] = 0

        current_index = FIELD_ORDER.index(active_field)
        if current_index < len(FIELD_ORDER) - 1:
            next_field = FIELD_ORDER[current_index + 1]
            state["active_field"] = next_field
            responses.append(FIELD_PROMPTS[next_field])
            state["last_bot_prompt"] = FIELD_PROMPTS[next_field]
            return state, responses

        state["stage"] = "questions"
        responses.append(
            "Thank you. I have collected your profile. Generating technical questions for your declared tech stack now."
        )
        state["last_bot_prompt"] = (
            "I can clarify your technical questions or discuss hiring-related follow-ups."
        )
        return state, responses

    if state["stage"] == "questions":
        responses.append(
            "I can clarify the generated technical questions or continue with hiring-related follow-ups. "
            "Type 'exit' whenever you want to end the conversation."
        )
        state["last_bot_prompt"] = responses[-1]
        return state, responses

    responses.append(
        "I am sorry, I did not understand that. Please continue with your hiring screening details, or type 'exit' to close."
    )
    return state, responses
