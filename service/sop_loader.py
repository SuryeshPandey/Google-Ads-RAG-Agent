import re
from pypdf import PdfReader
from .config import SOP_PATH
import logging

log = logging.getLogger(__name__)

def load_sop_text():
    reader = PdfReader(SOP_PATH)
    pages = []
    for i, page in enumerate(reader.pages):
        try:
            pages.append(page.extract_text() or "")
        except Exception as e:
            log.warning("Unable to extract text from SOP page %d: %s", i, e)
    text = "\n".join(pages)
    chunks = [c.strip() for c in re.split(r"\n{2,}", text) if c.strip()]
    log.info("SOP loaded: %d chunks", len(chunks))
    return chunks

def top_k_snippets(chunks, query: str, k: int = 4):
    q_terms = set(re.findall(r"[a-zA-Z0-9]+", query.lower()))
    def score(chunk: str) -> int:
        t = set(re.findall(r"[a-zA-Z0-9]+", chunk.lower()))
        return len(q_terms & t)
    ranked = sorted(chunks, key=score, reverse=True)
    return ranked[:k]
