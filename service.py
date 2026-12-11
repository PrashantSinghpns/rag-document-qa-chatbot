"""Question answering shared by the Gradio app and the Flask REST API."""
import logging
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from engine import InputError, Passage, generate, read_passages, retrieve

SAMPLE = Path(__file__).parent / "sample_documents" / "tool-library.pdf"
MAX_QUESTION_CHARS = 2000


@dataclass
class AskResult:
    """Outcome of one question. `error` is set when no answer could be produced."""

    answer: str = ""
    sources: list[Passage] = field(default_factory=list)
    mode: str = "local"
    error: str | None = None

    @property
    def evidence(self) -> str:
        return "\n\n".join(f"[Page {hit.page}] {hit.text}" for hit in self.sources)


@lru_cache(maxsize=16)
def _cached_passages(path: str, modified_ns: int, size: int) -> tuple[Passage, ...]:
    # The file's modification time and size are part of the key, so an edited
    # file is parsed again instead of returning stale passages.
    return tuple(read_passages(path))


def load_passages(pdf) -> list[Passage]:
    """Read a PDF into passages. Repeated questions on the same file reuse the parse."""
    path = Path(pdf or SAMPLE)
    stat = path.stat()
    return list(_cached_passages(str(path), stat.st_mtime_ns, stat.st_size))


def ask(pdf, question, use_cloud=False) -> AskResult:
    question = (question or "").strip()
    if not 1 <= len(question) <= MAX_QUESTION_CHARS:
        return AskResult(error="Enter a question of 1 to 2,000 characters.")
    try:
        hits = retrieve(load_passages(pdf), question)
    except InputError as error:
        return AskResult(error=str(error))
    except Exception:
        return AskResult(error="Could not read this PDF. Try an unencrypted, text-based PDF.")
    if not hits:
        return AskResult(error="No matching passage found. Try wording from the document.")

    result = AskResult(sources=hits)
    if not use_cloud:
        result.answer = hits[0].text
        return result

    result.mode = "cloud"
    try:
        result.answer = generate(question, result.evidence)
    except InputError as error:
        result.error = str(error)
    except Exception as error:
        # Keep credentials, remote response bodies and document text out of logs.
        logging.warning("watsonx.ai request failed (%s)", type(error).__name__)
        result.error = (
            "Generation failed. Check your IBM Cloud project, model access and connection."
        )
    return result
