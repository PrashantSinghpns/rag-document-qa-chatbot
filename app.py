"""Gradio interface. Run with python app.py. The bundled sample is the default document."""
from dotenv import load_dotenv

from service import SAMPLE, ask  # noqa: F401  (SAMPLE is re-exported for tests and scripts)


def answer(pdf, question, use_cloud=False):
    """Return (answer text, source passages text) for the Gradio outputs."""
    result = ask(pdf, question, use_cloud)
    if result.error:
        return result.error, result.evidence
    if result.mode == "local":
        return "Closest passage (local search):\n" + result.answer, result.evidence
    return result.answer, result.evidence


def build_demo():
    # Keep PDF retrieval usable from tests and scripts without starting Gradio.
    import gradio as gr

    return gr.Interface(
        fn=answer, title="Document QA",
        description=("Ask a standalone question about a PDF. "
                     "Leave the upload empty to try the fictional tool-library handbook."),
        inputs=[gr.File(label="PDF (optional)", file_types=[".pdf"]),
                gr.Textbox(label="Question", placeholder="How long is the loan period?"),
                gr.Checkbox(label="Send question and matching passages to IBM watsonx.ai", value=False)],
        outputs=[gr.Textbox(label="Answer", lines=5), gr.Textbox(label="Source passages", lines=8)],
        flagging_mode="never", analytics_enabled=False,
    )


if __name__ == "__main__":
    load_dotenv()
    build_demo().launch(server_name="127.0.0.1", max_file_size="10mb")
