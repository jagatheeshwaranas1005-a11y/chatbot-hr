from pathlib import Path
import tempfile
import unittest
from game import Store, apply_action, demo_game, load_ranked_game, parse_ranked_csv, public_board

CSV = 'question,answer,points,aliases\nA party food?,Pizza,50,pizzas\nA party food?,Cake,20,\nA party food?,Biryani,30,\nA forgotten item?,Charger,40,phone charger\n'


class ManualCsvTests(unittest.TestCase):
    def test_order_rank_aliases_and_points(self):
        questions = parse_ranked_csv('\ufeff' + CSV)
        self.assertEqual([q['id'] for q in questions], ['q1', 'q2'])
        self.assertEqual([a['text'] for a in questions[0]['answers']], ['Pizza', 'Biryani', 'Cake'])
        state = load_ranked_game(demo_game(), CSV)
        state = apply_action(state, 'guess', {'guess': 'pizzas'})
        self.assertEqual(state['bank'], 50)
        self.assertTrue(public_board(state)['manual'])
        tie = parse_ranked_csv('question,answer,points\nQ?,Zebra,20\nQ?,Apple,20\n')
        self.assertEqual(tie[0]['answers'][0]['text'], 'Zebra')

    def test_invalid_inputs(self):
        cases = ['q1,q2\na,b\n', 'question,answer,points\n', 'question,answer,points\nQ?,,20\n',
                 'question,answer,points\nQ?,A,-1\n', 'question,answer,points\nQ?,A,3.5\n',
                 'question,answer,points\nQ?,A,1000000\n',
                 'question,answer,points,aliases\nQ?,TV,30,television\nQ?,Television,20,\n',
                 'question,answer,points\n' + ''.join(f'Q?,Answer {i},10\n' for i in range(7)),
                 'question,answer,points\n' + ''.join(f'Q{i}?,Answer,10\n' for i in range(26))]
        for content in cases:
            with self.subTest(content=content), self.assertRaises(ValueError):
                parse_ranked_csv(content)

    def test_loading_resets_game_and_keeps_team_names(self):
        state = apply_action(demo_game(), 'reveal', {'index': 0})
        state = apply_action(state, 'award')
        state = apply_action(state, 'next')
        state = apply_action(state, 'timer_start')
        imported = load_ranked_game(state, CSV)
        self.assertEqual(imported['round'], 0)
        self.assertEqual(imported['timer']['status'], 'idle')
        self.assertEqual(imported['history'], [])
        self.assertTrue(all(t['score'] == 0 for t in imported['teams']))
        self.assertEqual([t['name'] for t in imported['teams']], [t['name'] for t in state['teams']])

    def test_twenty_five_full_questions_and_twenty_six_rejected(self):
        full = 'question,answer,points\n' + ''.join(f'Question {q}?,Answer {a},{a}\n' for q in range(25) for a in range(6))
        questions = parse_ranked_csv(full)
        self.assertEqual(len(questions), 25)
        self.assertEqual(questions[-1]['id'], 'q25')
        self.assertTrue(all(len(q['answers']) == 6 for q in questions))
        with self.assertRaises(ValueError):
            parse_ranked_csv(full + 'Question 26?,Answer,10\n')

    def test_persist_closed_game_and_response_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(f'sqlite:///{Path(tmp).as_posix()}/manual.db')
            code = store.create()
            state, version, _ = store.get(code)
            store.save(code, load_ranked_game(state, CSV), version, survey_open=False, require_no_responses=True)
            saved, _, opened = store.get(code)
            self.assertFalse(opened)
            self.assertEqual(saved['questions'][0]['answers'][0]['points'], 50)
            other = store.create()
            state, version, _ = store.get(other)
            store.submit(other, 'person', {'q1': 'A', 'q2': 'B', 'q3': 'C'})
            with self.assertRaises(ValueError):
                store.save(other, state, version, require_no_responses=True)
            store.engine.dispose()
