import streamlit as st
from pathlib import Path
from agent.pipeline import answer_question, CHINOOK_11_PATH, DISTRACTOR_39_PATH

st.set_page_config(page_title="Text-to-SQL Agent", layout="wide")
st.title("Text-to-SQL Agent")

db_options = {}
if Path(CHINOOK_11_PATH).exists():
    db_options["Chinook (11 tables)"] = ("11", str(CHINOOK_11_PATH))
if Path(DISTRACTOR_39_PATH).exists():
    db_options["Chinook + Distractors (39 tables)"] = ("39", str(DISTRACTOR_39_PATH))

with st.sidebar:
    st.header("Settings")
    selected_label = st.selectbox("Database", list(db_options.keys()))
    pool, db_path = db_options[selected_label]
    k = st.slider("Top-K Tables (RAG)", min_value=1, max_value=12, value=8)
    max_retries = st.slider("Max Retries", min_value=0, max_value=3, value=2)
    use_bfs = st.checkbox("BFS FK Expansion", value=True)
    use_col_check = st.checkbox("Column Diagnostic Hints (retry)", value=True)
    model_name = st.text_input("Ollama Model", value="qwen-coder")

question = st.text_input(
    "Ask a question in plain English",
    placeholder="Which 5 artists have the highest total sales?",
)

if st.button("Run Query", type="primary") and question.strip():
    settings = {
        "mode": "rag",
        "pool": pool,
        "k": k,
        "use_bfs": use_bfs,
        "use_fk_hints": True,
        "use_col_check": use_col_check,
        "max_retries": max_retries,
        "model_name": model_name,
        "db_path": db_path,
        "dataset": "chinook",
    }

    with st.spinner("Retrieving schema and generating SQL..."):
        result = answer_question(question.strip(), settings)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Status", "Success" if result["execution_success"] else "Failed")
    c2.metric("Attempts", result["attempts"])
    c3.metric("Prompt Tokens", result["prompt_tokens"])
    c4.metric("Latency (s)", result["generation_time_seconds"])

    st.subheader("Tables Used")
    t1, t2 = st.columns(2)
    t1.markdown(f"**Retrieved (RAG):** {', '.join(result['retrieved_tables'] or []) or 'None'}")
    t2.markdown(f"**Expanded (BFS):** {', '.join(result['expanded_tables'] or []) or 'None'}")

    st.subheader("Generated SQL")
    st.code(result["generated_sql"], language="sql")

    if result["blocked_by_safety"]:
        st.error(f"Blocked by safety validator: {result['error']}")
    elif result["error"]:
        st.error(f"Execution error: {result['error']}")
    else:
        st.subheader("Results")
        if result["rows"]:
            st.dataframe(result["rows"], use_container_width=True)
        else:
            st.info("Query executed successfully and returned 0 rows.")