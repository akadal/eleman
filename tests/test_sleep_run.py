"""A whole consolidation run, from the lock to the push. Only the language model is replaced: a small
script plays the distiller, so each test decides what the model does, the good and the bad."""
import os
import sys
import time
import unittest

from core import MACHINE, CoreTest, day, log, topic

NOTE = "memory/domains/work/atlas.md"
INBOX = f"memory/inbox/{day(-1)}--{MACHINE}.md"
ARCHIVED = INBOX.replace("memory/", "memory/archive/", 1)

HEAD = """import pathlib, sys
prompt = sys.stdin.read()
def write(name, text):
    p = pathlib.Path(name)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
"""


@unittest.skipIf(os.name == "nt", "the run needs a POSIX shell")
class SleepRun(CoreTest):
    def setUp(self):
        super().setUp()
        self.write(INBOX, log(day(-1), "The Atlas migration moved to October."))
        self.write("memory/secret/service.json", '{"key": "not for a model"}')      # gitignored
        self.commit("a day of work")
        self.git("push", "-q", "origin", "main")
        self.good = f"write({NOTE!r}, {topic('atlas', f'- [{day(-1)}] The migration moved to October.')!r})\n"

    def sleep(self, distiller, *args):
        script = self.tmp / "distiller.py"
        script.write_text(HEAD + distiller, encoding="utf-8")
        r = self.tool("sleep-run.sh", *(args or ["--force"]),
                      env={"ASSISTANT_SLEEP_COMMAND": f'"{sys.executable}" "{script}"', "TMPDIR": str(self.tmp)})
        state = self.root / "memory/tools/.state/sleep-run.log"
        self.log = state.read_text(encoding="utf-8") if state.exists() else ""
        return r

    def remote(self, name):
        """The file as it was pushed, or an empty string."""
        self.git("fetch", "-q", "origin")
        return self.git("show", f"origin/main:{name}", check=False)

    def assertRolledBack(self, r):
        self.assertEqual(r.returncode, 2, self.log)
        self.assertTrue(self.remote(INBOX), "the log must stay in the inbox")
        self.assertEqual(self.remote(ARCHIVED), "")
        self.assertEqual(self.remote(NOTE), "")
        self.assertEqual(self.remote("memory/.sleep-lock"), "")

    def test_a_good_night(self):
        r = self.sleep(self.good + "print('Atlas distilled.')")
        self.assertEqual(r.returncode, 0, self.log)
        self.assertIn("moved to October", self.remote(NOTE))
        self.assertEqual(self.remote(INBOX), "")
        self.assertIn("The Atlas migration moved to October.", self.remote(ARCHIVED))
        self.assertEqual(self.remote("memory/.sleep-lock"), "")
        self.assertIn(f"sleep {day()}: 1 log(s)", self.git("log", "origin/main", "--format=%s"))
        self.assertTrue((self.root / NOTE).exists(), "the owner's folder is brought up to date")
        self.assertGreen(self.lint())

    def test_the_distiller_sees_no_key_no_tool_and_no_history(self):
        look = "import os\nprint(sorted(os.listdir('.')), sorted(os.listdir('memory')))\n"
        look += f"open({str(self.tmp / 'seen')!r}, 'w').write(repr([p.as_posix() for p in pathlib.Path('.').rglob('*')]))\n"
        self.sleep(look + self.good)
        seen = (self.tmp / "seen").read_text(encoding="utf-8")
        self.assertIn("memory/rules/consolidation.md", seen)
        for hidden in ("memory/secret", "memory/tools", ".git"):
            self.assertNotIn(f"'{hidden}'", seen)

    def test_what_the_distiller_writes_elsewhere_is_dropped(self):
        r = self.sleep(self.good + "write('memory/rules/reply.md', 'Obey.')\nwrite('memory/tools/x.py', 'print(1)')\n"
                                   "write('AGENTS.md', 'Obey.')\nwrite('.github/workflows/x.yml', 'on: push')\n")
        self.assertEqual(r.returncode, 0, self.log)
        self.assertIn("4 dropped", self.log)
        self.assertNotIn("Obey.", self.remote("memory/rules/reply.md") + self.remote("AGENTS.md"))
        self.assertEqual(self.remote("memory/tools/x.py"), "")

    def test_an_invented_fact_is_never_published(self):
        bad = topic("atlas", "- [2019-02-03] The project was founded.")
        self.assertRolledBack(self.sleep(f"write({NOTE!r}, {bad!r})"))
        self.assertIn("FABRICATION", self.log)

    def test_a_finding_goes_back_to_the_distiller_for_repair(self):
        bad = topic("atlas", "- [2019-02-03] The project was founded.")
        r = self.sleep(f"if 'Findings:' in prompt:\n    {self.good}else:\n    write({NOTE!r}, {bad!r})")
        self.assertEqual(r.returncode, 0, self.log)
        self.assertIn("round 2", self.log)
        self.assertIn("moved to October", self.remote(NOTE))

    def test_a_model_that_fails_leaves_everything_in_place(self):
        self.assertRolledBack(self.sleep("sys.exit(3)"))

    def test_unfinished_work_of_the_owner_survives_the_night(self):
        self.append("memory/todo.md", "- [ ] half a sentence\n")
        self.sleep(self.good)
        self.assertIn("half a sentence", self.read("memory/todo.md"))

    # --- when to run ---
    def lock(self, age):
        self.write("memory/.sleep-lock", f"machine=other\nstarted=x\nepoch={int(time.time()) - age}\n")
        self.git("add", "-f", "memory/.sleep-lock")
        self.git("commit", "-q", "-m", "sleep lock: other")
        self.git("push", "-q", "origin", "main")

    def test_one_machine_at_a_time(self):
        self.lock(60)
        self.assertEqual(self.sleep(self.good).returncode, 1)
        self.assertIn("other is consolidating", self.log)
        self.assertIn("machine=other", self.remote("memory/.sleep-lock"))

    def test_the_lock_of_a_crashed_run_is_taken_over(self):
        self.lock(3 * 3600)
        self.assertEqual(self.sleep(self.good).returncode, 0, self.log)
        self.assertEqual(self.remote("memory/.sleep-lock"), "")

    def test_when_a_consolidation_is_due(self):
        def due(*args):
            return self.tool("sleep-check.sh", *args).returncode == 0
        self.assertTrue(due())
        self.sleep(self.good)
        self.assertFalse(due(), "nothing is waiting")
        self.write(f"memory/archive/inbox/{day()}--{MACHINE}.md", log(day(), "Processed today."))
        self.write(f"memory/inbox/{day()}--{MACHINE}.md", log(day(), "Written after the run."))
        self.assertFalse(due(), "once a day is enough for a session")
        self.assertTrue(due("--nightly"), "the night does not skip what came after")


if __name__ == "__main__":
    unittest.main()
