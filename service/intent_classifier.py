import logging
import google.generativeai as genai
from .config import GEMINI_API_KEY
from .usage_tracker import log_gemini_usage

# -----------------------------
# Gemini Configuration
# -----------------------------
genai.configure(api_key=GEMINI_API_KEY)

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# -----------------------------
# Intent Classification
# -----------------------------
def classify_intent(query: str) -> str:
    """
    Lightweight classifier to decide if user query needs analysis or casual chat.
    Returns either 'analysis' or 'chat'.
    Includes token and cost logging for Gemini API usage.
    """
    try:
        model = genai.GenerativeModel("gemini-2.5-pro")

        prompt = (
            "Classify the following query as either 'ANALYSIS' or 'CHAT'.\n"
            "Respond with one word only — ANALYSIS if it's about metrics, performance, data, or ads;\n"
            "otherwise CHAT.\n\n"
            f"Query: {query}"
        )

        response = model.generate_content(prompt)

        # --- Token usage logging ---
        if hasattr(response, "usage_metadata") and response.usage_metadata is not None:
            usage = response.usage_metadata
            input_tokens = getattr(usage, "prompt_token_count", 0) or 0
            output_tokens = getattr(usage, "candidates_token_count", 0) or 0

            # Log centralized usage
            log_gemini_usage("intent_classification", "gemini-2.5-pro", input_tokens, output_tokens)
        else:
            logger.warning("⚠️ No usage metadata returned from Gemini intent-classifier response")

        # --- Intent parsing ---
        answer = (response.text or "").strip().upper()
        if "ANALYSIS" in answer:
            return "analysis"
        return "chat"

    except Exception as e:
        logger.exception(f"❌ Intent classification failed: {e}")
        return "chat"
