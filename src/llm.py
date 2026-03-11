"""LLM integration layer for question generation, translation, and sentiment analysis."""

import os
from json import loads
from typing import Dict, List

from src.prompts import fallback_questions_for_tech, question_generation_prompt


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

ENABLE_LLM_SENTIMENT = os.getenv("ENABLE_LLM_SENTIMENT", "false").strip().lower() == "true"


class LLMClient:
    """Thin wrapper around the Groq client with deterministic fallbacks."""

    def __init__(self) -> None:
        """Initialize model settings and optional Groq SDK client."""
        self.model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
        self.api_key = os.getenv("GROQ_API_KEY", "").strip()
        self._client = None

        if self.api_key:
            try:
                from groq import Groq

                self._client = Groq(api_key=self.api_key)
            except Exception:
                self._client = None

    def enabled(self) -> bool:
        """Return whether live LLM calls are available."""
        return self._client is not None

    def _chat_completion(self, system_prompt: str, user_prompt: str, temperature: float) -> str:
        """Execute a chat completion and return stripped assistant text."""
        response = self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=temperature,
        )
        return (response.choices[0].message.content or "").strip()

    def _fallback_stack_questions(self, tech_stack: List[str]) -> Dict[str, List[str]]:
        """Build deterministic fallback questions for a full tech stack."""
        return {tech: fallback_questions_for_tech(tech) for tech in tech_stack}

    def generate_tech_questions(
        self,
        tech: str,
        years_experience: str,
        desired_positions: str,
    ) -> List[str]:
        """Generate 3-5 technical questions for a single technology."""
        if not self._client:
            return fallback_questions_for_tech(tech)

        prompt = question_generation_prompt(tech, years_experience, desired_positions)

        try:
            text = self._chat_completion(
                system_prompt="You are a technical interviewer generating concise screening questions.",
                user_prompt=prompt,
                temperature=0.4,
            )
            lines = [line.strip() for line in text.splitlines() if line.strip()]

            cleaned = []
            for line in lines:
                if line[0].isdigit() and "." in line:
                    cleaned.append(line.split(".", 1)[1].strip())
                else:
                    cleaned.append(line)

            # Keep only 3-5 questions as required.
            cleaned = [q for q in cleaned if len(q) > 8]
            if len(cleaned) < 3:
                return fallback_questions_for_tech(tech)
            return cleaned[:5]
        except Exception:
            return fallback_questions_for_tech(tech)

    def generate_questions_for_stack(
        self,
        tech_stack: List[str],
        years_experience: str,
        desired_positions: str,
    ) -> Dict[str, List[str]]:
        """Generate exactly three questions per technology in the candidate stack."""
        if not tech_stack:
            return {}

        if not self._client:
            return self._fallback_stack_questions(tech_stack)

        prompt = (
            "You are a senior technical interviewer. Generate screening questions for each technology below. "
            "Return strict JSON only.\n"
            "JSON schema: {\"<tech>\": [\"q1\", \"q2\", \"q3\"]}.\n"
            "Rules:\n"
            "1) Include every technology exactly once.\n"
            "2) Exactly 3 concise questions per technology.\n"
            "3) No answers.\n"
            "4) Keep each question practical and under 30 words.\n\n"
            f"Candidate years of experience: {years_experience}\n"
            f"Desired positions: {desired_positions}\n"
            f"Technologies: {', '.join(tech_stack)}"
        )

        try:
            content = self._chat_completion(
                system_prompt="Return strict JSON only with technology keys and question arrays.",
                user_prompt=prompt,
                temperature=0.3,
            )
            if content.startswith("```"):
                content = content.strip("`")
                if content.lower().startswith("json"):
                    content = content[4:].strip()

            data = loads(content)
            generated: Dict[str, List[str]] = {}
            for tech in tech_stack:
                raw_questions = data.get(tech, []) if isinstance(data, dict) else []
                cleaned = [str(item).strip() for item in raw_questions if str(item).strip()]
                cleaned = cleaned[:3]
                if len(cleaned) < 3:
                    cleaned = fallback_questions_for_tech(tech)
                generated[tech] = cleaned
            return generated
        except Exception:
            return self._fallback_stack_questions(tech_stack)

    def answer_hiring_follow_up(
        self,
        user_message: str,
        tech_stack: List[str],
        desired_positions: str,
        recent_history: str = "",
        generated_questions_context: str = "",
    ) -> str:
        """Answer hiring-related follow-ups while redirecting off-topic requests."""

        lowered = user_message.strip().lower()
        if any(word in lowered for word in OFF_TOPIC_KEYWORDS):
            return (
                "I am focused on TalentScout's hiring screening workflow. "
                "I can clarify your technical questions, role fit, or next hiring steps."
            )

        fallback = (
            "I can help with hiring-screening follow-ups related to your profile and generated technical questions. "
            "Please ask about your screening questions, role fit, or next hiring steps."
        )

        if not self._client:
            return fallback

        prompt = (
            "You are TalentScout Hiring Assistant. Stay strictly within hiring-screening context. "
            "If the user asks unrelated requests, politely redirect to hiring topics. "
            "Use concise responses under 80 words.\n\n"
            f"Candidate desired positions: {desired_positions}\n"
            f"Candidate tech stack: {', '.join(tech_stack)}\n"
            f"Previously generated technical questions: {generated_questions_context}\n"
            f"Recent conversation context: {recent_history}\n"
            f"User message: {user_message}\n"
        )

        try:
            text = self._chat_completion(
                system_prompt="You are TalentScout Hiring Assistant focused strictly on hiring pre-screening.",
                user_prompt=prompt,
                temperature=0.3,
            )
            return text or fallback
        except Exception:
            return fallback

    def translate_text(self, text: str, target_language: str) -> str:
        """Translate assistant text to the requested language with static/LLM fallback."""
        if target_language.lower() == "english" or not text.strip():
            return text

        fallback_translations = {
            "Spanish": {
                "Please share your full name.": "Por favor, comparte tu nombre completo.",
                "Please provide your full name (first and last name).": "Por favor, proporciona tu nombre completo (nombre y apellido).",
                "Please share your email address.": "Por favor, comparte tu direccion de correo electronico.",
                "That email format looks invalid. Please enter a valid email address.": "El formato del correo parece invalido. Ingresa una direccion de correo valida.",
                "Please share your phone number (include country code if possible).": "Por favor, comparte tu numero de telefono (incluye el codigo de pais si es posible).",
                "That phone number looks invalid. Please enter digits with optional +, -, spaces, or parentheses.": "Ese numero de telefono parece invalido. Ingresa digitos con +, -, espacios o parentesis opcionales.",
                "How many years of professional experience do you have?": "Cuantos anos de experiencia profesional tienes?",
                "Please provide years of experience as a number between 0 and 60.": "Por favor, proporciona los anos de experiencia como un numero entre 0 y 60.",
                "What position(s) are you targeting?": "Que puesto(s) estas buscando?",
                "What is your current location (City, Country)?": "Cual es tu ubicacion actual (Ciudad, Pais)?",
            },
            "French": {
                "Please share your full name.": "Veuillez partager votre nom complet.",
                "Please provide your full name (first and last name).": "Veuillez fournir votre nom complet (prenom et nom).",
                "Please share your email address.": "Veuillez partager votre adresse e-mail.",
                "That email format looks invalid. Please enter a valid email address.": "Le format de cet e-mail semble invalide. Veuillez saisir une adresse e-mail valide.",
                "Please share your phone number (include country code if possible).": "Veuillez partager votre numero de telephone (incluez l'indicatif pays si possible).",
                "That phone number looks invalid. Please enter digits with optional +, -, spaces, or parentheses.": "Ce numero de telephone semble invalide. Veuillez saisir des chiffres avec +, -, espaces ou parentheses facultatifs.",
                "How many years of professional experience do you have?": "Combien d'annees d'experience professionnelle avez-vous ?",
                "Please provide years of experience as a number between 0 and 60.": "Veuillez indiquer les annees d'experience sous forme de nombre entre 0 et 60.",
                "What position(s) are you targeting?": "Quel(s) poste(s) visez-vous ?",
                "What is your current location (City, Country)?": "Quelle est votre localisation actuelle (Ville, Pays) ?",
            },
            "German": {
                "Please share your full name.": "Bitte teilen Sie Ihren vollstandigen Namen mit.",
                "Please provide your full name (first and last name).": "Bitte geben Sie Ihren vollstandigen Namen an (Vor- und Nachname).",
                "Please share your email address.": "Bitte teilen Sie Ihre E-Mail-Adresse mit.",
                "That email format looks invalid. Please enter a valid email address.": "Dieses E-Mail-Format scheint ungueltig zu sein. Bitte geben Sie eine gueltige E-Mail-Adresse ein.",
                "Please share your phone number (include country code if possible).": "Bitte teilen Sie Ihre Telefonnummer mit (wenn moglich mit Landesvorwahl).",
                "That phone number looks invalid. Please enter digits with optional +, -, spaces, or parentheses.": "Diese Telefonnummer scheint ungueltig zu sein. Bitte geben Sie Ziffern mit optionalen +, -, Leerzeichen oder Klammern ein.",
                "How many years of professional experience do you have?": "Wie viele Jahre Berufserfahrung haben Sie?",
                "Please provide years of experience as a number between 0 and 60.": "Bitte geben Sie die Berufserfahrung als Zahl zwischen 0 und 60 an.",
                "What position(s) are you targeting?": "Welche Position(en) streben Sie an?",
                "What is your current location (City, Country)?": "Was ist Ihr aktueller Standort (Stadt, Land)?",
            },
            "Hindi": {
                "Please share your full name.": "Kripya apna pura naam batayen.",
                "Please provide your full name (first and last name).": "Kripya apna pura naam batayen (first aur last name).",
                "Please share your email address.": "Kripya apna email address batayen.",
                "That email format looks invalid. Please enter a valid email address.": "Yeh email format sahi nahi lag raha. Kripya valid email address darj karein.",
                "Please share your phone number (include country code if possible).": "Kripya apna phone number batayen (agar ho sake to country code ke saath).",
                "That phone number looks invalid. Please enter digits with optional +, -, spaces, or parentheses.": "Yeh phone number sahi nahi lag raha. Kripya digits darj karein, jisme optional +, -, spaces ya parentheses ho sakte hain.",
                "How many years of professional experience do you have?": "Aapke paas kitne saal ka professional experience hai?",
                "Please provide years of experience as a number between 0 and 60.": "Kripya experience ko 0 se 60 ke beech number ke roop mein batayen.",
                "What position(s) are you targeting?": "Aap kaun si position(s) target kar rahe hain?",
                "What is your current location (City, Country)?": "Aapki current location kya hai (City, Country)?",
            },
        }

        if target_language in fallback_translations and text in fallback_translations[target_language]:
            return fallback_translations[target_language][text]

        if not self._client:
            return text

        prompt = (
            "Translate the following assistant message to the requested language. "
            "Preserve meaning, bullet/number formatting, and tone.\n"
            f"Target language: {target_language}\n"
            f"Message:\n{text}"
        )

        try:
            translated = self._chat_completion(
                system_prompt="You are a precise translation assistant.",
                user_prompt=prompt,
                temperature=0.1,
            )
            return translated or text
        except Exception:
            return text

    def analyze_sentiment(self, text: str) -> dict:
        """Estimate sentiment label/score with local heuristics and optional LLM fallback."""
        fallback = {"label": "neutral", "score": 0.0}
        content = text.strip()
        if not content:
            return fallback

        # Fast local sentiment scoring keeps UI responsive; LLM is used only when
        # confidence is weak and API is available.
        lowered = content.lower()
        positive_words = {"good", "great", "excited", "happy", "confident", "love", "ready", "awesome"}
        negative_words = {"bad", "worried", "anxious", "confused", "sad", "frustrated", "stressed", "hard"}
        pos_hits = sum(1 for word in positive_words if word in lowered)
        neg_hits = sum(1 for word in negative_words if word in lowered)
        if pos_hits or neg_hits:
            score = (pos_hits - neg_hits) / max(1, pos_hits + neg_hits)
            label = "neutral"
            if score > 0.2:
                label = "positive"
            elif score < -0.2:
                label = "negative"
            return {"label": label, "score": round(float(score), 2)}

        # Defaulting to local-only sentiment avoids adding LLM latency to each message.
        if not ENABLE_LLM_SENTIMENT or not self._client:
            return fallback

        prompt = (
            "Analyze sentiment of the following candidate message. "
            "Return only compact JSON with keys: label and score. "
            "label must be one of positive, neutral, negative. "
            "score must be a float between -1 and 1.\n"
            f"Message: {text}"
        )

        try:
            content = self._chat_completion(
                system_prompt="You are a sentiment analysis engine returning strict JSON only.",
                user_prompt=prompt,
                temperature=0,
            )
            data = loads(content)
            label = str(data.get("label", "neutral")).lower().strip()
            score = float(data.get("score", 0.0))
            if label not in {"positive", "neutral", "negative"}:
                label = "neutral"
            score = max(-1.0, min(1.0, score))
            return {"label": label, "score": score}
        except Exception:
            return fallback
