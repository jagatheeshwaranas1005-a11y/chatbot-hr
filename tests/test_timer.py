import copy
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import unittest

from game import Store, apply_action, demo_game, public_board, timer_due


class TimerTests(unittest.TestCase):
    def start(self, now=100):
        return apply_action(demo_game(), "timer_start", now=now)

    def test_existing_events_start_a_full_minute(self):
        legacy = demo_game()
        legacy.pop("timer")
        self.assertEqual(public_board(legacy)["timer"]["id"], "ready")
        running = apply_action(legacy, "timer_start", {"timer_id": "ready"}, now=100)
        self.assertEqual(running["timer"]["deadline"], 160)
        self.assertFalse(timer_due(running, 159.999))
        self.assertTrue(timer_due(running, 160))

    def test_timeout_once_and_late_guess_is_not_scored(self):
        running = self.start()
        expired = apply_action(running, "guess", {"guess": "take off shoes", "timer_id": running["timer"]["id"]}, now=160)
        self.assertEqual(expired["strikes"], 1)
        self.assertEqual(expired["bank"], 0)
        self.assertEqual(expired["revealed"], [])
        self.assertEqual(expired["timer"]["status"], "expired")
        self.assertIn("Time's up", expired["feedback"]["text"])
        again = apply_action(expired, "timer_expired", {"timer_id": running["timer"]["id"]}, now=200)
        self.assertEqual(again, expired)
        self.assertEqual(apply_action(expired, "guess", {"guess": "take off shoes"}, now=200), expired)
        undone = apply_action(expired, "undo", now=999)
        self.assertEqual(undone["strikes"], 0)
        self.assertEqual(undone["timer"]["status"], "idle")
        early = apply_action(running, "timer_expired", {"timer_id": running["timer"]["id"]}, now=159)
        self.assertEqual(early["strikes"], 0)
        resumed = apply_action(expired, "timer_start", now=200)
        self.assertEqual(resumed["timer"]["deadline"], 260)

    def test_only_correct_answers_reset_timer(self):
        running = self.start()
        answered = apply_action(running, "guess", {"guess": "take off shoes"}, now=140)
        self.assertEqual(answered["bank"], 34)
        self.assertEqual(answered["timer"]["deadline"], 200)
        self.assertNotEqual(answered["timer"]["id"], running["timer"]["id"])
        repeat = apply_action(answered, "guess", {"guess": "take off shoes"}, now=150)
        self.assertEqual(repeat["timer"], answered["timer"])
        missed = apply_action(repeat, "guess", {"guess": "not ranked"}, now=160)
        self.assertEqual(missed["strikes"], 1)
        self.assertEqual(missed["timer"], repeat["timer"])
        missed = apply_action(missed, "strike", now=170)
        self.assertEqual(missed["timer"], repeat["timer"])
        missed = apply_action(missed, "strike", now=180)
        self.assertEqual(missed["strikes"], 3)
        self.assertEqual(missed["timer"]["status"], "paused")
        self.assertEqual(missed["timer"]["remaining"], 20)

    def test_wrong_answer_does_not_delay_timeout_or_change_paused_time(self):
        running = self.start()
        missed = apply_action(running, "guess", {"guess": "not on board"}, now=159)
        self.assertEqual(missed["timer"], running["timer"])
        expired = apply_action(missed, "timer_expired", {"timer_id": missed["timer"]["id"]}, now=160)
        self.assertEqual(expired["strikes"], 2)
        self.assertEqual(expired["timer"]["status"], "expired")
        paused = apply_action(running, "timer_pause", now=120)
        missed = apply_action(paused, "guess", {"guess": "wrong"}, now=150)
        self.assertEqual(missed["timer"], paused["timer"])

    def test_pause_resume_reset_and_stale_actions(self):
        running = self.start()
        paused = apply_action(running, "timer_pause", now=125)
        self.assertEqual(paused["timer"]["remaining"], 35)
        self.assertFalse(timer_due(paused, 999))
        resumed = apply_action(paused, "timer_start", now=200)
        self.assertEqual(resumed["timer"]["deadline"], 235)
        reset = apply_action(resumed, "timer_reset", now=210)
        self.assertEqual(reset["timer"]["remaining"], 60)
        self.assertIsNone(reset["timer"]["deadline"])
        stale = apply_action(reset, "strike", {"timer_id": running["timer"]["id"]}, now=220)
        self.assertEqual(stale, reset)
        late_pause = apply_action(running, "timer_pause", now=161)
        self.assertEqual(late_pause["strikes"], 1)
        self.assertEqual(late_pause["timer"]["status"], "expired")

    def test_team_award_next_undo_and_final_answer_stop_clock(self):
        state = self.start()
        state = apply_action(state, "team", {"team": 1}, now=110)
        self.assertEqual(state["timer"]["status"], "idle")
        state = apply_action(state, "timer_start", now=120)
        state = apply_action(state, "reveal", {"index": 0}, now=130)
        state = apply_action(state, "finish", now=140)
        self.assertEqual(state["timer"]["status"], "idle")
        undone = apply_action(state, "undo", now=999)
        self.assertEqual(undone["timer"]["status"], "idle")
        self.assertEqual(undone["teams"][1]["score"], 0)
        next_round = apply_action(state, "next", now=150)
        self.assertEqual(next_round["timer"]["status"], "idle")
        final = self.start()
        final["revealed"] = [0, 1, 2, 3, 4]
        final = apply_action(final, "reveal", {"index": 5}, now=110)
        self.assertEqual(final["timer"]["status"], "idle")

    def test_concurrent_host_and_projector_ticks_save_one_strike(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(f"sqlite:///{Path(tmp).as_posix()}/timer.db")
            code = store.create()
            state, version, _ = store.get(code)
            store.save(code, apply_action(state, "timer_start", now=100), version)
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(lambda _: store.tick(code, now=160), range(8)))
            expired, version, _ = store.get(code)
            self.assertEqual(expired["strikes"], 1)
            self.assertEqual(version, 2)
            self.assertEqual(expired["timer"]["status"], "expired")
            store.tick(code, now=999)
            self.assertEqual(store.get(code)[1], 2)
            store.engine.dispose()


if __name__ == "__main__":
    unittest.main()
