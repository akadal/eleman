"""Recall without a local model: the search that needs nothing but Python, and what it must never return."""
import unittest

from core import CoreTest, day, topic


class Recall(CoreTest):
    # A port where nothing listens: the test must not depend on a model that happens to be installed.
    OFF = {"OLLAMA_URL": "http://127.0.0.1:9"}

    def recall(self, *args, env=None):
        return self.tool("memory-recall.py", *args, env=env or self.OFF)

    def test_the_right_file_comes_first(self):
        self.write("memory/domains/work/atlas.md", topic("atlas", f"- [{day()}] The migration moved to October."))
        self.write("memory/domains/work/garden.md", topic("garden", f"- [{day()}] The tomatoes were planted."))
        r = self.recall("When were tomatoes planted?")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith("=== domains/work/garden.md"), r.stdout[:200])

    def test_keys_and_the_answer_sheet_are_never_returned(self):
        self.write("memory/secret/zebra.md", "The zebra password.\n")
        self.append("memory/tools/golden-set.md", "\nThe zebra answer.\n")
        self.assertNotIn("zebra", self.recall("zebra").stdout.lower())

    def test_memory_is_never_sent_to_another_machine(self):
        r = self.recall("atlas", env={"OLLAMA_URL": "http://models.example.org:11434"})
        self.assertEqual(r.returncode, 1)
        self.assertIn("not this machine", r.stderr)


if __name__ == "__main__":
    unittest.main()
