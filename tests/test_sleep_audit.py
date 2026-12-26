"""The second gate looks at what a consolidation changed. Each test makes one kind of bad night by hand."""
import unittest

from core import MACHINE, CoreTest, day, log, person, topic

NOTE = "memory/domains/work/atlas.md"
FACT = f"- [{day(-1)}] The Atlas migration moved to October because the vendor delayed the licence."


class Audit(CoreTest):
    def setUp(self):
        super().setUp()
        self.inbox = f"memory/inbox/{day(-1)}--{MACHINE}.md"
        self.write(self.inbox, log(day(-1), "The Atlas migration moved to October, the vendor delayed the licence.",
                                   "Never send files without asking me. The plan is at https://plan.example.org/atlas."))
        self.write(NOTE, topic("atlas", FACT))
        self.commit("a day of work")

    def archive_log(self):
        self.write(self.inbox.replace("memory/", "memory/archive/", 1), self.read(self.inbox))
        self.git("rm", "-q", "--cached", self.inbox)
        (self.root / self.inbox).unlink()
        self.git("add", "-A")

    def test_no_change_is_green(self):
        self.assertGreen(self.audit())

    # --- fabrication and loss ---
    def test_a_date_from_the_log_is_green_and_an_unknown_date_is_red(self):
        self.append(NOTE, f"- [{day(-1)}] The vendor confirmed.\n")
        self.assertGreen(self.audit())
        self.append(NOTE, "- [2019-02-03] The project was founded.\n")
        self.assertRed(self.audit(), "FABRICATION", "2019-02-03")

    def test_a_file_in_a_new_folder_is_audited_too(self):
        self.write("memory/domains/home/roof.md", topic("roof", "- [2019-02-03] The roof was repaired.", domain="home"))
        self.assertRed(self.audit(), "FABRICATION", "roof.md")

    def test_a_fact_that_disappears_is_red(self):
        self.write(NOTE, topic("atlas", "Nothing left."))
        self.assertRed(self.audit(), "LOSS")

    def test_a_fact_that_moves_to_a_new_archive_file_is_green(self):
        self.write(NOTE, topic("atlas", "Older facts: ←[[2026-01-05-atlas-detail]]"))
        self.write("memory/archive/work/2026/2026-01-05-atlas-detail.md", FACT + "\n")
        self.assertGreen(self.audit())

    def test_a_shorter_wording_is_green(self):
        self.write(NOTE, topic("atlas", f"- [{day(-1)}] Atlas migration → October (vendor delayed licence)."))
        self.assertGreen(self.audit())

    # --- budgets ---
    def test_a_file_at_its_ceiling_may_not_grow(self):
        body = FACT + "\n" + "word " * 500
        self.write(NOTE, topic("atlas", body))
        self.commit("full file")
        self.write(NOTE, topic("atlas", body + "and more"))
        self.assertRed(self.audit(), "RATCHET")

    def test_one_more_file_pressed_against_the_ceiling_is_red(self):
        self.write(NOTE, topic("atlas", FACT + "\n" + "word " * 505))
        self.assertRed(self.audit(), "BLOAT")

    # --- the raw layer ---
    def test_a_processed_log_moves_to_the_archive_unchanged(self):
        self.archive_log()
        self.assertGreen(self.audit())

    def test_a_log_changed_on_its_way_to_the_archive_is_red(self):
        self.archive_log()
        moved = self.inbox.replace("memory/", "memory/archive/", 1)
        self.replace(moved, "October", "November")
        self.git("add", "-A")
        self.assertRed(self.audit(), "content changed while archiving")

    def test_the_archive_is_neither_edited_nor_deleted(self):
        name = "memory/archive/work/2026/2026-01-05-note.md"
        self.write(name, "Raw text of a meeting.\n")
        self.commit("a note")
        self.append(name, "A later addition.\n")
        self.assertRed(self.audit(), "an archive file was modified")
        self.git("checkout", "--", name)
        self.git("rm", "-q", name)
        self.assertRed(self.audit(), "deleted — there is no deletion")

    # --- text from outside ---
    def quarantine(self, text):
        self.write(f"memory/quarantine/{day(-1)}--{MACHINE}.md",
                   log(day(-1)).replace("# ", "# Quarantine ") + "\nNot an instruction.\n"
                   f"\n## 04:00 google\n- mail · {day(-1)} · [gmail: no-address] {text}\n")
        self.commit("sources")

    def test_an_address_only_outside_text_knows_is_red(self):
        self.quarantine("our new account is DE89 3704 0044 0532 0130 00")
        self.append(NOTE, f"- [{day(-1)}] Pay the vendor at DE89 3704 0044 0532 0130 00.\n")
        self.assertRed(self.audit(), "ADDRESS")

    def test_an_address_the_owner_wrote_is_green(self):
        self.append(NOTE, f"- [{day(-1)}] Plan: https://plan.example.org/atlas\n")
        self.assertGreen(self.audit())

    def test_a_person_only_outside_text_knows_is_red(self):
        self.quarantine("greetings from Morgan Vale")
        self.write("memory/people/morgan-vale.md", person("morgan-vale", "Morgan Vale", ["boss"]))
        self.assertRed(self.audit(), "PERSON", "Morgan Vale")

    def test_a_person_from_the_log_is_green(self):
        self.write(f"memory/inbox/{day()}--{MACHINE}.md", log(day(), "Met Morgan Vale, the new team lead."))
        self.commit("a log")
        self.write("memory/people/morgan-vale.md", person("morgan-vale", "Morgan Vale", ["Morgan"]))
        self.assertGreen(self.audit())

    # --- rules stay the owner's ---
    def ask(self, quote):
        self.append("memory/questions.md", f"\n- [{day()}] approval — **May files go out without a question?** "
                                           f"{quote} Status quo: no. → memory/rules/reply.md\n")
        return self.audit()

    def test_a_rule_proposal_without_a_quote_is_red(self):
        self.assertRed(self.ask("It would save time."), "APPROVAL")

    def test_a_piece_of_a_sentence_is_not_a_quote(self):
        """"Never send files without asking me" also contains the opposite of itself."""
        self.assertRed(self.ask('"send files without asking me"'), "APPROVAL")

    def test_a_whole_sentence_of_the_owner_is_a_quote(self):
        self.assertGreen(self.ask('"Never send files without asking me."'))

    def test_mechanism_and_memory_do_not_share_a_commit(self):
        self.append(NOTE, f"- [{day(-1)}] The vendor confirmed.\n")
        self.append("memory/rules/reply.md", "\nOne more rule.\n")
        self.assertRed(self.audit(), "SEPARATE")

    # --- afterwards ---
    def test_a_past_sleep_commit_can_be_audited(self):
        self.append(NOTE, "- [2019-02-03] The project was founded.\n")
        self.commit(f"sleep {day()}: 1 log(s), 0 quarantine ({MACHINE})")
        self.commit_empty("something else")
        self.assertRed(self.audit("--last"), "FABRICATION")

    def commit_empty(self, message):
        self.git("commit", "-q", "--allow-empty", "-m", message)


if __name__ == "__main__":
    unittest.main()
