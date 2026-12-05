"""Bounded episodic memory, separate from the four identity slots.

Free speech depends conservatively on every core memory present when it was
heard. Losing any dependency redacts that speech, never the structured receipt.
This intentionally favors preventing resurrection over perfect semantic recall.
"""
import copy

from neomory_character_content import PROFILES, authored_content

LIMIT = 80
CONTEXT_LIMIT = 24

GENERIC_STORIES = {
    '清晨在窗边喝一杯温水，心情逐渐平静。':
        '天刚亮，我在窗台边端起一杯温水。街上有人拉开卷帘门，屋里还没有开灯。'
        '手指一点点暖起来，我把原本摊在桌上的待办单翻过去，决定喝完这杯再挑一件事做。',
    '第一次学会骑自行车，跌倒后重新站了起来。':
        '车轮在旧球场上晃了好几次，我擦破了膝盖。扶车的人松开手，等我自己把车架扶正。'
        '我推车走了半圈，再把脚放回踏板。这次我看的是前面那条白线，慢慢骑到了尽头。',
    '陌生人帮忙拾起散落的纸张，我认真说了谢谢。':
        '风从巷口卷过来，我手里的纸被吹到台阶上。一个背布包的人踩住最远的一张，把纸拾齐了才交还给我。'
        '我本来忙着看表，后来抬起头认真道谢，也替他捡起了滑到路边的车票。',
}


def slot_ids(resident):
    return [m['id'] for m in resident['memory_slots'] if m is not None]


def _nonempty_text(value, limit):
    return type(value) is str and 0 < len(value) <= limit and bool(value.strip())


def _memory_id(value):
    return type(value) is str and value.startswith('m') and value[1:].isascii() and value[1:].isdigit()


def _valid_dependencies(value):
    return (type(value) is list and len(value) <= 4 and all(_memory_id(mid) for mid in value)
            and len(set(value)) == len(value))


def _live_card(state, card):
    if not isinstance(card, dict) or not _nonempty_text(card.get('id'), 120):
        return False
    return (card in state.get('inventory', [])
            or any(card in resident['memory_slots'] for resident in state['residents'].values()))


def _matches(card, story):
    return (story['title'] == card['text'] and story['origin'] == card['origin']
            and story['kind'] == card['kind'])


def register_memory_story(state, card, story, *, provenance=None, depends_on=(), event_id=None):
    """Keep a generated story attached to its copy-independent card identity."""
    if not _live_card(state, card) or not _memory_id(card['id']) or card['kind'] == 'native':
        raise ValueError('只能为在册的新增记忆保存正文。')
    dependencies = list(depends_on)
    cause = provenance or card['kind']
    if (not _nonempty_text(story, 4000) or not _nonempty_text(cause, 32)
            or not _valid_dependencies(dependencies) or card['id'] in dependencies
            or (event_id is not None and not _nonempty_text(event_id, 120))):
        raise ValueError('记忆正文、来源或支撑依据不合法。')
    record = {
        'title': card['text'], 'origin': card['origin'], 'kind': card['kind'],
        'story': story.strip(), 'provenance': cause, 'depends_on': dependencies, 'event_id': event_id,
    }
    archive = state.setdefault('memory_stories', {})
    previous = archive.get(card['id'])
    if previous is not None and previous != record:
        raise ValueError('记忆正文已保存；改写需要新的记忆条目。')
    archive[card['id']] = record


def validate_story_archive(state):
    archive = state.get('memory_stories', {})
    if type(archive) is not dict:
        return False
    live = {card['id']: card for card in state['inventory']}
    for resident in state['residents'].values():
        live.update((card['id'], card) for card in resident['memory_slots'] if card is not None)
    keys = {'title', 'origin', 'kind', 'story', 'provenance', 'depends_on', 'event_id'}
    for mid, record in archive.items():
        if not (_memory_id(mid) and int(mid[1:]) < state['next_memory_id']
                and type(record) is dict and set(record) == keys):
            return False
        if (not all(_nonempty_text(record[k], 4000) for k in ('title', 'origin', 'kind', 'story'))
                or not _nonempty_text(record['provenance'], 32) or record['kind'] == 'native'
                or not _valid_dependencies(record['depends_on']) or mid in record['depends_on']
                or (record['event_id'] is not None and not _nonempty_text(record['event_id'], 120))):
            return False
        if mid in live and not _matches(live[mid], record):
            return False
    return True


def memory_detail(state, card):
    """Resolve a card the caller has already authorized from a slot or inventory."""
    if not _live_card(state, card):
        raise ValueError('找不到在册的记忆。')
    mid = card['id']
    title = card['text']
    origin = card['origin']
    kind = card['kind']
    detail = {
        'id': mid, 'title': title, 'origin': origin, 'kind': kind, 'provenance': kind,
        'story': title, 'depends_on': [], 'event_id': None,
    }
    if kind == 'native':
        original = authored_content()[1].get(mid)
        if original and original['title'] == title and original['origin'] == origin:
            detail['story'] = original['story']
        return detail
    saved = state.get('memory_stories', {}).get(mid)
    if saved and _matches(card, saved):
        detail.update(copy.deepcopy(saved))
    elif kind == 'generic' and origin == '通用':
        detail['story'] = GENERIC_STORIES.get(title, title)
    return detail


def memory_available(state, name, card):
    """A synthesis in the author's slots requires its supporting memories."""
    resident = state['residents'][name]
    if not card or card not in resident['memory_slots']:
        return False
    held = {m['id']: m for m in resident['memory_slots'] if m is not None}
    archive = state.get('memory_stories', {})

    def supported(mid, path):
        if mid not in held or mid in path:
            return False
        source = archive.get(mid)
        if not source or source['origin'] not in (name, 'edited'):
            return True
        return all(supported(ref, path | {mid}) for ref in source['depends_on'])

    return supported(card['id'], set())


def _available_ids(state, name):
    return {card['id'] for card in state['residents'][name]['memory_slots']
            if memory_available(state, name, card)}


def resident_memory_context(state, name):
    """Project current cards, sources and the ideas they can now support."""
    identities, originals = authored_content()
    resident = state['residents'][name]
    profile = copy.deepcopy(PROFILES.get(name, {}))
    profile.update(identities.get(name, {}))
    core = []
    beliefs = []
    for card in resident['memory_slots']:
        if not memory_available(state, name, card):
            continue
        detail = memory_detail(state, card)
        own = detail['origin'] == name
        detail['perspective'] = '亲历或自我反思' if own else '植入或改写'
        core.append(detail)
        original = originals.get(card['id'])
        if own and detail['kind'] == 'native' and original and _matches(
            card, {**original, 'kind': 'native'}
        ):
            beliefs.append({'belief': original['belief'], 'evidence': [card['id']], 'source': '原生经历'})
        elif own:
            beliefs.append({
                'belief': detail['title'], 'evidence': [card['id'], *detail['depends_on']],
                'source': detail['provenance'],
            })
        else:
            beliefs.append({
                'belief': detail['title'], 'evidence': [card['id']],
                'source': '改写' if detail['kind'] == 'edited' else '植入',
                'status': '待确认',
            })
    return {
        'profile': profile,
        'core_memories': core,
        'cognition': {
            'supported_beliefs': beliefs,
            'unavailable_slots': len(resident['memory_slots']) - len(core),
            'current_relationships': copy.deepcopy(state.get('relationships', {}).get(name, {})),
            'fate_belief': resident.get('fate_belief', ''),
        },
    }


def remember(state, name, kind, facts=None, *, depends_on=None, dialogue=None, **speech):
    resident = state['residents'][name]
    dependencies = slot_ids(resident) if depends_on is None else list(depends_on)
    if not _valid_dependencies(dependencies) or not set(dependencies) <= set(slot_ids(resident)):
        raise ValueError('亲历记录的记忆依据不合法。')
    record = {'day': state['day'], 'kind': kind,
              'facts': copy.deepcopy(facts or {}),
              'depends_on': dependencies,
              'speech': {k: str(v)[:4000] for k, v in speech.items()},
              'redacted': False}
    if dialogue is not None:
        if not _valid_dialogue(dialogue, set(state['residents']) | {'玩家'}):
            raise ValueError('亲历对话的发言人或正文不合法。')
        record['dialogue'] = copy.deepcopy(dialogue)
    resident.setdefault('episodic_memory', []).append(record)
    resident['episodic_memory'] = resident['episodic_memory'][-LIMIT:]
    return record


def _redact(record):
    record['speech'] = {}
    if 'dialogue' in record:
        record['dialogue'] = []
    record['redacted'] = True


def reconcile(state, name):
    """Permanently remove old text and dependencies; reimplant cannot restore it."""
    resident = state['residents'][name]
    current = _available_ids(state, name)
    for record in resident.get('episodic_memory', []):
        if not set(record.get('depends_on', [])).issubset(current):
            _redact(record)
            record['depends_on'] = []
    # The legacy recent-chat cache is not a hidden second source of recall.
    state['shop_dialogue'] = [item for item in state.get('shop_dialogue', [])
                              if item.get('agent_name') != name]


def recall(state, name):
    resident = state['residents'][name]
    current = _available_ids(state, name)
    records = resident.get('episodic_memory', [])[-CONTEXT_LIMIT:]
    result = []
    for record in records:
        safe = {'day': record['day'], 'kind': record['kind'],
                'facts': copy.deepcopy(record['facts']),
                'speech': copy.deepcopy(record['speech']),
                'redacted': record['redacted']}
        if 'dialogue' in record:
            safe['dialogue'] = copy.deepcopy(record['dialogue'])
        if not set(record.get('depends_on', [])).issubset(current):
            _redact(safe)
        result.append(safe)
    return result


def _valid_dialogue(dialogue, people):
    return (type(dialogue) is list and len(dialogue) <= 12
            and all(type(line) is dict and set(line) == {'speaker', 'text'}
                    and type(line['speaker']) is str and line['speaker'] in people
                    and _nonempty_text(line['text'], 4000) for line in dialogue))


def validate(records, names):
    if type(records) is not list or len(records) > LIMIT:
        return False
    from neomory_five_schedule import LOCATIONS, TOWN_LOCATIONS
    people = set(names) | {'玩家'}
    fact_keys = {'action', 'slot', 'price', 'buy_price', 'sell_price', 'truthful',
                 'outcome', 'location', 'participants', 'time_of_day', 'location_id', 'scene_id', 'event_id'}
    record_keys = {'day', 'kind', 'facts', 'depends_on', 'speech', 'redacted'}
    for r in records:
        if type(r) is not dict or not record_keys <= set(r) <= record_keys | {'dialogue'}:
            return False
        if type(r['day']) is not int or not 1 <= r['day'] <= 5:
            return False
        if r['kind'] not in ('chat','decision','transaction','night','event','reflection') or type(r['redacted']) is not bool:
            return False
        if type(r['facts']) is not dict or not set(r['facts']) <= fact_keys:
            return False
        for key, value in r['facts'].items():
            if key in ('slot','price','buy_price','sell_price'):
                if type(value) is not int or value < 0: return False
            elif key == 'truthful':
                if type(value) is not bool: return False
            elif key == 'participants':
                if type(value) is not list or any(type(n) is not str or n not in people for n in value): return False
            elif key == 'action':
                if value not in ('acquire','sell','swap','edit','reveal_fate','收购','出售','换新','编辑'): return False
            elif key == 'outcome':
                if value not in ('accepted','refused','cancelled','completed'): return False
            elif key == 'location':
                if value not in LOCATIONS and value not in TOWN_LOCATIONS.values(): return False
            elif key == 'location_id':
                if type(value) is not str or value not in TOWN_LOCATIONS: return False
            elif key in ('event_id', 'scene_id'):
                if not _nonempty_text(value, 120): return False
            elif key == 'time_of_day':
                if value not in ('DAY','NIGHT'): return False
        if not _valid_dependencies(r['depends_on']): return False
        if type(r['speech']) is not dict or not set(r['speech']) <= {'player','resident','summary'}: return False
        if any(type(v) is not str or len(v) > 4000 for v in r['speech'].values()): return False
        if 'dialogue' in r and not _valid_dialogue(r['dialogue'], people): return False
        if r['redacted'] and (r['speech'] or r.get('dialogue')): return False
    return True
