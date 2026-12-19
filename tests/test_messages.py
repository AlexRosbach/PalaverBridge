"""Every error shown to a user needs an English text."""
import ast
import unittest
from pathlib import Path

from messages import EN, language, translate

ROOT = Path(__file__).resolve().parents[1]


def templates():
    for file in ROOT.glob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "Problem" and node.args:
                text = node.args[0]
                if isinstance(text, ast.Constant):
                    yield file.name, text.value
                elif isinstance(text, ast.JoinedStr):
                    yield file.name, "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in text.values)
                else:
                    yield file.name, ast.unparse(text)


class MessagesTest(unittest.TestCase):
    def test_complete(self):
        found = list(templates())
        self.assertGreater(len(found), 80)
        self.assertEqual([item for item in found if item[1] not in EN], [])

    def test_placeholders(self):
        for source, target in EN.items():
            self.assertEqual(source.count("{}"), target.count("{}"), source)

    def test_values(self):
        for text, expected in (
                ("Haru-WebSocket HTTP 500", "Haru WebSocket HTTP 500"),
                ("Haru-WebSocket HTTP 500. Loopback und Port prüfen.",
                 "Haru WebSocket HTTP 500. Check loopback and port."),
                ("Spracherkennung antwortet mit HTTP 503", "Speech recognition responded with HTTP 503"),
                ("Ungültiger Schlüssel für HA_TOKEN", "Invalid key for HA_TOKEN"),
                ("Unübersetzt", "Unübersetzt")):
            self.assertEqual(translate(text, "en"), expected)
            self.assertEqual(translate(text, "de"), text)

    def test_language(self):
        self.assertEqual([language(v) for v in ("en-US,en;q=0.9", "EN", "de-DE,en;q=0.5", "*", "", None)],
                         ["en", "en", "de", "de", "de", "de"])


if __name__ == "__main__":
    unittest.main()
