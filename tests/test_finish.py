import unittest
from game import apply_action, configure_teams, demo_game


class FinishTests(unittest.TestCase):
    def test_finish_discards_pending_keeps_banked_and_advances_team(self):
        state = apply_action(demo_game(), 'reveal', {'index': 0})
        state = apply_action(state, 'bank')
        state = apply_action(state, 'team', {'team': 1})
        state = apply_action(state, 'reveal', {'index': 1})
        state = apply_action(state, 'strike')
        state = apply_action(state, 'timer_start', now=100)
        finished = apply_action(state, 'finish', now=110)
        self.assertEqual([t['score'] for t in finished['teams']], [34, 0])
        self.assertEqual(finished['round'], 1)
        self.assertEqual(finished['active'], 0)
        self.assertEqual(finished['bank'], 0)
        self.assertEqual(finished['strikes'], 0)
        self.assertEqual(finished['revealed'], [])
        self.assertEqual(finished['timer']['status'], 'idle')
        self.assertFalse(finished['awarded'])
        self.assertIn('23 unawarded points cleared', finished['feedback']['text'])
        restored = apply_action(finished, 'undo', now=120)
        self.assertEqual(restored['bank'], 23)
        self.assertEqual(restored['round'], 0)
        self.assertEqual(restored['active'], 1)
        self.assertEqual(restored['revealed'], [0, 1])

    def test_last_round_finishes_without_awarding_or_advancing(self):
        state = demo_game()
        state['round'] = 2
        state = apply_action(state, 'reveal', {'index': 0})
        finished = apply_action(state, 'finish')
        self.assertTrue(finished['awarded'])
        self.assertEqual(finished['round'], 2)
        self.assertEqual(finished['bank'], 0)
        self.assertEqual(sum(t['score'] for t in finished['teams']), 0)
        with self.assertRaises(ValueError):
            apply_action(finished, 'finish')

    def test_legacy_award_and_next_never_credit_points(self):
        for action in ('finish', 'award', 'next'):
            state = apply_action(demo_game(), 'reveal', {'index': 0})
            state = apply_action(state, 'timer_start', now=100)
            finished = apply_action(state, action, now=200)
            self.assertEqual(sum(t['score'] for t in finished['teams']), 0)
            self.assertEqual(finished['round'], 1)
            self.assertEqual(finished['active'], 1)
            self.assertEqual(finished['bank'], 0)

    def test_next_team_cycles_in_ten_team_roster(self):
        state = configure_teams(demo_game(), [f'Team {i}' for i in range(10)])
        state['active'] = 8
        state = apply_action(state, 'finish')
        self.assertEqual(state['active'], 9)
        state = apply_action(state, 'finish')
        self.assertEqual(state['active'], 0)
