import os
import csv
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

# Path where all usage logs will persist
USAGE_LOG_PATH = os.path.join(
    os.path.dirname(__file__), "..", "data", "logs", "gemini_usage_stats.csv"
)
os.makedirs(os.path.dirname(USAGE_LOG_PATH), exist_ok=True)

# Gemini 2.5 Pro pricing
COST_PER_1K_INPUT = 0.000125
COST_PER_1K_OUTPUT = 0.000375


def log_gemini_usage(task_name: str, model_name: str, input_tokens: int, output_tokens: int):
    """
    Logs Gemini API usage into CSV and console for cost monitoring.
    Each row = one API call.
    """
    total_tokens = input_tokens + output_tokens
    cost_usd = (input_tokens / 1000 * COST_PER_1K_INPUT) + (output_tokens / 1000 * COST_PER_1K_OUTPUT)

    # --- CSV persistence ---
    file_exists = os.path.exists(USAGE_LOG_PATH)
    with open(USAGE_LOG_PATH, "a", newline="") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["timestamp", "task", "model", "input_tokens", "output_tokens", "total_tokens", "cost_usd"])
        writer.writerow([
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            task_name,
            model_name,
            input_tokens,
            output_tokens,
            total_tokens,
            round(cost_usd, 6)
        ])

    # --- Console log summary ---
    logger.info(
        f"🧾 [{task_name.upper()}] {model_name}: in={input_tokens}, out={output_tokens}, "
        f"total={total_tokens}, 💲 cost=${cost_usd:.6f}"
    )
