import copy
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import time
import unittest

from game import Conflict, Store, aggregate, apply_action, configure_teams, demo_game, parse_csv, public_board


class GameTests(unittest.TestCase):
    def test_bank_team_a_then_team_b_remaining_answers(self):
        state = apply_action(demo_game(), 'reveal', {'index': 0})
        state = apply_action(state, 'bank')
        self.assertEqual(state['teams'][0]['score'], 34)
        self.assertEqual(state['bank'], 0)
        self.assertEqual(state['revealed'], [0])
        self.assertFalse(state['awarded'])
        with self.assertRaises(ValueError):
            apply_action(state, 'bank')
        state = apply_action(state, 'team', {'team': 1})
        state = apply_action(state, 'guess', {'guess': 'check their phone'})
        self.assertEqual(state['bank'], 23)
        state = apply_action(state, 'bank')
        self.assertEqual([t['score'] for t in state['teams']], [34, 23])
        self.assertEqual(state['revealed'], [0, 1])
        state = apply_action(state, 'finish')
        self.assertEqual([t['score'] for t in state['teams']], [34, 23])
        self.assertEqual(state['round'], 1)
        with self.assertRaises(ValueError):
            apply_action(state, 'bank')

    def test_banking_resets_turn_and_undo_restores_pending_points(self):
        state = apply_action(demo_game(), 'timer_start', now=100)
        state = apply_action(state, 'reveal', {'index': 0}, now=110)
        state = apply_action(state, 'strike', now=120)
        banked = apply_action(state, 'bank', now=130)
        self.assertEqual(banked['strikes'], 0)
        self.assertEqual(banked['timer']['status'], 'idle')
        undone = apply_action(banked, 'undo', now=140)
        self.assertEqual(undone['teams'][0]['score'], 0)
        self.assertEqual(undone['bank'], 34)
        self.assertEqual(undone['strikes'], 1)
        self.assertEqual(undone['revealed'], [0])

    def test_banking_multiplied_points_never_scores_revealed_answer_again(self):
        state = apply_action(demo_game(), 'multiplier', {'value': 2})
        state = apply_action(state, 'reveal', {'index': 0})
        state = apply_action(state, 'bank')
        state = apply_action(state, 'team', {'team': 1})
        state = apply_action(state, 'reveal', {'index': 0})
        self.assertEqual(state['bank'], 0)
        state = apply_action(state, 'reveal', {'index': 1})
        state = apply_action(state, 'bank')
        self.assertEqual([t['score'] for t in state['teams']], [68, 46])

    def test_ten_teams_scoring_steal_and_undo(self):
        state = configure_teams(demo_game(), [f"Team {i+1}" for i in range(10)])
        state = apply_action(state, "team", {"team": 8})
        state = apply_action(state, "guess", {"guess": "take off shoes"})
        state = apply_action(state, "team", {"team": 9})
        state = apply_action(state, "bank")
        self.assertEqual(state["teams"][9]["score"], 34)
        self.assertEqual(sum(t["score"] for t in state["teams"]), 34)
        self.assertEqual(len(public_board(state)["teams"]), 10)
        state = apply_action(state, "undo")
        self.assertEqual(state["teams"][9]["score"], 0)
        self.assertFalse(state["awarded"])
        with self.assertRaises(ValueError):
            apply_action(state, "team", {"team": 10})
        with self.assertRaises(ValueError):
            apply_action(state, "team", {"team": -1})

    def test_roster_changes_preserve_points_and_guard_removals(self):
        state = apply_action(demo_game(), "reveal", {"index": 0})
        state = apply_action(state, "bank")
        state = configure_teams(state, ["Renamed team", "Team Tide", "New team"])
        self.assertEqual(state["teams"][0]["score"], 34)
        self.assertEqual(state["teams"][2]["score"], 0)
        self.assertEqual(state["history"], [])
        self.assertEqual(apply_action(state, "undo")["teams"], state["teams"])
        state["active"] = 2
        reduced = configure_teams(state, ["Renamed team", "Team Tide"])
        self.assertEqual(reduced["active"], 0)
        state["teams"][2]["score"] = 10
        with self.assertRaises(ValueError):
            configure_teams(state, ["Renamed team", "Team Tide"])
        for names in (["One"], [str(i) for i in range(11)], ["Duplicate", "duplicate!"], ["Valid", " "]):
            with self.assertRaises(ValueError):
                configure_teams(demo_game(), names)

    def test_scoring_double_award_repeat_and_undo(self):
        state = demo_game()
        state = apply_action(state, "multiplier", {"value": 2})
        state = apply_action(state, "guess", {"guess": "TAKE OFF SHOES!"})
        self.assertEqual(state["bank"], 68)
        repeat = apply_action(state, "guess", {"guess": "take off shoes"})
        self.assertEqual(repeat["bank"], 68)
        self.assertEqual(repeat["strikes"], 0)
        state = apply_action(state, "team", {"team": 1})
        state = apply_action(state, "bank")
        self.assertEqual(state["teams"][1]["score"], 68)
        with self.assertRaises(ValueError):
            apply_action(state, "bank")
        state = apply_action(state, "undo")
        self.assertEqual(state["teams"][1]["score"], 0)
        self.assertFalse(state["awarded"])
        state = apply_action(state, "undo")
        self.assertEqual(state["active"], 0)
        finished = apply_action(state, "finish")
        self.assertEqual(finished["bank"], 0)
        self.assertEqual(finished["teams"][0]["score"], 0)

    def test_misses_aliases_and_public_masking(self):
        state = demo_game()
        state["questions"][0]["answers"][0]["aliases"] = ["shoes"]
        for _ in range(4):
            state = apply_action(state, "guess", {"guess": "Fly to the moon"})
        self.assertEqual(state["strikes"], 3)
        self.assertEqual(state["bank"], 0)
        state = apply_action(state, "guess", {"guess": "shoes"})
        public = public_board(state)
        self.assertEqual(public["answers"][0]["text"], "Take off shoes")
        self.assertEqual(public["answers"][1]["text"], "")
        self.assertIsNone(public["answers"][1]["points"])
        self.assertNotIn("questions", public)
        self.assertNotIn("aliases", str(public))

    def test_ranking_and_csv(self):
        rows = parse_csv('\ufeffq1,q2\nTV,pizza\n television ,\nTv!,cake\n', ["q1", "q2"])
        ranks = aggregate(rows, "q1", {"tv": "television"})
        self.assertEqual(ranks, [{"answer": "television", "count": 3}])
        with self.assertRaises(ValueError):
            parse_csv("name\na\n", ["q1"])
        self.assertEqual(aggregate([{"q1": "zebra"}, {"q1": "apple"}], "q1")[0]["answer"], "apple")

    def test_600_submissions_and_storage_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(f"sqlite:///{Path(tmp).as_posix()}/test.db")
            code = store.create()
            answers = {"q1": "TV", "q2": "Charger", "q3": "Pizza"}
            start = time.perf_counter()
            with ThreadPoolExecutor(max_workers=32) as pool:
                results = list(pool.map(lambda n: store.submit(code, f"person-{n}", answers), range(600)))
            elapsed = time.perf_counter() - start
            self.assertTrue(all(results))
            self.assertEqual(len(store.list_responses(code)), 600)
            self.assertFalse(store.submit(code, "person-0", answers))
            self.assertEqual(store.import_rows(code, [answers], "same-file"), 1)
            self.assertEqual(store.import_rows(code, [answers], "same-file"), 0)
            state, version, _ = store.get(code)
            changed = copy.deepcopy(state)
            changed["questions"][0]["text"] = "Changed question"
            with self.assertRaises(ValueError):
                store.save(code, changed, version)
            store.save(code, state, version, survey_open=False)
            with self.assertRaises(ValueError):
                store.submit(code, "late", answers)
            with self.assertRaises(ValueError):
                store.import_rows(code, [answers], "late-file")
            with self.assertRaises(Conflict):
                store.save(code, state, version)
            store.engine.dispose()
            print(f"600 submissions, 32 workers: {elapsed:.2f}s (database only)")


if __name__ == "__main__":
    unittest.main(verbosity=2)
