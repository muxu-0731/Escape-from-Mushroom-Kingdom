# -*- coding: utf-8 -*-
"""
经典模式关卡选择界面（LevelSelectState）。
纯键盘交互，风格与 PrepState / ControlsState 统一，严禁导入 data.setup 以便独立单元测试。
"""

import os
import pygame as pg
from .. import tools
from .. import constants as c
from ..level_configs import get_level_config


LEVEL_CHOICES = (
    {
        "key": "1",
        "id": "1-1",
        "title": "WORLD 1-1",
        "subtitle": "Classic Overworld",
        "tag": "OVERWORLD",
        "accent": (95, 195, 255),
        "badge_bg": (28, 72, 118),
        "desc": "Sunny plains, green pipes & classic brick runs",
    },
    {
        "key": "2",
        "id": "1-2",
        "title": "WORLD 1-2",
        "subtitle": "Underground Cave",
        "tag": "UNDERGROUND",
        "accent": (125, 225, 175),
        "badge_bg": (24, 68, 58),
        "desc": "Dark cavern ceilings, secret blocks & ambush foes",
    },
    {
        "key": "3",
        "id": "1-3",
        "title": "WORLD 1-3",
        "subtitle": "Dusk Sky Bridges",
        "tag": "SUNSET SKY",
        "accent": (255, 185, 95),
        "badge_bg": (96, 54, 28),
        "desc": "Elevated timber bridges, wide gaps & precision jumps",
    },
)

STALE_PERSIST_KEYS = (
    "pending_save_data",
    "pending_save_msg",
    "extraction_result",
    "classic_cleared",
    "classic_timeout",
    "carry_big",
    "carry_fire",
    "carry_inventory",
    "carry_time",
    "carry_hound_spawned",
    "carry_hound_hits",
    "portal_transition",
    "level_sequence",
    "stage_index",
    "loadout_big",
    "loadout_fire",
    "safe_capacity",
    "loadout_cost",
)


class LevelSelectState(tools._State):
    """经典模式关卡选择页：支持方向键与 1-3 直选 1-1 / 1-2 / 1-3 开局。"""

    def __init__(self):
        tools._State.__init__(self)
        self.cursor_index = 0
        self._wait_key_release = False
        self._fonts = {}

    def _ensure_fonts(self):
        """安全加载本地复古字体，缺失时回退至系统/默认字体，避免中文环境乱码方块。"""
        if self._fonts:
            return
        sizes = {"sm": 13, "md": 16, "lg": 20, "xl": 26}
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

    def startup(self, current_time, persist):
        """每次进入关卡选择页时默认高亮 1-1，并防连跳保护。"""
        tools._State.startup(self, current_time, persist)
        self.game_info = self.persist
        self.next = c.LOAD_SCREEN
        cur_lvl = str(self.persist.get("current_level", "1-1"))
        self.cursor_index = 0
        for idx, item in enumerate(LEVEL_CHOICES):
            if item["id"] == cur_lvl:
                self.cursor_index = idx
                break
        # 若切入时上一界面的确认键仍按住，等松手后再响应确认，防止直接跳过选关页
        pressed = pg.key.get_pressed() if pg.get_init() else None
        self._wait_key_release = bool(
            pressed and (pressed[pg.K_RETURN] or pressed[pg.K_KP_ENTER] or pressed[pg.K_SPACE])
        )

    def _confirm_selection(self):
        """将所选关卡写入 persist，干净初始化经典模式数据并跳转至过场加载屏。"""
        choice = LEVEL_CHOICES[self.cursor_index]
        top_score = int(self.persist.get(c.TOP_SCORE, 0))
        self.persist[c.COIN_TOTAL] = 0
        self.persist[c.SCORE] = 0
        self.persist[c.LIVES] = 3
        self.persist[c.TOP_SCORE] = top_score
        self.persist[c.CURRENT_TIME] = 0.0
        self.persist[c.LEVEL_STATE] = None
        self.persist[c.CAMERA_START_X] = 0
        self.persist[c.MARIO_DEAD] = False
        for stale_key in STALE_PERSIST_KEYS:
            self.persist.pop(stale_key, None)

        self.persist["game_mode"] = "classic"
        self.persist["current_level"] = choice["id"]
        self.game_info = self.persist

        if getattr(self, "toast", None) is not None:
            self.toast.show("Starting {}...".format(choice["title"]), is_error=False)

        self.next = c.LOAD_SCREEN
        self.done = True

    def get_event(self, event):
        """处理纯键盘选关、数字键直选、确认开局与返回主菜单。"""
        if event.type != pg.KEYDOWN:
            return

        key = event.key
        count = len(LEVEL_CHOICES)
        if key in (pg.K_UP, pg.K_w):
            self.cursor_index = (self.cursor_index - 1) % count
        elif key in (pg.K_DOWN, pg.K_s):
            self.cursor_index = (self.cursor_index + 1) % count
        elif key in (pg.K_1, pg.K_KP1):
            self.cursor_index = 0
        elif key in (pg.K_2, pg.K_KP2):
            self.cursor_index = 1
        elif key in (pg.K_3, pg.K_KP3):
            self.cursor_index = 2
        elif key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE):
            if not self._wait_key_release:
                self._confirm_selection()
        elif key in (pg.K_ESCAPE, pg.K_BACKSPACE):
            self.next = c.MAIN_MENU
            self.done = True

    def update(self, surface, keys, current_time):
        """每帧解除确认键松手锁并绘制关卡选择界面。"""
        self.current_time = current_time
        if self._wait_key_release:
            confirm_keys = (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE)
            if not any(keys[k] for k in confirm_keys):
                self._wait_key_release = False
        self._ensure_fonts()
        self._draw(surface)

    def _draw_level_card(self, surface, rect, item, cfg, selected):
        """绘制单张关卡选择卡片，高亮当前光标选中项。"""
        bg_col = (28, 38, 58) if selected else (20, 26, 40)
        border_col = (255, 215, 70) if selected else (68, 86, 120)
        border_w = 3 if selected else 1

        pg.draw.rect(surface, bg_col, rect, border_radius=8)
        pg.draw.rect(surface, border_col, rect, border_w, border_radius=8)

        # 左侧序号方块
        num_rect = pg.Rect(rect.x + 16, rect.y + 20, 56, 56)
        pg.draw.rect(surface, item["badge_bg"], num_rect, border_radius=6)
        pg.draw.rect(surface, item["accent"], num_rect, 2, border_radius=6)
        num_s = self._fonts["xl"].render(item["key"], True, item["accent"])
        surface.blit(
            num_s,
            (
                num_rect.centerx - num_s.get_width() // 2,
                num_rect.centery - num_s.get_height() // 2,
            ),
        )

        # 标题与副标题
        title_col = (255, 225, 100) if selected else (230, 238, 250)
        title_s = self._fonts["lg"].render(item["title"], True, title_col)
        sub_s = self._fonts["md"].render("- {}".format(item["subtitle"]), True, item["accent"])
        surface.blit(title_s, (rect.x + 90, rect.y + 18))
        surface.blit(sub_s, (rect.x + 90 + title_s.get_width() + 10, rect.y + 21))

        # 简介行
        desc_s = self._fonts["sm"].render(item["desc"], True, (185, 200, 225))
        surface.blit(desc_s, (rect.x + 90, rect.y + 49))

        # 右侧动态关卡参数（来自 level_configs.py）
        meta_text = "LEN {}px  |  TIME {}s".format(cfg["width"], cfg["time_limit"])
        meta_s = self._fonts["sm"].render(meta_text, True, (140, 165, 200))
        surface.blit(meta_s, (rect.x + 90, rect.y + 71))

        # 右上角主题标签与选中标记
        tag_s = self._fonts["sm"].render(item["tag"], True, item["accent"])
        tag_rect = pg.Rect(rect.right - tag_s.get_width() - 32, rect.y + 16, tag_s.get_width() + 16, 24)
        pg.draw.rect(surface, item["badge_bg"], tag_rect, border_radius=4)
        pg.draw.rect(surface, item["accent"], tag_rect, 1, border_radius=4)
        surface.blit(tag_s, (tag_rect.x + 8, tag_rect.y + 4))

        if selected:
            mark_s = self._fonts["md"].render("< SELECTED >", True, (255, 215, 70))
            surface.blit(mark_s, (rect.right - mark_s.get_width() - 16, rect.y + 56))
        else:
            mark_s = self._fonts["sm"].render("[{}] Press to Select".format(item["key"]), True, (115, 132, 160))
            surface.blit(mark_s, (rect.right - mark_s.get_width() - 16, rect.y + 58))

    def _draw(self, surface):
        surface.fill((14, 18, 28))

        # 顶部标题栏（与 PrepState / ControlsState 统一）
        header_rect = pg.Rect(24, 20, 752, 56)
        pg.draw.rect(surface, (24, 32, 48), header_rect, border_radius=8)
        pg.draw.rect(surface, (95, 175, 235), header_rect, 2, border_radius=8)
        title_s = self._fonts["xl"].render("CLASSIC MODE :: LEVEL SELECT", True, (255, 225, 105))
        sub_s = self._fonts["sm"].render("CHOOSE STAGE", True, (135, 220, 255))
        surface.blit(title_s, (42, 33))
        surface.blit(sub_s, (header_rect.right - sub_s.get_width() - 20, 40))

        # 说明栏
        top_score = int(self.persist.get(c.TOP_SCORE, 0))
        info_s = self._fonts["md"].render(
            "Select starting stage (clear 1-1 -> 1-2 -> 1-3 in sequence)",
            True,
            (175, 205, 235),
        )
        score_s = self._fonts["sm"].render(
            "TOP SCORE: {}".format(str(top_score).zfill(6)),
            True,
            (255, 215, 80),
        )
        surface.blit(info_s, (28, 92))
        surface.blit(score_s, (surface.get_width() - score_s.get_width() - 28, 94))

        # 三张关卡卡片
        card_y = 128
        card_h = 98
        card_gap = 18
        for idx, item in enumerate(LEVEL_CHOICES):
            cfg = get_level_config(item["id"])
            rect = pg.Rect(24, card_y + idx * (card_h + card_gap), 752, card_h)
            self._draw_level_card(surface, rect, item, cfg, selected=(idx == self.cursor_index))

        # 当前选择摘要框
        sel = LEVEL_CHOICES[self.cursor_index]
        summary_rect = pg.Rect(24, 472, 752, 46)
        pg.draw.rect(surface, (20, 26, 40), summary_rect, border_radius=6)
        pg.draw.rect(surface, sel["accent"], summary_rect, 1, border_radius=6)
        sum_text = "READY: {} ({})   |   LIVES: 3   |   MODE: CLASSIC".format(
            sel["title"], sel["subtitle"]
        )
        sum_s = self._fonts["md"].render(sum_text, True, (240, 245, 255))
        surface.blit(sum_s, ((surface.get_width() - sum_s.get_width()) // 2, 485))

        # 底部按键引导
        btn_rect = pg.Rect(68, 534, 664, 44)
        pg.draw.rect(surface, (24, 34, 52), btn_rect, border_radius=8)
        pg.draw.rect(surface, (245, 195, 70), btn_rect, 2, border_radius=8)
        hint = "UP/DOWN or 1-3: Select   |   ENTER: Start   |   ESC: Back"
        hint_s = self._fonts["md"].render(hint, True, (255, 230, 140))
        surface.blit(hint_s, ((surface.get_width() - hint_s.get_width()) // 2, 546))
