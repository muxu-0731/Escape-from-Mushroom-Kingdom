# -*- coding: utf-8 -*-
"""
摸金模式交互式传送门组件（Portal）。
用于在三关随机拼接的第 1 关、第 2 关终点替代结束旗杆，由玩家按 E / UP 主动选择进入下一关。
注意：本模块严禁导入 data.setup，以便独立单元测试。
"""

import math
import os
import pygame as pg


class Portal(pg.sprite.Sprite):
    """动态发光旋转传送门实体。"""

    WIDTH = 66
    HEIGHT = 96
    INTERACT_PAD_X = 28

    def __init__(self, x, ground_y=538, next_level="1-2", next_stage_num=2, total_stages=3):
        super(Portal, self).__init__()
        self.next_level = str(next_level)
        self.next_stage_num = int(next_stage_num)
        self.total_stages = int(total_stages)
        self.rect = pg.Rect(0, 0, self.WIDTH, self.HEIGHT)
        self.rect.centerx = int(x)
        self.rect.bottom = int(ground_y)
        self.image = pg.Surface((self.WIDTH, self.HEIGHT), pg.SRCALPHA)
        self._font_sm = None
        self._font_md = None

    def _ensure_fonts(self):
        if self._font_sm is not None:
            return
        try:
            if not pg.font.get_init():
                pg.font.init()
            local_font = os.path.join("resources", "fonts", "Fixedsys500c.ttf")
            if os.path.isfile(local_font):
                self._font_sm = pg.font.Font(local_font, 12)
                self._font_md = pg.font.Font(local_font, 14)
            else:
                self._font_sm = pg.font.SysFont("arial", 12, bold=True)
                self._font_md = pg.font.SysFont("arial", 14, bold=True)
        except Exception:
            try:
                self._font_sm = pg.font.Font(None, 15)
                self._font_md = pg.font.Font(None, 18)
            except Exception:
                self._font_sm = None
                self._font_md = None

    def is_player_in_range(self, mario_rect):
        """判断马里奥是否处于可交互传送门范围内。"""
        zone = self.rect.inflate(self.INTERACT_PAD_X * 2, 24)
        return zone.colliderect(mario_rect)

    def draw(self, level_surface, current_time):
        """在关卡画布上绘制带动态旋转光环与发光旋涡的传送门。"""
        t = float(current_time) / 1000.0
        cx, cy = self.rect.centerx, self.rect.centery - 4
        pulse = 0.5 + 0.5 * math.sin(t * 5.0)

        # 外圈能量光晕
        glow_surf = pg.Surface((self.WIDTH + 34, self.HEIGHT + 34), pg.SRCALPHA)
        gcx, gcy = glow_surf.get_width() // 2, glow_surf.get_height() // 2
        glow_alpha = int(65 + 45 * pulse)
        pg.draw.ellipse(glow_surf, (80, 175, 255, glow_alpha), (4, 8, glow_surf.get_width() - 8, glow_surf.get_height() - 16))
        pg.draw.ellipse(glow_surf, (170, 95, 255, int(110 + 40 * pulse)), (14, 16, self.WIDTH + 6, self.HEIGHT + 2), 4)
        pg.draw.ellipse(glow_surf, (24, 38, 92, 235), (22, 24, self.WIDTH - 10, self.HEIGHT - 14))
        pg.draw.ellipse(glow_surf, (105, 225, 255, 235), (24, 26, self.WIDTH - 14, self.HEIGHT - 18), 3)

        # 动态旋转旋涡星点
        for i in range(6):
            angle = t * 3.4 + (i * math.pi / 3.0)
            rx = int(gcx + math.cos(angle) * (16 + 4 * pulse))
            ry = int(gcy + math.sin(angle) * (27 + 5 * pulse))
            col = (140, 250, 255, 245) if i % 2 == 0 else (255, 210, 120, 245)
            pg.draw.circle(glow_surf, col, (rx, ry), 4 if i % 2 == 0 else 3)

        # 中心能量核
        core_r = int(8 + 3 * pulse)
        pg.draw.circle(glow_surf, (220, 250, 255, 225), (gcx, gcy), core_r)
        level_surface.blit(glow_surf, (cx - gcx, cy - gcy))

        # 金属底座
        base_rect = pg.Rect(self.rect.left - 4, self.rect.bottom - 12, self.WIDTH + 8, 12)
        pg.draw.rect(level_surface, (52, 68, 98), base_rect, border_radius=3)
        pg.draw.rect(level_surface, (125, 215, 255), base_rect, 2, border_radius=3)

        # 门顶常驻标签
        self._ensure_fonts()
        if self._font_sm is not None:
            tag = "PORTAL -> STAGE {}/{}".format(self.next_stage_num, self.total_stages)
            ts = self._font_sm.render(tag, True, (150, 240, 255))
            bg = pg.Surface((ts.get_width() + 10, ts.get_height() + 6), pg.SRCALPHA)
            bg.fill((12, 20, 38, 205))
            pg.draw.rect(bg, (105, 220, 255), bg.get_rect(), 1, border_radius=3)
            bg.blit(ts, (5, 3))
            level_surface.blit(bg, (cx - bg.get_width() // 2, self.rect.top - 32))

    def draw_prompt(self, screen_surface, mario, viewport):
        """当马里奥靠近传送门时，在头顶绘制清晰的交互确认提示。"""
        if not self.is_player_in_range(mario.rect):
            return
        self._ensure_fonts()
        if self._font_md is None:
            return
        txt = "Press E / UP: Enter Next Zone (Stage {}/{} [{}])".format(
            self.next_stage_num, self.total_stages, self.next_level
        )
        t_surf = self._font_md.render(txt, True, (240, 255, 255))
        box_w = min(screen_surface.get_width() - 20, t_surf.get_width() + 18)
        box_h = 28
        screen_x = mario.rect.centerx - viewport.x
        box_x = max(10, min(screen_surface.get_width() - box_w - 10, screen_x - box_w // 2))
        box_y = max(122, mario.rect.top - 48)

        box = pg.Surface((box_w, box_h), pg.SRCALPHA)
        box.fill((18, 28, 54, 225))
        pg.draw.rect(box, (115, 230, 255), box.get_rect(), 2, border_radius=5)
        box.blit(t_surf, ((box_w - t_surf.get_width()) // 2, 5))
        screen_surface.blit(box, (box_x, box_y))
