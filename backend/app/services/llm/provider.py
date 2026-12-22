"""Configurable LLM provider adapter (mock, openai, gemini, ollama).

Security: The LLM never receives database credentials and never writes SQL.
It only interprets user intent into validated structured actions.
"""

import json
import re
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import get_settings


@dataclass
class IntentResult:
    intent: str
    params: dict[str, Any]
    direct_reply: str | None = None
    provider: str = "mock"


ALLOWED_INTENTS = {
    "get_patient_profile",
    "get_patient_appointments",
    "get_available_doctors",
    "book_appointment",
    "cancel_appointment",
    "get_invoice_details",
    "get_no_show_prediction",
    "general_help",
}

SYSTEM_PROMPT = """You are a healthcare platform intent router.
You MUST output valid JSON only with keys:
  "intent": one of [
    "get_patient_profile",
    "get_patient_appointments",
    "get_available_doctors",
    "book_appointment",
    "cancel_appointment",
    "get_invoice_details",
    "get_no_show_prediction",
    "general_help"
  ],
  "params": object with optional keys (specialization, doctor_id, appointment_id, date, time, reason),
  "direct_reply": optional short string when intent is "general_help".

Rules:
- Never generate SQL or request another patient's data.
- Never give medical diagnoses or clinical advice.
- Keep responses concise and polite.
"""


def _mock_parse_intent(message: str) -> IntentResult:
    """Deterministic local intent parser used when LLM_PROVIDER=mock (or no API key)."""
    text = message.lower().strip()

    # Extract optional specialization keywords
    specialization: str | None = None
    for spec in (
        "cardiology",
        "pediatrics",
        "dermatology",
        "orthopedics",
        "general medicine",
        "neurology",
    ):
        if spec in text:
            specialization = spec.title()
            break

    # Extract optional IDs / dates / times
    appt_id_match = re.search(r"appointment\s*(?:#|id)?\s*(\d+)", text)
    doc_id_match = re.search(r"doctor\s*(?:#|id)?\s*(\d+)", text)
    date_match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
    time_match = re.search(r"\b(\d{1,2}:\d{2})\b", text)

    params: dict[str, Any] = {}
    if specialization:
        params["specialization"] = specialization
    if appt_id_match:
        params["appointment_id"] = int(appt_id_match.group(1))
    if doc_id_match:
        params["doctor_id"] = int(doc_id_match.group(1))
    if date_match:
        params["appointment_date"] = date_match.group(1)
    if time_match:
        hh, mm = time_match.group(1).split(":")
        params["start_time"] = f"{int(hh):02d}:{mm}:00"

    if any(k in text for k in ("no-show", "no show", "miss my appointment", "attendance prediction")):
        return IntentResult(intent="get_no_show_prediction", params=params, provider="mock")

    if any(k in text for k in ("cancel appointment", "cancel my appointment", "cancel #")):
        return IntentResult(intent="cancel_appointment", params=params, provider="mock")

    if any(k in text for k in ("book ", "schedule an appointment", "schedule appointment")):
        return IntentResult(intent="book_appointment", params=params, provider="mock")

    if any(k in text for k in ("bill", "invoice", "payment", "pending amount", "due")):
        return IntentResult(intent="get_invoice_details", params=params, provider="mock")

    if any(k in text for k in ("doctor", "specialist", "available", "cardiolog", "pediatr", "dermatolog", "orthoped")):
        return IntentResult(intent="get_available_doctors", params=params, provider="mock")

    if any(k in text for k in ("profile", "my details", "my info", "my account", "patient details")):
        return IntentResult(intent="get_patient_profile", params=params, provider="mock")

    if any(k in text for k in ("appointment", "booking", "visit", "status")):
        return IntentResult(intent="get_patient_appointments", params=params, provider="mock")

    return IntentResult(
        intent="general_help",
        params={},
        direct_reply=(
            "I can help you with:\n"
            "• **Show my appointments** or check appointment status\n"
            "• **Show available doctors** (e.g., Cardiology)\n"
            "• **Book** or **cancel an appointment** (with confirmation)\n"
            "• **Show my billing information**\n"
            "• **Show my patient profile**\n"
            "• **No-show prediction** estimate\n\n"
            "_Note: I cannot provide medical diagnoses or clinical advice._"
        ),
        provider="mock",
    )


def _safe_parse_json(raw_text: str, provider: str) -> IntentResult | None:
    try:
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?|```$", "", cleaned, flags=re.IGNORECASE).strip()
        data = json.loads(cleaned)
        intent = str(data.get("intent", "general_help"))
        if intent not in ALLOWED_INTENTS:
            intent = "general_help"
        params = data.get("params") if isinstance(data.get("params"), dict) else {}
        reply = data.get("direct_reply")
        return IntentResult(
            intent=intent,
            params=params,
            direct_reply=str(reply) if reply else None,
            provider=provider,
        )
    except Exception:
        return None


def classify_user_intent(message: str) -> IntentResult:
    """Route a user message via the configured LLM provider with safe fallback."""
    settings = get_settings()
    provider = settings.llm_provider.lower().strip()

    if provider == "mock" or (provider in ("openai", "gemini") and not settings.llm_api_key):
        return _mock_parse_intent(message)

    try:
        if provider == "openai":
            base_url = (settings.llm_base_url or "https://api.openai.com/v1").rstrip("/")
            model = settings.llm_model or "gpt-4o-mini"
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(
                    f"{base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                    json={
                        "model": model,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": message},
                        ],
                    },
                )
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
                parsed = _safe_parse_json(content, provider="openai")
                return parsed or _mock_parse_intent(message)

        if provider == "gemini":
            model = settings.llm_model or "gemini-2.0-flash"
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(
                    url,
                    params={"key": settings.llm_api_key},
                    json={
                        "contents": [
                            {
                                "role": "user",
                                "parts": [{"text": f"{SYSTEM_PROMPT}\n\nUser: {message}"}],
                            }
                        ],
                        "generationConfig": {"responseMimeType": "application/json"},
                    },
                )
                resp.raise_for_status()
                parts = resp.json()["candidates"][0]["content"]["parts"]
                parsed = _safe_parse_json(parts[0]["text"], provider="gemini")
                return parsed or _mock_parse_intent(message)

        if provider == "ollama":
            base_url = (settings.llm_base_url or "http://127.0.0.1:11434").rstrip("/")
            model = settings.llm_model or "llama3.2"
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(
                    f"{base_url}/api/chat",
                    json={
                        "model": model,
                        "stream": False,
                        "format": "json",
                        "messages": [
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": message},
                        ],
                    },
                )
                resp.raise_for_status()
                content = resp.json()["message"]["content"]
                parsed = _safe_parse_json(content, provider="ollama")
                return parsed or _mock_parse_intent(message)
    except Exception:
        # Never expose API keys or upstream error internals; gracefully fall back
        fallback = _mock_parse_intent(message)
        fallback.provider = f"{provider}_fallback"
        return fallback

    return _mock_parse_intent(message)
