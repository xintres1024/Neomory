import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from neomory_five_engine import Game
from neomory_five_memory import (
    memory_available, memory_detail, recall, register_memory_story, remember,
    resident_memory_context,
)


class CharacterContentTests(unittest.TestCase):
    def test_authored_story_and_cognitive_support_follow_the_card(self):
        game = Game()
        owner = game.current()['name']
        for resident in game.s['residents'].values():
            for card in resident['memory_slots']:
                self.assertNotEqual(memory_detail(game.s, card)['story'], card['text'])

        card = game.current()['memory_slots'][1]
        detail = memory_detail(game.s, card)
        game.acquire(2, 10)
        seller = resident_memory_context(game.s, owner)
        self.assertNotIn(card['id'], [entry['id'] for entry in seller['core_memories']])
        self.assertNotIn('留一盏灯', json.dumps(seller, ensure_ascii=False))
        self.assertTrue(all(card['id'] not in item['evidence']
                            for item in seller['cognition']['supported_beliefs']))
        self.assertEqual(memory_detail(game.s, game.s['inventory'][-1]), detail)

        game.leave()
        buyer = game.current()['name']
        game.acquire(4, 5)
        game.sell(card['id'], 4, 10)
        buyer_context = resident_memory_context(game.s, buyer)
        received = buyer_context['core_memories'][-1]
        self.assertEqual(received['story'], detail['story'])
        self.assertEqual(received['origin'], owner)
        self.assertEqual(received['perspective'], '植入或改写')
        self.assertIn(
            {'belief': card['text'], 'evidence': [card['id']], 'source': '植入', 'status': '待确认'},
            buyer_context['cognition']['supported_beliefs'],
        )

    def test_generated_story_survives_reload_but_loses_invalid_support(self):
        game = Game()
        owner = game.current()['name']
        basis = game.current()['memory_slots'][0]['id']
        game.edit(2, '在商店里学会坐下来慢慢说话', 0)
        card = game.current()['memory_slots'][1]
        story = '窗外还下着雨。我给对面的人倒了杯水，把想说的话慢慢讲完。'
        register_memory_story(game.s, card, story, depends_on=[basis], event_id='e0027')

        with TemporaryDirectory() as folder:
            path = Path(folder) / 'save.json'
            game.save(path)
            restored = Game.load(path)

        self.assertEqual(memory_detail(restored.s, card)['story'], story)
        self.assertTrue(memory_available(restored.s, owner, card))
        self.assertIn(
            {'belief': card['text'], 'evidence': [card['id']], 'source': '改写', 'status': '待确认'},
            resident_memory_context(restored.s, owner)['cognition']['supported_beliefs'],
        )
        restored.acquire(1, 0)
        self.assertFalse(memory_available(restored.s, owner, card))
        self.assertNotIn(story, json.dumps(resident_memory_context(restored.s, owner), ensure_ascii=False))

    def test_only_dependent_dialogue_is_redacted(self):
        game = Game()
        owner = game.current()['name']
        first, second, *_ = game.current()['memory_slots']
        facts = {'location': '社区', 'location_id': 'community', 'event_id': 'e0003',
                 'participants': [owner, '飞飞'], 'time_of_day': 'DAY'}
        for card in (first, second):
            remember(game.s, owner, 'event', facts, depends_on=[card['id']],
                     dialogue=[{'speaker': owner, 'text': card['text']}])
        game.acquire(2, 0)
        records = recall(game.s, owner)
        self.assertEqual(records[0]['dialogue'][0]['text'], first['text'])
        self.assertEqual(records[1]['dialogue'], [])
        self.assertEqual(records[1]['facts']['event_id'], 'e0003')
        self.assertEqual(recall(game.s, '飞飞'), [])


if __name__ == '__main__':
    unittest.main()
