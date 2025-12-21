import logging
import google.generativeai as genai

from .config import GEMINI_API_KEY
from .usage_tracker import log_gemini_usage

# --------------------------------------------------
# Gemini Configuration
# --------------------------------------------------
genai.configure(api_key=GEMINI_API_KEY)

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# --------------------------------------------------
# Intent Classification
# --------------------------------------------------
def classify_intent(query: str) -> str:
    """
    Lightweight intent classifier to decide whether the user query
    requires analytical processing or casual chat.

    Returns:
        "analysis" or "chat"

    Gemini usage (tokens + cost) is logged server-side via usage_tracker.
    """

    try:
        model = genai.GenerativeModel("models/gemini-2.5-pro")

        prompt = (
            "Classify the following query as either 'ANALYSIS' or 'CHAT'.\n"
            "Respond with one word only — ANALYSIS if it's about metrics, "
            "performance, data, or ads; otherwise CHAT.\n\n"
            f"Query: {query}"
        )

        response = model.generate_content(prompt)

        # --------------------------------------------------
        # Gemini token + cost logging
        # --------------------------------------------------
        if hasattr(response, "usage_metadata") and response.usage_metadata:
            usage = response.usage_metadata

            prompt_tokens = getattr(usage, "prompt_token_count", 0) or 0
            output_tokens = getattr(usage, "candidates_token_count", 0) or 0

            log_gemini_usage(
                stage="intent_classification",
                client=None,
                model="models/gemini-2.5-pro",
                prompt_tokens=prompt_tokens,
                output_tokens=output_tokens,
            )
        else:
            logger.warning(
                "⚠️ No usage metadata returned from Gemini intent classifier"
            )

        # --------------------------------------------------
        # Parse intent
        # --------------------------------------------------
        answer = (response.text or "").strip().upper()

        if "ANALYSIS" in answer:
            return "analysis"

        return "chat"

    except Exception as e:
        logger.exception("❌ Intent classification failed")
        return "chat"
