import io

import numpy as np
import pytest
import requests

import insight


class WordCountEmbedder:
    words = ("revenue", "hiring", "risk")

    def encode(self, texts):
        return np.array([[t.lower().count(w) for w in self.words] for t in texts], dtype="float32")


class FakeClient:
    def __init__(self):
        self.prompt = ""

    def ask(self, prompt, max_tokens=0):
        self.prompt = prompt
        return "ok"


def make_index():
    index = insight.DocumentIndex(WordCountEmbedder())
    index.chunks = ["Revenue grew 12%.", "Hiring is paused.", "Risk is low."]
    index.vectors = index._embed(index.chunks)
    return index


def test_search_ranks_the_matching_chunk_first():
    assert make_index().search("hiring", k=1) == ["Hiring is paused."]


def test_answer_sends_passages_and_recent_history():
    client = FakeClient()
    history = [{"question": f"q{n}", "answer": f"a{n}"} for n in range(5)]
    _, passages = insight.answer(client, make_index(), "revenue?", history)
    assert passages[0] == "Revenue grew 12%." and "[1] Revenue grew 12%." in client.prompt
    assert "q4" in client.prompt and "q1" not in client.prompt


def test_docx_and_text_are_read():
    from docx import Document

    buffer, document = io.BytesIO(), Document()
    document.add_paragraph("Hello from Word")
    document.save(buffer)
    assert insight.read_document("a.docx", buffer.getvalue()) == "Hello from Word"
    assert insight.read_document("a.TXT", b" plain ") == "plain"


def test_other_file_types_are_refused():
    with pytest.raises(ValueError, match="not supported"):
        insight.read_document("a.exe", b"")


def test_empty_document_is_refused():
    with pytest.raises(ValueError):
        insight.DocumentIndex(WordCountEmbedder()).build("")


def test_network_errors_become_one_clear_error(monkeypatch):
    def fail(*args, **kwargs):
        raise requests.ConnectionError("no route")

    monkeypatch.setattr(requests, "post", fail)
    with pytest.raises(insight.CerebrasError, match="could not be reached"):
        insight.CerebrasClient("key").ask("hi")
