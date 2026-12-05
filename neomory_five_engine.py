"""Deterministic, standard-library-only five-day Neomory rules.

Only memory_slots are character memory. Transaction snapshots are an audit trail,
never a second biography: resident_context deliberately does not expose them.
"""
from __future__ import annotations

import copy
import json
import os
import uuid
from pathlib import Path


class RuleError(ValueError):
    """An invalid action; no state changes have been committed."""


from neomory_five_schedule import LOCATIONS, period, valid_scene_time, ordered
ACTIONS = ('卖记忆', '买记忆', '问未来')
PHASES = ("DAY_SHOP", "DIRECTOR_PLAN", "NIGHT_SIM", "ENDING")
SCHEMA_VERSION = "neomory-five-1"
# Replaced with the user's verbatim eight-character seed before delivery.
CHARACTERS = (
    ('小升', '青年建筑师', 160, ('大学时通宵做建筑模型的纯粹热爱', '和飞飞挤在出租屋里画未来小家的甜蜜', '方案被甲方当众扔进垃圾桶的屈辱', '对空间、光影与结构的敏锐直觉')),
    ('飞飞', '银行家', 300, ('第一次主导大额并购成功的兴奋', '小升亲手送她的那枚手作建筑模型戒指', '习惯用ROI（投资回报率）衡量万物的职业病', '深夜加班后面对冰冷玻璃幕墙的孤独')),
    ('吴老师', '资深中学老师', 240, ('三十年讲台生涯赢得的敬重', '早年忙于工作没能陪好家人的遗憾', '对一切“不稳妥选择”的本能严厉', '偷偷收藏女儿从小到大每一张奖状的温情')),
    ('玉蕊', '花店店主', 150, ('修剪花枝时独有的宁静与治愈感', '从小习惯顺从母亲、压抑委屈的乖巧', '第一次靠自己赚到房租的骄傲', '对“如果不听话就会闯祸”的隐秘恐惧')),
    ('佟君', '自由设计师', 120, ('被辛向背叛那晚淋透的大雨', '对极致美感近乎偏执的才华', '哪怕很穷也要喂流浪猫的善良', '对所有合作关系的极度不信任')),
    ('辛向', '创业公司老板', 280, ('和佟君在地下室通宵写商业计划书的热血', '亲手把佟君踢出局时的愧疚与心虚', '酒桌上逢场作戏的圆滑手腕', '对阶层滑落的极度恐惧')),
    ('纽来', '咖啡馆老板', 220, ('第一次靠小镇八卦让店里爆火的多巴胺', '日复一日平庸守店的枯燥日常', '敏锐捕捉邻里矛盾与热点的八卦嗅觉', '对店里冷清、没人关注自己的深夜焦虑')),
    ('露露', '深夜酒吧老板', 200, ('连续加班三年后在地铁站麻木流泪的夜晚', '熟练调制鸡尾酒的肌肉记忆', '早已模糊不清的童年老家画面', '对世间万物提不起兴趣的虚无感')),
)
# Public relationship labels contain no recoverable copies of native memories.
RELATIONSHIP_LABELS = {'小升→飞飞': '情侣', '飞飞→小升': '情侣',
    '吴老师→玉蕊': '母女', '玉蕊→吴老师': '母女',
    '佟君→辛向': '决裂旧友', '辛向→佟君': '决裂旧友'}
INITIAL_RELATIONSHIPS = {
    '小升': {'飞飞': 75, '纽来': 45}, '飞飞': {'小升': 65, '露露': 45},
    '吴老师': {'玉蕊': 60, '纽来': 45}, '玉蕊': {'吴老师': 55, '露露': 45},
    '佟君': {'辛向': -60, '露露': 45}, '辛向': {'佟君': -35, '纽来': 45},
    '纽来': {'小升': 45, '吴老师': 45, '辛向': 45, '露露': 50},
    '露露': {'飞飞': 45, '玉蕊': 45, '佟君': 45, '纽来': 50}}



def _require(ok, message):
    if not ok:
        raise RuleError(message)


def _integer(value, minimum=0, maximum=None):
    return type(value) is int and value >= minimum and (maximum is None or value <= maximum)


def _text(value):
    return type(value) is str and bool(value.strip())


def _clamp(value):
    return max(0, min(100, value))


class Game:
    LOCATIONS = LOCATIONS
    ACTIONS = ACTIONS

    def __init__(self):
        residents = {}
        serial = 0
        for name, job, money, memories in CHARACTERS:
            slots = []
            for text in memories:
                serial += 1
                slots.append({'id': f'm{serial:04d}', 'text': text,
                              'origin': name, 'kind': 'native'})
            residents[name] = {'name': name, 'job': job, 'money': money,
                'memory_slots': slots, 'originality': 100, 'fate_belief': '',
                'present_vitality': 100, 'happiness': 50, 'short_term_logs': [], 'episodic_memory': []}
        inventory = []
        for text in ('清晨在窗边喝一杯温水，心情逐渐平静。',
                     '第一次学会骑自行车，跌倒后重新站了起来。',
                     '陌生人帮忙拾起散落的纸张，我认真说了谢谢。'):
            serial += 1
            inventory.append({'id': f'm{serial:04d}', 'text': text,
                              'origin': '通用', 'kind': 'generic'})
        names = list(residents)
        self.s = {'schema_version': SCHEMA_VERSION, 'day': 1, 'phase': 'DAY_SHOP',
            'cash': 180, 'rent': 60, 'debt': 0, 'residents': residents,
            'inventory': inventory, 'queue': [
                {'agent_name': n, 'visit_reason': '想看看记忆商店。', 'desired_action': '买记忆'}
                for n in names[:3]], 'queue_index': 0, 'today_transactions': [],
            'world_history': [], 'plan': None, 'night_cursor': 0,
            'relationships': copy.deepcopy(INITIAL_RELATIONSHIPS),
            'fate_revealed': [], 'next_memory_id': serial + 1}

    def current(self):
        if self.s['phase'] != 'DAY_SHOP' or self.s['queue_index'] >= len(self.s['queue']):
            return None
        return self.s['residents'][self.s['queue'][self.s['queue_index']]['agent_name']]

    def resident_context(self, name):
        """Safe LLM projection: no original-memory archive, trade snapshots or seed."""
        _require(name in self.s['residents'], '未知居民。')
        r = self.s['residents'][name]
        return copy.deepcopy({**r, 'relationships': self.s['relationships'].get(name, {})})

    def _customer(self):
        r = self.current()
        _require(r is not None, '目前没有可交易的顾客。')
        return r

    @staticmethod
    def _slot(slot):
        _require(_integer(slot, 1, 4), '记忆槽必须为1到4的整数。')
        return slot - 1

    @staticmethod
    def _price(price):
        _require(_integer(price), '价格必须是非负整数。')

    def _item(self, memory_id):
        _require(type(memory_id) is str, '记忆ID必须为字符串。')
        for m in self.s['inventory']:
            if m['id'] == memory_id:
                return m
        raise RuleError('库存中没有这条记忆。')

    def _new_memory(self, text):
        m = {'id': f"m{self.s['next_memory_id']:04d}", 'text': text,
             'origin': 'edited', 'kind': 'edited'}
        self.s['next_memory_id'] += 1
        return m

    def _audit(self, action, before, prices):
        r = self.current()
        r['originality'] = sum(m is not None and m['origin'] == r['name'] and
                               m['kind'] == 'native' for m in r['memory_slots']) * 25
        from neomory_five_memory import reconcile, remember
        reconcile(self.s, r['name'])
        old_slots = before['resident']['memory_slots']
        changed = [i + 1 for i, pair in enumerate(zip(old_slots, r['memory_slots'])) if pair[0] != pair[1]]
        facts = {'action': action, 'outcome': 'completed', **prices}
        if changed:
            facts['slot'] = changed[0]
        remember(self.s, r['name'], 'transaction', facts)
        record = {'day': self.s['day'], 'action': action, 'agent_name': r['name'],
                  'price': prices.get('price', prices.get('sell_price', 0) - prices.get('buy_price', 0)), 'prices': prices, 'before': before, 'after': self._snapshot(r)}
        self.s['today_transactions'].append(record)
        self.s['world_history'].append({'type': 'transaction', **copy.deepcopy(record)})
        return copy.deepcopy(record)

    def _snapshot(self, r):
        return copy.deepcopy({'resident': r, 'cash': self.s['cash'],
                              'inventory': self.s['inventory']})

    def acquire(self, slot, price):
        r = self._customer(); idx = self._slot(slot); self._price(price)
        _require(r['memory_slots'][idx] is not None, '该记忆槽为空。')
        _require(len(self.s['inventory']) < 12, '库存已满。')
        _require(self.s['cash'] >= price, '店铺资金不足。')
        before = self._snapshot(r)
        self.s['inventory'].append(r['memory_slots'][idx]); r['memory_slots'][idx] = None
        self.s['cash'] -= price; r['money'] += price
        return self._audit('acquire', before, {'price': price})

    def sell(self, memory_id, slot, price):
        r = self._customer(); idx = self._slot(slot); self._price(price)
        m = self._item(memory_id)
        _require(r['memory_slots'][idx] is None, '出售记忆需要空槽；覆盖请用swap。')
        _require(r['money'] >= price, '顾客资金不足。')
        before = self._snapshot(r)
        self.s['inventory'].remove(m); r['memory_slots'][idx] = m
        self.s['cash'] += price; r['money'] -= price
        return self._audit('sell', before, {'price': price})

    def swap(self, memory_id, slot, buy_price, sell_price):
        r = self._customer(); idx = self._slot(slot)
        self._price(buy_price); self._price(sell_price); m = self._item(memory_id)
        _require(r['memory_slots'][idx] is not None, '交换需要非空槽。')
        _require(self.s['cash'] + sell_price >= buy_price, '店铺结算资金不足。')
        _require(r['money'] + buy_price >= sell_price, '顾客结算资金不足。')
        before = self._snapshot(r)
        old = r['memory_slots'][idx]
        self.s['inventory'].remove(m); self.s['inventory'].append(old)
        r['memory_slots'][idx] = m
        self.s['cash'] += sell_price - buy_price; r['money'] += buy_price - sell_price
        return self._audit('swap', before, {'buy_price': buy_price, 'sell_price': sell_price})

    def edit(self, slot, text, price):
        r = self._customer(); idx = self._slot(slot); self._price(price)
        _require(_text(text), '记忆文本不能为空。')
        _require(r['money'] >= price, '顾客资金不足。')
        before = self._snapshot(r)
        r['memory_slots'][idx] = self._new_memory(text)
        self.s['cash'] += price; r['money'] -= price
        return self._audit('edit', before, {'price': price})

    def reveal_fate(self, text, truthful):
        r = self._customer()
        _require(_text(text) and type(truthful) is bool, '命运内容或类型不合法。')
        _require(r['name'] not in self.s['fate_revealed'], '同一顾客每天只能揭示一次命运。')
        price = 60 if truthful else 30
        _require(r['money'] >= price, '顾客资金不足。')
        before = self._snapshot(r)
        r['money'] -= price; self.s['cash'] += price
        r['present_vitality'] = _clamp(r['present_vitality'] - (25 if truthful else 8))
        r['fate_belief'] = text
        self.s['fate_revealed'].append(r['name'])
        return self._audit('reveal_fate', before, {'price': price, 'truthful': truthful})

    def leave(self):
        r = self._customer()
        self.s['queue_index'] += 1
        return r['name']

    def close_day(self):
        _require(self.s['phase'] == 'DAY_SHOP', '只有营业阶段可以结账。')
        _require(self.s['queue_index'] == len(self.s['queue']), '必须先送走所有顾客。')
        paid = min(self.s['cash'], self.s['rent'])
        self.s['cash'] -= paid; self.s['debt'] += self.s['rent'] - paid
        self.s['world_history'].append({'type': 'rent', 'day': self.s['day'],
            'paid': paid, 'unpaid': self.s['rent'] - paid})
        self.s['phase'] = 'DIRECTOR_PLAN'

    def _validate_queue(self, queue):
        _require(type(queue) is list and 2 <= len(queue) <= 3, '队列需要2到3位顾客。')
        names = []
        for item in queue:
            _require(type(item) is dict and set(item) == {'agent_name', 'visit_reason', 'desired_action'}, '队列字段不匹配。')
            _require(type(item['agent_name']) is str and item['agent_name'] in self.s['residents'] and _text(item['visit_reason'])
                     and type(item['desired_action']) is str and item['desired_action'] in ACTIONS, '队列人物、来访理由或操作不合法。')
            names.append(item['agent_name'])
        _require(len(set(names)) == len(names), '队列不能有重复人物。')

    def _validate_plan(self, plan):
        _require(type(plan) is dict and set(plan) == {'tonight_world_event', 'scenes', 'tomorrow_shop_queue'}, '计划字段不匹配。')
        _require(_text(plan['tonight_world_event']), '世界事件不能为空。')
        scenes = plan['scenes']
        _require(type(scenes) is list and 2 <= len(scenes) <= 3, '需要2到3个居民事件场景。')
        for scene in scenes:
            _require(type(scene) is dict and set(scene) in ({'location', 'participants', 'hidden_trigger', 'dramatic_goal'}, {'location', 'participants', 'hidden_trigger', 'dramatic_goal', 'time_of_day'}), '场景字段不匹配。')
            _require(_text(scene['hidden_trigger']) and _text(scene['dramatic_goal']), '场景触发与戏剧目标不能为空。')
            _require(valid_scene_time(scene), '时段与地点不匹配：白天在镇内场景，晚上只在酒吧。')
            names = scene['participants']
            _require(type(names) is list and 2 <= len(names) <= 3 and all(type(n) is str and n in self.s['residents'] for n in names)
                     and len(names) == len(set(names)), '每场需要2到3位不同合法人物。')
        self._validate_queue(plan['tomorrow_shop_queue'])

    def set_plan(self, plan):
        _require(self.s['phase'] == 'DIRECTOR_PLAN', '现在不能设置导演计划。')
        self._validate_plan(plan)
        self.s['plan'] = copy.deepcopy(plan)
        self.s['plan']['scenes'] = ordered(self.s['plan']['scenes'])
        self.s['night_cursor'] = 0
        self.s['phase'] = 'NIGHT_SIM'

    def complete_night(self, logs):
        _require(self.s['phase'] == 'NIGHT_SIM', '现在不是夜间阶段。')
        scenes = self.s['plan']['scenes']
        _require(type(logs) is list and len(logs) == len(scenes), '夜间日志必须覆盖全部场景。')
        # Validate the entire batch before modifying even the first scene.
        for log, scene in zip(logs, scenes):
            _require(type(log) is dict and set(log) in ({'location', 'participants', 'dialogue', 'summary', 'happiness_delta', 'relationship_delta'}, {'location', 'participants', 'dialogue', 'summary', 'happiness_delta', 'relationship_delta', 'time_of_day'}), '夜间日志字段不匹配。')
            _require(log['location'] == scene['location'] and log['participants'] == scene['participants'], '日志场景与计划不一致。')
            _require(period(log) == period(scene), '日志时段与计划不一致。')
            names = scene['participants']
            _require(_text(log['summary']), '场景总结不能为空。')
            dialogue = log['dialogue']
            _require(type(dialogue) is list and len(dialogue) > 0, '对话不能为空。')
            for line in dialogue:
                _require(type(line) is dict and set(line) == {'speaker', 'text'} and line['speaker'] in names and _text(line['text']), '对话发言人或文本不合法。')
            deltas = log['happiness_delta']
            _require(type(deltas) is dict and set(deltas) == set(names) and all(_integer(v, -100, 100) for v in deltas.values()), '幸福变化必须为每位参与者的整数。')
            _require(_integer(log['relationship_delta'], -100, 100), '关系变化必须为-100至100的整数。')
        for index, log in enumerate(logs):
            clock = period(scenes[index])
            record = {'type': 'day_event' if clock == 'DAY' else 'night', 'day': self.s['day'], **copy.deepcopy(log), 'time_of_day': clock}
            self.s['world_history'].append(record)
            for name in log['participants']:
                r = self.s['residents'][name]
                r['short_term_logs'].append(copy.deepcopy(record))
                from neomory_five_memory import remember
                remember(self.s, name, 'event', {'location': log['location'], 'participants': log['participants'], 'time_of_day': clock}, summary=log['summary'])
                r['happiness'] = _clamp(r['happiness'] + log['happiness_delta'][name])
                edges = self.s['relationships'].setdefault(name, {})
                for other in log['participants']:
                    if other != name:
                        edges[other] = max(-100, min(100, edges.get(other, 0) + log['relationship_delta']))
            self.s['night_cursor'] = index + 1
        if self.s['day'] == 5:
            self.s['phase'] = 'ENDING'
        else:
            self.s['day'] += 1; self.s['phase'] = 'DAY_SHOP'
            self.s['queue'] = copy.deepcopy(self.s['plan']['tomorrow_shop_queue'])
            self.s['queue_index'] = 0; self.s['today_transactions'] = []
            self.s['fate_revealed'] = []; self.s['plan'] = None; self.s['night_cursor'] = 0

    def metrics(self):
        residents = list(self.s['residents'].values()); n = len(residents)
        happiness = [r['happiness'] for r in residents]
        total = sum(happiness)
        edges = {(a, b) for a, row in self.s['relationships'].items() for b, value in row.items() if value >= 40}
        incident = {a for pair in edges for a in pair}
        # Cohesion: share of possible directed ties that are positive, weighted by strength.
        cohesion = sum(max(0, value) for row in self.s['relationships'].values() for value in row.values()) / (8 * 7 * 100)
        return {'happiness_mean': total / n,
                'gini': sum(abs(a-b) for a in happiness for b in happiness) / (2*n*total) if total else 0.0,
                'directed_density': len(edges) / (8*7), 'isolated_count': n-len(incident),
                'cohesion': cohesion,
                'average_originality': sum(r['originality'] for r in residents) / n,
                'average_vitality': sum(r['present_vitality'] for r in residents) / n,
                'belief_ratio': sum(bool(r['fate_belief'].strip()) for r in residents) / n,
                'debt': self.s['debt'], 'effective_relationship_definition': '有向支持边权重>=40；密度E/(8*7)，凝聚力为正关系权重总和/(8*7*100)'}

    def save(self, path):
        self._validate_state()
        target = Path(path).resolve()
        payload = json.dumps(self.s, ensure_ascii=False, indent=2, allow_nan=False)
        staging = target.with_name(target.name + '.' + uuid.uuid4().hex + '.tmp')
        try:
            with staging.open('x', encoding='utf-8') as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(staging, target)
        finally:
            if staging.exists():
                staging.unlink()

    @classmethod
    def load(cls, path):
        try:
            state = json.loads(Path(path).read_text(encoding='utf-8'))
            game = cls.__new__(cls); game.s = state; game._validate_state()
            from neomory_five_memory import remember
            for name, resident in state['residents'].items():
                if 'episodic_memory' in resident:
                    continue
                resident['episodic_memory'] = []
                for item in state.get('shop_dialogue', []):
                    if not isinstance(item, dict) or item.get('agent_name') != name:
                        continue
                    if not (type(item.get('day')) is int and 1 <= item['day'] <= state['day'] and type(item.get('player')) is str and type(item.get('text')) is str):
                        continue
                    record = remember(state, name, 'chat', player=item['player'], resident=item['text'])
                    record['day'] = item['day']
                    if any(tx.get('agent_name') == name for tx in state['today_transactions'] if isinstance(tx, dict)):
                        record.update(speech={}, depends_on=[], redacted=True)
            # The legacy cache has no identity dependency metadata; do not send it separately.
            state['shop_dialogue'] = []
            game._validate_state()
            return game
        except (ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
            raise RuleError('存档格式不兼容或已损坏。') from exc

    def _validate_state(self):
        s = self.s
        _require(type(s) is dict and s.get('schema_version') == SCHEMA_VERSION, '不支持旧版存档。')
        required = {'day', 'phase', 'cash', 'rent', 'debt', 'residents', 'inventory', 'queue', 'queue_index',
                    'today_transactions', 'world_history', 'plan', 'night_cursor', 'relationships', 'fate_revealed', 'next_memory_id'}
        _require(required <= set(s), '存档缺少必要字段。')
        _require(_integer(s['day'], 1, 5) and s['phase'] in PHASES, '日期或阶段不合法。')
        for key in ('cash', 'rent', 'debt', 'night_cursor', 'next_memory_id'):
            _require(_integer(s[key]), '资金、游标或记忆序号不合法。')
        _require(s['next_memory_id'] > 0 and s['rent'] == 60, '记忆序号或租金不合法。')
        _require(type(s['residents']) is dict and set(s['residents']) == {c[0] for c in CHARACTERS}, '居民名单不匹配。')
        _require(type(s['inventory']) is list and len(s['inventory']) <= 12, '库存不合法。')
        ids = set()
        def memory(m):
            _require(type(m) is dict and set(m) == {'id', 'text', 'origin', 'kind'} and all(_text(v) for v in m.values()), '记忆格式不合法。')
            _require(m['id'] not in ids and m['id'].startswith('m') and m['id'][1:].isdigit() and int(m['id'][1:]) < s['next_memory_id'], '记忆ID重复或不合法。')
            ids.add(m['id'])
        for m in s['inventory']:
            memory(m)
        for name, r in s['residents'].items():
            _require(type(r) is dict and r.get('name') == name and _text(r.get('job')) and _integer(r.get('money')), '居民基本字段不合法。')
            _require(type(r.get('memory_slots')) is list and len(r['memory_slots']) == 4, '记忆必须恰好四槽。')
            for m in r['memory_slots']:
                if m is not None:
                    memory(m)
            for key in ('originality', 'present_vitality', 'happiness'):
                _require(_integer(r.get(key), 0, 100), '居民指标不合法。')
            from neomory_five_memory import validate
            _require(validate(r.get('episodic_memory', []), s['residents']), '长期对话记忆格式不合法。')
            expected = sum(m is not None and m['kind'] == 'native' and m['origin'] == name for m in r['memory_slots']) * 25
            _require(r['originality'] == expected and type(r.get('fate_belief')) is str and type(r.get('short_term_logs')) is list, '原生比例、信念或日志不合法。')
        self._validate_queue(s['queue'])
        _require(_integer(s['queue_index'], 0, len(s['queue'])), '队列游标不合法。')
        for key in ('today_transactions', 'world_history', 'fate_revealed'):
            _require(type(s[key]) is list, '历史字段必须是列表。')
        _require(all(type(n) is str and n in s['residents'] for n in s['fate_revealed']) and len(set(s['fate_revealed'])) == len(s['fate_revealed']), '命运揭示名单不合法。')
        rel = s['relationships']
        _require(type(rel) is dict, '关系格式不合法。')
        for a, row in rel.items():
            _require(a in s['residents'] and type(row) is dict, '关系起点不合法。')
            _require(all(b in s['residents'] and b != a and _integer(v, -100, 100) for b, v in row.items()), '关系目标或权重不合法。')
        if s['plan'] is not None:
            self._validate_plan(s['plan'])
        if s['phase'] in ('NIGHT_SIM', 'ENDING'):
            _require(s['plan'] is not None, '夜间阶段必须有计划。')
            _require(s['night_cursor'] <= len(s['plan']['scenes']), '夜间游标越界。')
        _require(s['phase'] != 'ENDING' or s['day'] == 5, '结局日期不合法。')
