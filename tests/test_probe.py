"""Distinguish a working audio transport from correct recognition."""
import contextlib
import io
import unittest

from probe import compare_speech


class ProbeTest(unittest.TestCase):
    def test_speech_comparison(self):
        expected = "Hallo, dies ist ein kurzer Sprachtest in Hamburg."
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertTrue(compare_speech(expected, expected.lower().replace(",", "")))
            self.assertNotIn("Hinweis", output.getvalue())
            self.assertTrue(compare_speech(expected, expected.replace("Sprachtest", "Sprachdust")))
            self.assertIn("Hinweis", output.getvalue())
            self.assertFalse(compare_speech(expected, ""))
            self.assertFalse(compare_speech(expected, "Der Satz ist ganz anders."))
