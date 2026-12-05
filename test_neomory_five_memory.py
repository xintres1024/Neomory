import copy
import json
import unittest
from unittest.mock import patch
from neomory_five_engine import Game
from neomory_five_agents import AgentSystem
from neomory_five import chat, trade
from neomory_five_memory import remember, recall, validate
from test_neomory_five_agents import MockClient, valid_plan
from neomory_api import APIError


class MemoryTests(unittest.TestCase):
    def test_chat_cross_day_consent_and_isolation(self):
        g = Game()
        client = MockClient([{'text':'我会考虑你报的20G'}, {'accept':True,'text':'按昨天谈的来','wants_future':False}])
        agents = AgentSystem(client)
        chat(g, agents, '下次我给你20G，可以吗？')
        g.s['day'] = 2
        agents.consent(g, {'action':'收购'})
        payload = client.calls[-1][1]['self']['episodic_memory']
        self.assertEqual(payload[0]['speech']['player'], '下次我给你20G，可以吗？')
        self.assertEqual(payload[0]['day'], 1)
        self.assertEqual(recall(g.s, '飞飞'), [])
        g._validate_state()
        cloned = Game.__new__(Game)
        cloned.s = json.loads(json.dumps(g.s, ensure_ascii=False))
        cloned._validate_state()
        self.assertEqual(recall(cloned.s, '小升'), recall(g.s, '小升'))

    def test_removed_identity_cannot_return_via_chat(self):
        g = Game()
        old = g.current()['memory_slots'][0]['text']
        remember(g.s, '小升', 'chat', player=old, resident='那件事确实改变了我')
        g.acquire(1, 12)
        g.s['day'] = 2
        client = MockClient([{'text':'只记得交易'}])
        AgentSystem(client).talk(g, '你记得什么？')
        context = json.dumps(client.calls[0][1], ensure_ascii=False)
        self.assertNotIn(old, context)
        self.assertTrue(recall(g.s, '小升')[0]['redacted'])
        self.assertEqual(recall(g.s, '小升')[-1]['facts']['price'], 12)
        # Even restoring the original does not resurrect the old chat archive.
        g.sell(g.s['inventory'][-1]['id'], 1, 0)
        self.assertEqual(recall(g.s, '小升')[0]['speech'], {})

    def test_chat_failure_has_no_memory_side_effect(self):
        g = Game(); before = copy.deepcopy(g.s)
        with self.assertRaises(APIError):
            chat(g, AgentSystem(MockClient([APIError('fail')])), '你好')
        self.assertEqual(g.s, before)

    def test_sale_into_empty_slot_preserves_negotiation(self):
        g = Game(); g.acquire(3, 1)
        remember(g.s, '小升', 'chat', player='这段记忆只收20G', resident='我愿意买')
        system = AgentSystem(demo=True)
        with patch('builtins.print'):
            updated = trade(g, system, '出售', [g.s['inventory'][0]['id'],'3','20'], auto=True)
        self.assertIn('这段记忆只收20G', json.dumps(recall(updated.s, '小升'), ensure_ascii=False))
        self.assertEqual(len([r for r in recall(updated.s, '小升') if r['kind']=='transaction']), 2)
        updated._validate_state()

    def test_memory_bounded_and_malformed_rejected(self):
        g = Game()
        for i in range(100): remember(g.s, '小升', 'chat', player=str(i))
        self.assertEqual(len(g.current()['episodic_memory']), 80)
        self.assertEqual(len(recall(g.s, '小升')), 24)
        g.current()['episodic_memory'][0]['facts']['secret'] = '不能变成隐藏传记'
        self.assertFalse(validate(g.current()['episodic_memory'], g.s['residents']))

    def test_night_summary_remembered_and_read_by_next_night(self):
        g = Game()
        remember(g.s, '小升', 'chat', player='我答应明天等你', resident='我记住了')
        while g.current(): g.leave()
        g.close_day(); g.set_plan(valid_plan())
        logs = AgentSystem(demo=True).night(g, emit=None)
        g.complete_night(logs)
        self.assertTrue(any(r['kind']=='event' for r in recall(g.s, '小升')))
        self.assertEqual(recall(g.s, '佟君'), [])
        client = MockClient([{'text':'记得昨晚'}])
        AgentSystem(client).talk(g, '还记得昨晚吗？')
        self.assertTrue(client.calls[0][1]['self']['episodic_memory'])


if __name__ == '__main__': unittest.main()
