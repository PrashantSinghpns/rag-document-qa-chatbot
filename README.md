# RAG Document QA Chatbot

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

## Enable IBM watsonx.ai generation

Use an IBM Cloud watsonx.ai project in **us-south** with access to a chat-capable foundation model. Copy `.env.example` to `.env` beside `app.py`, then set:

| Variable | Value |
| --- | --- |
| `WATSONX_API_KEY` | IBM Cloud API key authorized for your project |
| `WATSONX_PROJECT_ID` | Your watsonx.ai project ID |
| `WATSONX_MODEL_ID` | A chat model ID available in that project and region |

Restart the app. Select the IBM checkbox only for content you intend to send to IBM Cloud. The app exchanges the API key for an IAM token and sends the selected excerpts to the [watsonx.ai chat API](https://cloud.ibm.com/apidocs/watsonx-ai). Local credentials belong in the ignored `.env` file or process environment.

## Verification

Run `python -m unittest -v`. Tests cover retrieval from both sample pages, blank and unmatched queries, missing cloud configuration, and the cloud request/response path using mock responses. Live IBM authentication, model availability and generated answer quality have not been verified.

## Attribution

This independent portfolio implementation was inspired by a document-QA exercise in IBM coursework on Coursera. The application, retrieval implementation and fictional handbook were prepared separately for this repository. The course introduced a vector-search workflow. This edition uses lexical retrieval and an optional direct IBM Cloud chat request.
