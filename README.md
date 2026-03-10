# TalentScout Hiring Assistant Chatbot

A Streamlit-based AI hiring assistant for initial candidate screening at **TalentScout** (fictional recruitment agency). The bot collects candidate details, asks for declared tech stack, and generates technical questions tailored to each listed technology.

## Features

- Guided conversational flow for initial screening
- Structured data collection:
  - Full Name
  - Email Address
  - Phone Number
  - Years of Experience
  - Desired Position(s)
  - Current Location
  - Tech Stack
- Technical question generation:
  - 3 questions per declared technology
  - LLM-backed generation with fallback templates
- Multilingual assistant responses (English, Spanish, French, German, Hindi)
- Sentiment analysis for candidate messages with session summary
- Enhanced UI/UX with custom theme, progress indicators, and quick-reply suggestions
- Performance optimizations with cached LLM client, translation cache, and batched question generation per tech stack
- Context-aware state handling using Streamlit session state
- Conversation ending keywords (`exit`, `quit`, `bye`, etc.)
- Fallback handling for invalid or unexpected inputs
- Privacy-first storage:
  - Email and phone are masked + hashed before persistence
  - Local JSONL storage using simulated/anonymized records

## Project Structure

```text
.
├── app.py
├── requirements.txt
├── .env.example
├── .gitignore
├── .streamlit/
│   └── config.toml
├── data/
│   └── (runtime) candidates.jsonl
└── src/
    ├── __init__.py
    ├── chatbot.py
    ├── llm.py
    ├── models.py
    ├── privacy.py
    ├── prompts.py
    └── validators.py
```

## Installation

1. Clone repository and enter project folder.
2. Create and activate a virtual environment.
3. Install dependencies.
4. Create environment file.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Optional but recommended:
- Set `GROQ_API_KEY` in `.env` for live LLM question generation.
- Set a secure random `DATA_SALT` in `.env`.

## Run Locally

```bash
streamlit run app.py
```

Open the URL shown in terminal (usually `http://localhost:8501`).

## Usage Guide

1. Start the app.
2. Respond to each prompted field.
3. Provide tech stack as comma-separated values.
4. Bot generates technical questions per technology.
5. Type `exit` anytime to gracefully end session.
6. Click **Restart Session** in sidebar for a fresh session.

## Technical Details

- Language: Python
- Frontend: Streamlit
- LLM: Groq Cloud API (if API key is configured)
- Local fallback: deterministic question templates when LLM/API unavailable
- Data storage: local JSONL with anonymized contact fields

### Architecture Decisions

- `src/chatbot.py`: state machine for collection and conversation flow
- `src/validators.py`: validation/parsing logic
- `src/prompts.py`: prompt templates and guardrails
- `src/llm.py`: Groq LLM wrapper for question generation, translation, follow-ups, and sentiment analysis
- `src/privacy.py`: masking/hashing and append-only JSONL persistence
- `app.py`: Streamlit UI + session orchestration

## Prompt Design

Prompting strategy is split into two categories:

1. **Screening flow prompts**
   - Deterministic prompts ensure required fields are collected in order.
   - Validation-first handling keeps interactions coherent and context-aware.

2. **Technical question prompts**
   - Prompt includes technology + candidate context (experience and target role).
   - Hard constraints enforce:
     - exactly 3 questions
     - concise format
     - varied difficulty
     - no answers

This keeps outputs relevant across diverse tech stacks and prevents prompt drift.

## Data Privacy & Compliance Notes

- Uses simulated/anonymized local records for assignment context.
- Contact details are never stored as raw values in persistence layer.
- Email/phone are:
  - masked for human-readable record review
  - salted SHA-256 hashed for pseudonymous linkage
- Add retention/deletion workflows and consent capture before production usage.

## Challenges & Solutions

- **Challenge:** LLM/API dependency can fail or be unavailable.
  - **Solution:** Added fallback question generation templates to keep app functional.
- **Challenge:** Maintaining coherent conversation flow.
  - **Solution:** Implemented explicit stage-based state machine.
- **Challenge:** Sensitive data handling.
  - **Solution:** Added masking + hashing before storage.

## How This Maps to Assignment Requirements

- Streamlit UI: Implemented in `app.py`
- Greeting + purpose + end keywords: Implemented
- Candidate details collection: Implemented
- Tech stack declaration: Implemented
- 3-5 technical questions per tech (implemented as 3 per tech): Implemented
- Context handling: Implemented with session state and stage control
- Fallback mechanism: Implemented for invalid input and LLM failure
- End conversation: Implemented
- Prompt engineering: Implemented via reusable templates and constraints
- Data handling/privacy: Implemented with anonymized JSONL records
- Bonus multilingual support: Implemented with language selector + translated assistant responses
- Bonus sentiment analysis: Implemented with per-message sentiment tracking and summary
- Documentation: This README

## Optional Enhancements (Future Work)

- Recruiter dashboard for reviewing candidate sessions
- Cloud deployment (Streamlit Community Cloud / AWS / GCP)
- Demo video walkthrough (Loom)

## Demo

Local deployment is supported. If needed for submission, record a short walkthrough using Loom and include the link in your career portal submission.

## Version Control Recommendation

Use clear commit messages such as:

- `feat: add Streamlit hiring assistant workflow`
- `feat: implement LLM-based technical question generation`
- `feat: add privacy-safe candidate record storage`
- `docs: add assignment-focused README`
# AI-ML-Intern-Assignment-
