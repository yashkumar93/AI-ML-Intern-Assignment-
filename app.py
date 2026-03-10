from typing import Dict, List

import streamlit as st
from dotenv import load_dotenv

from src.chatbot import FIELD_ORDER, FIELD_PROMPTS, greeting, init_state, process_user_message
from src.llm import LLMClient
from src.privacy import anonymized_candidate_record, append_jsonl


load_dotenv()

st.set_page_config(page_title="TalentScout Hiring Assistant", page_icon="TS", layout="centered")

st.markdown('<div class="main-title">TalentScout Hiring Assistant</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="sub-title">Initial candidate screening for technology roles.</div>',
    unsafe_allow_html=True,
)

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

if "dark_mode" not in st.session_state:
    st.session_state.dark_mode = False


@st.cache_resource
def get_llm_client() -> LLMClient:
    return LLMClient()


llm_client = get_llm_client()


with st.sidebar:
    st.header("Appearance")
    st.session_state.dark_mode = st.toggle("Dark mode", value=st.session_state.dark_mode)

    st.divider()
    st.header("Language")
    selected_language = st.selectbox(
        "Assistant response language",
        ["English", "Spanish", "French", "German", "Hindi"],
        index=["English", "Spanish", "French", "German", "Hindi"].index(st.session_state.selected_language),
    )
    st.session_state.selected_language = selected_language


def _render_theme() -> None:
    if st.session_state.dark_mode:
        css = """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Merriweather:wght@400;700&family=Space+Grotesk:wght@400;600;700&display=swap');
            :root {
                --ink: #f3f7ff;
                --muted: #c4d4ea;
                --card-bg: linear-gradient(145deg, #172332 0%, #1f2f43 100%);
                --card-border: #38506b;
            }
            .stApp {
                background: radial-gradient(circle at 20% 10%, #1f2f43 0%, #101922 45%, #0b141c 100%);
            }
            .main-title {
                font-family: 'Space Grotesk', sans-serif;
                font-size: 2.2rem;
                font-weight: 800;
                letter-spacing: -0.02em;
                margin-bottom: 0.2rem;
                color: var(--ink);
            }
            .sub-title {
                font-family: 'Merriweather', serif;
                color: var(--muted);
                margin-bottom: 1.4rem;
            }
            .status-card {
                border: 1px solid var(--card-border);
                border-radius: 16px;
                padding: 0.8rem 1rem;
                background: var(--card-bg);
                box-shadow: 0 10px 24px rgba(0, 0, 0, 0.32);
            }
            .status-label {
                font-size: 0.78rem;
                color: #9bb4d2;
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
            [data-testid='stChatMessage'] {
                background: rgba(30, 45, 64, 0.55);
                border: 1px solid #38506b;
                border-radius: 12px;
                padding: 0.3rem 0.5rem;
            }
            .stChatInputContainer {
                border-radius: 16px;
                border: 1px solid #4b6584;
                background-color: #162433;
            }
            .stChatInputContainer textarea {
                color: #f3f7ff !important;
            }
        </style>
        """
    else:
        css = """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Merriweather:wght@400;700&family=Space+Grotesk:wght@400;600;700&display=swap');
            :root {
                --ink: #16324f;
                --muted: #4a6572;
                --card-bg: linear-gradient(145deg, #ffffff 0%, #f2f7fc 100%);
                --card-border: #d6e2ef;
            }
            .stApp {
                background: radial-gradient(circle at 90% 10%, #ffe8cc 0%, #f8f8f8 35%, #e7f1fa 100%);
            }
            .main-title {
                font-family: 'Space Grotesk', sans-serif;
                font-size: 2.2rem;
                font-weight: 800;
                letter-spacing: -0.02em;
                margin-bottom: 0.2rem;
                color: var(--ink);
            }
            .sub-title {
                font-family: 'Merriweather', serif;
                color: var(--muted);
                margin-bottom: 1.4rem;
            }
            .status-card {
                border: 1px solid var(--card-border);
                border-radius: 16px;
                padding: 0.8rem 1rem;
                background: var(--card-bg);
                box-shadow: 0 8px 18px rgba(22, 50, 79, 0.06);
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
            .stChatInputContainer {
                border-radius: 16px;
                border: 1px solid #f0c5a1;
                background-color: #fffdfa;
            }
        </style>
        """
    st.markdown(css, unsafe_allow_html=True)


_render_theme()


def _assistant_text(text: str) -> str:
    target_language = st.session_state.selected_language
    cache_key = f"{target_language}::{text}"
    cached = st.session_state.translation_cache.get(cache_key)
    if cached:
        return cached
    translated = llm_client.translate_text(text=text, target_language=target_language)
    st.session_state.translation_cache[cache_key] = translated
    return translated


def _profile_completion_pct() -> int:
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

if not st.session_state.chat_messages:
    welcome = greeting()
    st.session_state.chat_messages.append({"role": "assistant", "content": welcome})

profile = st.session_state.screening_state["profile"]
stage = st.session_state.screening_state["stage"]
completion = _profile_completion_pct()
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
    f"<div class='status-card'><div class='status-label'>Tech Items</div><div class='status-value'>{len(profile.tech_stack)}</div></div>",
    unsafe_allow_html=True,
)
st.progress(completion / 100, text="Screening progress")

for msg in st.session_state.chat_messages:
    with st.chat_message(msg["role"]):
        content = _assistant_text(msg["content"]) if msg["role"] == "assistant" else msg["content"]
        st.markdown(content)


def _format_questions(question_map: Dict[str, List[str]]) -> str:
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
    recent = st.session_state.chat_messages[-max_items:]
    lines: List[str] = []
    for item in recent:
        role = item.get("role", "assistant")
        content = item.get("content", "")
        lines.append(f"{role}: {content}")
    return "\n".join(lines)


def _questions_context_text(question_map: Dict[str, List[str]]) -> str:
    chunks: List[str] = []
    for tech, questions in question_map.items():
        chunks.append(f"{tech}: {' | '.join(questions)}")
    return " ; ".join(chunks)


def _handle_user_prompt(prompt: str) -> None:
    was_in_questions_stage = st.session_state.screening_state["stage"] == "questions"
    st.session_state.chat_messages.append({"role": "user", "content": prompt})
    sentiment = llm_client.analyze_sentiment(prompt)
    st.session_state.sentiment_history.append(sentiment)

    state, responses = process_user_message(st.session_state.screening_state, prompt)
    st.session_state.screening_state = state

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

    st.rerun()


if prompt := st.chat_input("Type your response here..."):
    _handle_user_prompt(prompt)

with st.sidebar:
    st.divider()
    st.header("Session Status")
    stage = st.session_state.screening_state["stage"]
    st.write(f"Current stage: **{stage}**")

    if st.session_state.sentiment_history:
        latest = st.session_state.sentiment_history[-1]
        avg_score = sum(item["score"] for item in st.session_state.sentiment_history) / len(
            st.session_state.sentiment_history
        )
        st.caption(f"Latest sentiment: **{latest['label']}** ({latest['score']:.2f})")
        st.caption(f"Average sentiment score: **{avg_score:.2f}**")

    if st.button("Restart Session"):
        st.session_state.chat_messages = []
        st.session_state.screening_state = init_state()
        st.session_state.profile_saved = False
        st.session_state.technical_questions = {}
        st.session_state.sentiment_history = []
        st.session_state.translation_cache = {}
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
