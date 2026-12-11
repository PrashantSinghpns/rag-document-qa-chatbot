# RAG Document QA Chatbot

[![CI](https://github.com/PrashantSinghpns/rag-document-qa-chatbot/actions/workflows/ci.yml/badge.svg)](https://github.com/PrashantSinghpns/rag-document-qa-chatbot/actions/workflows/ci.yml)

Ask a question about a text-based PDF and inspect the passages behind the result. Try the fictional Alder Street Tool Library handbook without an API key. For example, **“What is the loan period?”** retrieves page 1, which specifies nine calendar days. **“What tag is used for a damaged tool?”** retrieves the orange repair tag instructions on page 2.

![Local question about a damaged tool with the matching handbook passage on page 2](screenshots/local-qa.png)

## How it works

```mermaid
flowchart LR
  A[PDF or sample] --> B[Extract text by page]
  B --> C[Overlapping word windows]
  C --> D[BM25 ranking]
  Q[Question] --> D
  D --> E[Up to three labeled passages]
  E --> F[Local excerpt view]
  E --> G[Optional watsonx.ai chat request]
  Q --> G
  G --> H[Generated answer beside evidence]
```

Gradio accepts one PDF and one standalone question per submission. pypdf extracts each page separately so citations refer to physical PDF page numbers. The retriever builds windows of 180 words with a 40-word overlap and ranks them with BM25. Local mode returns the highest-ranked passage verbatim. With cloud generation enabled, the app sends the question and selected passages to IBM and displays the model response alongside the original evidence.

BM25 makes retrieval inspectable and inexpensive for a small document. It relies on shared terms and can miss paraphrases. An overlapping word can also produce an irrelevant match. Check the passage before relying on an answer, including a model-generated citation. The app reparses the PDF for each question. Scans require OCR beforehand. Uploads are limited to 10 MiB and 100 pages.

## Run locally

Use Python 3.14 and a virtual environment.

```sh
python -m venv .venv
```

Activate with `.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on macOS/Linux. Then run:

```sh
python -m pip install -r requirements.txt
python app.py
```

Open the local address printed by Gradio. Leave the PDF field empty to use the included sample, enter a question and select **Submit**. Leave the IBM checkbox unchecked for local retrieval. Gradio may temporarily cache uploaded files on the machine running the app.

## REST API (Flask)

The same retrieval is available as a JSON API, so other applications can ask questions without the Gradio page. The Gradio app and the API share one question-answering module (`service.py`), and the bundled sample is parsed once and cached between requests.

| Method | Path | Body | Returns |
| --- | --- | --- | --- |
| `GET` | `/health` | none | `{"status": "ok"}` |
| `POST` | `/api/ask` | JSON `{"question": "...", "use_cloud": false}` (asks the bundled sample) or a multipart form with `question`, optional `use_cloud` and a `pdf` file | `{"answer": "...", "mode": "local", "sources": [{"page": 1, "text": "..."}]}` |

Errors are JSON with an `error` message: 400 for a blank, overlong or malformed question, 404 when no passage matches, 413 for uploads over 10 MiB, 415 for a non-PDF upload, 422 for an unreadable or text-free PDF, and 502 when IBM generation fails (the retrieved `sources` are still returned).

Run it locally after installing the requirements:

```sh
flask --app api run --port 8000
```

```sh
curl -X POST http://localhost:8000/api/ask -H "Content-Type: application/json" -d "{\"question\": \"What is the loan period?\"}"
curl -X POST http://localhost:8000/api/ask -F "question=What tag is used for a damaged tool?" -F "pdf=@sample_documents/tool-library.pdf"
```

### Run the API with Docker

```sh
docker build -t rag-document-qa-api .
docker run -p 8000:8000 --env-file .env rag-document-qa-api
```

The container serves the API with Gunicorn on port 8000. `--env-file .env` is only needed for IBM generation; leave it out for local retrieval.

## Enable IBM watsonx.ai generation

Use an IBM Cloud watsonx.ai project in **us-south** with access to a chat-capable foundation model. Copy `.env.example` to `.env` beside `app.py`, then set:

| Variable | Value |
| --- | --- |
| `WATSONX_API_KEY` | IBM Cloud API key authorized for your project |
| `WATSONX_PROJECT_ID` | Your watsonx.ai project ID |
| `WATSONX_MODEL_ID` | A chat model ID available in that project and region |

Restart the app. Select the IBM checkbox only for content you intend to send to IBM Cloud. The app exchanges the API key for an IAM token and sends the selected excerpts to the [watsonx.ai chat API](https://cloud.ibm.com/apidocs/watsonx-ai). Local credentials belong in the ignored `.env` file or process environment.

## Verification

Install the development requirements and run the tests:

```sh
python -m pip install -r requirements-dev.txt
python -m pytest --cov=.
ruff check .
```

28 tests cover retrieval from both sample pages, blank and unmatched queries, unreadable and text-free PDFs, missing cloud configuration, the cloud request/response path with mocked IBM responses, and every API route and error code. GitHub Actions runs the linter and tests on each push, then builds the Docker image, starts it and checks a real `/api/ask` request. Live IBM authentication, model availability and generated answer quality have not been verified.

## Attribution

This independent portfolio implementation was inspired by a document-QA exercise in IBM coursework on Coursera. The application, retrieval implementation and fictional handbook were prepared separately for this repository. The course introduced a vector-search workflow. This edition uses lexical retrieval and an optional direct IBM Cloud chat request.
