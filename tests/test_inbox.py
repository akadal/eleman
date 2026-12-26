"""Capture: one way in, nothing overwritten, and one question at a time."""
import re
import subprocess
import sys
import unittest

from core import ENV, MACHINE, CoreTest, day

LOG = f"memory/inbox/{day()}--{MACHINE}.md"


class InboxAppend(CoreTest):
    def test_the_first_block_opens_the_day_and_the_second_is_added(self):
        r = self.tool("inbox-append.py", "--time", "09:15", "--text", "First.")
        self.assertEqual(r.stdout.strip(), LOG, r.stderr)
        first = self.read(LOG)
        self.assertIn("## 09:15\nFirst.\n", first)
        self.tool("inbox-append.py", "--time", "10:30", "--text", "Second.")
        self.assertEqual(self.read(LOG), first + "\n## 10:30\nSecond.\n")
        self.assertGreen(self.lint())

    def test_text_from_stdin_keeps_its_letters(self):
        self.tool("inbox-append.py", stdin="Çay, façade, 東京.\n")
        self.assertIn("Çay, façade, 東京.", self.read(LOG))

    def test_an_empty_block_is_refused(self):
        self.assertNotEqual(self.tool("inbox-append.py", "--text", "  ").returncode, 0)
        self.assertFalse((self.root / LOG).exists())

    def test_a_file_opened_by_hand_gets_its_header_and_keeps_its_text(self):
        self.write(LOG, "written by hand\n")
        self.assertRed(self.lint(), "no frontmatter")
        self.tool("inbox-append.py", "--text", "By the tool.")
        self.assertIn("written by hand", self.read(LOG))
        self.assertGreen(self.lint())

    def test_sessions_writing_at_the_same_moment_lose_nothing(self):
        tool = str(self.root / "memory/tools/inbox-append.py")
        many = ("import datetime, runpy, sys\ntool = runpy.run_path(sys.argv[1])\n"
                "for i in range(40):\n    tool['append'](f'Block {sys.argv[2]}-{i}.', datetime.datetime.now())\n")
        running = [subprocess.Popen([sys.executable, "-c", many, tool, str(n)], cwd=self.root, env=ENV)
                   for n in range(8)]
        for p in running:
            self.assertEqual(p.wait(100), 0)
        found = re.findall(r"Block (\d+)-(\d+)\.\n", self.read(LOG))
        self.assertEqual(sorted((int(n), int(i)) for n, i in found), [(n, i) for n in range(8) for i in range(40)])
        self.assertGreen(self.lint())

    def test_the_name_of_the_machine(self):
        self.write("memory/.machine", "Work Mac\n")
        self.assertEqual(self.tool("_machine.py").stdout.strip(), "work-mac")
        (self.root / "memory/.machine").unlink()
        self.assertEqual(self.tool("_machine.py", env={"ASSISTANT_MACHINE": "cloud"}).stdout.strip(), "cloud")
        self.assertRegex(self.tool("_machine.py").stdout.strip(), r"^[a-z0-9-]+$")


class QuestionPick(CoreTest):
    def ask(self, *lines):
        self.write("memory/questions.md", "# Questions\n\n" + "\n".join(lines) + "\n")

    def pick(self, *args):
        return self.tool("question-pick.py", *args).stdout

    def test_silent_without_a_question(self):
        self.assertEqual(self.pick(), "")

    def test_the_nearest_due_date_comes_first_and_an_undated_question_ages(self):
        self.ask(f"- [{day(-1)}] fact · due {day(20)} — **Dated?** Status quo: open.",
                 f"- [{day(-25)}] fact — **Undated and old?** Status quo: open.")
        self.assertIn("Undated and old?", self.pick())
        self.ask(f"- [{day(-1)}] fact · due {day(2)} — **Dated?** Status quo: open.",
                 f"- [{day(-25)}] fact — **Undated and old?** Status quo: open.")
        self.assertIn("Dated?", self.pick())

    def test_asked_twice_is_not_asked_again(self):
        self.ask(f"- [{day()}] fact · asked 0 — **Which office?** Status quo: open.")
        for n in (1, 2):
            self.pick("--asked")
            self.assertEqual(re.findall(r"asked \d+", self.read("memory/questions.md")), [f"asked {n}"])
            self.assertGreen(self.lint())
        self.assertEqual(self.pick(), "")

    def test_a_yes_does_not_loosen_a_safety_rule(self):
        self.ask(f"- [{day()}] approval — **Merge the two Alexes?** Status quo: separate. → memory/people/")
        self.assertIn("never loosens a safety rule", self.pick())


if __name__ == "__main__":
    unittest.main()
