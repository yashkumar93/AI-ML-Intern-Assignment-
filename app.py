"""Streamlit entrypoint for the TalentScout hiring pre-screening assistant."""

import json
from datetime import datetime, timezone
from typing import Dict, List

import streamlit as st
from dotenv import load_dotenv

from src.chatbot import FIELD_ORDER, greeting, init_state, process_user_message
from src.llm import LLMClient
from src.privacy import anonymized_candidate_record, append_jsonl


load_dotenv()

SUPPORTED_LANGUAGES = ["English", "Spanish", "French", "German", "Hindi"]
MAX_BATCH_INPUTS = 5

st.set_page_config(page_title="TalentScout Hiring Assistant", page_icon="TS", layout="centered")

def _ensure_session_state() -> None:
    """Initialize expected Streamlit session keys once per browser session."""
    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = []

    if "screening_state" not in st.session_state:
        st.session_state.screening_state = init_state()

    if "profile_saved" not in st.session_state:
        st.session_state.profile_saved = False

    if "technical_questions" not in st.session_state:
        st.session_state.technical_questions = {}

    if "sentiment_history" not in st.session_state:
        st.session_state.sentiment_history = []

    if "selected_language" not in st.session_state:
        st.session_state.selected_language = "English"

    if "translation_cache" not in st.session_state:
        st.session_state.translation_cache = {}


def _reset_session_state() -> None:
    """Reset conversational data while preserving app-level preferences like language."""
    st.session_state.chat_messages = []
    st.session_state.screening_state = init_state()
    st.session_state.profile_saved = False
    st.session_state.technical_questions = {}
    st.session_state.sentiment_history = []
    st.session_state.translation_cache = {}


_ensure_session_state()


@st.cache_resource
def get_llm_client() -> LLMClient:
    """Return a cached LLM client instance for the active Streamlit process."""
    return LLMClient()


llm_client = get_llm_client()


def _render_language_selector() -> None:
    """Render language controls in sidebar and persist the selected assistant language."""
    with st.sidebar:
        st.header("Language")
        selected_language = st.selectbox(
            "Assistant response language",
            SUPPORTED_LANGUAGES,
            index=SUPPORTED_LANGUAGES.index(st.session_state.selected_language),
        )
        st.session_state.selected_language = selected_language


_render_language_selector()


def _render_theme() -> None:
    """Inject custom CSS styles that define the app's visual system."""
    css = """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Merriweather:wght@400;700&family=Space+Grotesk:wght@400;600;700&display=swap');
            :root {
                --ink: #16324f;
                --muted: #4a6572;
                --accent: #0f9ecf;
                --accent-2: #ff9a3d;
                --card-bg: linear-gradient(145deg, #ffffff 0%, #f5f9fd 100%);
                --card-border: #d6e2ef;
            }
            .stApp {
                background:
                    radial-gradient(circle at 6% 8%, rgba(15, 158, 207, 0.18) 0%, rgba(15, 158, 207, 0) 44%),
                    radial-gradient(circle at 93% 15%, rgba(255, 154, 61, 0.2) 0%, rgba(255, 154, 61, 0) 46%),
                    linear-gradient(170deg, #fff8f0 0%, #f8fcff 40%, #ebf4fb 100%);
            }
            [data-testid='stAppViewContainer'] {
                animation: fadeInPage 0.55s ease-out;
            }
            @keyframes fadeInPage {
                from { opacity: 0; transform: translateY(8px); }
                to { opacity: 1; transform: translateY(0); }
            }
            .hero-panel {
                border: 1px solid #d8e8f5;
                border-radius: 20px;
                padding: 1.05rem 1.2rem;
                background: linear-gradient(122deg, rgba(255, 255, 255, 0.93), rgba(244, 251, 255, 0.95));
                box-shadow: 0 15px 35px rgba(22, 50, 79, 0.08);
                margin-bottom: 1rem;
            }
            .main-title {
                font-family: 'Space Grotesk', sans-serif;
                font-size: 2.1rem;
                font-weight: 800;
                letter-spacing: -0.02em;
                margin-bottom: 0.15rem;
                color: var(--ink);
            }
            .sub-title {
                font-family: 'Merriweather', serif;
                color: var(--muted);
                margin-bottom: 0.35rem;
                font-size: 0.95rem;
                line-height: 1.45;
            }
            .hero-tag {
                display: inline-flex;
                align-items: center;
                gap: 0.35rem;
                font-family: 'Space Grotesk', sans-serif;
                font-size: 0.74rem;
                letter-spacing: 0.07em;
                color: #0c5172;
                background: rgba(15, 158, 207, 0.1);
                border: 1px solid rgba(15, 158, 207, 0.22);
                border-radius: 999px;
                padding: 0.26rem 0.55rem;
            }
            .status-card {
                border: 1px solid var(--card-border);
                border-radius: 16px;
                padding: 0.8rem 1rem;
                background: var(--card-bg);
                box-shadow: 0 8px 18px rgba(22, 50, 79, 0.06);
                transition: transform 0.2s ease, box-shadow 0.2s ease;
            }
            .status-card:hover {
                transform: translateY(-2px);
                box-shadow: 0 12px 24px rgba(22, 50, 79, 0.1);
            }
            .status-label {
                font-size: 0.78rem;
                color: #62809a;
                text-transform: uppercase;
                letter-spacing: 0.07em;
                font-family: 'Space Grotesk', sans-serif;
            }
            .status-value {
                font-size: 1.15rem;
                color: var(--ink);
                font-weight: 700;
                font-family: 'Space Grotesk', sans-serif;
            }
            [data-testid='stChatMessage']:has([aria-label='assistant']) {
                border-left: 3px solid rgba(15, 158, 207, 0.8);
            }
            div[data-testid='stButton'] > button {
                border-radius: 999px;
                border: 1px solid rgba(15, 158, 207, 0.28);
                background: rgba(15, 158, 207, 0.08);
                color: #1a4d68;
                font-family: 'Space Grotesk', sans-serif;
                font-size: 0.82rem;
                transition: all 0.18s ease;
            }
            div[data-testid='stButton'] > button:hover {
                border-color: rgba(255, 154, 61, 0.52);
                background: rgba(255, 154, 61, 0.12);
            }
            .stChatInputContainer {
                border-radius: 16px;
                border: 1px solid #f0c5a1;
                background-color: #fffdfa;
            }
            @media (max-width: 768px) {
                .hero-panel { padding: 0.9rem 0.95rem; }
                .main-title { font-size: 1.65rem; }
                .status-value { font-size: 1rem; }
            }
        </style>
    """
    st.markdown(css, unsafe_allow_html=True)


_render_theme()

st.markdown(
    """
    <section class='hero-panel'>
        <div class='main-title'>TalentScout Hiring Assistant</div>
        <div class='sub-title'>Initial candidate screening for technology roles with multilingual support and privacy-safe records.</div>
        <span class='hero-tag'>Conversational Screening</span>
    </section>
    """,
    unsafe_allow_html=True,
)


def _assistant_text(text: str) -> str:
    """Translate assistant messages to the user's selected language using a simple cache."""
    target_language = st.session_state.selected_language
    cache_key = f"{target_language}::{text}"
    cached = st.session_state.translation_cache.get(cache_key)
    if cached:
        return cached
    translated = llm_client.translate_text(text=text, target_language=target_language)
    st.session_state.translation_cache[cache_key] = translated
    return translated


def _profile_completion_pct() -> int:
    """Compute profile completion percent across required candidate fields."""
    stage = st.session_state.screening_state["stage"]
    if stage in {"questions", "ended"}:
        return 100
    profile = st.session_state.screening_state["profile"]
    filled = 0
    for field in FIELD_ORDER:
        value = getattr(profile, field)
        if isinstance(value, list):
            if value:
                filled += 1
        elif str(value).strip():
            filled += 1
    return int((filled / len(FIELD_ORDER)) * 100)


def _render_status_cards(stage: str, completion: int, tech_count: int) -> None:
    """Render top-level screening metrics in compact status cards."""
    metric_cols = st.columns(3)
    metric_cols[0].markdown(
        f"<div class='status-card'><div class='status-label'>Stage</div><div class='status-value'>{stage.title()}</div></div>",
        unsafe_allow_html=True,
    )
    metric_cols[1].markdown(
        f"<div class='status-card'><div class='status-label'>Profile Completion</div><div class='status-value'>{completion}%</div></div>",
        unsafe_allow_html=True,
    )
    metric_cols[2].markdown(
        f"<div class='status-card'><div class='status-label'>Tech Items</div><div class='status-value'>{tech_count}</div></div>",
        unsafe_allow_html=True,
    )


def _render_chat_history() -> None:
    """Render all chat messages, translating assistant text on demand."""
    for msg in st.session_state.chat_messages:
        with st.chat_message(msg["role"]):
            content = _assistant_text(msg["content"]) if msg["role"] == "assistant" else msg["content"]
            st.markdown(content)

if not st.session_state.chat_messages:
    welcome = greeting()
    st.session_state.chat_messages.append({"role": "assistant", "content": welcome})

profile = st.session_state.screening_state["profile"]
stage = st.session_state.screening_state["stage"]
completion = _profile_completion_pct()
_render_status_cards(stage=stage, completion=completion, tech_count=len(profile.tech_stack))
st.progress(completion / 100, text="Screening progress")
_render_chat_history()


def _format_questions(question_map: Dict[str, List[str]]) -> str:
    """Format generated technical questions into a readable markdown block."""
    lines: List[str] = []
    lines.append("Here are your technical screening questions:")
    lines.append("")
    for tech, questions in question_map.items():
        lines.append(f"**{tech}**")
        for idx, question in enumerate(questions, start=1):
            lines.append(f"{idx}. {question}")
        lines.append("")
    lines.append("You can answer them now, or type 'exit' to end this session.")
    return "\n".join(lines)


def _store_candidate(questions: Dict[str, List[str]]) -> None:
    """Persist anonymized candidate data and sentiment summary as JSONL."""
    profile = st.session_state.screening_state["profile"]
    sentiment_history = st.session_state.sentiment_history
    avg_sentiment = (
        sum(item["score"] for item in sentiment_history) / len(sentiment_history)
        if sentiment_history
        else 0.0
    )
    record = anonymized_candidate_record(
        {
            "full_name": profile.full_name,
            "email": profile.email,
            "phone": profile.phone,
            "years_experience": profile.years_experience,
            "desired_positions": profile.desired_positions,
            "current_location": profile.current_location,
            "tech_stack": profile.tech_stack,
            "technical_questions": questions,
            "preferred_language": st.session_state.selected_language,
            "sentiment_summary": {
                "message_count": len(sentiment_history),
                "average_score": round(avg_sentiment, 3),
                "latest": sentiment_history[-1] if sentiment_history else None,
            },
        }
    )
    append_jsonl("data/candidates.jsonl", record)


def _recent_context_from_chat(max_items: int = 6) -> str:
    """Build compact role-tagged chat context for LLM follow-up responses."""
    recent = st.session_state.chat_messages[-max_items:]
    lines: List[str] = []
    for item in recent:
        role = item.get("role", "assistant")
        content = item.get("content", "")
        lines.append(f"{role}: {content}")
    return "\n".join(lines)


def _questions_context_text(question_map: Dict[str, List[str]]) -> str:
    """Flatten technical questions into a compact context string for follow-up prompts."""
    chunks: List[str] = []
    for tech, questions in question_map.items():
        chunks.append(f"{tech}: {' | '.join(questions)}")
    return " ; ".join(chunks)


def _downloadable_transcript() -> str:
    """Return session transcript as formatted JSON for sidebar download."""
    payload = {
        "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "stage": st.session_state.screening_state["stage"],
        "language": st.session_state.selected_language,
        "messages": st.session_state.chat_messages,
        "sentiment_history": st.session_state.sentiment_history,
        "technical_questions": st.session_state.technical_questions,
    }
    return json.dumps(payload, indent=2)


def _process_single_user_prompt(prompt: str) -> None:
    """Process one user prompt without forcing a rerun."""
    was_in_questions_stage = st.session_state.screening_state["stage"] == "questions"
    st.session_state.chat_messages.append({"role": "user", "content": prompt})
    sentiment = llm_client.analyze_sentiment(prompt)
    st.session_state.sentiment_history.append(sentiment)

    state, responses = process_user_message(st.session_state.screening_state, prompt)
    st.session_state.screening_state = state

    # Keep a conversational follow-up mode while candidate answers generated question prompts.
    if was_in_questions_stage and st.session_state.technical_questions and state["stage"] == "questions":
        profile_local = st.session_state.screening_state["profile"]
        follow_up = llm_client.answer_hiring_follow_up(
            user_message=prompt,
            tech_stack=profile_local.tech_stack,
            desired_positions=profile_local.desired_positions,
            recent_history=_recent_context_from_chat(),
            generated_questions_context=_questions_context_text(st.session_state.technical_questions),
        )
        st.session_state.chat_messages.append({"role": "assistant", "content": follow_up})
    else:
        for response in responses:
            st.session_state.chat_messages.append({"role": "assistant", "content": response})

    if st.session_state.screening_state["stage"] == "questions" and not st.session_state.technical_questions:
        profile_local = st.session_state.screening_state["profile"]
        with st.spinner("Generating tailored technical questions..."):
            generated = llm_client.generate_questions_for_stack(
                tech_stack=profile_local.tech_stack,
                years_experience=profile_local.years_experience,
                desired_positions=profile_local.desired_positions,
            )

        st.session_state.technical_questions = generated
        questions_text = _format_questions(generated)
        st.session_state.chat_messages.append({"role": "assistant", "content": questions_text})

        if not st.session_state.profile_saved:
            _store_candidate(generated)
            st.session_state.profile_saved = True


def _split_user_input(raw_input: str) -> List[str]:
    """Split multi-line input into ordered prompt chunks, with a safe upper bound."""
    chunks = [line.strip() for line in raw_input.splitlines() if line.strip()]
    if not chunks:
        return []
    return chunks[:MAX_BATCH_INPUTS]


def _handle_user_prompts(raw_input: str) -> None:
    """Handle one or more prompts and rerun once for faster multi-input UX."""
    prompts = _split_user_input(raw_input)
    if not prompts:
        return

    for prompt in prompts:
        _process_single_user_prompt(prompt)

    st.rerun()


if prompt := st.chat_input("Type your response here... (Use new lines to submit multiple inputs)"):
    _handle_user_prompts(prompt)


def _render_sidebar_session_status() -> None:
    """Render session analytics, download tools, and reset controls in sidebar."""
    stage_local = st.session_state.screening_state["stage"]
    st.divider()
    st.header("Session Status")
    st.write(f"Current stage: **{stage_local}**")
    st.progress(_profile_completion_pct() / 100, text="Profile completion")

    if st.session_state.sentiment_history:
        latest = st.session_state.sentiment_history[-1]
        avg_score = sum(item["score"] for item in st.session_state.sentiment_history) / len(
            st.session_state.sentiment_history
        )
        st.caption(f"Latest sentiment: **{latest['label']}** ({latest['score']:.2f})")
        st.caption(f"Average sentiment score: **{avg_score:.2f}**")

    st.divider()
    st.header("Session Tools")
    st.download_button(
        "Download Transcript (JSON)",
        data=_downloadable_transcript(),
        file_name="talentscout_session_transcript.json",
        mime="application/json",
        use_container_width=True,
    )

    if st.button("Restart Session"):
        _reset_session_state()
        st.rerun()

    st.divider()
    st.caption("Privacy Note")
    st.caption(
        "Candidate contact details are masked and hashed before storage in local JSONL records."
    )

    st.divider()
    st.caption("Purpose")
    st.caption(
        "This assistant is restricted to initial hiring-screening interactions and technical question generation."
    )

with st.sidebar:
    _render_sidebar_session_status()
