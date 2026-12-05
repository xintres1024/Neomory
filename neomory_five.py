"""Neomory:记忆商店 CLI。标准库即可运行。"""
from __future__ import annotations
import argparse
import copy
import html
import json
import os
from pathlib import Path
import shlex

from neomory_five_engine import Game
from neomory_five_agents import AgentSystem
from neomory_api import Client, APIError
from neomory_five_memory import memory_available, memory_detail, remember, recall, register_memory_story
from neomory_five_schedule import TOWN_LOCATIONS

TITLE = 'Neomory:记忆商店'
SAVE = 'neomory_five_save.json'
HELP = '''
状态 / 地点 / 居民 / 消息 / 队列 / 日志 / 指标
前往 苗圃                           移动到指定地点
对话 玉蕊 最近店里怎么样？          和同地点居民交谈
接待 [居民] / 送客                   在记忆商店处理委托
说 你想对顾客说的话                  也可直接输入
槽位 / 回忆 / 库存 / 查看记忆 槽位或ID
收购 槽位 报价                       拆出记忆，店主付款
出售 库存ID 空槽 售价                 植入库存，顾客付款
换新 库存ID 槽位 收购价 售价           两笔款项原子结算
编辑 槽位 收费 新记忆名称             改写或在空槽创造记忆
窥探未来                              先询问居民是否愿意知道
剧透 / 模糊 自定义预言                全价如实告知 / 半价改写
继续 / 结束白天                      播放一场剧情 / 结租并进入夜晚
保存 [路径] / 读档 [路径] / 报纸 / 帮助 / 退出
记忆交易在记忆商店办理，需居民同意并由玩家确认。槽位为1~4。
'''


def load_env(path='.env'):
    """Only read explicit NEOMORY_ variables; never print secrets or execute shell."""
    p = Path(path)
    if not p.is_file():
        return
    for line in p.read_text(encoding='utf-8-sig').splitlines():
        key, sep, value = line.strip().partition('=')
        if sep and key.startswith('NEOMORY_') and key.replace('_', '').isalnum():
            os.environ.setdefault(key, value.strip().strip('\"\''))


def show(game, cmd):
    s = game.s
    town = s.get('town')
    if cmd == '帮助':
        print(HELP)
    elif cmd == '状态':
        r = game.current()
        print(f"第{s['day']}天 · {phase_label(game)} · 店款{s['cash']}G · 租金{s['rent']}G · 债务{s['debt']}G")
        if town:
            print('当前位置：' + TOWN_LOCATIONS[town['player_location']])
        print('当前顾客：' + (r['name'] if r else '无'))
    elif cmd == '地点' and town:
        for location_id, label in TOWN_LOCATIONS.items():
            present = '、'.join(name for name, place in town['resident_locations'].items() if place == location_id)
            marker = '→' if town['player_location'] == location_id else ' '
            print(f'{marker} {label} · {present or "暂无居民"}')
    elif cmd == '队列':
        if town:
            requests = [request for request in town['commissions'] if request['status'] == '待处理']
            for request in requests:
                marker = '→' if request['agent_name'] == town['customer'] else ' '
                print(f"{marker} {request['agent_name']} · {request['desired_action']} · {request['visit_reason']}")
            if not requests:
                print('暂无待处理委托。')
        else:
            for i, q in enumerate(s['queue']):
                print(f"{'→' if i == s['queue_index'] else ' '} {q['agent_name']} · {q['desired_action']} · {q['visit_reason']}")
    elif cmd == '槽位':
        r = game.current()
        if not r:
            print('没有当前顾客。'); return True
        print(f"{r['name']} · {r['money']}G · 原真性{r['originality']} · 当下活力{r['present_vitality']}")
        for i, m in enumerate(r['memory_slots'], 1):
            print(f"[{i}] {m['text'] if m else '（空槽）'}")
        print('命运信念：' + (r['fate_belief'] or '未知'))
    elif cmd == '回忆':
        r = game.current()
        if not r:
            print('没有当前顾客。'); return True
        records = recall(s, r['name'])
        for record in records:
            print(json.dumps(record, ensure_ascii=False))
        if not records:
            print('该居民尚无长期交互记录。')
    elif cmd == '居民':
        for r in s['residents'].values():
            place = ' · ' + TOWN_LOCATIONS[town['resident_locations'][r['name']]] if town else ''
            print(f"{r['name']} / {r['job']}{place} · 幸福{r['happiness']} · 原真性{r['originality']} · 活力{r['present_vitality']}")
    elif cmd == '库存':
        for m in s['inventory']:
            print(f"{m['id']} · {m['text']} · 来源{m['origin']}")
        if not s['inventory']: print('库存为空。')
    elif cmd == '日志':
        for entry in s['world_history'][-12:]:
            print(json.dumps(entry, ensure_ascii=False))
    elif cmd == '指标':
        print(json.dumps(game.metrics(), ensure_ascii=False, indent=2))
        print('以上是游戏代理指标，不是OECD标准化测量或心理诊断。')
    else:
        return False
    return True


def phase_label(game):
    return {'DAY_SHOP': '白天', 'DIRECTOR_PLAN': '夜晚',
            'NIGHT_SIM': '过场', 'ENDING': '结局'}[game.s['phase']]


def show_memory(game, key):
    resident = game.current()
    if key.isdecimal():
        index = int(key) - 1
        if not resident or not 0 <= index < 4:
            raise ValueError('请在接待时选择 1–4 号槽，或输入店内库存 ID。')
        card = resident['memory_slots'][index]
    else:
        available = game.s['inventory']
        if resident:
            available = available + [slot for slot in resident['memory_slots'] if slot]
        card = next((item for item in available if item['id'] == key), None)
    if not card:
        raise ValueError('当前可查看的记忆中没有这一条。')
    if resident and card in resident['memory_slots'] and not memory_available(game.s, resident['name'], card):
        raise ValueError('这段记忆缺少原来的支撑，居民暂时无法调出正文。')
    detail = memory_detail(game.s, card)
    print(f"【{detail['title']}】 · {detail['id']} · 来源 {detail['origin']}")
    print(detail['story'])


def show_messages(game):
    messages = game.read_messages()
    if not messages:
        print('暂无委托消息。')
    for item in messages:
        print(f"第{item['day']}天 · {item['id']} · {item['agent_name']} · {item['desired_action']} · {item['status']}")
        print(item['visit_reason'])


def chat(game, system, player_text):
    name = game.current()['name'] if game.current() else None
    if name is None:
        raise ValueError('当前没有可交谈顾客。')
    response = system.talk(game, player_text)
    remember(game.s, name, 'chat', player=player_text, resident=response)
    game.s.setdefault('shop_dialogue', []).append({'day':game.s['day'], 'agent_name':name, 'player':player_text, 'text':response})
    game.s['shop_dialogue'] = game.s['shop_dialogue'][-48:]
    return response


def town_chat(game, system, name, player_text):
    town = game.s['town']
    player_location = town['player_location']
    if name not in town['resident_locations']:
        raise ValueError('小镇里没有这位居民。')
    if town['resident_locations'][name] != player_location:
        raise ValueError(f"{name}现在在{TOWN_LOCATIONS[town['resident_locations'][name]]}。")
    if not player_text.strip():
        raise ValueError('请输入要说的话。')
    response = system.town_talk(game, name, player_text)
    game.record_town_chat(name, player_text, response)
    return response


def confirmed(prompt, auto=False):
    return auto or input(prompt + ' [y/N] ').strip().lower() in ('y', 'yes', '是')


def trade(game, system, cmd, args, auto=False):
    """Validate on a copy before asking the model; commit only after explicit consent."""
    if not game.current():
        raise ValueError('请到记忆商店接待居民后办理交易。')
    required = {'收购': 2, '出售': 3, '换新': 4, '编辑': 3}
    if len(args) < required[cmd] or (cmd != '编辑' and len(args) != required[cmd]):
        raise ValueError('交易参数不完整。可输入 帮助 查看用法。')
    candidate = copy.deepcopy(game)
    if cmd == '收购':
        slot, price = int(args[0]), int(args[1])
        candidate.acquire(slot, price)
        proposal = {'action': cmd, 'slot': slot, 'price': price, 'memory': game.current()['memory_slots'][slot-1]}
    elif cmd == '出售':
        mid, slot, price = args[0], int(args[1]), int(args[2])
        candidate.sell(mid, slot, price)
        proposal = {'action': cmd, 'slot': slot, 'price': price, 'incoming': next(m for m in game.s['inventory'] if m['id'] == mid)}
    elif cmd == '换新':
        mid, slot, buy, sell = args[0], int(args[1]), int(args[2]), int(args[3])
        candidate.swap(mid, slot, buy, sell)
        proposal = {'action': cmd, 'slot': slot, 'buy_price': buy, 'sell_price': sell, 'outgoing': game.current()['memory_slots'][slot-1], 'incoming': next(m for m in game.s['inventory'] if m['id'] == mid)}
    else:
        slot, price = int(args[0]), int(args[1])
        text = ' '.join(args[2:]).strip()
        candidate.edit(slot, text, price)
        proposal = {'action': cmd, 'slot': slot, 'price': price, 'old_memory': game.current()['memory_slots'][slot-1], 'new_memory': text}
    resident_name = game.current()['name']
    if cmd == '收购':
        operation = 'resident_sells_memory_to_shop'
        transfers = [{'from': resident_name, 'to': '店铺库存', 'memory': proposal['memory']}]
        payments = [{'from': '店主', 'to': resident_name, 'amount': price}]
        description = f'店主收购你的第{slot}槽记忆；你交出该记忆并收到{price}G，该槽随后变空。'
    elif cmd == '出售':
        operation = 'resident_buys_memory_from_shop'
        transfers = [{'from': '店铺库存', 'to': resident_name, 'target_slot': slot, 'memory': proposal['incoming']}]
        payments = [{'from': resident_name, 'to': '店主', 'amount': price}]
        description = f'店主向你出售库存记忆；你支付{price}G，把incoming记忆植入你的第{slot}个空槽。你不是卖方，无需交出自己的记忆；目标空槽是正确条件。'
    elif cmd == '换新':
        operation = 'resident_exchanges_memory_with_shop'
        transfers = [{'from': resident_name, 'to': '店铺库存', 'memory': proposal['outgoing']}, {'from': '店铺库存', 'to': resident_name, 'target_slot': slot, 'memory': proposal['incoming']}]
        payments = [{'from': '店主', 'to': resident_name, 'amount': buy}, {'from': resident_name, 'to': '店主', 'amount': sell}]
        description = f'你交出第{slot}槽旧记忆并收到{buy}G，同时支付{sell}G把库存新记忆植入该槽。'
    else:
        operation = 'resident_pays_for_memory_edit'
        transfers = []
        payments = [{'from': resident_name, 'to': '店主', 'amount': price}]
        description = f'你支付{price}G请店主将第{slot}槽改为new_memory；原有内容若存在会被覆盖。'
    proposal.update(operation=operation, perspective='action为店主视角；你是当前居民，不是店主',
                    description=description, memory_transfers=transfers, money_transfers=payments,
                    target_slot_before=copy.deepcopy(game.current()['memory_slots'][slot-1]))
    decision = system.consent(game, proposal)
    print('顾客：' + decision['text'])
    facts = {'action': cmd, 'slot': slot}
    facts.update({'buy_price': buy, 'sell_price': sell} if cmd == '换新' else {'price': price})
    if not decision['accept']:
        remember(game.s, resident_name, 'decision', {**facts, 'outcome':'refused'}, resident=decision['text'])
        print('居民拒绝，未修改任何记忆或资金。'); return game
    if confirmed('确认按上述条件交易？', auto):
        if cmd == '编辑' and 'town' in game.s:
            edited_card = candidate.current()['memory_slots'][slot-1]
            story = system.memory_story(candidate, resident_name, text)
            register_memory_story(candidate.s, edited_card, story, provenance='编辑')
        # Attach the utterance to PRE-trade identities, then redact if those were removed.
        previous = copy.deepcopy(game.s)
        remember(previous, resident_name, 'decision', {**facts, 'outcome':'accepted'}, resident=decision['text'])
        candidate.s['residents'][resident_name]['episodic_memory'] = copy.deepcopy(previous['residents'][resident_name].get('episodic_memory', [])) + candidate.s['residents'][resident_name].get('episodic_memory', [])[-1:]
        from neomory_five_memory import reconcile
        reconcile(candidate.s, resident_name)
        candidate.s['residents'][resident_name]['episodic_memory'] = candidate.s['residents'][resident_name]['episodic_memory'][-80:]
        print('交易完成；当前记忆已立即生效。')
        return candidate
    remember(game.s, resident_name, 'decision', {**facts, 'outcome':'cancelled'}, resident=decision['text'])
    return game


def advance(game, system):
    candidate = copy.deepcopy(game)
    if candidate.s['phase'] == 'DAY_SHOP':
        candidate.close_day()
        print('租金已结算，导演准备离店后到入夜的场景。')
        # Commit rent separately; model outage must not lose a successful settlement.
        return candidate
    if candidate.s['phase'] == 'DIRECTOR_PLAN':
        plan = system.plan(candidate)
        candidate.set_plan(plan)
        print('\n当日小镇公共事件：' + plan['tonight_world_event'])
        return candidate
    if candidate.s['phase'] == 'NIGHT_SIM':
        print('\n── 小镇事件监控（按白天→夜晚执行，居民互不共享私有记忆）──')
        logs = system.night(candidate, emit=print)
        candidate.complete_night(logs)
        for scene in logs:
            from neomory_five_schedule import period
            print(('白天事件：' if period(scene) == 'DAY' else '夜间事件：') + scene['summary'])
        return candidate
    print('本局已经结束，输入 报纸 查看结局。')
    return game


def town_advance(game, system, *, close=False):
    phase = game.s['phase']
    if phase == 'NIGHT_SIM':
        resumed = advance(game, system)
        if resumed.s['phase'] == 'DAY_SHOP':
            for item in resumed.s['queue'][resumed.s['queue_index']:]:
                resumed.add_commission(**item)
            if resumed.s['town']['player_location'] == 'memory_shop':
                resumed.receive()
        return resumed
    if phase == 'ENDING':
        print('本局已经结束，输入 报纸 查看结局。')
        return game

    candidate = copy.deepcopy(game)
    if close:
        candidate.close_town_shop()
        print('租金已结算，输入 继续 推进夜晚剧情。')
        return candidate

    time_of_day = 'DAY' if phase == 'DAY_SHOP' else 'NIGHT'
    counts = candidate.s['town']['scene_count']
    if time_of_day == 'DAY' and counts['DAY'] >= 2:
        print('今日白天剧情已播放完。可以继续走动、接待，或输入 结束白天。')
        return game
    if time_of_day == 'NIGHT' and counts['NIGHT'] and not system.due_town_forecasts(candidate):
        candidate.finish_town_day()
        if candidate.s['phase'] == 'ENDING':
            print('故事暂告一段落，输入 报纸 查看结局。')
        else:
            print(f"第{candidate.s['day']}天 · 白天")
        return candidate

    print('导演正在安排这一场剧情……')
    scene = system.town_plan(candidate, time_of_day)
    moves = candidate.stage_town_scene(scene)
    log = system.town_play(candidate, scene)
    event = candidate.complete_town_scene(scene, log)
    for move in moves:
        print_movement(move)
    label = '白天' if time_of_day == 'DAY' else '夜晚'
    print(f"\n【{label}过场 · {TOWN_LOCATIONS[scene['location_id']]}】{scene['trigger']}")
    for line in log['dialogue']:
        print(f"{line['speaker']}：{line['text']}")
    print('场景小结：' + log['summary'])
    for item in event['memory_updates']:
        status = {'已加入': '将这次经历记入四格', '已提升': '把先前的经历记入四格',
                  '待提升': '留下了一段新的经历'}[item['status']]
        print(f"【记忆】{item['agent_name']}{status}。")
    if time_of_day == 'NIGHT' and not system.due_town_forecasts(candidate):
        print('输入 继续 结束今晚。')
    return candidate


def print_movement(move):
    if move:
        print(f"{move['actor']} · {TOWN_LOCATIONS[move['from_location_id']]} → {TOWN_LOCATIONS[move['location_id']]}")


def peek_future(game, system):
    resident = game.current()
    if not resident:
        raise ValueError('请在记忆商店接待居民后占卜。')
    name = resident['name']
    day = game.s['day']
    if name in game.s['fate_revealed']:
        raise ValueError('该顾客今日已占卜收费。')
    forecasts = game.s.get('forecasts', [])
    existing = next((item for item in forecasts if item['day'] == day and item['agent_name'] == name), None)
    if existing:
        game.s['pending_forecast'] = copy.deepcopy(existing)
        print('【已窥见】' + existing['prediction'])
        return existing
    decision = system.consent(game, {'action': '问未来'})
    print('顾客：' + decision['text'])
    if not decision['wants_future']:
        remember(game.s, name, 'chat', player='是否愿意知道未来？', resident=decision['text'])
        return None
    future = {'day': day, 'agent_name': name, **system.town_forecast(game)}
    game.s['pending_forecast'] = copy.deepcopy(future)
    game.s.setdefault('forecasts', []).append(future)
    remember(game.s, name, 'chat', player='是否愿意知道未来？', resident=decision['text'])
    print(f"【仅店主可见 · 预计第{future['due_day']}天】{future['prediction']}")
    print('输入 剧透 收60G并扣25活力，或 模糊 自定义文本 收30G并扣8活力。')
    return future


def share_forecast(game, cmd, text='', *, auto=False):
    future = game.s.get('pending_forecast')
    resident = game.current()
    if not future or not resident or future['agent_name'] != resident['name'] or future['day'] != game.s['day']:
        raise ValueError('请先向当前顾客询问占卜意愿并窥探未来。')
    truthful = cmd == '剧透'
    spoken = future['prediction'] if truthful else text.strip()
    if not spoken:
        raise ValueError('请输入你打算对居民说的预言。')
    if confirmed('确认收费并写入命运信念？', auto):
        game.reveal_fate(spoken, truthful)
        game.s.pop('pending_forecast', None)
        print('居民已听到预言。')


def export_newspaper(game, system, directory='neomory_output'):
    if game.s['phase'] != 'ENDING':
        raise ValueError('本局结束后才能生成结局报纸。')
    paper = system.newspaper(game)
    metrics = game.metrics()
    residents = list(game.s['residents'].values())
    from neomory_five_report import interpret
    analysis = interpret(game)
    def esc(value): return html.escape(str(value))
    analysis_html = ''.join('<section><h2>'+esc(title)+'</h2><p>'+esc(text).replace('\n','<br>')+'</p></section>' for title, text in analysis.items())
    rows = ''.join(f"<tr><td>{esc(r['name'])}</td><td>{r['happiness']}</td><td>{r['originality']}</td><td>{r['present_vitality']}</td><td>{esc(r['fate_belief'] or '仍未知')}</td></tr>" for r in residents)
    bars = ''.join(f'<text x="8" y="{i*34+23}" font-size="14">{esc(r["name"])}</text><rect x="85" y="{i*34+8}" width="{r["happiness"]*3}" height="20" fill="#527d74"/><text x="395" y="{i*34+23}">{r["happiness"]}</text>' for i, r in enumerate(residents))
    body = f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>{esc(TITLE)} · 结局报纸</title><style>body{{max-width:1050px;margin:40px auto;background:#f3ecda;color:#302d29;font-family:serif;padding:24px}}h1{{font-size:42px;border-block:3px double;padding:20px 0}}article{{columns:2;column-gap:40px}}p{{line-height:1.8}}table{{width:100%;border-collapse:collapse}}td,th{{padding:9px;border-bottom:1px solid #b5aa91}}pre{{white-space:pre-wrap}}svg{{max-width:100%}}@media(max-width:650px){{article{{columns:1}}}}</style><header>{esc(TITLE)}</header><h1>{esc(paper['headline'])}</h1><p>{esc(paper['lead'])}</p><article>{''.join('<p>'+esc(x)+'</p>' for x in paper['sections'])}</article>{analysis_html}<h2>幸福分布</h2><svg viewBox="0 0 450 280" role="img" aria-label="八位居民幸福度柱状图">{bars}</svg><h2>居民终态</h2><table><tr><th>居民</th><th>幸福</th><th>原真性</th><th>活力</th><th>命运信念</th></tr>{rows}</table><details><summary>原始指标（可展开）</summary><pre>{esc(json.dumps(metrics,ensure_ascii=False,indent=2))}</pre></details><p>指标借鉴社会福祉与社会网络分析的维度，仅为游戏代理量，并非OECD官方评分。幸福不平等使用Gini；支持网络密度的分母为8×7，不把敌对边算作支持。原真性低不等同道德失败，幸福上升也不抵消个体损失。</p></html>'''
    out = Path(directory)
    out.mkdir(parents=True, exist_ok=True)
    (out/'小镇因果报纸.html').write_text(body, encoding='utf-8')
    (out/'小镇因果报纸.json').write_text(json.dumps({'paper':paper,'metrics':metrics,'residents':residents,'world_history':game.s['world_history']}, ensure_ascii=False, indent=2), encoding='utf-8')
    print('\n【小镇因果报纸】' + paper['headline'])
    print(paper['lead'])
    for x in paper['sections']: print('\n' + x)
    readable = '# ' + TITLE + '\n\n' + paper['headline'] + '\n\n' + paper['lead'] + '\n\n' + '\n\n'.join(paper['sections'])
    for title, text in analysis.items():
        readable += '\n\n## ' + title + '\n\n' + text
        print('\n【' + title + '】\n' + text)
    (out/'小镇因果报纸.md').write_text(readable, encoding='utf-8')
    print('\n图文报纸：' + str((out/'小镇因果报纸.html').resolve()))
    return out/'小镇因果报纸.html'


def main(argv=None):
    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument('--demo', action='store_true', help='离线试玩')
    parser.add_argument('--auto', action='store_true', help='自动试玩，须配合 --demo')
    parser.add_argument('--load', metavar='PATH')
    parser.add_argument('--save', default=SAVE)
    parser.add_argument('--output', default='neomory_output')
    args = parser.parse_args(argv)
    if args.auto and not args.demo: parser.error('--auto仅用于--demo')
    load_env()
    try:
        system = AgentSystem(demo=True) if args.demo else AgentSystem(client=Client())
        if not args.demo:
            from check_api import probe
            print('正在检查模型连接（不会显示密钥）……')
            if probe(system.client) != {'ok': 'yes'}:
                raise APIError('模型连通性响应不符合预期。')
            print('模型连接成功，游戏将自动调用真实居民与导演 Agent。')
        game = Game.load(args.load) if args.load else Game()
        game.enable_town()
    except (APIError, ValueError, OSError) as exc:
        print('启动失败：', exc)
        print('无需API试玩：python neomory_five.py --demo；真实模式请设置 NEOMORY_API_BASE / NEOMORY_MODEL / NEOMORY_API_KEY。')
        return 1
    print(TITLE)
    print('【离线试玩】' if args.demo else '【在线 Agent】')
    if args.auto:
        return autoplay(game, system, args)
    print(HELP)
    show(game, '队列')
    while True:
        try:
            place = TOWN_LOCATIONS[game.s['town']['player_location']]
            line = input(f"\nD{game.s['day']} {phase_label(game)} · {place} · {game.s['cash']}G> ").strip()
            if not line: continue
            parts = shlex.split(line, posix=True)
            cmd, values = parts[0], parts[1:]
            if show(game, cmd): continue
            if cmd == '退出':
                game.save(args.save); print('已保存。'); return 0
            if cmd == '保存': game.save(values[0] if values else args.save); print('已保存。'); continue
            if cmd == '读档':
                loaded = Game.load(values[0] if values else args.save)
                loaded.enable_town()
                game = loaded
                print('已读档。')
                continue
            request_ids = {item['id'] for item in game.s['town']['commissions']}
            if cmd in ('收购','出售','换新','编辑'):
                game = trade(game, system, cmd, values)
            elif cmd == '前往':
                print_movement(game.move_player(' '.join(values)))
            elif cmd == '消息':
                show_messages(game)
            elif cmd == '查看记忆':
                if len(values) != 1:
                    raise ValueError('用法为 查看记忆 槽位或ID。')
                show_memory(game, values[0])
            elif cmd == '接待':
                visitor = game.receive(' '.join(values) or None)
                print('正在接待：' + visitor['name'])
            elif cmd == '送客':
                print('已送客：' + game.leave())
            elif cmd in ('结束白天','继续'):
                game = town_advance(game, system, close=cmd == '结束白天')
            elif cmd == '窥探未来':
                peek_future(game, system)
            elif cmd in ('剧透','模糊'):
                share_forecast(game, cmd, ' '.join(values))
            elif cmd == '报纸': export_newspaper(game, system, args.output)
            elif cmd == '对话':
                if len(values) < 2:
                    raise ValueError('用法为 对话 居民 你想说的话。')
                print(values[0] + '：' + town_chat(game, system, values[0], ' '.join(values[1:])))
            else:
                player_text = ' '.join(values) if cmd == '说' else line
                current = game.current()
                if not current:
                    raise ValueError('可以输入 对话 居民 内容，或在店内使用 接待。')
                print(current['name'] + '：' + town_chat(game, system, current['name'], player_text))
            game.save(args.save)
            notices = [item for item in game.s['town']['commissions']
                       if item['id'] not in request_ids and not item['read']]
            if notices and game.s['town']['player_location'] != 'memory_shop':
                print('【消息】' + '、'.join(item['agent_name'] for item in notices) + '发来委托。')
        except (EOFError, KeyboardInterrupt):
            game.save(args.save); print('\n已保存，告辞。'); return 0
        except (ValueError, APIError, OSError, IndexError, KeyError) as exc:
            print('操作未完成：', exc)
            print('可修正输入重试；模型失败不会自动换成离线模式。')


def autoplay(game, system, args):
    while game.s['phase'] != 'ENDING':
        if game.s['phase'] == 'DAY_SHOP':
            print_movement(game.move_player('记忆商店'))
            if not game.current() and any(item['status'] == '待处理' for item in game.s['town']['commissions']):
                game.receive()
            resident = game.current()
            if resident:
                name = resident['name']
                print(f"\n第{game.s['day']}天 · {name}：" + town_chat(game, system, name, '你今天想改变什么？'))
                anchor = resident['memory_slots'][1]
                if game.s['day'] == 1 and name == '小升' and anchor and anchor['id'] == 'm0002':
                    if name not in game.s['fate_revealed']:
                        peek_future(game, system)
                        share_forecast(game, '剧透', auto=True)
                    game = trade(game, system, '收购', ['2', str(min(20, game.s['cash']))], auto=True)
                else:
                    game = trade(game, system, '编辑', ['1', str(min(20, resident['money'])), '我决定试着和对方把话说清楚'], auto=True)
                game.leave()
            print_movement(game.move_player('咖啡馆'))
            while game.s['town']['scene_count']['DAY'] < 2:
                game = town_advance(game, system)
            show_messages(game)
            game = town_advance(game, system, close=True)
        else:
            game = town_advance(game, system)
        game.save(args.save)
    export_newspaper(game, system, args.output)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
