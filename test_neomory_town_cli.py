import contextlib
import copy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from neomory_api import APIError, Client
from neomory_five import main, town_advance
from neomory_five_agents import AgentSystem
from neomory_five_engine import Game
from neomory_five_memory import memory_detail, recall


class TownCLITests(unittest.TestCase):
    def test_online_cli_routes_commission_into_a_story_transaction(self):
        calls = []
        outcomes = [
            {'ok': 'yes'},
            {'text': '这张桌子一向留到下午。'},
            {'location_id': 'nursery', 'participants': ['纽来', '玉蕊'],
             'trigger': '苗圃里送来一篮还待贴签的花。',
             'dramatic_goal': '让他们商量是否各留一束。', 'rounds': 1},
            {'text': '店门口那只空瓶还能再放一束。', 'core_memory': {}},
            {'text': '我愿意挑几枝给你。', 'core_memory': {}},
            {'summary': '两人在苗圃谈妥留花的事。',
             'happiness_delta': {'纽来': 1, '玉蕊': 1}, 'relationship_delta': 1,
             'commissions': [{'agent_name': '玉蕊', 'visit_reason': '想留住在苗圃做决定的那一刻',
                              'desired_action': '买记忆'}]},
            {'accept': True, 'text': '我愿意试试这段故事。', 'wants_future': True},
            {'story': '玉蕊在苗圃把每一盆重新排好，给最晚开花的那株单独留了一张标签。'},
        ]

        def transport(request, timeout):
            body = json.loads(request.data)
            system_prompt, user_prompt = [entry['content'] for entry in body['messages']]
            calls.append((request.full_url, system_prompt, user_prompt))
            result = outcomes[len(calls) - 1]
            return json.dumps({'choices': [{'message': {'content': json.dumps(result)}}]}).encode()

        client = Client(transport=transport, max_retries=0, api_base='http://localhost:9000/v1',
                        api_key='integration-test-key', model='fake-model', api_format='openai')
        commands = ['前往 咖啡馆', '对话 纽来 你在等谁？', '继续', '消息', '收购 1 5',
                    '前往 记忆商店', '接待 玉蕊', '编辑 1 15 新的花期', 'y', '查看记忆 1', '退出']
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            save = Path(directory) / 'town.json'
            with patch('neomory_five.Client', return_value=client), patch('builtins.input', side_effect=commands):
                with contextlib.redirect_stdout(out):
                    self.assertEqual(main(['--save', str(save)]), 0)
            game = Game.load(save)

        self.assertEqual(len(calls), len(outcomes))
        self.assertTrue(all(url.endswith('/v1/chat/completions') for url, _, _ in calls))
        self.assertIn('【在线 Agent】', out.getvalue())
        self.assertIn('【消息】玉蕊发来委托', out.getvalue())
        self.assertIn('请到记忆商店接待居民后办理交易', out.getvalue())
        self.assertIn('给最晚开花的那株单独留了一张标签', out.getvalue())
        self.assertEqual(game.current()['name'], '玉蕊')
        self.assertEqual(game.s['town']['player_location'], 'memory_shop')
        self.assertEqual(game.s['town']['scene_count']['DAY'], 1)
        self.assertEqual(game.current()['memory_slots'][0]['text'], '新的花期')
        self.assertIn('标签', memory_detail(game.s, game.current()['memory_slots'][0])['story'])
        self.assertTrue(any(record.get('dialogue') for record in recall(game.s, '纽来')))
        self.assertEqual(recall(game.s, '露露'), [])

    def test_scene_api_failure_preserves_map_and_retries(self):
        game = Game()
        game.enable_town()
        system = AgentSystem(demo=True)
        before = copy.deepcopy(game.s)
        with patch.object(system, 'town_play', side_effect=APIError('unavailable')):
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(APIError):
                town_advance(game, system)
        self.assertEqual(game.s, before)
        with contextlib.redirect_stdout(io.StringIO()):
            played = town_advance(game, system)
        self.assertEqual(played.s['town']['scene_count']['DAY'], 1)
        self.assertIsNot(played, game)
        self.assertEqual(game.s, before)

    def test_loading_legacy_scene_plan_preserves_next_day_visitors(self):
        game = Game()
        system = AgentSystem(demo=True)
        while game.current():
            game.leave()
        game.close_day()
        game.set_plan(system.plan(game))
        next_visitors = [item['agent_name'] for item in game.s['plan']['tomorrow_shop_queue']]
        with tempfile.TemporaryDirectory() as directory:
            save = Path(directory) / 'legacy.json'
            game.save(save)
            loaded = Game.load(save)
            loaded.enable_town()
            with contextlib.redirect_stdout(io.StringIO()):
                resumed = town_advance(loaded, system)
            resumed.save(save)
            restored = Game.load(save)
        self.assertEqual(restored.s['day'], 2)
        self.assertEqual(restored.current()['name'], next_visitors[0])
        self.assertEqual([item['agent_name'] for item in restored.s['town']['commissions']], next_visitors)


if __name__ == '__main__':
    unittest.main()
