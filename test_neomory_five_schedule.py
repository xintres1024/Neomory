import copy
import unittest
from neomory_five_engine import Game, RuleError
from neomory_five_agents import AgentSystem
from neomory_five_schedule import DAY_LOCATIONS, valid_scene_time, period
from test_neomory_five_agents import valid_plan, MockClient
from neomory_api import APIError


class ScheduleTests(unittest.TestCase):
    def test_each_day_location_and_only_bar_at_night(self):
        for location in DAY_LOCATIONS:
            self.assertTrue(valid_scene_time({'location':location,'time_of_day':'DAY'}))
            self.assertFalse(valid_scene_time({'location':location,'time_of_day':'NIGHT'}))
        self.assertTrue(valid_scene_time({'location':'露露的深夜酒吧','time_of_day':'NIGHT'}))
        self.assertFalse(valid_scene_time({'location':'露露的深夜酒吧','time_of_day':'DAY'}))

    def test_plan_executes_day_before_night_and_saves_clock(self):
        g = Game()
        while g.current(): g.leave()
        g.close_day()
        p = valid_plan()
        p['scenes'][0].update(location='公园',time_of_day='DAY')
        p['scenes'][1].update(time_of_day='NIGHT')
        p['scenes'].reverse()
        g.set_plan(p)
        self.assertEqual(period(g.s['plan']['scenes'][0]), 'DAY')
        logs = AgentSystem(demo=True).night(g, emit=None)
        self.assertEqual(logs[0]['time_of_day'], 'DAY')
        g.complete_night(logs)
        events = [e for e in g.s['world_history'] if e['type'] in ('night','day_event')]
        self.assertEqual([e['type'] for e in events], ['day_event','night'])
        g._validate_state()

    def test_invalid_night_cafe_rejected_by_engine_and_agent(self):
        g = Game(); p = valid_plan()
        p['scenes'][0]['time_of_day'] = 'NIGHT'
        with self.assertRaises(RuleError): g._validate_plan(p)
        with self.assertRaises(APIError): AgentSystem(MockClient([p])).plan(g)

    def test_legacy_plan_without_clock_is_supported(self):
        g = Game(); g._validate_plan(valid_plan())
        self.assertEqual(period(valid_plan()['scenes'][0]), 'DAY')


if __name__ == '__main__': unittest.main()
