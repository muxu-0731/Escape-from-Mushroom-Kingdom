# -*- coding: utf-8 -*-
"""
多关卡背景程序化预渲染器（用于 1-2 地下洞穴与 1-3 黄昏高空栈桥）。
仅在加载关卡时一次性绘制到 offscreen Surface，运行期零额外开销、零素材缺失风险。
严禁导入 data.setup，以便独立测试。
"""

import pygame as pg


def _draw_gradient_vertical(surface, stops):
    """按颜色停靠点 (ratio, (r, g, b)) 绘制整张背景的垂直渐变天空。"""
    w, h = surface.get_size()
    for y in range(h):
        t = y / float(max(1, h - 1))
        for i in range(len(stops) - 1):
            t0, c0 = stops[i]
            t1, c1 = stops[i + 1]
            if t0 <= t <= t1:
                local = (t - t0) / float(max(1e-6, t1 - t0))
                col = (
                    int(c0[0] + (c1[0] - c0[0]) * local),
                    int(c0[1] + (c1[1] - c0[1]) * local),
                    int(c0[2] + (c1[2] - c0[2]) * local),
                )
                pg.draw.line(surface, col, (0, y), (w, y))
                break


def _tile_rect_pattern(surface, rect, base_col, mortar_col, hi_col, tile_w=43, tile_h=30):
    """用清晰的像素砌砖纹理平铺矩形区域（地面/天花板/石柱）。"""
    x0, y0, rw, rh = rect
    pg.draw.rect(surface, base_col, rect)
    row = 0
    y = y0
    while y < y0 + rh:
        bh = min(tile_h, y0 + rh - y)
        offset = (tile_w // 2) if (row % 2 == 1) else 0
        x = x0 - offset
        while x < x0 + rw:
            bx = max(x0, x)
            bw = min(x0 + rw, x + tile_w) - bx
            if bw > 2 and bh > 2:
                pg.draw.line(surface, hi_col, (bx + 1, y + 1), (bx + bw - 2, y + 1), 2)
                pg.draw.rect(surface, mortar_col, (bx, y, bw, bh), 1)
            x += tile_w
        y += tile_h
        row += 1


def _draw_pipe(surface, rect, rim_highlight=None):
    """绘制立体感绿色水管（带管口帽檐、高光与深影边）。"""
    x, y, w, h = rect
    body_dark = (18, 108, 36)
    body_mid = (36, 168, 56)
    body_light = (108, 232, 104)
    outline = (10, 44, 18)

    # 管身
    body = pg.Rect(x + 6, y + 24, max(8, w - 12), max(8, h - 24))
    pg.draw.rect(surface, body_mid, body)
    pg.draw.rect(surface, body_light, (body.x + 8, body.y, 10, body.h))
    pg.draw.rect(surface, body_dark, (body.right - 16, body.y, 16, body.h))
    pg.draw.rect(surface, outline, body, 2)

    # 管口帽檐
    lip = pg.Rect(x, y, w, min(26, h))
    pg.draw.rect(surface, body_mid, lip, border_radius=2)
    pg.draw.rect(surface, body_light, (lip.x + 8, lip.y + 2, 12, lip.h - 4))
    pg.draw.rect(surface, body_dark, (lip.right - 18, lip.y + 2, 16, lip.h - 4))
    if rim_highlight is not None:
        pg.draw.line(surface, rim_highlight, (lip.x + 2, lip.y + 2), (lip.right - 2, lip.y + 2), 2)
    pg.draw.rect(surface, outline, lip, 2, border_radius=2)


def _draw_castle(surface, castle_x, ground_y, stone_col, dark_col, trim_col):
    """在终点处绘制程序化城堡剪影与拱门，与 checkpoint '12' 精确对齐。"""
    base_w = 210
    base_h = 128
    base_left = castle_x - 85
    base_top = ground_y - base_h

    # 主城墙
    _tile_rect_pattern(
        surface,
        (base_left, base_top, base_w, base_h),
        stone_col,
        dark_col,
        trim_col,
        tile_w=30,
        tile_h=22,
    )
    # 垛口
    for i in range(5):
        cx = base_left + i * 44
        pg.draw.rect(surface, stone_col, (cx, base_top - 18, 30, 18))
        pg.draw.rect(surface, dark_col, (cx, base_top - 18, 30, 18), 2)

    # 上层塔楼
    tower_rect = (base_left + 44, base_top - 96, 122, 96)
    _tile_rect_pattern(surface, tower_rect, stone_col, dark_col, trim_col, tile_w=26, tile_h=20)
    for i in range(3):
        cx = base_left + 44 + i * 44
        pg.draw.rect(surface, stone_col, (cx, base_top - 114, 32, 18))
        pg.draw.rect(surface, dark_col, (cx, base_top - 114, 32, 18), 2)

    # 拱门洞口（中心对准 castle_x）
    door_w, door_h = 46, 62
    door_rect = pg.Rect(castle_x - door_w // 2, ground_y - door_h, door_w, door_h)
    pg.draw.rect(surface, (8, 8, 14), door_rect)
    pg.draw.circle(surface, (8, 8, 14), (door_rect.centerx, door_rect.top + 8), door_w // 2)
    # 小窗
    pg.draw.rect(surface, (12, 12, 20), (base_left + 72, base_top - 66, 20, 28), border_radius=4)
    pg.draw.rect(surface, (12, 12, 20), (base_left + 118, base_top - 66, 20, 28), border_radius=4)


def _draw_bridge_platform(surface, rect, world_bottom=600):
    """为 1-3 黄昏高空栈桥绘制木板桥面、横梁与下方支撑柱。"""
    x, y, w, h = rect
    # 两侧垂直木柱（若为悬浮桥则画到屏幕底部作为背景支撑）
    post_col = (74, 42, 32)
    post_hi = (108, 66, 48)
    for px in range(x + 28, x + w - 20, 210):
        pg.draw.rect(surface, post_col, (px, y + h, 14, max(0, world_bottom - (y + h))))
        pg.draw.line(surface, post_hi, (px + 2, y + h), (px + 2, world_bottom), 2)

    # 木质横梁与桥板
    pg.draw.rect(surface, (158, 92, 46), rect, border_radius=3)
    pg.draw.rect(surface, (235, 168, 92), (x + 2, y + 2, max(0, w - 4), 7), border_radius=2)
    for bx in range(x, x + w, 28):
        pg.draw.line(surface, (82, 42, 24), (bx, y + 2), (bx, y + h - 2), 2)
    pg.draw.rect(surface, (62, 30, 18), rect, 2, border_radius=3)


def render_level_background(cfg, tile_set_surface=None):
    """
    根据关卡配置字典程序化预渲染完整背景 Surface。
    tile_set_surface 预留兼容参数，确保即使无图片资源也可独立离屏绘制。
    """
    width = int(cfg["width"])
    height = int(cfg["height"])
    theme = cfg.get("theme", "underground")
    surface = pg.Surface((width, height)).convert() if pg.display.get_surface() else pg.Surface((width, height))

    if theme == "underground":
        # 1. 深蓝/暗黑洞穴底色渐变
        _draw_gradient_vertical(surface, [
            (0.0, (6, 10, 22)),
            (0.55, (14, 22, 42)),
            (1.0, (8, 12, 24)),
        ])

        # 2. 远景钟乳石与岩柱剪影
        for rx in range(180, width, 420):
            pillar = pg.Rect(rx, 64, 54, height - 64)
            pg.draw.rect(surface, (18, 28, 52), pillar)
            pg.draw.line(surface, (30, 44, 76), (rx + 8, 64), (rx + 8, height), 3)
            # 顶部钟乳石尖锥
            pts = [(rx - 22, 64), (rx + 2, 132), (rx + 24, 64)]
            pg.draw.polygon(surface, (24, 38, 68), pts)
        for sx in range(90, width, 260):
            pts = [(sx, 64), (sx + 16, 104), (sx + 32, 64)]
            pg.draw.polygon(surface, (28, 44, 76), pts)

        # 3. 顶部洞穴岩砖天花板
        for ceil_rect in cfg.get("ceiling_segments", []):
            _tile_rect_pattern(
                surface,
                ceil_rect,
                base_col=(36, 56, 92),
                mortar_col=(14, 22, 38),
                hi_col=(72, 102, 148),
                tile_w=43,
                tile_h=32,
            )

        # 4. 地下石砖地面
        for g_rect in cfg.get("ground", []):
            _tile_rect_pattern(
                surface,
                g_rect,
                base_col=(42, 70, 106),
                mortar_col=(14, 24, 42),
                hi_col=(88, 132, 178),
                tile_w=43,
                tile_h=31,
            )

        # 5. 深青台阶石块
        for s_rect in cfg.get("steps", []):
            _tile_rect_pattern(
                surface,
                s_rect,
                base_col=(52, 88, 128),
                mortar_col=(18, 30, 50),
                hi_col=(112, 160, 206),
                tile_w=43,
                tile_h=43,
            )

        # 6. 绿色立体水管
        for p_rect in cfg.get("pipes", []):
            _draw_pipe(surface, p_rect, rim_highlight=(150, 255, 145))

        # 7. 终点洞穴石堡
        _draw_castle(
            surface,
            int(cfg["castle_x"]),
            538,
            stone_col=(62, 86, 122),
            dark_col=(20, 30, 48),
            trim_col=(118, 152, 196),
        )

    else:
        # 黄昏高空栈桥（sunset）
        _draw_gradient_vertical(surface, [
            (0.0, (42, 26, 78)),
            (0.32, (124, 48, 86)),
            (0.65, (218, 112, 62)),
            (1.0, (246, 186, 104)),
        ])

        # 远景夕阳与光晕（每间隔一段出现视觉焦点，避免单调）
        sun_positions = (520, 2600, 4800)
        for sx in sun_positions:
            pg.draw.circle(surface, (255, 210, 125), (sx, 220), 68)
            pg.draw.circle(surface, (255, 240, 175), (sx, 220), 50)

        # 远山剪影
        for mx in range(-80, width + 180, 340):
            pts = [(mx, height), (mx + 145, 340), (mx + 220, 395), (mx + 340, height)]
            pg.draw.polygon(surface, (78, 36, 68), pts)
        # 暮色流云剪影
        for cx in range(120, width, 460):
            cy = 105 + ((cx // 460) % 3) * 42
            pg.draw.ellipse(surface, (244, 152, 102), (cx, cy, 118, 28))
            pg.draw.ellipse(surface, (252, 186, 122), (cx + 22, cy - 12, 74, 28))

        # 悬空栈桥 / 起点与终点桥面
        for g_rect in cfg.get("ground", []):
            if g_rect[1] >= 530:
                _tile_rect_pattern(
                    surface,
                    g_rect,
                    base_col=(148, 76, 42),
                    mortar_col=(62, 28, 16),
                    hi_col=(218, 134, 72),
                    tile_w=43,
                    tile_h=31,
                )
            else:
                _draw_bridge_platform(surface, g_rect, world_bottom=height)

        # 暖褐台阶与浮空岛屿
        for s_rect in cfg.get("steps", []):
            if s_rect[2] >= 120 and s_rect[3] <= 30:
                _draw_bridge_platform(surface, s_rect, world_bottom=s_rect[1] + s_rect[3] + 10)
            else:
                _tile_rect_pattern(
                    surface,
                    s_rect,
                    base_col=(162, 92, 48),
                    mortar_col=(66, 32, 18),
                    hi_col=(234, 162, 92),
                    tile_w=43,
                    tile_h=43,
                )

        # 绿色水管（带暖金反光边缘）
        for p_rect in cfg.get("pipes", []):
            _draw_pipe(surface, p_rect, rim_highlight=(255, 224, 145))

        # 黄昏城堡
        _draw_castle(
            surface,
            int(cfg["castle_x"]),
            538,
            stone_col=(128, 66, 56),
            dark_col=(52, 24, 26),
            trim_col=(224, 148, 92),
        )

    return surface
