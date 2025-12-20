import os
import google.generativeai as genai

def run_gemini_freeform(query: str) -> Dict[str, Any]:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return {"ok": False, "error": "GEMINI_API_KEY not found in environment."}

    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.0-flash")
        response = model.generate_content(query)
        text = (response.text or "").strip()
        return {"ok": True, "mode": "freeform", "answer_markdown": text}
    except Exception as e:
        return {"ok": False, "error": f"Gemini call failed: {e}"}
