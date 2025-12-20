import os
from dotenv import load_dotenv

# Load .env if present
load_dotenv()

# ---- Core config ----
PG_DSN = os.getenv(
    "PG_DSN",
    "postgresql://suryeshpandey@localhost:5432/marketing_data",
)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "models/gemini-2.5-pro")

# Absolute path to your SOP PDF (you already confirmed this path)
SOP_PATH = os.getenv("SOP_PATH", "/Users/suryeshpandey/Downloads/PG SOP.pdf")

# Timezone used for period resolution
TZ = os.getenv("TZ", "Asia/Kolkata")

# Guard: run extra checks before LLM answers
VERIFY_BEFORE_ANSWER = os.getenv("VERIFY_BEFORE_ANSWER", "1") == "1"

# Logging
LOG_FILE = os.getenv(
    "LOG_FILE",
    os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        "data",
        "logs",
        "rag_pipeline.log",
    ),
)
