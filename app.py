"""Run with python app.py. The bundled sample is the default document."""
import logging
from pathlib import Path

from dotenv import load_dotenv

from engine import InputError, generate, read_passages, retrieve

SAMPLE = Path(__file__).parent / "sample_documents" / "tool-library.pdf"


def answer(pdf, question, use_cloud=False):
    question = (question or "").strip()
    if not 1 <= len(question) <= 2000:
        return "Enter a question of 1 to 2,000 characters.", ""
    try:
        hits = retrieve(read_passages(pdf or SAMPLE), question)
    except InputError as error:
        return str(error), ""
    except Exception:
        return "Could not read this PDF. Try an unencrypted, text-based PDF.", ""
    if not hits:
        return "No matching passage found. Try wording from the document.", ""
    evidence = "\n\n".join(f"[Page {hit.page}] {hit.text}" for hit in hits)
    if not use_cloud:
        return "Closest passage (local search):\n" + hits[0].text, evidence
    try:
        return generate(question, evidence), evidence
    except InputError as error:
        return str(error), evidence
    except Exception as error:
        # Keep credentials, remote response bodies and document text out of logs.
        logging.warning("watsonx.ai request failed (%s)", type(error).__name__)
    return "Generation failed. Check your IBM Cloud project, model access and connection.", evidence


def build_demo():
    # Keep PDF retrieval usable from tests and scripts without starting Gradio.
    import gradio as gr

    return gr.Interface(
        fn=answer, title="Document QA",
        description="Ask a standalone question about a PDF. Leave the upload empty to try the fictional tool-library handbook.",
        inputs=[gr.File(label="PDF (optional)", file_types=[".pdf"]),
                gr.Textbox(label="Question", placeholder="How long is the loan period?"),
                gr.Checkbox(label="Send question and matching passages to IBM watsonx.ai", value=False)],
        outputs=[gr.Textbox(label="Answer", lines=5), gr.Textbox(label="Source passages", lines=8)],
        flagging_mode="never", analytics_enabled=False,
    )


if __name__ == "__main__":
    load_dotenv()
    build_demo().launch(server_name="127.0.0.1", max_file_size="10mb")
