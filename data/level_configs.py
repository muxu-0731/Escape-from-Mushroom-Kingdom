# -*- coding: utf-8 -*-
"""
多关卡数据驱动配置模块（1-1、1-2、1-3）。
注意：本模块严禁导入 data.setup，仅依赖 constants，以便独立单元测试与可达性校验。
"""

from . import constants as c


STAGE_ORDER = ("1-1", "1-2", "1-3")
GROUND_Y = c.GROUND_HEIGHT  # 538


def _stair_up(start_x, base_y, count, step_w=43, step_h=43):
    """生成向右逐级升高的台阶碰撞体列表。"""
    rects = []
    for i in range(count):
        h = (i + 1) * step_h
        rects.append((start_x + i * step_w, base_y - h, step_w, h + 12))
    return rects


def _stair_down(start_x, base_y, count, step_w=43, step_h=43):
    """生成向右逐级降低的台阶碰撞体列表。"""
    rects = []
    for i in range(count):
        h = (count - i) * step_h
        rects.append((start_x + i * step_w, base_y - h, step_w, h + 12))
    return rects


LEVEL_1_1 = {
    "id": "1-1",
    "theme": "overworld",
    "width": 9087,
    "height": c.SCREEN_HEIGHT,
    "time_limit": 401,
    "mario_start_x": 110,
    "mario_start_bottom": GROUND_Y,
    "flag_x": 8505,
    "flag_cp_x": 8504,
    "castle_x": 8775,
    "castle_flag_x": 8745,
    "use_image_bg": "level_1",
    "ceiling_segments": [],
    "ground": [
        (0, GROUND_Y, 2953, 60),
        (3048, GROUND_Y, 635, 60),
        (3819, GROUND_Y, 2735, 60),
        (6647, GROUND_Y, 2300, 60),
    ],
    "pipes": [
        (1202, 452, 83, 82),
        (1631, 409, 83, 140),
        (1973, 366, 83, 170),
        (2445, 366, 83, 170),
        (6989, 452, 83, 82),
        (7675, 452, 83, 82),
    ],
    "steps": [
        (5745, 495, 40, 44), (5788, 452, 40, 44), (5831, 409, 40, 44), (5874, 366, 40, 176),
        (6001, 366, 40, 176), (6044, 408, 40, 40), (6087, 452, 40, 40), (6130, 495, 40, 40),
        (6345, 495, 40, 40), (6388, 452, 40, 40), (6431, 409, 40, 40), (6474, 366, 40, 40),
        (6517, 366, 40, 176),
        (6644, 366, 40, 176), (6687, 408, 40, 40), (6728, 452, 40, 40), (6771, 495, 40, 40),
        (7760, 495, 40, 40), (7803, 452, 40, 40), (7845, 409, 40, 40), (7888, 366, 40, 40),
        (7931, 323, 40, 40), (7974, 280, 40, 40), (8017, 237, 40, 40), (8060, 194, 40, 40),
        (8103, 194, 40, 360),
        (8488, 495, 40, 40),
    ],
    "bricks": [
        (858, 365, None), (944, 365, None), (1030, 365, None),
        (3299, 365, None), (3385, 365, None),
        (3430, 193, None), (3473, 193, None), (3516, 193, None), (3559, 193, None),
        (3602, 193, None), (3645, 193, None), (3688, 193, None), (3731, 193, None),
        (3901, 193, None), (3944, 193, None), (3987, 193, None),
        (4030, 365, c.SIXCOINS),
        (4287, 365, None), (4330, 365, c.STAR),
        (5058, 365, None),
        (5187, 193, None), (5230, 193, None), (5273, 193, None),
        (5488, 193, None), (5574, 193, None), (5617, 193, None),
        (5531, 365, None), (5574, 365, None),
        (7202, 365, None), (7245, 365, None), (7331, 365, None),
    ],
    "coin_boxes": [
        (685, 365, c.COIN), (901, 365, c.MUSHROOM), (987, 365, c.COIN), (943, 193, c.COIN),
        (3342, 365, c.MUSHROOM), (4030, 193, c.COIN), (4544, 365, c.COIN), (4672, 365, c.COIN),
        (4672, 193, c.MUSHROOM), (4800, 365, c.COIN), (5531, 193, c.COIN), (7288, 365, c.COIN),
        # 显式火焰花宝箱：小马里奥顶出后直接拾取变身火焰形态，应对后半段尖刺龟与食人花
        (2160, 365, c.FIREFLOWER),
    ],
    # 食人花仅挂载在非撤离水管索引上（摸金撤离点固定为第 3/5 根水管，即索引 2 与 4）
    "piranha_plants": [3, 5],
    "moving_platforms": [],
    "enemies": [
        (510, [(c.GOOMBA, GROUND_Y)]),
        (1400, [(c.GOOMBA, GROUND_Y)]),
        (1740, [(c.GOOMBA, GROUND_Y), (c.GOOMBA, GROUND_Y)]),
        (3080, [(c.GOOMBA, 193), (c.GOOMBA, 193)]),
        (3750, [(c.GOOMBA, GROUND_Y), (c.HOPPING_KOOPA, GROUND_Y)]),
        (4150, [(c.KOOPA, GROUND_Y), (c.SPINY, GROUND_Y)]),
        (4470, [(c.GOOMBA, GROUND_Y), (c.GOOMBA, GROUND_Y)]),
        (4950, [(c.HOPPING_KOOPA, GROUND_Y), (c.GOOMBA, GROUND_Y)]),
        (5100, [(c.SPINY, GROUND_Y), (c.GOOMBA, GROUND_Y)]),
        (6800, [(c.HOPPING_KOOPA, GROUND_Y), (c.GOOMBA, GROUND_Y)]),
    ],
    "extra_checkpoints": [
        (2740, "secret_mushroom", 360, 40, 12),
    ],
}


# 1-2：地下洞穴主题（总宽 6400px）
# 所有深坑宽度 <= 140px，相邻台阶/平台高差 <= 129px，顶部洞穴岩顶留足净空避免卡头。
LEVEL_1_2 = {
    "id": "1-2",
    "theme": "underground",
    "width": 6400,
    "height": c.SCREEN_HEIGHT,
    "time_limit": 380,
    "mario_start_x": 110,
    "mario_start_bottom": GROUND_Y,
    "flag_x": 5850,
    "flag_cp_x": 5849,
    "castle_x": 6120,
    "castle_flag_x": 6090,
    "use_image_bg": None,
    # 洞穴顶部连续石砖天花板（仅装饰于 0..5600，留足高度到 y=64，不挡高台跳跃）
    "ceiling_segments": [
        (0, 0, 5600, 64),
    ],
    "ground": [
        (0, GROUND_Y, 1760, 62),
        (1890, GROUND_Y, 880, 62),     # 坑宽 130
        (2910, GROUND_Y, 720, 62),     # 坑宽 140
        (3760, GROUND_Y, 1260, 62),    # 坑宽 130
        (5140, GROUND_Y, 1260, 62),    # 坑宽 120
    ],
    "pipes": [
        (920, 452, 83, 86),
        (1460, 409, 83, 129),
        (2150, 396, 83, 142),          # 第 3 根水管（摸金提前撤离点）
        (3380, 420, 83, 118),
        (4300, 409, 83, 129),          # 第 5 根水管（摸金深度撤离点）
        (4760, 452, 83, 86),
    ],
    "steps": (
        # 地下入口与中段错落石台 + 双层分岔暗道岩层（上层藏高价值宝箱/火焰花）
        [(620, 495, 86, 48), (748, 452, 86, 91)]
        + [(1040, 235, 320, 26), (1440, 195, 220, 26)]   # 前段上层暗道夹层
        + _stair_up(2520, GROUND_Y, 3)
        + [(2920, 240, 360, 26), (3360, 200, 220, 26)]   # 中段上层藏宝连廊
        + _stair_up(3860, GROUND_Y, 2)
        + _stair_down(4000, GROUND_Y, 2)
        + [(4420, 235, 280, 26)]                         # 后段上层补给石廊
        + _stair_up(5340, GROUND_Y, 6)
        + [(5833, 495, 43, 48)]
    ),
    "bricks": [
        # 入口探索砖组
        (380, 365, None), (423, 365, None), (466, 365, None), (552, 365, c.SIXCOINS),
        # 问号密室上层连廊
        (1080, 365, None), (1123, 365, None), (1166, 365, None), (1209, 365, None),
        (1123, 145, None), (1166, 145, None), (1209, 145, c.STAR),
        # 第一段深坑上方空中平台砖
        (1775, 410, None), (1818, 410, None),
        # 中段洞穴双层藏宝砖
        (2960, 365, None), (3003, 365, None), (3089, 365, None),
        (3003, 145, None), (3046, 145, c.SIXCOINS), (3089, 145, None),
        # 后段伏击区高空补给砖
        (3640, 410, None), (3683, 410, None),
        (4480, 365, None), (4523, 365, c.SIXCOINS), (4566, 365, None),
        (4980, 365, None), (5023, 365, None),
    ],
    "coin_boxes": [
        (337, 365, c.MUSHROOM),
        (509, 365, c.COIN),
        (1080, 145, c.FIREFLOWER),       # 上层暗道显式火焰花
        (1520, 115, c.COIN),
        (2020, 365, c.COIN),
        (2320, 365, c.FIREFLOWER),       # 中段显式火焰花
        (3046, 365, c.COIN),
        (3175, 145, c.COIN),
        (3440, 115, c.MUSHROOM),
        (3940, 260, c.MUSHROOM),
        (4160, 365, c.COIN),
        (4520, 145, c.COIN),
        (4609, 365, c.COIN),
    ],
    # 非撤离水管索引 0, 1, 3, 5 布置食人花（严格避开 2 与 4 撤离水管）
    "piranha_plants": [0, 1, 3, 5],
    # 短距垂直升降平台，衔接地下双层路线
    "moving_platforms": [
        {"x": 865, "y": 280, "width": 84, "height": 18, "axis": "y", "travel": 135, "speed": 1.3},
        {"x": 2790, "y": 275, "width": 84, "height": 18, "axis": "y", "travel": 140, "speed": 1.4},
    ],
    "enemies": [
        (320, [(c.GOOMBA, GROUND_Y), (c.GOOMBA, GROUND_Y)]),
        (780, [(c.KOOPA, GROUND_Y), (c.SPINY, GROUND_Y)]),
        (1180, [(c.GOOMBA, GROUND_Y), (c.SPINY, GROUND_Y)]),
        (1650, [(c.GOOMBA, GROUND_Y), (c.HOPPING_KOOPA, GROUND_Y)]),
        (2100, [(c.KOOPA, GROUND_Y), (c.GOOMBA, GROUND_Y)]),
        (2680, [(c.SPINY, GROUND_Y), (c.GOOMBA, GROUND_Y)]),
        (3120, [(c.HOPPING_KOOPA, GROUND_Y), (c.SPINY, 240)]),
        (3560, [(c.GOOMBA, GROUND_Y), (c.SPINY, GROUND_Y), (c.KOOPA, GROUND_Y)]),
        (4220, [(c.HOPPING_KOOPA, GROUND_Y), (c.GOOMBA, GROUND_Y)]),
        (4680, [(c.SPINY, GROUND_Y), (c.GOOMBA, GROUND_Y)]),
    ],
    "extra_checkpoints": [],
}


# 1-3：黄昏高空栈桥主题（总宽 6800px）
# 多段悬空栈桥 + 跳台深坑，所有坑宽 <= 160px，相邻栈桥落差 <= 105px，突出跳跃节奏与精英怪伏击。
LEVEL_1_3 = {
    "id": "1-3",
    "theme": "sunset",
    "width": 6800,
    "height": c.SCREEN_HEIGHT,
    "time_limit": 360,
    "mario_start_x": 110,
    "mario_start_bottom": GROUND_Y,
    "flag_x": 6250,
    "flag_cp_x": 6249,
    "castle_x": 6520,
    "castle_flag_x": 6490,
    "use_image_bg": None,
    "ceiling_segments": [],
    "ground": [
        # 起点栈桥
        (0, GROUND_Y, 1020, 62),
        # 连续高低错落的黄昏高空栈桥（每段坑宽 120~155px，相邻高度差 <= 96px）
        (1145, 495, 580, 30),         # 坑宽 125，上升 43
        (1865, 430, 660, 30),         # 坑宽 140，上升 65
        (2675, 495, 580, 30),         # 坑宽 150，下降 65
        (3385, 410, 680, 30),         # 坑宽 130，上升 85
        (4220, 480, 640, 30),         # 坑宽 155，下降 70
        (5000, GROUND_Y, 540, 62),    # 坑宽 140，下降 58
        (5670, GROUND_Y, 1130, 62),   # 坑宽 130，平齐终点地面
    ],
    "pipes": [
        (760, 452, 83, 86),
        (1480, 409, 83, 86),
        (2250, 344, 83, 86),          # 第 3 根水管（摸金提前撤离点）
        (3010, 409, 83, 86),
        (4560, 394, 83, 86),          # 第 5 根水管（摸金深度撤离点）
        (5360, 452, 83, 86),
    ],
    "steps": (
        [(1310, 452, 43, 45), (1353, 409, 43, 88)]
        + [(2020, 387, 43, 45), (2063, 344, 43, 88)]
        + [(1620, 305, 160, 24)]                    # 前段浮空岛屿
        + [(3180, 315, 150, 24)]                    # 中段浮空跳台
        + [(3540, 367, 43, 45), (3583, 324, 43, 88), (3626, 367, 43, 45)]
        + [(4020, 295, 170, 24)]                    # 高空奖励浮岛
        + [(4810, 355, 150, 24)]                    # 后段高空跳台
        + _stair_up(5750, GROUND_Y, 7)
        + [(6233, 495, 43, 48)]
    ),
    "bricks": [
        (420, 365, None), (463, 365, None), (549, 365, None),
        # 高空栈桥奖励砖群
        (1240, 325, None), (1283, 325, c.SIXCOINS), (1326, 325, None),
        (1960, 260, None), (2003, 260, None), (2046, 260, c.STAR), (2089, 260, None),
        (2780, 325, None), (2823, 325, None), (2866, 325, None),
        (3490, 240, None), (3533, 240, c.SIXCOINS), (3576, 240, None), (3619, 240, None),
        (4050, 195, None), (4093, 195, c.SIXCOINS), (4136, 195, None),
        (4310, 310, None), (4353, 310, None), (4439, 310, None),
        (5120, 365, None), (5163, 365, None), (5206, 365, None),
    ],
    "coin_boxes": [
        (377, 365, c.FIREFLOWER),        # 开局显式火焰花，方便高空狙击跳跃红乌龟与尖刺龟
        (506, 365, c.COIN),
        (1580, 325, c.COIN),
        (1680, 200, c.COIN),
        (2132, 260, c.MUSHROOM),
        (2823, 180, c.COIN),
        (3235, 210, c.COIN),
        (3750, 240, c.FIREFLOWER),
        (3860, 240, c.COIN),
        (4093, 195, c.COIN),
        (4396, 310, c.COIN),
        (4720, 310, c.COIN),
        (4865, 250, c.STAR),
        (5249, 365, c.MUSHROOM),
    ],
    # 食人花仅放非撤离水管（避开索引 2 与 4）
    "piranha_plants": [1, 3],
    # 3 段水平/垂直移动平台，打造立体空中跑酷
    "moving_platforms": [
        {"x": 1730, "y": 385, "width": 88, "height": 18, "axis": "x", "travel": 115, "speed": 1.6},
        {"x": 2545, "y": 360, "width": 88, "height": 18, "axis": "y", "travel": 115, "speed": 1.5},
        {"x": 4050, "y": 430, "width": 94, "height": 18, "axis": "x", "travel": 135, "speed": 1.9},
    ],
    "enemies": [
        (300, [(c.GOOMBA, GROUND_Y)]),
        (920, [(c.HOPPING_KOOPA, 495), (c.SPINY, 495)]),
        (1550, [(c.SPINY, 430), (c.HOPPING_KOOPA, 430)]),
        (2180, [(c.KOOPA, 495), (c.SPINY, 495)]),
        (2940, [(c.HOPPING_KOOPA, 410), (c.SPINY, 410), (c.GOOMBA, 410)]),
        (3680, [(c.SPINY, 480), (c.HOPPING_KOOPA, 480)]),
        (4380, [(c.HOPPING_KOOPA, 480), (c.SPINY, 480)]),
        (4920, [(c.GOOMBA, GROUND_Y), (c.HOPPING_KOOPA, GROUND_Y)]),
        (5420, [(c.SPINY, GROUND_Y)]),
    ],
    "extra_checkpoints": [],
}


LEVEL_CONFIGS = {
    "1-1": LEVEL_1_1,
    "1-2": LEVEL_1_2,
    "1-3": LEVEL_1_3,
}


def get_level_config(level_id):
    """按关卡编号返回配置字典；未知编号安全回退至 1-1。"""
    return LEVEL_CONFIGS.get(str(level_id), LEVEL_1_1)


def get_next_level(level_id):
    """返回下一关编号（1-1 -> 1-2 -> 1-3 -> None）。"""
    lid = str(level_id)
    if lid in STAGE_ORDER:
        idx = STAGE_ORDER.index(lid)
        if idx + 1 < len(STAGE_ORDER):
            return STAGE_ORDER[idx + 1]
    return None
