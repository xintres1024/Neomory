"""Standard-library regression tests for the standalone five-day rules."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from neomory_five_engine import Game, RuleError, CHARACTERS, LOCATIONS


def plan(game):
    names = list(game.s['residents'])
    return {'tonight_world_event': '小镇停电，居民相互照应。',
            'scenes': [{'location': location, 'participants': names[i:i+2],
                        'hidden_trigger': '一起等待灯亮。', 'dramatic_goal': '认真听对方说话。'}
                       for i, location in zip((0, 2), LOCATIONS)],
            'tomorrow_shop_queue': [{'agent_name': n, 'visit_reason': '买一段安慰。',
                                    'desired_action': '买记忆'} for n in names[2:5]]}


def logs(game, happiness=3, relationship=5):
    return [{'location': scene['location'], 'participants': scene['participants'],
             'dialogue': [{'speaker': n, 'text': '今天也要好好生活。'} for n in scene['participants']],
             'summary': '大家暂时放下争执。',
             'happiness_delta': {n: happiness for n in scene['participants']},
             'relationship_delta': relationship} for scene in game.s['plan']['scenes']]


def close(game):
    while game.current() is not None:
        game.leave()
    game.close_day()


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.g = Game()

    def rejected(self, operation):
        before = copy.deepcopy(self.g.s)
        with self.assertRaises(RuleError):
            operation()
        self.assertEqual(before, self.g.s)

    def test_original_memory_seed_complete(self):
        self.assertEqual(len(self.g.s['residents']), 8)
        self.assertEqual(len(self.g.s['inventory']), 3)
        self.assertEqual(self.g.s['cash'], 180)
        for name, job, money, memories in CHARACTERS:
            r = self.g.s['residents'][name]
            self.assertEqual(r['name'], name)
            self.assertEqual(r['job'], job)
            self.assertEqual([m['text'] for m in r['memory_slots']], list(memories))
            self.assertEqual(r['originality'], 100)
        self.assertEqual(self.g.s['relationships']['小升']['飞飞'], 75)
        self.assertLess(self.g.s['relationships']['佟君']['辛向'], 0)

    def test_acquire_and_sell_exact_memory(self):
        r = self.g.current(); native = copy.deepcopy(r['memory_slots'][0])
        record = self.g.acquire(1, 30)
        self.assertIsNone(r['memory_slots'][0]); self.assertEqual(r['originality'], 75)
        self.assertEqual(self.g.s['cash'], 150)
        self.assertEqual(record['before']['resident']['memory_slots'][0], native)
        self.assertIsNone(record['after']['resident']['memory_slots'][0])
        self.assertEqual(record['agent_name'], r['name']); self.assertEqual(record['price'], 30)
        self.g.sell(native['id'], 1, 40)
        self.assertEqual(r['memory_slots'][0], native); self.assertEqual(r['originality'], 100)
        self.assertEqual(self.g.s['cash'], 190)

    def test_trade_rejections_atomic(self):
        for slot in (0, 5, True, 1.0, '1'):
            self.rejected(lambda slot=slot: self.g.acquire(slot, 1))
        for price in (-1, True, 1.5, '3'):
            self.rejected(lambda price=price: self.g.acquire(1, price))
        self.rejected(lambda: self.g.acquire(1, 181))
        self.rejected(lambda: self.g.sell(self.g.s['inventory'][0]['id'], 1, 0))
        self.g.acquire(1, 0)
        self.rejected(lambda: self.g.acquire(1, 0))
        self.rejected(lambda: self.g.sell('missing', 1, 0))
        self.rejected(lambda: self.g.sell(self.g.s['inventory'][0]['id'], 1, 999))

    def test_swap_is_net_settlement_at_capacity(self):
        r = self.g.current(); self.g.s['cash'] = 0; r['money'] = 0
        for i in range(9):
            self.g.s['inventory'].append(self.g._new_memory('库存试验'+str(i)))
        self.assertEqual(len(self.g.s['inventory']), 12)
        self.rejected(lambda: self.g.acquire(1, 0))
        memory_id = self.g.s['inventory'][0]['id']
        native_id = r['memory_slots'][0]['id']
        self.g.swap(memory_id, 1, 30, 30)
        self.assertEqual(len(self.g.s['inventory']), 12)
        self.assertEqual(r['memory_slots'][0]['id'], memory_id)
        self.assertIn(native_id, [m['id'] for m in self.g.s['inventory']])
        self.assertEqual(r['originality'], 75)
        self.rejected(lambda: self.g.swap(native_id, 1, 1, 0))
        self.rejected(lambda: self.g.swap(native_id, 1, 0, 1))

    def test_edit_new_id_charges_and_allows_empty_slot(self):
        r = self.g.current(); old = r['memory_slots'][0]['id']; money = r['money']
        self.g.edit(1, '新的快乐', 10)
        self.assertNotEqual(r['memory_slots'][0]['id'], old)
        self.assertEqual(r['memory_slots'][0]['origin'], 'edited')
        self.assertEqual(r['money'], money-10); self.assertEqual(r['originality'], 75)
        self.g.acquire(2, 0); self.g.edit(2, '后来学会了从容', 0)
        self.assertEqual(r['originality'], 50)
        self.rejected(lambda: self.g.edit(1, '  ', 0))
        self.rejected(lambda: self.g.edit(1, '有效', 999))

    def test_fate_daily_limit_and_vitality(self):
        r = self.g.current(); money = r['money']
        self.g.reveal_fate('未来不会替你做决定。', True)
        self.assertEqual(r['money'], money-60); self.assertEqual(r['present_vitality'], 75)
        self.assertEqual(r['fate_belief'], '未来不会替你做决定。')
        self.rejected(lambda: self.g.reveal_fate('再一次。', False))
        self.g.leave(); r = self.g.current(); self.g.reveal_fate('也许会有转机。', False)
        self.assertEqual(r['present_vitality'], 92)
        self.assertEqual(self.g.metrics()['belief_ratio'], 2/8)

    def test_only_current_customer_and_phase_guards(self):
        other = copy.deepcopy(self.g.s['residents']['露露'])
        self.g.acquire(1, 1)
        self.assertEqual(other, self.g.s['residents']['露露'])
        self.rejected(self.g.close_day)
        self.rejected(lambda: self.g.set_plan(plan(self.g)))
        self.rejected(lambda: self.g.complete_night([]))
        close(self.g)
        self.assertIsNone(self.g.current())
        self.rejected(lambda: self.g.acquire(1, 0))
        self.rejected(self.g.leave)
        self.rejected(self.g.close_day)

    def test_plan_strict_validation_and_copy_isolation(self):
        close(self.g)
        good = plan(self.g)
        bad = copy.deepcopy(good); bad['scenes'][0]['location'] = '未开放的车站'
        self.rejected(lambda: self.g.set_plan(bad))
        bad = copy.deepcopy(good); bad['tomorrow_shop_queue'][0]['desired_action'] = 'chat'
        self.rejected(lambda: self.g.set_plan(bad))
        bad = copy.deepcopy(good); bad['tomorrow_shop_queue'][1] = bad['tomorrow_shop_queue'][0]
        self.rejected(lambda: self.g.set_plan(bad))
        bad = copy.deepcopy(good); del bad['tonight_world_event']
        self.rejected(lambda: self.g.set_plan(bad))
        bad = copy.deepcopy(good); bad['scenes'][0]['participants'] = ['小升', '不存在']
        self.rejected(lambda: self.g.set_plan(bad))
        self.g.set_plan(good); good['scenes'][0]['participants'][0] = '露露'
        self.assertEqual(self.g.s['plan']['scenes'][0]['participants'][0], '小升')

    def test_night_batch_atomic_and_updates(self):
        close(self.g); self.g.set_plan(plan(self.g)); entries = logs(self.g)
        invalid = copy.deepcopy(entries); invalid[-1]['dialogue'][0]['speaker'] = '露露'
        self.rejected(lambda: self.g.complete_night(invalid))
        invalid = copy.deepcopy(entries); invalid[-1]['happiness_delta']['吴老师'] = True
        self.rejected(lambda: self.g.complete_night(invalid))
        before = self.g.s['relationships']['小升']['飞飞']
        self.g.complete_night(entries)
        self.assertEqual(self.g.s['day'], 2); self.assertEqual(self.g.s['phase'], 'DAY_SHOP')
        self.assertEqual(self.g.s['residents']['小升']['happiness'], 53)
        self.assertEqual(self.g.s['relationships']['小升']['飞飞'], before+5)
        self.assertEqual(len(self.g.s['residents']['小升']['short_term_logs']), 1)
        self.assertEqual(self.g.current()['name'], '吴老师')
        entries[0]['summary'] = '外部修改'
        self.assertNotEqual(self.g.s['residents']['小升']['short_term_logs'][0]['summary'], '外部修改')

    def test_five_days_even_without_rent_money(self):
        self.g.s['cash'] = 0
        for day in range(1, 6):
            self.assertEqual(self.g.s['day'], day)
            close(self.g); self.g.set_plan(plan(self.g)); self.g.complete_night(logs(self.g))
        self.assertEqual(self.g.s['phase'], 'ENDING'); self.assertEqual(self.g.s['day'], 5)
        self.assertEqual(self.g.s['debt'], 300); self.assertEqual(self.g.s['cash'], 0)
        self.assertIsNone(self.g.current())
        self.rejected(self.g.close_day)

    def test_metric_formulas_and_hostility(self):
        for r in self.g.s['residents'].values():
            r['happiness'] = 0
        self.g.s['relationships'] = {'小升': {'飞飞': 50}, '佟君': {'辛向': -100}}
        m = self.g.metrics()
        self.assertEqual(m['gini'], 0); self.assertEqual(m['directed_density'], 1/56)
        self.assertEqual(m['isolated_count'], 6); self.assertEqual(m['cohesion'], 50/5600)
        self.g.s['residents']['小升']['happiness'] = 100
        self.assertEqual(self.g.metrics()['gini'], 7/8)
        self.assertEqual(self.g.metrics()['happiness_mean'], 12.5)

    def test_context_does_not_resurrect_acquired_or_edited_memory(self):
        r = self.g.current(); lost = r['memory_slots'][0]['text']
        self.g.acquire(1, 0)
        visible = json.dumps(self.g.resident_context(r['name']), ensure_ascii=False)
        self.assertNotIn(lost, visible)
        context = self.g.resident_context(r['name']); context['money'] = -100
        self.assertGreaterEqual(r['money'], 0)

    def test_save_load_and_schema_rejection(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent, prefix='five_test_') as folder:
            path = Path(folder)/'game.json'
            self.g.acquire(1, 10); self.g.save(path)
            loaded = Game.load(path)
            self.assertEqual(self.g.s, loaded.s)
            loaded.sell(loaded.s['inventory'][-1]['id'], 1, 10)
            invalid = copy.deepcopy(self.g.s); invalid['schema_version'] = 'old'
            path.write_text(json.dumps(invalid), encoding='utf-8')
            with self.assertRaises(RuleError): Game.load(path)
            for mutate in (lambda s: s['residents']['小升']['memory_slots'].append(None),
                           lambda s: s.update(cash=-1),
                           lambda s: s['residents']['小升'].update(happiness=True),
                           lambda s: s.update(next_memory_id=1)):
                invalid = copy.deepcopy(self.g.s); mutate(invalid)
                path.write_text(json.dumps(invalid), encoding='utf-8')
                with self.assertRaises(RuleError): Game.load(path)
            path.write_text('{bad json', encoding='utf-8')
            with self.assertRaises(RuleError): Game.load(path)

    def test_deterministic_identical_actions(self):
        other = Game()
        self.g.acquire(1, 10); other.acquire(1, 10)
        self.g.edit(1, '相同的新经历', 20); other.edit(1, '相同的新经历', 20)
        self.assertEqual(self.g.s, other.s)


if __name__ == '__main__':
    unittest.main()
