"""Bounded episodic memory, separate from the four identity slots.

Free speech depends conservatively on every core memory present when it was
heard. Losing any dependency redacts that speech, never the structured receipt.
This intentionally favors preventing resurrection over perfect semantic recall.
"""
import copy

LIMIT = 80
CONTEXT_LIMIT = 24


def slot_ids(resident):
    return [m['id'] for m in resident['memory_slots'] if m is not None]


def remember(state, name, kind, facts=None, **speech):
    resident = state['residents'][name]
    record = {'day': state['day'], 'kind': kind,
              'facts': copy.deepcopy(facts or {}),
              'depends_on': slot_ids(resident),
              'speech': {k: str(v)[:4000] for k, v in speech.items()},
              'redacted': False}
    resident.setdefault('episodic_memory', []).append(record)
    resident['episodic_memory'] = resident['episodic_memory'][-LIMIT:]
    return record


def reconcile(state, name):
    """Permanently remove old text and dependencies; reimplant cannot restore it."""
    resident = state['residents'][name]
    current = set(slot_ids(resident))
    for record in resident.get('episodic_memory', []):
        if not set(record.get('depends_on', [])).issubset(current):
            record['speech'] = {}
            record['depends_on'] = []
            record['redacted'] = True
    # The legacy recent-chat cache is not a hidden second source of recall.
    state['shop_dialogue'] = [item for item in state.get('shop_dialogue', [])
                              if item.get('agent_name') != name]


def recall(state, name):
    resident = state['residents'][name]
    current = set(slot_ids(resident))
    records = resident.get('episodic_memory', [])[-CONTEXT_LIMIT:]
    result = []
    for record in records:
        safe = {'day': record['day'], 'kind': record['kind'],
                'facts': copy.deepcopy(record['facts']),
                'speech': copy.deepcopy(record['speech']),
                'redacted': record['redacted']}
        if not set(record.get('depends_on', [])).issubset(current):
            safe['speech'] = {}
            safe['redacted'] = True
        result.append(safe)
    return result


def validate(records, names):
    if type(records) is not list or len(records) > LIMIT:
        return False
    from neomory_five_schedule import LOCATIONS
    fact_keys = {'action', 'slot', 'price', 'buy_price', 'sell_price', 'truthful',
                 'outcome', 'location', 'participants', 'time_of_day'}
    for r in records:
        if type(r) is not dict or set(r) != {'day','kind','facts','depends_on','speech','redacted'}:
            return False
        if type(r['day']) is not int or not 1 <= r['day'] <= 5:
            return False
        if r['kind'] not in ('chat','decision','transaction','night','event') or type(r['redacted']) is not bool:
            return False
        if type(r['facts']) is not dict or not set(r['facts']) <= fact_keys:
            return False
        for key, value in r['facts'].items():
            if key in ('slot','price','buy_price','sell_price'):
                if type(value) is not int or value < 0: return False
            elif key == 'truthful':
                if type(value) is not bool: return False
            elif key == 'participants':
                if type(value) is not list or any(type(n) is not str or n not in names for n in value): return False
            elif key == 'action':
                if value not in ('acquire','sell','swap','edit','reveal_fate','收购','出售','换新','编辑'): return False
            elif key == 'outcome':
                if value not in ('accepted','refused','cancelled','completed'): return False
            elif key == 'location':
                if value not in LOCATIONS: return False
            elif key == 'time_of_day':
                if value not in ('DAY','NIGHT'): return False
        if type(r['depends_on']) is not list or any(type(v) is not str for v in r['depends_on']): return False
        if type(r['speech']) is not dict or not set(r['speech']) <= {'player','resident','summary'}: return False
        if any(type(v) is not str or len(v) > 4000 for v in r['speech'].values()): return False
        if r['redacted'] and r['speech']: return False
    return True
