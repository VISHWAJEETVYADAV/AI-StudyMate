
import os
import logging
from pathlib import Path

from dotenv import load_dotenv
from google import genai

# Load .env from the project directory
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def ai_is_configured():
    return bool(os.getenv("GEMINI_API_KEY"))


def generate_text(prompt):
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError(
            "AI is not configured. Please add GEMINI_API_KEY to your .env file."
        )

    primary_model = os.getenv(
        "GEMINI_MODEL", "gemini-3.8-flash"
    )

    fallback_model = os.getenv(
        "GEMINI_FALLBACK_MODEL", "gemini-3.6-flash"
    )

    client = genai.Client(api_key=api_key)

    models_to_try = [primary_model]

    if fallback_model and fallback_model != primary_model:
        models_to_try.append(fallback_model)

    last_error = None

    for model in models_to_try:
        try:
            logger.info("Trying Gemini model: %s", model)

            response = client.models.generate_content(
                model=model,
                contents=prompt
            )

            result = getattr(response, "text", None)

            if result and result.strip():
                logger.info("AI response generated successfully.")
                return result.strip()

            raise RuntimeError("The AI provider returned an empty response.")

        except Exception as exc:
            last_error = exc

            error_code = getattr(exc, "code", None)
            error_message = str(exc)

            is_unavailable = (
                error_code == 503
                or "503" in error_message
                or "UNAVAILABLE" in error_message.upper()
            )

            if is_unavailable:
                logger.warning(
                    "Model %s is unavailable. Trying fallback if configured.",
                    model
                )
                continue

            logger.exception("Gemini API request failed.")
            raise RuntimeError(
                "The AI request failed. Please check your API configuration "
                "and try again."
            ) from exc

    logger.error("All configured Gemini models failed: %s", last_error)

    raise RuntimeError(
        "AI StudyMate is temporarily unable to generate a response. "
        "Both configured Gemini models failed. Please try again later."
    ) from last_error
