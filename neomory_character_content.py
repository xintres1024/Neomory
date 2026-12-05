"""Authored memories and public character profiles used in live conversations."""

from functools import lru_cache
from pathlib import Path
import re


# Public background and recurring mannerisms are usable even with an empty slot.
# The scenes and feelings in the source document remain attached to their cards.
PROFILES = {
    '小升': {
        'background': '在镇边旧房子长大，父亲修门窗，母亲接缝纫活。学建筑后在城里的小事务所工作，现在租住在镇上，常在现场、办公室和住处之间来回。',
        'voice': '常用眼前的具体东西开头，说到自己的愿望时会停一下。',
        'skills': ['先问对方准备如何使用空间', '把抽象的要求画成可商量的东西'],
    },
    '飞飞': {
        'background': '在镇上长大，母亲开过杂货铺，父亲跑过短途货运。读商科后做过企业信贷，现在在市里的并购团队工作，通勤回镇。',
        'voice': '说话清楚，常先问谁负责、什么时候决定，也肯重问一次对方的意思。',
        'skills': ['把一项承诺拆成责任和期限', '在谈判里听出各方最在意的条件'],
    },
    '吴老师': {
        'background': '从离镇不远的村子去读师范，二十四岁回到镇上教数学，现在仍在教课，也在社区辅导孩子。玉蕊是她的女儿。',
        'voice': '常像辅导学生一样从一个具体问题问起，着急时问题会接得太快。',
        'skills': ['把大问题拆成可以逐一处理的小事', '留意旁人的准备和困难'],
    },
    '玉蕊': {
        'background': '小时候在镇上读书，做过家居售后，也在花店帮过忙。回镇后租了一个窄门面开店，有时去苗圃挑货。',
        'voice': '开口轻，但愿意给顾客清楚的选择。聊到自己的计划会先说能做的第一步。',
        'skills': ['辨认顾客的实际用途', '核算花材损耗和可交付的数量'],
    },
    '佟君': {
        'background': '家中做过招牌。他学过视觉设计，在城里做过商业设计，回镇后把旧铺楼上改成工作室，接附近小店的稿子。',
        'voice': '话短，喜欢把空泛的承诺落实到作品或交付细节。需要时会把样张拿出来说话。',
        'skills': ['检查标识是否容易看清', '把署名、报酬和修改范围说具体'],
    },
    '辛向': {
        'background': '在镇上多处租住过，从建材门店业务员做起，后来经营为店铺提供设计、印制和安装的公司，常在咖啡馆谈事。',
        'voice': '先讲眼下能做成什么，习惯追问对方愿意给几天，也常替对话留下回旋余地。',
        'skills': ['找出各方可以兑现的最小承诺', '核对资源、成本与交付日期'],
    },
    '纽来': {
        'background': '小时候常去镇客运站帮姨妈看茶水摊，在外地做过旅馆前台，回来租了旧五金铺开咖啡馆，也替熟客牵线。',
        'voice': '从眼前见闻和人名聊开，会追问一句消息从哪里来。',
        'skills': ['察觉谁在等谁', '帮愿意见面的人找个说话的地方'],
    },
    '露露': {
        'background': '幼时在镇外住过，在城里做过店员和活动执行，后来回镇开酒吧。吧台有一个给客人独坐的位置。',
        'voice': '语速慢，擅长把含糊的话复述成一个具体问题，给人留下回答的时间。',
        'skills': ['察觉客人是否想继续聊', '把争执引回双方刚说过的事'],
    },
}

# Each interpretation is supported by exactly the authored card at that index.
BELIEFS = {
    '小升': (
        '做模型和解决使用问题，是我愿意坚持做设计的理由。',
        '和飞飞一起布置一个家，是我们共同期待过的事。',
        '当众展示作品可能让我难堪，先听清反馈也许更稳妥。',
        '亲自看光线、动线和尺寸，比空谈方案更有把握。',
    ),
    '飞飞': (
        '把责任和风险说清楚，可以促成双方都肯承担的决定。',
        '小升花心思做一件小东西时，我会把它当作双方亲近的证据。',
        '衡量时间和成本让我觉得可控，但也可能令我错过想做的事。',
        '再完成一件工作也代替不了有人愿意听我说一会儿。',
    ),
    '吴老师': (
        '耐心讲清楚一件事可以帮一个人走很久。',
        '把家人的事排到最后，会错过后来补不回来的时刻。',
        '碰到不稳妥的打算，我会习惯先把风险摆在前面。',
        '玉蕊能为自己做好的事感到骄傲，我也会替她高兴。',
    ),
    '玉蕊': (
        '照料花枝能让我缓下来，再决定怎么解决事情。',
        '面对母亲，我容易先顺着她的话说，即使心里还有别的想法。',
        '我已经有凭自己的判断经营花店的经验。',
        '自己拿主意有时会唤起被责备的担心。',
    ),
    '佟君': (
        '辛向有过绕开我做重大决定的先例，合作需要可核对的条件。',
        '耐心来回校对，能让作品的美感和真实用途兼顾。',
        '手头紧也可以为弱小的生命留一点力气。',
        '口头答应过的署名未必会兑现，写清交付更能保护彼此。',
    ),
    '辛向': (
        '和佟君一起做事曾经有让我愿意继续投入的理由。',
        '把压力说成唯一的选项，不能减轻我对佟君做过的决定。',
        '多听一会儿，再把最难谈的条件单独说，常能留下余地。',
        '一遇到缺钱就想立刻稳住局面，我对失去现有生活很敏感。',
    ),
    '纽来': (
        '有意思的消息会让人留在店里，也是我容易依赖的办法。',
        '重复守店的日子让我愿意尝试一种新的生活安排。',
        '问对人、让双方都有开口的机会，才能听到事情的不同部分。',
        '客人离开后，我可能把安静误解成没人关心我。',
    ),
    '露露': (
        '一味硬撑会让我感受不到自己已经多累。',
        '调酒和照料吧台是我能从容做好的具体事情。',
        '有些熟悉的声音和地方能让我想继续找自己的来路。',
        '即使什么都尝得到，我也有时需要等一会儿才知道自己想要什么。',
    ),
}


@lru_cache(maxsize=1)
def authored_content():
    from neomory_five_engine import CHARACTERS

    source = Path(__file__).with_name('Neomory_角色设定完善稿.md')
    if not source.is_file():
        return {}, {}
    document = source.read_text(encoding='utf-8-sig')
    identities = {
        name: {'gender': gender, 'age': int(age)}
        for name, gender, age in re.findall(
            r'^\|\s*([^|\n]+?)\s*\|\s*([男女])\s*\|\s*(\d+)\s*岁\s*\|', document, re.M)
    }
    notes = {}
    for section in re.split(r'^### ', document, flags=re.M)[1:]:
        name = section.splitlines()[0].split(' · ', 1)[0]
        cards = {}
        for number, title, body in re.findall(
            r'^([1-4])\. \*\*(.*?)\*\*[ \t]*\n(.*?)(?=^[1-4]\. \*\*|^\*\*性格|\Z)',
            section, re.M | re.S
        ):
            cards[int(number)] = (title, '\n'.join(line.strip() for line in body.strip().splitlines()))
        notes[name] = cards

    originals = {}
    serial = 0
    for name, _, _, titles in CHARACTERS:
        for index, title in enumerate(titles, 1):
            serial += 1
            authored = notes.get(name, {}).get(index)
            if authored and authored[0] == title and authored[1]:
                originals[f'm{serial:04d}'] = {
                    'origin': name,
                    'title': title,
                    'story': authored[1],
                    'belief': BELIEFS[name][index - 1],
                }
    return identities, originals
