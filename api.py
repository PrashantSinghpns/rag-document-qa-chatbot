"""Flask REST API for document question answering.

Run locally:   flask --app api run --port 8000
Production:    gunicorn -b 0.0.0.0:8000 "api:create_app()"

Endpoints
  GET  /health    -> {"status": "ok"}
  POST /api/ask   -> JSON body {"question": "...", "use_cloud": false} asks the bundled sample,
                     or multipart form with fields `question`, optional `use_cloud` and a `pdf` file.
"""
import tempfile
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from service import ask

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
TRUE_VALUES = {"1", "true", "yes", "on"}


class ApiError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


def _read_request() -> tuple[str, bool, object]:
    """Return (question, use_cloud, uploaded file or None) from JSON or multipart input."""
    if request.files or request.form:
        upload = request.files.get("pdf")
        if upload is not None and not upload.filename.lower().endswith(".pdf"):
            raise ApiError("The uploaded file must be a .pdf", 415)
        use_cloud = request.form.get("use_cloud", "false").strip().lower() in TRUE_VALUES
        return request.form.get("question", ""), use_cloud, upload

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("Send JSON like {\"question\": \"...\"} or a multipart form with a pdf file.")
    question = data.get("question", "")
    use_cloud = data.get("use_cloud", False)
    if not isinstance(question, str) or not isinstance(use_cloud, bool):
        raise ApiError("`question` must be a string and `use_cloud` a boolean.")
    return question, use_cloud, None


def _result_json(result):
    return {
        "answer": result.answer,
        "mode": result.mode,
        "sources": [{"page": hit.page, "text": hit.text} for hit in result.sources],
    }


def create_app() -> Flask:
    load_dotenv()
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    @app.post("/api/ask")
    def ask_question():
        question, use_cloud, upload = _read_request()
        if upload is None:
            result = ask(None, question, use_cloud)
        else:
            # Save the upload to a private temporary file, read it, then delete it.
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "upload.pdf"
                upload.save(path)
                result = ask(path, question, use_cloud)

        if result.error and not result.sources:
            status = 404 if result.error.startswith("No matching passage") else 422
            if result.error.startswith("Enter a question"):
                status = 400
            raise ApiError(result.error, status)
        if result.error:
            # Retrieval worked but cloud generation failed: return the evidence anyway.
            return jsonify(_result_json(result) | {"error": result.error}), 502
        return jsonify(_result_json(result))

    @app.errorhandler(ApiError)
    def handle_api_error(error: ApiError):
        return jsonify(error=error.message), error.status

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        # Return JSON instead of Flask's HTML error pages (404, 405, 413 ...).
        message = "PDF uploads are limited to 10 MiB." if error.code == 413 else error.description
        return jsonify(error=message), error.code

    return app
