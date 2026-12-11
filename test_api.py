"""Tests for the Flask REST API (run with pytest)."""
import io
import os
from unittest.mock import Mock, patch

import pytest
from pypdf import PdfWriter

from api import create_app
from service import SAMPLE


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


def blank_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_ask_sample_with_json(client):
    response = client.post("/api/ask", json={"question": "What is the loan period?"})
    assert response.status_code == 200
    body = response.get_json()
    assert body["mode"] == "local"
    assert "nine calendar days" in body["answer"]
    assert body["sources"][0]["page"] == 1
    assert len(body["sources"]) <= 3


def test_ask_uploaded_pdf(client):
    data = {"question": "What tag is used for a damaged tool?", "pdf": (SAMPLE.open("rb"), "handbook.pdf")}
    response = client.post("/api/ask", data=data, content_type="multipart/form-data")
    assert response.status_code == 200
    body = response.get_json()
    assert "orange repair tag" in body["answer"]
    assert body["sources"][0]["page"] == 2


def test_blank_question_returns_400(client):
    response = client.post("/api/ask", json={"question": "   "})
    assert response.status_code == 400
    assert "Enter a question" in response.get_json()["error"]


def test_question_too_long_returns_400(client):
    assert client.post("/api/ask", json={"question": "x" * 2001}).status_code == 400


def test_unmatched_question_returns_404(client):
    response = client.post("/api/ask", json={"question": "astronomy quasars"})
    assert response.status_code == 404
    assert "No matching passage" in response.get_json()["error"]


@pytest.mark.parametrize(
    "payload",
    [None, ["not", "an", "object"], {"question": 42}, {"question": "loan", "use_cloud": "yes"}],
)
def test_malformed_json_returns_400(client, payload):
    if payload is None:
        response = client.post("/api/ask", data="not json", content_type="application/json")
    else:
        response = client.post("/api/ask", json=payload)
    assert response.status_code == 400
    assert "error" in response.get_json()


def test_non_pdf_upload_returns_415(client):
    data = {"question": "loan period", "pdf": (io.BytesIO(b"hello"), "notes.txt")}
    response = client.post("/api/ask", data=data, content_type="multipart/form-data")
    assert response.status_code == 415


def test_pdf_without_text_returns_422(client):
    data = {"question": "loan period", "pdf": (io.BytesIO(blank_pdf_bytes()), "scan.pdf")}
    response = client.post("/api/ask", data=data, content_type="multipart/form-data")
    assert response.status_code == 422
    assert "No text found" in response.get_json()["error"]


def test_corrupt_pdf_returns_422(client):
    data = {"question": "loan period", "pdf": (io.BytesIO(b"not a pdf"), "broken.pdf")}
    response = client.post("/api/ask", data=data, content_type="multipart/form-data")
    assert response.status_code == 422
    assert "Could not read" in response.get_json()["error"]


def test_upload_over_limit_returns_413(client):
    big = io.BytesIO(b"0" * (10 * 1024 * 1024 + 1))
    data = {"question": "loan period", "pdf": (big, "big.pdf")}
    response = client.post("/api/ask", data=data, content_type="multipart/form-data")
    assert response.status_code == 413
    assert "10 MiB" in response.get_json()["error"]


def test_unknown_route_returns_json_404(client):
    response = client.get("/nope")
    assert response.status_code == 404
    assert "error" in response.get_json()


def test_wrong_method_returns_405(client):
    assert client.get("/api/ask").status_code == 405


@patch.dict(os.environ, {}, clear=True)
def test_cloud_without_credentials_returns_502_with_sources(client):
    response = client.post("/api/ask", json={"question": "loan period", "use_cloud": True})
    assert response.status_code == 502
    body = response.get_json()
    assert "variables" in body["error"]
    assert body["sources"][0]["page"] == 1


@patch.dict(
    os.environ, WATSONX_API_KEY="unit-test", WATSONX_PROJECT_ID="mock", WATSONX_MODEL_ID="mock"
)
@patch("engine.requests.post")
def test_cloud_answer_with_mocked_ibm(post, client):
    token, chat = Mock(), Mock()
    token.json.return_value = {"access_token": "unit-test"}
    chat.json.return_value = {"choices": [{"message": {"content": "Nine days [Page 1]."}}]}
    post.side_effect = [token, chat]
    response = client.post("/api/ask", json={"question": "loan period", "use_cloud": True})
    assert response.status_code == 200
    body = response.get_json()
    assert body == body | {"answer": "Nine days [Page 1].", "mode": "cloud"}


def test_multipart_use_cloud_flag_is_parsed(client):
    with patch("api.ask") as fake_ask:
        fake_ask.return_value = Mock(error=None, sources=[], answer="x", mode="cloud")
        client.post(
            "/api/ask",
            data={"question": "loan", "use_cloud": "true"},
            content_type="multipart/form-data",
        )
    assert fake_ask.call_args.args[2] is True


def test_sample_is_parsed_once_for_repeated_questions(client):
    from service import _cached_passages

    _cached_passages.cache_clear()
    client.post("/api/ask", json={"question": "loan period"})
    client.post("/api/ask", json={"question": "damaged tool"})
    info = _cached_passages.cache_info()
    assert (info.misses, info.hits) == (1, 1)
