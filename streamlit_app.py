import os
import sys
import streamlit as st
import pandas as pd
import re

# ============================================================
# Ensure correct project root
# ============================================================
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from service.reactive_agent import run_reactive_analysis
import service.reactive_agent


# ============================================================
# Helper: Render Markdown + Auto-Extract Tables (Fixes formatting)
# ============================================================

def render_markdown_with_tables(markdown_text: str):
    """
    Detect markdown tables inside LLM output and render them using st.table(),
    while rendering normal text with st.markdown().

    This completely fixes alignment issues caused by Streamlit Markdown.
    """

    # Regex to capture markdown table blocks
    table_pattern = r"((?:\|[^\n]*\n)+)"

    parts = re.split(table_pattern, markdown_text)

    for part in parts:
        # If part contains a markdown table
        if "|" in part and "---" in part:
            try:
                # Convert markdown table → DataFrame
                df = pd.read_csv(
                    pd.io.common.StringIO(part),
                    sep="|",
                    engine="python"
                )

                # Drop empty unnamed columns created by left/right pipes
                df = df.dropna(axis=1, how="all")

                # Strip whitespace from column names
                df.columns = [c.strip() for c in df.columns]

                st.table(df)
            except Exception:
                st.markdown(part)
        else:
            st.markdown(part)


# ============================================================
# Streamlit UI
# ============================================================

st.set_page_config(page_title="Reactive Ads Analyst", layout="wide")

st.title("🧠 Reactive Ads Analyst (Google Ads + Gemini)")
st.caption("Ask anything about your Google Ads performance using your Postgres data.")

st.write("🔧 Using reactive_agent.py from:", service.reactive_agent.__file__)

query = st.text_area(
    "Enter your query:",
    placeholder=(
        "Example: Give me a full weekly Google Ads e-commerce analysis "
        "for the last 7 days for FOY | FOR YOU..."
    ),
    height=200,
)

if st.button("Run Analysis"):
    if not query.strip():
        st.error("❗ Please enter a query first.")
    else:
        with st.spinner("⚡ Running analysis..."):
            try:
                result = run_reactive_analysis(query)

                st.success("✅ Analysis Complete!")

                # ============================================================
                # 1. LLM Thinking / Query Understanding
                # ============================================================
                with st.expander("🧠 Query Understanding (Planning Agent Output)", expanded=True):
                    st.json(result.get("plan", {}))

                # ============================================================
                # 2. Date Window chosen
                # ============================================================
                with st.expander("⏱ Date Range (Final Normalized Window)", expanded=False):
                    st.json(result.get("window", {}))

                # ============================================================
                # 3. SQL Generated
                # ============================================================
                sql_map = result.get("sql", {})
                if sql_map:
                    with st.expander("🔍 SQL Used For Each Table", expanded=False):
                        for table_key, data in sql_map.items():
                            st.markdown(f"### 🗂 Table: `{table_key}`")
                            if "sql" in data:
                                st.code(data["sql"])
                            st.write("**Params:**", data.get("params"))

                # ============================================================
                # 4. Aggregated Data
                # ============================================================
                if "tables" in result:
                    st.subheader("📊 Aggregated Data (Per Table)")

                    table_keys = list(result["tables"].keys())
                    selected = st.selectbox("Select table to preview:", table_keys)

                    block = result["tables"][selected]
                    st.write(f"**Table Name:** `{block.get('table')}`")
                    st.write(f"**Rows:** `{block.get('row_count')}`")

                    with st.expander("🔍 Aggregated Rows", expanded=False):
                        st.json(block.get("rows", []))

                # ============================================================
                # 5. FACTS JSON (Full)
                # (MATCHES YOUR FINAL reactive_agent.py)
                # ============================================================
                if "facts_json_full" in result:
                    with st.expander("📦 FACTS JSON passed to Gemini", expanded=False):
                        st.json(result["facts_json_full"])

                # ============================================================
                # 6. FINAL ANALYSIS (Gemini output)
                # ============================================================
                explanation = (
                    result.get("markdown")
                    or result.get("explanation_markdown")
                    or result.get("explanation")
                )

                if explanation:
                    st.markdown("---")
                    st.markdown("### 📄 Final AI-Generated Analysis")

                    # 🔥 FIX — Render with table extraction
                    st.markdown(explanation, unsafe_allow_html=True)


                else:
                    st.warning("⚠ No analysis returned.")

                # ============================================================
                # 7. Debug (Raw returned dictionary)
                # ============================================================
                with st.expander("🧾 Full Raw Response (debug)", expanded=False):
                    st.json(result)

            except Exception as e:
                st.error(f"❌ Error: {e}")
