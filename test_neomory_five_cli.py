import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from neomory_five import trade, advance, export_newspaper
from neomory_five_engine import Game
from neomory_five_agents import AgentSystem
from neomory_api import APIError


class CLITests(unittest.TestCase):
    def test_sale_proposal_is_resident_purchase_into_empty_slot(self):
        g = Game()
        g.acquire(3, 10)
        name = g.current()['name']
        money = g.current()['money']
        item = copy.deepcopy(g.s['inventory'][0])
        system = AgentSystem(demo=True)
        with patch.object(system, 'consent', return_value={'accept':True,'text':'我购买','wants_future':False}) as consent, patch('builtins.print'):
            updated = trade(g, system, '出售', [item['id'], '3', '20'], auto=True)
        proposal = consent.call_args.args[1]
        self.assertEqual(proposal['operation'], 'resident_buys_memory_from_shop')
        self.assertIsNone(proposal['target_slot_before'])
        self.assertEqual(proposal['memory_transfers'][0]['from'], '店铺库存')
        self.assertEqual(proposal['memory_transfers'][0]['to'], name)
        self.assertEqual(proposal['money_transfers'], [{'from':name,'to':'店主','amount':20}])
        self.assertEqual(updated.current()['memory_slots'][2], item)
        self.assertEqual(updated.current()['money'], money - 20)
        self.assertIsNone(g.current()['memory_slots'][2])

    def test_consent_failure_never_commits(self):
        g = Game()
        before = copy.deepcopy(g.s)
        system = AgentSystem(demo=True)
        with patch.object(system, 'consent', side_effect=APIError('unavailable')):
            with self.assertRaises(APIError):
                trade(g, system, '编辑', ['1','20','new'], auto=True)
        self.assertEqual(g.s, before)

    def test_resident_and_player_can_refuse(self):
        g = Game(); system = AgentSystem(demo=True)
        before = copy.deepcopy(g.s)
        with patch.object(system, 'consent', return_value={'accept':False,'text':'不愿意','wants_future':False}):
            self.assertIs(trade(g, system, '收购', ['1','10'], auto=True), g)
        with patch('builtins.input', return_value='n'):
            self.assertIs(trade(g, system, '收购', ['1','10']), g)
        self.assertEqual(g.s['cash'], before['cash'])
        self.assertEqual(g.s['inventory'], before['inventory'])
        self.assertEqual(g.current()['memory_slots'], before['residents'][g.current()['name']]['memory_slots'])
        self.assertEqual([x['facts']['outcome'] for x in g.current()['episodic_memory']], ['refused','cancelled'])

    def test_five_day_pipeline_and_html(self):
        g = Game(); system = AgentSystem(demo=True)
        nights = 0
        with tempfile.TemporaryDirectory() as directory, patch('builtins.print'):
            while g.s['phase'] != 'ENDING':
                if g.s['phase'] == 'DAY_SHOP':
                    self.assertIn(len(g.s['queue']), (2,3))
                    while g.current():
                        g = trade(g, system, '编辑', ['1','10','我愿意重新倾听'], auto=True)
                        g.leave()
                if g.s['phase'] == 'NIGHT_SIM': nights += 1
                g = advance(g, system)
                save = Path(directory)/'save.json'
                g.save(save)
                g = Game.load(save)
            self.assertEqual(nights, 5)
            result = export_newspaper(g, system, directory)
            html = result.read_text(encoding='utf-8')
            self.assertIn('<svg', html)
            self.assertTrue((Path(directory)/'小镇因果报纸.json').is_file())

    def test_night_failure_rolls_back(self):
        g = Game(); system = AgentSystem(demo=True)
        while g.current(): g.leave()
        g = advance(g, system)
        g = advance(g, system)
        before = copy.deepcopy(g.s)
        with patch.object(system, 'night', side_effect=APIError('fail')):
            with self.assertRaises(APIError): advance(g, system)
        self.assertEqual(g.s, before)

    def test_paper_escapes_model_html(self):
        g = Game(); g.s['phase'] = 'ENDING'
        system = AgentSystem(demo=True)
        with tempfile.TemporaryDirectory() as directory, patch.object(system,'newspaper', return_value={'headline':'<script>alert(1)</script>','lead':'<img>','sections':['<iframe>']}), patch('builtins.print'):
            path = export_newspaper(g, system, directory)
            text = path.read_text(encoding='utf-8')
            self.assertNotIn('<script>',text)
            self.assertIn('&lt;script&gt;',text)


if __name__ == '__main__': unittest.main()
