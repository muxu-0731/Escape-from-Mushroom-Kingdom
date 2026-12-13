# -*- coding: utf-8 -*-
"""
独立键位说明界面（ControlsState）。
动态读取 tools.keybinding 并与 level1 / extraction / prep / result 保持 100% 一致。
"""

import os
import pygame as pg
from .. import tools
from .. import constants as c


class ControlsState(tools._State):
    """显示游戏基本操作、摸金撤离以及存档/截图/全屏等系统快捷键说明。"""

    def __init__(self):
        tools._State.__init__(self)
        self._fonts = {}

    def _ensure_fonts(self):
        if self._fonts:
            return
        sizes = {"sm": 13, "md": 15, "lg": 18, "xl": 25}
        local_font = os.path.join("resources", "fonts", "Fixedsys500c.ttf")
        try:
            if not pg.font.get_init():
                pg.font.init()
            if os.path.isfile(local_font):
                for key, sz in sizes.items():
                    self._fonts[key] = pg.font.Font(local_font, sz)
            else:
                for key, sz in sizes.items():
                    self._fonts[key] = pg.font.SysFont("arial", sz, bold=True)
        except Exception:
            for key, sz in sizes.items():
                self._fonts[key] = pg.font.Font(None, sz + 3)

    @staticmethod
    def _format_key(key_code):
        """将 Pygame 按键码转换为清晰可读的英文按键名。"""
        special_names = {
            pg.K_LSHIFT: "L-SHIFT",
            pg.K_RSHIFT: "R-SHIFT",
            pg.K_SPACE: "SPACE",
            pg.K_RETURN: "ENTER",
            pg.K_ESCAPE: "ESC",
            pg.K_UP: "UP",
            pg.K_DOWN: "DOWN",
            pg.K_LEFT: "LEFT",
            pg.K_RIGHT: "RIGHT",
        }
        if key_code in special_names:
            return special_names[key_code]
        try:
            return pg.key.name(key_code).upper()
        except Exception:
            return str(key_code)

    def _get_dynamic_rows(self):
        """动态汇总代码中的真实按键映射，保证界面与逻辑一致。"""
        kb = tools.keybinding
        left_k = self._format_key(kb.get("left", pg.K_a))
        right_k = self._format_key(kb.get("right", pg.K_d))
        down_k = self._format_key(kb.get("down", pg.K_s))
        jump_k = self._format_key(kb.get("jump", pg.K_SPACE))
        run_k = self._format_key(kb.get("action", pg.K_LSHIFT))
        shoot_k = self._format_key(
            kb.get("shoot", kb.get("fireball_shoot", pg.K_c))
        )

        movement_rows = [
            ("Move Left / Right", "{} / {}".format(left_k, right_k)),
            ("Crouch / Pipe Action", down_k),
            ("Jump (Hold = Higher)", jump_k),
            ("Sprint / Run (Hold)", run_k),
            ("Shoot Fireball", "{} (Fire Mario)".format(shoot_k)),
        ]

        extraction_rows = [
            ("Switch Game Mode", "TAB (Main Menu)"),
            ("Prep Loadout Select", "UP/DOWN, SPACE / 1-4"),
            ("Deploy / Next Raid", "ENTER"),
            ("Extract at Exit Pipe", "Hold DOWN/{}/E (2.5s)".format(down_k)),
            ("Stun The Hound (x3)", "{} Fireball / Stomp".format(shoot_k)),
        ]

        system_rows = [
            ("Save Progress (Slots 1-3)", "1 - 3   or   F5 - F7"),
            ("Load Progress (Slots 1-3)", "4 - 6   or   F9 - F11"),
            ("Save Screenshot (PNG)", "F12"),
            ("Toggle Fullscreen / Window", "F8   or   ALT + ENTER"),
            ("Show FPS / Back to Menu", "F3   |   ESC / BACKSPACE"),
        ]
        return movement_rows, extraction_rows, system_rows

    def startup(self, current_time, persist):
        tools._State.startup(self, current_time, persist)
        self.next = c.MAIN_MENU

    def get_event(self, event):
        if event.type != pg.KEYDOWN:
            return
        if event.key in (pg.K_ESCAPE, pg.K_RETURN, pg.K_KP_ENTER, pg.K_BACKSPACE):
            self.next = c.MAIN_MENU
            self.done = True

    def update(self, surface, keys, current_time):
        self.current_time = current_time
        self._ensure_fonts()
        self._draw(surface)

    def _draw_card(self, surface, rect, title, title_col, border_col, rows):
        pg.draw.rect(surface, (20, 26, 40), rect, border_radius=8)
        pg.draw.rect(surface, border_col, rect, 2, border_radius=8)

        head_s = self._fonts["md"].render(title, True, title_col)
        surface.blit(head_s, (rect.x + 16, rect.y + 12))
        pg.draw.line(
            surface,
            (65, 85, 120),
            (rect.x + 14, rect.y + 38),
            (rect.right - 14, rect.y + 38),
            1,
        )

        y = rect.y + 48
        row_step = 32
        for action_lbl, key_lbl in rows:
            a_surf = self._fonts["sm"].render(action_lbl, True, (215, 225, 240))
            k_surf = self._fonts["sm"].render(key_lbl, True, (255, 220, 105))

            badge_w = k_surf.get_width() + 14
            badge_h = 22
            badge_x = rect.right - badge_w - 14
            badge_rect = pg.Rect(badge_x, y - 2, badge_w, badge_h)
            pg.draw.rect(surface, (30, 38, 56), badge_rect, border_radius=4)
            pg.draw.rect(surface, (95, 120, 165), badge_rect, 1, border_radius=4)

            surface.blit(a_surf, (rect.x + 16, y + 2))
            surface.blit(k_surf, (badge_x + 7, y + 2))
            y += row_step

    def _draw(self, surface):
        surface.fill((14, 18, 28))

        # 顶部标题卡
        header_rect = pg.Rect(24, 16, 752, 52)
        pg.draw.rect(surface, (24, 32, 48), header_rect, border_radius=8)
        pg.draw.rect(surface, (95, 175, 235), header_rect, 2, border_radius=8)
        title_s = self._fonts["xl"].render("CONTROLS & KEYBINDINGS", True, (255, 225, 105))
        sub_s = self._fonts["sm"].render("CLASSIC & EXTRACTION GUIDE", True, (135, 220, 255))
        surface.blit(title_s, (42, 28))
        surface.blit(sub_s, (header_rect.right - sub_s.get_width() - 18, 35))

        movement_rows, extraction_rows, system_rows = self._get_dynamic_rows()

        # 左上：基本操作
        self._draw_card(
            surface,
            pg.Rect(24, 82, 366, 218),
            "MOVEMENT & ACTION",
            (125, 235, 165),
            (75, 165, 120),
            movement_rows,
        )

        # 右上：摸金模式操作
        self._draw_card(
            surface,
            pg.Rect(410, 82, 366, 218),
            "EXTRACTION MODE (RAID)",
            (255, 205, 85),
            (220, 165, 65),
            extraction_rows,
        )

        # 下方通栏：系统、存档与全屏快捷键
        self._draw_card(
            surface,
            pg.Rect(24, 314, 752, 212),
            "SYSTEM, SAVE & DISPLAY",
            (135, 210, 255),
            (85, 145, 215),
            system_rows,
        )

        # 底部返回按钮提示
        btn_rect = pg.Rect(180, 540, 440, 42)
        pg.draw.rect(surface, (28, 38, 58), btn_rect, border_radius=8)
        pg.draw.rect(surface, (245, 195, 70), btn_rect, 2, border_radius=8)
        hint = "[ESC / ENTER / BACKSPACE] Return to Main Menu"
        hint_s = self._fonts["md"].render(hint, True, (255, 230, 140))
        surface.blit(hint_s, ((surface.get_width() - hint_s.get_width()) // 2, 552))
