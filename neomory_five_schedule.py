"""Scene clock shared by director, engine and episodic memory."""
DAY_LOCATIONS = ('公园','铁匠铺','木匠铺','广场','钟表修理间','社区房间','苗圃','咖啡店','纽来的咖啡馆')
NIGHT_LOCATIONS = ('露露的深夜酒吧','酒吧')
LOCATIONS = DAY_LOCATIONS + NIGHT_LOCATIONS

TOWN_LOCATIONS = {
    'bar': '酒吧',
    'cafe': '咖啡馆',
    'community': '社区',
    'clock_shop': '钟表修理间',
    'nursery': '苗圃',
    'smithy': '铁匠铺',
    'carpentry': '木匠铺',
    'memory_shop': '记忆商店',
}
_LOCATION_IDS = {name: key for key, name in TOWN_LOCATIONS.items()}
_LOCATION_IDS.update({
    '露露的深夜酒吧': 'bar',
    '纽来的咖啡馆': 'cafe',
    '咖啡店': 'cafe',
    '社区房间': 'community',
})


def location_id(value):
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value if value in TOWN_LOCATIONS else _LOCATION_IDS.get(value)


def period(scene):
    return scene.get('time_of_day', 'NIGHT' if scene.get('location') in NIGHT_LOCATIONS else 'DAY')


def valid_scene_time(scene):
    clock = period(scene)
    return (clock == 'DAY' and scene.get('location') in DAY_LOCATIONS
            or clock == 'NIGHT' and scene.get('location') in NIGHT_LOCATIONS)


def ordered(scenes):
    return sorted(scenes, key=lambda scene: period(scene) != 'DAY')
