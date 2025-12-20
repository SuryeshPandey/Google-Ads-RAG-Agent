# service/graph_app.py

import streamlit as st
from service.graph import run_agent

st.set_page_config(page_title="Ads RAG Analyst", layout="wide")

st.title("📊 Ads RAG Analyst — Performance Intelligence")

st.markdown("""
Type your performance marketing question below.

The agent will:
1. Understand your intent  
2. Convert it into a structured plan  
3. Execute SQL on ads_master_view  
4. Add SOP context  
5. Produce a detailed analysis  
""")

query = st.text_area(
    "Ask a question:",
    placeholder="e.g., Compare last 7 days vs previous 7 days for clicks, cost, conversions",
    height=140,
)

if st.button("Analyze", type="primary", use_container_width=True):
    if not query.strip():
        st.warning("Please type a query.")
    else:
        with st.spinner("Running RAG analysis..."):
            result = run_agent(query)

        st.markdown("### 📈 Analysis Result")
        st.markdown(result)
