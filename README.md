# InsightCraft

Turns a long document into a summary, key insights, topics and entities, then answers questions about it with cited passages.

[![CI](https://github.com/Swetanshu575/Insight-project-/actions/workflows/ci.yml/badge.svg)](https://github.com/Swetanshu575/Insight-project-/actions/workflows/ci.yml)

```mermaid
flowchart LR
    A[PDF, DOCX, TXT, MD] --> B[Text]
    B --> C[Summary, insights, topics, entities]
    B --> D[Chunks and embeddings] --> E[Closest passages] --> F[Cited answer]
    C -.-> G[Cerebras API]
    F -.-> G
```

## What it does

- **Four analyses:** summary, insights, topics and entities.
- **Question answering:** searches the whole document and shows the passages behind each answer.
- **Follow-up questions:** the last three exchanges are sent as context.
- **Export:** download the conversation as text.

## Run it

```bash
git clone https://github.com/Swetanshu575/Insight-project-.git
cd Insight-project-
pip install -r requirements.txt
cp .env.example .env        # add your Cerebras key
streamlit run app.py
```

Or with Docker:

```bash
docker build -t insightcraft .
docker run -p 8501:8501 --env-file .env insightcraft
```

To deploy on Streamlit Community Cloud, choose `app.py` and add `CEREBRAS_API_KEY` under **Secrets**.

## Files

| File | Purpose |
| --- | --- |
| `app.py` | Streamlit interface |
| `insight.py` | File reading, search, prompts and the API client |
| `tests/` | Tests that run without a key or a model download |

## Limits

- The four analyses read the first 60,000 characters. Question answering covers the full document.
- The index is kept in memory, so it is rebuilt when the app restarts.
- Scanned PDFs need OCR first.

## Licence

[MIT](LICENSE)
