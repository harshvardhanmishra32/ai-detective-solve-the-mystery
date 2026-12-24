"""Local Ollama transport. No API key, cloud fallback or document access."""

import json
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException


@dataclass(frozen=True)
class Ollama:
    model: str = "qwen3:4b"
    timeout: int = 240

    def __call__(self, instructions: str, text: str, schema: dict) -> str:
        if "cloud" in self.model.lower():
            raise ValueError("Use a local model tag")
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": instructions},
                {"role": "user", "content": text},
            ],
            "format": schema,
            "think": False,
            "stream": False,
            "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 4096},
        }
        connection = HTTPConnection("127.0.0.1", 11434, timeout=self.timeout)
        try:
            connection.request("POST", "/api/chat", json.dumps(body),
                               {"Content-Type": "application/json"})
            response = connection.getresponse()
            if response.status == 404:
                raise RuntimeError(f"Model unavailable. Run ollama pull {self.model}")
            if response.status != 200:
                raise RuntimeError(f"Ollama returned HTTP {response.status}")
            result = json.loads(response.read())
        except (OSError, HTTPException) as exc:
            raise RuntimeError(f"Check ollama serve on localhost:11434 ({exc})") from exc
        finally:
            connection.close()

        if not isinstance(result, dict) or result.get("done") is not True or result.get("done_reason") != "stop":
            raise ValueError("Incomplete Ollama response")
        message = result.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            raise ValueError("Missing Ollama message content")
        return message["content"]
