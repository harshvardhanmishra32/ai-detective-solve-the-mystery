import json
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator

from extraction import Document, extract_events, schema_for
from llm_client import Ollama


@patch("llm_client.HTTPConnection")
class OllamaTests(unittest.TestCase):
    doc = Document("X42", "X42.txt", "A new note.")

    def test_local_chat_payload_and_model_switch(self, connect):
        Draft202012Validator.check_schema(schema_for(self.doc))
        connection = connect.return_value
        response = connection.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"done":true,"done_reason":"stop","message":{"content":"[]"}}'
        for client in (Ollama(), Ollama("qwen3:8b")):
            self.assertEqual(extract_events(self.doc, client), [])
            connect.assert_called_with("127.0.0.1", 11434, timeout=240)
            method, path, raw, _ = connection.request.call_args.args
            self.assertEqual((method, path), ("POST", "/api/chat"))
            payload = json.loads(raw)
            self.assertEqual(payload["model"], client.model)
            self.assertEqual(payload["messages"][1], {"role": "user", "content": self.doc.text})
            self.assertEqual(payload["format"], schema_for(self.doc))
            self.assertIs(payload["think"], False)
            self.assertIs(payload["stream"], False)
            self.assertEqual(payload["options"]["temperature"], 0)
            connection.close.assert_called()

    def test_incomplete_or_invalid_response(self, connect):
        response = connect.return_value.getresponse.return_value
        response.status = 200
        for body in (b'{"done":true,"done_reason":"length","message":{"content":"[]"}}',
                     b'{"done":true,"done_reason":"stop","message":{}}', b"bad json"):
            response.read.return_value = body
            with self.assertRaisesRegex(ValueError, "X42"):
                extract_events(self.doc, Ollama())

    def test_unavailable_server_or_model(self, connect):
        connection = connect.return_value
        connection.getresponse.return_value.status = 404
        with self.assertRaisesRegex(RuntimeError, "ollama pull"):
            extract_events(self.doc, Ollama())
        connection.request.side_effect = ConnectionRefusedError()
        with self.assertRaisesRegex(RuntimeError, "ollama serve"):
            extract_events(self.doc, Ollama())
