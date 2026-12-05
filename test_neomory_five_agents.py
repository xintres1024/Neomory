"""Mock-only tests: no network or credentials required."""
import copy
import json
import unittest
from types import SimpleNamespace

from neomory_api import APIError
from neomory_five_agents import AgentSystem


class MockClient:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def generate(self, system, user, required_keys):
        self.calls.append((system, json.loads(user), required_keys))
        answer = self.replies.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return copy.deepcopy(answer)


def game():
    names = ["小升", "飞飞", "吴老师", "玉蕊", "佟君", "辛向", "纽来", "露露"]
    residents = {}
    for name in names:
        residents[name] = {"name": name, "job": "店员", "money": 100,
            "memory_slots": [{"id": name + str(i), "text": name + "当前记忆" + str(i),
                              "origin": name, "kind": "native"} for i in range(4)],
            "originality": 100, "fate_belief": "相信", "present_vitality": 80,
            "happiness": 50, "short_term_logs": ["不可泄漏的删除前日志"]}
    s = {"day": 1, "phase": "DAY_SHOP", "cash": 100, "residents": residents,
         "inventory": [], "queue": [], "queue_index": 0, "today_transactions": [],
         "world_history": ["导演秘密"], "plan": None, "night_cursor": 0}
    return SimpleNamespace(s=s, current=lambda: residents["小升"], metrics=lambda: {"happiness": 50})


def valid_plan():
    return {"tonight_world_event": "临时灯亮了", "scenes": [
        {"location": "纽来的咖啡馆", "participants": ["小升", "飞飞"],
         "hidden_trigger": "桌上有一杯温水", "dramatic_goal": "让当下相遇"},
        {"location": "露露的深夜酒吧", "participants": ["吴老师", "玉蕊"],
         "hidden_trigger": "窗外有风声", "dramatic_goal": "各自选择"}],
        "tomorrow_shop_queue": [{"agent_name": "小升", "visit_reason": "想谈现在", "desired_action": "卖记忆"},
                                {"agent_name": "飞飞", "visit_reason": "想了解未来", "desired_action": "问未来"}]}


class AgentTests(unittest.TestCase):
    def test_all_residents_know_they_are_visiting_players_shop(self):
        g = game()
        for name, resident in g.s['residents'].items():
            with self.subTest(name=name):
                g.current = lambda r=resident: r
                g.s['queue'] = [{'agent_name':name, 'visit_reason':'想处理最近的焦虑', 'desired_action':'问未来'}]
                client = MockClient([{'text':'你好店主'}, {'accept':True,'text':'请为我解释','wants_future':True}])
                agents = AgentSystem(client)
                agents.talk(g, '你好')
                agents.consent(g, {'action':'问未来'})
                for prompt, payload, _ in client.calls:
                    self.assertEqual(payload['shop_context']['resident_role'], '来访顾客')
                    self.assertEqual(payload['shop_context']['player_role'], '这家记忆与占卜店的店主')
                    self.assertEqual(payload['shop_context']['visit_reason'], '想处理最近的焦虑')
                    self.assertIn('不能把玩家当作来你店里购物的顾客', prompt)
                    self.assertIn('旧对话若误认场景', prompt)


    def test_resident_context_isolated(self):
        g = game()
        g.s["residents"]["小升"]["memory_slots"][0] = None
        g.s["residents"]["小升"]["bio"] = "删除的旧原始记忆"
        g.s["residents"]["小升"]["relation"] = "飞飞曾经读过删除的旧原始记忆"
        g.s["today_transactions"] = [{"agent_name": "小升", "before": "删除的旧原始记忆"}]
        client = MockClient([{"text": "你好"}, {"accept": True, "text": "愿意", "wants_future": False}])
        agents = AgentSystem(client)
        agents.talk(g, "现在好吗")
        agents.consent(g, {"action": "买记忆", "text": "本次待买记忆"})
        for _, context, _ in client.calls:
            serialized = json.dumps(context, ensure_ascii=False)
            self.assertNotIn("飞飞当前记忆", serialized)
            self.assertNotIn("删除的旧原始记忆", serialized)
            self.assertNotIn("删除前日志", serialized)
            self.assertNotIn("导演秘密", serialized)
            self.assertIsNone(context["self"]["memory_slots"][0])
        self.assertFalse(client.calls[1][1]["self"].get("wants_future", False))

    def test_talk_recent_conversation_filter(self):
        g = game()
        g.s["shop_dialogue"] = [{"day": 1, "agent_name": "飞飞", "player": "其他人私事", "text": "秘密"},
                                  {"day": 0, "agent_name": "小升", "player": "昨天", "text": "旧话"},
                                  {"day": 1, "agent_name": "小升", "player": "你好", "text": "早"}]
        client = MockClient([{"text": "继续"}])
        AgentSystem(client).talk(g, "接着说")
        self.assertEqual(client.calls[0][1]["conversation"], [{"player": "你好", "text": "早"}])

    def test_no_mutation_and_forecast_enforced(self):
        g = game()
        g.s["forecasts"] = [{"day": 1, "agent_name": "吴老师", "partner": "玉蕊",
                            "prediction": "今晚两人会看见纸船", "trigger": "窗边放着一艘纸船"}]
        before = copy.deepcopy(g.s)
        client = MockClient([valid_plan()])
        out = AgentSystem(client).plan(g)
        self.assertEqual(g.s, before)
        self.assertIn("窗边放着一艘纸船", out["scenes"][0]["hidden_trigger"])
        self.assertEqual(out["scenes"][0]["participants"], ["吴老师", "玉蕊"])
        self.assertEqual(set(out), {"tonight_world_event", "scenes", "tomorrow_shop_queue"})

    def test_three_forecasts_fit_three_scenes(self):
        g = game()
        g.s["forecasts"] = [{"day": 1, "agent_name": a, "partner": b,
                            "prediction": "今晚会见面", "trigger": "桌边放着一张纸"}
                           for a, b in [("小升", "飞飞"), ("吴老师", "玉蕊"), ("佟君", "辛向")]]
        out = AgentSystem(MockClient([valid_plan()])).plan(g)
        self.assertEqual(len(out["scenes"]), 3)
        self.assertTrue(all(len(s["participants"]) == 2 for s in out["scenes"]))

    def test_night_three_rounds_and_separate_summaries(self):
        g = game()
        g.s["plan"] = valid_plan()
        replies = []
        for scene in g.s["plan"]["scenes"]:
            replies.extend({"text": "这是我的选择"} for _ in range(6))
            replies.append({"summary": "彼此听完", "happiness_delta": {n: 1 for n in scene["participants"]}, "relationship_delta": -1})
        client = MockClient(replies)
        before = copy.deepcopy(g.s)
        out = AgentSystem(client).night(g, emit=None)
        self.assertEqual(before, g.s)
        self.assertEqual(len(client.calls), 14)
        for scene in out:
            self.assertEqual([x["speaker"] for x in scene["dialogue"]], scene["participants"] * 3)
        speech = client.calls[:6]
        for index, (_, context, _) in enumerate(speech):
            self.assertEqual(len(context["public_dialogue"]), index)
            own = context["self"]["name"]
            other = "飞飞" if own == "小升" else "小升"
            self.assertNotIn(other + "当前记忆", json.dumps(context, ensure_ascii=False))
            self.assertNotIn("dramatic_goal", context)
        self.assertNotIn("self", client.calls[6][1])

    def test_schema_rejects_nested_invalid(self):
        mutations = [lambda p: p["scenes"][0].update(participants=["不存在", "小升"]),
                     lambda p: p["scenes"][0].update(participants=["小升", "小升"]),
                     lambda p: p["scenes"][0].pop("hidden_trigger"),
                     lambda p: p["scenes"][0].update(location="未知地点"),
                     lambda p: p["tomorrow_shop_queue"][0].update(desired_action="任意"),
                     lambda p: p["tomorrow_shop_queue"].append({"agent_name": "不存在"}),
                     lambda p: p.update(scenes=[None, {}])]
        for mutate in mutations:
            with self.subTest(mutate=mutate):
                p = valid_plan()
                mutate(p)
                with self.assertRaises(APIError):
                    AgentSystem(MockClient([p])).plan(game())

    def test_director_cannot_copy_memories_into_stimulus(self):
        g = game()
        p = valid_plan()
        p["scenes"][0]["hidden_trigger"] = "眼前出现" + g.s["residents"]["飞飞"]["memory_slots"][0]["text"]
        with self.assertRaises(APIError):
            AgentSystem(MockClient([p])).plan(g)

    def test_summary_strict_range_and_coverage(self):
        for delta, relation in [({"小升": 1}, 0), ({"小升": True, "飞飞": 1}, 0),
                                ({"小升": 11, "飞飞": 1}, 0), ({"小升": 1, "飞飞": 1}, -11)]:
            client = MockClient([{"summary": "总结", "happiness_delta": delta, "relationship_delta": relation}])
            with self.assertRaises(APIError):
                AgentSystem(client)._summary(game(), valid_plan()["scenes"][0], [])

    def test_api_error_no_fallback(self):
        with self.assertRaisesRegex(APIError, "故障"):
            AgentSystem(MockClient([APIError("故障")])).talk(game(), "你好")

    def test_forecast_unknown_partner_and_wrong_bool(self):
        with self.assertRaises(APIError):
            AgentSystem(MockClient([{"prediction": "今晚", "trigger": "灯亮", "partner": "不存在"}])).forecast(game())
        with self.assertRaises(APIError):
            AgentSystem(MockClient([{"accept": 1, "text": "答应", "wants_future": True}])).consent(game(), {})

    def test_demo_rotating_queue_forecast_belief_and_visible_stimulus(self):
        g = game()
        agents = AgentSystem(demo=True)
        visitors = set()
        for day in range(1, 6):
            g.s["day"] = day
            g.s["today_transactions"] = [{"agent_name": "小升"}]
            g.s["plan"] = agents.plan(g)
            visitors.update(item["agent_name"] for item in g.s["plan"]["tomorrow_shop_queue"])
        self.assertEqual(visitors, set(g.s["residents"]))
        g.s["residents"]["小升"]["fate_belief"] = "今晚会看见纸船"
        g.s["plan"] = valid_plan()
        lines = []
        out = agents.night(g, emit=lines.append)
        self.assertIn(g.s["plan"]["scenes"][0]["hidden_trigger"], lines[0])
        self.assertIn("今晚会看见纸船", json.dumps(out, ensure_ascii=False))

    def test_demo_five_days_current_slots_and_transaction_pairing(self):
        g = game()
        agents = AgentSystem(demo=True)
        g.s["residents"]["小升"]["memory_slots"][0] = None
        for day in range(1, 6):
            g.s["day"] = day
            g.s["today_transactions"] = [{"agent_name": "小升", "action": "acquire", "before": {"text": "永久删除的秘密"}}]
            before = copy.deepcopy(g.s)
            agents.talk(g, "你好")
            agents.consent(g, {"price": 2})
            forecast = agents.forecast(g)
            self.assertEqual(g.s, before)
            g.s["forecasts"] = [{"day": day, "agent_name": "小升", **forecast}]
            g.s["plan"] = agents.plan(g)
            self.assertTrue(any('小升' in s['participants'] and '飞飞' in s['participants'] and s.get('time_of_day') == 'NIGHT' for s in g.s['plan']['scenes']))
            results = agents.night(g, emit=None)
            self.assertTrue(2 <= len(results) <= 3)
            self.assertNotIn("永久删除的秘密", json.dumps(results, ensure_ascii=False))
            self.assertNotIn("小升当前记忆0", json.dumps(results, ensure_ascii=False))
            self.assertEqual(len(agents.newspaper(g)["sections"]), 2)


if __name__ == "__main__":
    unittest.main()
