# -*- coding: utf-8 -*-
"""
《蘑菇摸金计划》战前备战仓库界面（PrepState）。
纯键盘交互，避免改动 setup.py 事件白名单。
"""

import os
import random
import pygame as pg
from .. import tools
from .. import constants as c
from ..level_configs import STAGE_ORDER
from ..components.stash_manager import StashManager


class PrepState(tools._State):
    """战前备战界面：查看仓库资产、购买基础装备与安全箱扩容后出击。"""

    GEAR_OPTIONS = (
        {
            "key": "1",
            "id": "naked",
            "name": "Naked Run",
            "cost": 0,
            "desc": "Start as Small Mario (Zero Risk)",
            "big": False,
            "fire": False,
        },
        {
            "key": "2",
            "id": "mushroom",
            "name": "Super Mushroom",
            "cost": 500,
            "desc": "Start Big Mario (Extra Hit Protection)",
            "big": True,
            "fire": False,
        },
        {
            "key": "3",
            "id": "fireflower",
            "name": "Fire Flower",
            "cost": 1200,
            "desc": "Start Fire Mario (Fireball + Extra Hit)",
            "big": True,
            "fire": True,
        },
    )

    SAFE_BOX_UPGRADE_COST = 800

    def __init__(self):
        tools._State.__init__(self)
        self.stash_manager = StashManager()
        self.stash_data = StashManager.default_data()
        self.cursor_index = 0
        self.selected_gear = 0
        self._gear_explicitly_chosen = False
        self.safe_expanded = False
        self.status_msg = ""
        self.status_is_error = False
        self._fonts = {}

    def _ensure_fonts(self):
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
        """每次进入备战界面时刷新最新仓库余额与统计。"""
        tools._State.startup(self, current_time, persist)
        self.next = c.LOAD_SCREEN
        self.game_info = self.persist
        self.stash_data, load_msg = self.stash_manager.load()
        self.cursor_index = 0
        self.selected_gear = 0
        self._gear_explicitly_chosen = False
        self.safe_expanded = False
        self.status_msg = load_msg if "Reset" in load_msg or "Initialized" in load_msg else ""
        self.status_is_error = "Corrupted" in load_msg or "Error" in load_msg

    def get_total_cost(self):
        """计算当前所选基础装备与扩容插件的合计成本。"""
        gear_cost = self.GEAR_OPTIONS[self.selected_gear]["cost"]
        plugin_cost = self.SAFE_BOX_UPGRADE_COST if self.safe_expanded else 0
        return gear_cost + plugin_cost

    def get_event(self, event):
        """处理纯键盘导航、切换装备、确认出击或返回主菜单。"""
        if event.type != pg.KEYDOWN:
            return

        key = event.key
        if key in (pg.K_UP, pg.K_w):
            self.cursor_index = (self.cursor_index - 1) % 4
            self.status_msg = ""
        elif key in (pg.K_DOWN, pg.K_s):
            self.cursor_index = (self.cursor_index + 1) % 4
            self.status_msg = ""
        elif key == pg.K_SPACE:
            self._toggle_row(self.cursor_index)
        elif key in (pg.K_1, pg.K_KP1):
            self.cursor_index = 0
            self._toggle_row(0)
        elif key in (pg.K_2, pg.K_KP2):
            self.cursor_index = 1
            self._toggle_row(1)
        elif key in (pg.K_3, pg.K_KP3):
            self.cursor_index = 2
            self._toggle_row(2)
        elif key in (pg.K_4, pg.K_KP4):
            self.cursor_index = 3
            self._toggle_row(3)
        elif key in (pg.K_RETURN, pg.K_KP_ENTER):
            # 防误操作：若玩家只用上下键把光标移到了蘑菇/火焰花行就按回车，未按过 SPACE/1-3 时自动装备该行
            if not getattr(self, "_gear_explicitly_chosen", False) and self.cursor_index in (1, 2):
                self.selected_gear = self.cursor_index
            self._confirm_deploy()
        elif key == pg.K_ESCAPE:
            self.next = c.MAIN_MENU
            self.done = True

    def _toggle_row(self, row_idx):
        self.status_msg = ""
        if 0 <= row_idx <= 2:
            self.selected_gear = row_idx
            self._gear_explicitly_chosen = True
        elif row_idx == 3:
            self.safe_expanded = not self.safe_expanded

    def _confirm_deploy(self):
        """校验仓库余额并扣款，通过 persist 向关卡注入起装配置。"""
        total_cost = self.get_total_cost()
        ok, updated_data, msg = self.stash_manager.spend(total_cost)
        self.stash_data = updated_data
        if not ok:
            self.status_msg = msg
            self.status_is_error = True
            if getattr(self, "toast", None) is not None:
                self.toast.show(msg, is_error=True)
            return

        gear = self.GEAR_OPTIONS[self.selected_gear]
        self.persist[c.COIN_TOTAL] = 0
        self.persist[c.SCORE] = 0
        self.persist[c.LIVES] = 1
        self.persist[c.CURRENT_TIME] = 0.0
        self.persist[c.LEVEL_STATE] = None
        self.persist[c.CAMERA_START_X] = 0
        self.persist[c.MARIO_DEAD] = False
        level_sequence = random.sample(list(STAGE_ORDER), len(STAGE_ORDER))
        self.persist["game_mode"] = "extraction"
        self.persist["level_sequence"] = level_sequence
        self.persist["stage_index"] = 0
        self.persist["current_level"] = level_sequence[0]
        self.persist["loadout_big"] = bool(gear["big"]) or bool(gear["fire"])
        self.persist["loadout_fire"] = bool(gear["fire"])
        self.persist["safe_capacity"] = 2 if self.safe_expanded else 1
        self.persist["loadout_cost"] = int(total_cost)
        for stale_key in (
            "pending_save_data",
            "pending_save_msg",
            "extraction_result",
            "portal_transition",
            "carry_inventory",
            "carry_time",
            "carry_big",
            "carry_fire",
            "carry_hound_spawned",
            "carry_hound_hits",
        ):
            self.persist.pop(stale_key, None)

        if getattr(self, "toast", None) is not None:
            route = "->".join(level_sequence)
            self.toast.show("Deployed! {} (${})".format(route, total_cost), is_error=False)

        self.next = c.LOAD_SCREEN
        self.done = True

    def update(self, surface, keys, current_time):
        self.current_time = current_time
        self._ensure_fonts()
        self._draw(surface)

    def _draw(self, surface):
        surface.fill((14, 18, 28))

        # 顶部标题栏
        header_rect = pg.Rect(24, 18, 752, 54)
        pg.draw.rect(surface, (24, 32, 48), header_rect, border_radius=8)
        pg.draw.rect(surface, (240, 190, 60), header_rect, 2, border_radius=8)
        title_s = self._fonts["xl"].render("MUSHROOM RAID :: PREP & STASH", True, (255, 220, 95))
        sub_s = self._fonts["sm"].render("EXTRACTION MODE", True, (130, 220, 255))
        surface.blit(title_s, (42, 30))
        surface.blit(sub_s, (header_rect.right - sub_s.get_width() - 18, 37))

        # 仓库统计概览卡
        stats_rect = pg.Rect(24, 84, 752, 72)
        pg.draw.rect(surface, (20, 26, 40), stats_rect, border_radius=8)
        pg.draw.rect(surface, (75, 95, 130), stats_rect, 1, border_radius=8)

        bal = self.stash_data["balance"]
        runs = self.stash_data["total_runs"]
        rate = StashManager.get_extraction_rate(self.stash_data)
        best = self.stash_data["best_run_value"]

        col_w = 185
        cards = [
            ("STASH BALANCE", "${}".format(bal), (255, 215, 70)),
            ("TOTAL RUNS", str(runs), (210, 225, 245)),
            ("EXTRACT RATE", "{:.1f}%".format(rate), (110, 240, 155)),
            ("BEST RUN", "${}".format(best), (185, 145, 255)),
        ]
        for idx, (label, val, col) in enumerate(cards):
            cx = 40 + idx * col_w
            l_surf = self._fonts["sm"].render(label, True, (150, 165, 190))
            v_surf = self._fonts["lg"].render(val, True, col)
            surface.blit(l_surf, (cx, 96))
            surface.blit(v_surf, (cx, 118))

        # 基础装备区标题
        sec1 = self._fonts["md"].render("PRIMARY LOADOUT (Select 1 of 3)", True, (170, 200, 235))
        surface.blit(sec1, (28, 170))

        # 3 个基础装备行 + 1 个战术插件行
        row_y = 198
        for idx, gear in enumerate(self.GEAR_OPTIONS):
            selected = (self.selected_gear == idx)
            focused = (self.cursor_index == idx)
            self._draw_option_row(
                surface,
                y=row_y + idx * 58,
                title="[{}] {}  (${})".format(gear["key"], gear["name"], gear["cost"]),
                desc=gear["desc"],
                badge="EQUIPPED" if selected else "SELECT",
                active=selected,
                focused=focused,
                badge_col=(90, 235, 140) if selected else (130, 145, 170),
            )

        sec2 = self._fonts["md"].render("TACTICAL PLUGIN (Optional Toggle)", True, (255, 205, 85))
        surface.blit(sec2, (28, 380))

        self._draw_option_row(
            surface,
            y=406,
            title="[4] Expanded Safe Box  (${})".format(self.SAFE_BOX_UPGRADE_COST),
            desc="Upgrade Protected Safe Slots: 1 -> 2 Slots",
            badge="ON (2 SLOTS)" if self.safe_expanded else "OFF (1 SLOT)",
            active=self.safe_expanded,
            focused=(self.cursor_index == 3),
            badge_col=(255, 210, 75) if self.safe_expanded else (130, 145, 170),
        )

        # 底部成本总结与状态提示
        total_cost = self.get_total_cost()
        remain = bal - total_cost
        affordable = remain >= 0

        summary_rect = pg.Rect(24, 476, 752, 68)
        pg.draw.rect(surface, (20, 26, 40), summary_rect, border_radius=8)
        pg.draw.rect(surface, (220, 85, 85) if not affordable else (75, 140, 195), summary_rect, 2, border_radius=8)

        cost_s = self._fonts["lg"].render("LOADOUT COST: ${}".format(total_cost), True, (255, 225, 120))
        rem_col = (115, 240, 155) if affordable else (255, 95, 95)
        rem_txt = "AFTER DEPLOY: ${}".format(remain) if affordable else "INSUFFICIENT FUNDS (-${})".format(-remain)
        rem_s = self._fonts["lg"].render(rem_txt, True, rem_col)
        surface.blit(cost_s, (42, 488))
        surface.blit(rem_s, (756 - rem_s.get_width(), 488))

        msg_txt = self.status_msg if self.status_msg else "Ready to deploy with Safe Box x{}".format(2 if self.safe_expanded else 1)
        msg_col = (255, 110, 110) if self.status_is_error else (175, 195, 220)
        msg_s = self._fonts["sm"].render(msg_txt, True, msg_col)
        surface.blit(msg_s, (42, 520))

        # 底部快捷键指南
        hint = "UP/DOWN: Move | SPACE/1-4: Select | ENTER: Deploy | C: Shoot Fireball | ESC: Menu"
        hint_s = self._fonts["sm"].render(hint, True, (195, 205, 225))
        surface.blit(hint_s, ((surface.get_width() - hint_s.get_width()) // 2, 562))

    def _draw_option_row(self, surface, y, title, desc, badge, active, focused, badge_col):
        rect = pg.Rect(24, y, 752, 50)
        bg_col = (34, 46, 68) if focused else (22, 28, 42)
        border_col = (255, 215, 75) if focused else ((95, 185, 130) if active else (65, 80, 110))
        pg.draw.rect(surface, bg_col, rect, border_radius=6)
        pg.draw.rect(surface, border_col, rect, 2 if focused or active else 1, border_radius=6)

        prefix = "> " if focused else "  "
        t_col = (255, 245, 210) if focused else (225, 235, 245)
        t_surf = self._fonts["md"].render(prefix + title, True, t_col)
        d_surf = self._fonts["sm"].render(desc, True, (160, 175, 200))
        b_surf = self._fonts["md"].render("[{}]".format(badge), True, badge_col)

        surface.blit(t_surf, (36, y + 6))
        surface.blit(d_surf, (54, y + 28))
        surface.blit(b_surf, (rect.right - b_surf.get_width() - 16, y + 15))
