"""Scene clock shared by director, engine and episodic memory."""
DAY_LOCATIONS = ('公园','铁匠铺','木匠铺','广场','钟表修理间','社区房间','苗圃','咖啡店','纽来的咖啡馆')
NIGHT_LOCATIONS = ('露露的深夜酒吧','酒吧')
LOCATIONS = DAY_LOCATIONS + NIGHT_LOCATIONS


def period(scene):
    return scene.get('time_of_day', 'NIGHT' if scene.get('location') in NIGHT_LOCATIONS else 'DAY')


def valid_scene_time(scene):
    clock = period(scene)
    return (clock == 'DAY' and scene.get('location') in DAY_LOCATIONS
            or clock == 'NIGHT' and scene.get('location') in NIGHT_LOCATIONS)


def ordered(scenes):
    return sorted(scenes, key=lambda scene: period(scene) != 'DAY')
