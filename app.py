"""InsightCraft: summarise a document and ask questions about it."""

from __future__ import annotations

import os

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

import insight  # noqa: E402  (reads model names from the environment)

st.set_page_config(page_title="InsightCraft", page_icon="🧠", layout="wide")


@st.cache_resource(show_spinner="Loading the embedding model…")
def get_embedder():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(insight.EMBEDDING_MODEL)


def get_key() -> str:
    try:
        return st.secrets.get("CEREBRAS_API_KEY", "") or os.getenv("CEREBRAS_API_KEY", "")
    except FileNotFoundError:  # no secrets.toml
        return os.getenv("CEREBRAS_API_KEY", "")


def start_document(name: str, text: str) -> None:
    st.session_state.update(name=name, text=text, results={}, history=[], index=None)


st.title("InsightCraft")
st.caption("Summaries, insights and cited answers from your documents.")

key = get_key()
client = insight.CerebrasClient(key) if key else None

with st.sidebar:
    st.header("Document")
    file = st.file_uploader("PDF, DOCX, TXT or MD", type=["pdf", "docx", "txt", "md"])
    if file and st.session_state.get("file_id") != file.file_id:
        st.session_state.file_id = file.file_id
        try:
            start_document(file.name, insight.read_document(file.name, file.getvalue()))
        except Exception as error:  # damaged files raise many different errors
            st.error(f"Could not read this file: {error}")
    pasted = st.text_area("Or paste text", height=160)
    if st.button("Use pasted text", disabled=not pasted.strip()):
        start_document("Pasted text", pasted.strip())
    if not client:
        st.warning("Set CEREBRAS_API_KEY in .env or in Streamlit secrets.")

text = st.session_state.get("text")
if not text:
    st.info("Add a document with some text to begin. Scanned PDFs need OCR first.")
    st.stop()

st.subheader(st.session_state.name)
st.caption(f"{len(text.split()):,} words")
if len(text) > insight.MAX_CHARS:
    st.warning(f"Analyses use the first {insight.MAX_CHARS:,} characters. Questions search the whole document.")

*analysis_tabs, chat_tab = st.tabs([*insight.ANALYSES, "Ask"])
for tab, kind in zip(analysis_tabs, insight.ANALYSES, strict=True):
    with tab:
        if st.button(f"Create {kind.lower()}", key=f"run-{kind}", disabled=not client):
            with st.spinner("Reading the document…"):
                try:
                    st.session_state.results[kind] = insight.analyse(client, kind, text)
                except insight.CerebrasError as error:
                    st.error(str(error))
        st.markdown(st.session_state.results.get(kind, ""))

with chat_tab:
    for turn in st.session_state.history:
        st.chat_message("user").write(turn["question"])
        with st.chat_message("assistant"):
            st.markdown(turn["answer"])
            with st.expander("Passages used"):
                for number, passage in enumerate(turn["passages"], start=1):
                    st.text(f"[{number}] {passage}")
    with st.form("ask", clear_on_submit=True):
        question = st.text_input("Question")
        asked = st.form_submit_button("Ask", disabled=not client)
    if asked and question.strip():
        with st.spinner("Searching…"):
            try:
                if st.session_state.index is None:
                    st.session_state.index = insight.DocumentIndex(get_embedder()).build(text)
                reply, passages = insight.answer(client, st.session_state.index, question, st.session_state.history)
            except insight.CerebrasError as error:
                st.error(str(error))
            else:
                st.session_state.history.append({"question": question, "answer": reply, "passages": passages})
                st.rerun()
    if st.session_state.history:
        export = "\n\n".join(f"Q: {t['question']}\nA: {t['answer']}" for t in st.session_state.history)
        st.download_button("Download chat", export, file_name="insightcraft-chat.txt")
