"""Evidence-bound ending interpretation: inequality and supportive network density."""
from neomory_five_engine import Game


def interpret(game):
    now = game.metrics()
    initial = Game().metrics()
    residents = list(game.s['residents'].values())
    ordered = sorted(residents, key=lambda r: (r['happiness'], r['name']))
    low, high = ordered[0], ordered[-1]
    gini = now['gini']
    mean = now['happiness_mean']
    welfare = (f"八位居民的平均幸福度由50.0变为{mean:.1f}/100；幸福Gini由0.000变为{gini:.3f}。"
               f"Gini越接近0，幸福分布越均衡，而不是代表大家越幸福。"
               f"当前最低为{low['name']}（{low['happiness']}），最高为{high['name']}（{high['happiness']}），差距{high['happiness']-low['happiness']}点。")
    if mean > 50 and gini > 0:
        welfare += '平均水平上升，但收益没有均匀落到每个人身上；不能用全镇变好掩盖个体处境。'
    elif mean < 50:
        welfare += '平均幸福下降；即便分布均衡，也不应把共同受损解读成理想的平等。'
    elif gini == 0:
        welfare += '居民当前幸福分数相同，但这不等于他们拥有相同身份、选择或生活。'
    edge_count = round(now['directed_density'] * 56)
    before_edges = round(initial['directed_density'] * 56)
    shift = '增加' if edge_count > before_edges else ('减少' if edge_count < before_edges else '保持不变')
    network = (f"有效支持关系由{before_edges}条变为{edge_count}条，有向网络密度由{initial['directed_density']:.1%}变为{now['directed_density']:.1%}，支持边{shift}。"
               f"这里E/(8×7)只统计关系权重≥40的支持边，不把敌意当作社会资本；当前有{now['isolated_count']}位居民没有有效支持边相连。")
    if edge_count < before_edges:
        network += '小镇的支持网络正在收缩：认识彼此不等于仍能依靠彼此。'
    elif edge_count > before_edges:
        network += '小镇形成了更多可依靠的联系，但密度增加不等于每段关系都亲密或平等。'
    else:
        network += '支持边数量未变不表示关系没有变化；既有联系的强弱和幸福分布仍可能改变。'
    transactions = [r for r in game.s['world_history'] if isinstance(r, dict) and r.get('type') == 'transaction']
    nights = [r for r in game.s['world_history'] if isinstance(r, dict) and r.get('type') in ('night','day_event')]
    evidence = []
    from neomory_five_schedule import period
    for scene in nights[-3:]:
        clock = '白天' if period(scene) == 'DAY' else '夜晚'
        evidence.append(f"第{scene['day']}天{clock}，{'、'.join(scene['participants'])}在{scene['location']}：{scene['summary']}")
    conclusion = (f"五天内共记录{len(transactions)}笔交易、{len(nights)}场居民相遇。店铺期末现金{game.s['cash']}G，欠租债务{now['debt']}G；"
                  f"居民平均原真性{now['average_originality']:.1f}，平均当下活力{now['average_vitality']:.1f}。"
                  '经营收入、居民幸福和社会连接不是同一件事。上述指标描述这一局记录到的结果，不能单凭相关变化认定某一笔交易造成全部后果。')
    return {'幸福不平等 · 谁受益，谁被落下': welfare,
            '社会凝聚力 · 谁还能依靠谁': network,
            '小镇事件回看': '\n'.join(evidence) or '没有可引用的小镇事件记录。',
            '终局判断': conclusion}
