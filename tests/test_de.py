import json, os, subprocess, sys, tempfile, unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DE = os.path.join(REPO, "scripts", "de.py")
sys.path.insert(0, os.path.join(REPO, "scripts"))
import de  # noqa: E402


class Engine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.vault = os.path.join(self.tmp.name, "vault")
        os.makedirs(os.path.join(self.vault, "Daily"))
        with open(os.path.join(self.vault, "Daily", "d1.md"), "w") as f:
            f.write("- [ ] call the bank\n")
        self.env = dict(os.environ, DECISIONS_ENGINE_POINTER=os.path.join(self.tmp.name, "pointer.json"))
        self.env.pop("DECISIONS_ENGINE_HOME", None)

    def tearDown(self):
        self.tmp.cleanup()

    def run_de(self, *args, ok=True):
        r = subprocess.run([sys.executable, DE, *args], env=self.env, capture_output=True, text=True)
        if ok:
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        return r

    def init(self):
        self.run_de("init", "obsidian", "--vault", self.vault, "--notes", "Daily/*.md")
        self.home = os.path.join(self.vault, "Decisions Engine")

    def test_init_creates_layout(self):
        self.init()
        for f in ["config.json", "state.md", "decision-log.md", "Decisions Engine.base"]:
            self.assertTrue(os.path.exists(os.path.join(self.home, f)), f)
        base = open(os.path.join(self.home, "Decisions Engine.base")).read()
        self.assertIn('name: "Needs you"', base)
        self.assertIn('file.inFolder("Decisions Engine/Items")', base)

    def test_add_dedupe_set_and_roundtrip(self):
        self.init()
        self.run_de("add", "Raise Pro to $59?", "--kind", "Decision", "--status", "Needs you", "--flags", "money,outside eyes",
                    "--yes-does", "Change the price", "--agent-call", "Not now", "--if-no-answer", "Keep $49", "--due", "2026-12-19")
        r = self.run_de("add", "raise pro to $59", "--kind", "Task", "--status", "Captured", ok=False)
        self.assertEqual(r.returncode, 3)
        self.run_de("set", "Raise Pro to $59", "answer=Yes", 'answer_note=only for new users "test"')
        data, _ = de.parse_note(open(os.path.join(self.home, "Items", "Raise Pro to $59.md")).read())
        self.assertEqual(data["flags"], ["money", "outside eyes"])
        self.assertEqual(data["answer_note"], 'only for new users "test"')
        self.assertEqual(data["due"], "2026-12-19")
        answered = json.loads(self.run_de("list", "--answered", "--json").stdout)
        self.assertEqual([a["title"] for a in answered], ["Raise Pro to $59"])

    def test_obsidian_block_lists_parse(self):
        text = "---\nstatus: Needs you\nflags:\n  - money\n  - \"can't undo\"\nanswer: Yes\n---\nbody"
        data, body = de.parse_note(text)
        self.assertEqual(data["flags"], ["money", "can't undo"])
        self.assertEqual(data["answer"], "Yes")
        self.assertEqual(body, "body")

    def test_bad_values_rejected(self):
        self.init()
        r = self.run_de("add", "X", "--kind", "Task", "--status", "Captured", "--flags", "vibes", ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.run_de("add", "Y", "--kind", "Task", "--status", "Captured")
        r = self.run_de("set", "Y", "answer=Maybe", ok=False)
        self.assertNotEqual(r.returncode, 0)

    def test_log_answer_match_and_stats(self):
        self.init()
        self.run_de("add", "Cancel workspace?", "--kind", "Decision", "--status", "Needs you", "--flags", "can't undo",
                    "--yes-does", "Cancel it", "--agent-call", "Not now", "--if-no-answer", "Keep it", "--due", "2026-12-19")
        self.run_de("add", "Summarize interviews", "--kind", "Task", "--status", "Agent on it", "--owner", "Agent")
        self.run_de("set", "Cancel workspace", "answer=Yes")
        self.assertFalse(json.loads(self.run_de("log-answer", "Cancel workspace?").stdout)["match"])
        self.assertFalse(json.loads(self.run_de("log-answer", "Cancel workspace?").stdout)["logged"])  # no double log
        self.run_de("set", "Cancel workspace", "status=Done", "result=Cancelled")
        r = self.run_de("check", ok=False)
        self.assertIn("Done without a learning", r.stdout)
        self.run_de("set", "Cancel workspace", "learning=Unused tools pile up", "next_action=Audit tools monthly, Jan 15")
        self.run_de("check")
        s = json.loads(self.run_de("stats").stdout)
        self.assertEqual(s["shipped"], 1)
        self.assertEqual(s["closed_well"], 1)
        self.assertEqual(s["match"], {"matches": 0, "answers": 1, "by_flag": {"can't undo": [0, 1]}})
        self.assertEqual(s["decisions"], {"by_owner": 1, "by_agents": 1, "total": 2})

    def test_new_notes_and_mark_swept(self):
        self.init()
        notes = self.run_de("new-notes").stdout.strip().splitlines()
        self.assertEqual([os.path.basename(n) for n in notes], ["d1.md"])
        self.run_de("mark-swept")
        self.assertEqual(self.run_de("new-notes").stdout.strip(), "")

    def test_dashboard_renders_data(self):
        self.init()
        self.run_de("add", "Post memo", "--kind", "Task", "--status", "Needs you", "--flags", "outside eyes")
        out = self.run_de("dashboard").stdout.strip()
        with open(out) as f:
            html = f.read()
        self.assertNotIn("/*STATS*/null", html)
        self.assertIn('"total": 1', html)

    def test_match_helper(self):
        self.assertTrue(de.answers_match("Yes", "Yes"))
        self.assertTrue(de.answers_match("Not now: no budget", "Not now"))
        self.assertFalse(de.answers_match("No", "Not now"))
        self.assertFalse(de.answers_match(None, "Yes"))


if __name__ == "__main__":
    unittest.main()
