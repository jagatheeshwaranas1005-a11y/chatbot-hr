import os
from pathlib import Path
import tempfile
import unittest

from streamlit.testing.v1 import AppTest
from game import Store

ROOT = Path(__file__).resolve().parents[1]


class AppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.url = f"sqlite:///{Path(cls.tmp.name).as_posix()}/app.db"
        os.environ["DATABASE_URL"] = cls.url
        os.environ["HOST_PASSWORD"] = "test-password-only"
        cls.store = Store(cls.url)
        cls.code = cls.store.create()

    @classmethod
    def tearDownClass(cls):
        cls.store.engine.dispose()
        # Streamlit cache owns another engine; Windows may retain its file handle.

    def test_rehearsal_loads(self):
        app = AppTest.from_file(str(ROOT / "app.py")).run(timeout=20)
        self.assertFalse(app.exception)
        self.assertEqual(len(app.sidebar.text_input), 1)

    def test_host_audience_and_studio(self):
        app = AppTest.from_file(str(ROOT / "app.py"))
        app.query_params["event"] = self.code
        app.run(timeout=20)
        app.sidebar.text_input[0].set_value("test-password-only")
        app.sidebar.button[0].click().run(timeout=20)
        self.assertFalse(app.exception)
        app.sidebar.radio[0].set_value("Audience & QR").run(timeout=20)
        self.assertFalse(app.exception)
        self.assertIn("Invite the crowd", [t.value for t in app.title])
        app.sidebar.radio[0].set_value("Question studio").run(timeout=20)
        self.assertFalse(app.exception)
        self.assertEqual(len(app.tabs), 2)

    def test_survey_submit_and_closed(self):
        app = AppTest.from_file(str(ROOT / "app.py"))
        app.query_params.update({"mode": "survey", "event": self.code})
        app.run(timeout=20)
        self.assertFalse(app.exception)
        for field in app.text_input:
            field.set_value("Pizza")
        app.button[0].click().run(timeout=20)
        self.assertFalse(app.exception)
        self.assertTrue(app.success)
        self.assertEqual(len(self.store.list_responses(self.code)), 1)
        state, version, _ = self.store.get(self.code)
        self.store.save(self.code, state, version, survey_open=False)
        other = AppTest.from_file(str(ROOT / "app.py"))
        other.query_params.update({"mode": "survey", "event": self.code})
        other.run(timeout=20)
        self.assertFalse(other.exception)
        self.assertEqual(len(other.text_input), 0)
        self.assertTrue(other.info)

    def test_publish_rankings(self):
        code = self.store.create()
        for n in range(3):
            self.store.submit(code, f"publish-{n}", {"q1": "TV", "q2": "charger", "q3": "pizza"})
        state, version, _ = self.store.get(code)
        self.store.save(code, state, version, survey_open=False)
        app = AppTest.from_file(str(ROOT / "app.py"))
        app.query_params["event"] = code
        app.session_state["authenticated"] = True
        app.run(timeout=20)
        app.sidebar.radio[0].set_value("Question studio").run(timeout=20)
        self.assertFalse(app.exception)
        publish = next(b for b in app.button if b.label == "Publish rankings & close survey")
        self.assertFalse(publish.disabled)
        publish.click().run(timeout=20)
        self.assertFalse(app.exception)
        published, _, opened = self.store.get(code)
        self.assertFalse(opened)
        self.assertFalse(published["demo"])
        self.assertEqual(published["questions"][0]["answers"][0]["points"], 3)
        self.assertEqual(published["questions"][0]["respondents"], 3)

    def test_configure_ten_teams_on_existing_event(self):
        code = self.store.create()
        state, version, _ = self.store.get(code)
        state["teams"][0]["score"] = 34
        self.store.save(code, state, version)
        app = AppTest.from_file(str(ROOT / "app.py"))
        app.query_params["event"] = code
        app.session_state["authenticated"] = True
        app.run(timeout=20)
        app.sidebar.radio[0].set_value("Question studio").run(timeout=20)
        app.number_input[0].set_value(10).run(timeout=20)
        self.assertFalse(app.exception)
        fields = [f for f in app.text_input if f.label.startswith("Team ")]
        self.assertEqual(len(fields), 10)
        next(f for f in fields if f.label == "Team 10 name").set_value("Team Champions")
        next(b for b in app.button if b.label == "Save questions and teams").click().run(timeout=20)
        self.assertFalse(app.exception)
        saved, _, _ = self.store.get(code)
        self.assertEqual(len(saved["teams"]), 10)
        self.assertEqual(saved["teams"][9]["name"], "Team Champions")
        self.assertEqual(saved["teams"][0]["score"], 34)
        self.assertEqual(len(saved["questions"]), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
