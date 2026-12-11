import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from pypdf import PdfWriter

from app import SAMPLE, answer
from engine import read_passages


class DocumentQATests(unittest.TestCase):
    @patch("engine.PdfReader")
    def test_long_page_keeps_overlap_and_source(self, reader):
        page = Mock()
        page.extract_text.return_value = " ".join(f"word{i}" for i in range(325))
        reader.return_value.is_encrypted = False
        reader.return_value.pages = [page]
        chunks = read_passages(SAMPLE)
        self.assertEqual([item.page for item in chunks], [1, 1, 1])
        self.assertEqual(chunks[0].text.split()[-40:], chunks[1].text.split()[:40])
        self.assertTrue(chunks[-1].text.endswith("word324"))

    def test_sample_questions(self):
        for question, fact, page in [
            ("What is the loan period?", "nine calendar days", 1),
            ("What tag is used for a damaged tool?", "orange repair tag", 2),
        ]:
            with self.subTest(question=question):
                reply, sources = answer(None, question)
                self.assertIn(fact, reply)
                self.assertTrue(sources.startswith(f"[Page {page}]"))

    def test_unrelated_question(self):
        self.assertEqual(answer(None, "astronomy quasars")[1], "")

    def test_empty_question(self):
        self.assertIn("Enter a question", answer(None, "  ")[0])

    def test_unreadable_uploads(self):
        with TemporaryDirectory() as directory:
            uploaded = Path(directory) / "upload.pdf"
            uploaded.write_bytes(b"not a PDF")
            self.assertIn("Could not read", answer(uploaded, "loan period")[0])
            writer = PdfWriter()
            writer.add_blank_page(width=200, height=200)
            writer.write(uploaded)
            self.assertIn("No text found", answer(uploaded, "loan period")[0])
            writer.encrypt("example")
            writer.write(uploaded)
            self.assertIn("unencrypted", answer(uploaded, "loan period")[0])

    @patch.dict(os.environ, {}, clear=True)
    def test_missing_credentials_preserves_sources(self):
        reply, sources = answer(None, "loan period", True)
        self.assertIn("variables", reply)
        self.assertIn("[Page 1]", sources)

    @patch("service.generate", side_effect=TimeoutError("private service detail"))
    def test_service_failure_keeps_local_evidence(self, generate):
        reply, sources = answer(None, "loan period", True)
        self.assertIn("Generation failed", reply)
        self.assertNotIn("private service detail", reply)
        self.assertIn("nine calendar days", sources)

    @patch.dict(os.environ, WATSONX_API_KEY="unit-test", WATSONX_PROJECT_ID="mock", WATSONX_MODEL_ID="mock")
    @patch("engine.requests.post")
    def test_cloud_request_with_mock_responses(self, post):
        token, chat = Mock(), Mock()
        token.json.return_value = {"access_token": "unit-test"}
        chat.json.return_value = {"choices": [{"message": {"content": "Nine days [Page 1]."}}]}
        post.side_effect = [token, chat]
        reply, sources = answer(None, "loan period", True)
        self.assertEqual(reply, "Nine days [Page 1].")
        payload = post.call_args.kwargs["json"]
        self.assertIn(sources, payload["messages"][-1]["content"])
        self.assertEqual(post.call_count, 2)


if __name__ == "__main__":
    unittest.main()
