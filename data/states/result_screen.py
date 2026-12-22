# -*- coding: utf-8 -*-
"""
统一双模式结算界面（ResultState）：
- 摸金模式（extraction）：展示战利品清单、安全箱保底、手续费与净盈亏，并幂等入库 StashManager；
- 经典模式（classic）：展示 GAME OVER - CLASSIC SUMMARY、SCORE、COINS 与 TOP SCORE；
支持明确快捷键返回主菜单并干净重置状态。
"""

import os
import pygame as pg
from .. import tools
from .. import constants as c
from ..components.loot import LootManager
from ..components.stash_manager import StashManager


class ResultState(tools._State):
    """统一撤离/Game Over 结算界面：根据 game_mode 自适应展示传统或摸金结算清单。"""

    def __init__(self):
        tools._State.__init__(self)
        self.stash_manager = StashManager()
        self.loot_manager = LootManager()
        self.game_mode = "classic"
        self.result = {}
        self.classic_summary = {}
        self.stash_data = StashManager.default_data()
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
        """
        根据 game_mode 加载结算数据：
        - extraction：执行幂等入库结算（settled=True 防重入加钱）
        - classic：汇总 SCORE / COINS / TOP SCORE，不触碰摸金仓库 saves/stash.json
        """
        tools._State.startup(self, current_time, persist)
        self.game_info = self.persist
        self.game_mode = self.persist.get("game_mode", "classic")

        if self.game_mode != "extraction":
            self.next = c.MAIN_MENU
            score = int(self.persist.get(c.SCORE, 0))
            coins = int(self.persist.get(c.COIN_TOTAL, 0))
            top_score = max(score, int(self.persist.get(c.TOP_SCORE, 0)))
            self.persist[c.TOP_SCORE] = top_score
            self.classic_summary = {
                "score": score,
                "coins": coins,
                "top_score": top_score,
                "cleared": bool(self.persist.get("classic_cleared", False)),
                "timeout": bool(self.persist.get("classic_timeout", False)),
            }
            return

        self.next = c.PREP_SCREEN
        raw_res = self.persist.get("extraction_result")
        if not isinstance(raw_res, dict):
            raw_res = {
                "success": False,
                "zone_label": "Unknown",
                "failure_reason": "No Raid Data",
                "safe_value": 0,
                "backpack_value": 0,
                "gross_value": 0,
                "fee_rate": 0.0,
                "bonus_rate": 0.0,
                "fee_amount": 0,
                "bonus_amount": 0,
                "net_value": 0,
                "loadout_cost": int(self.persist.get("loadout_cost", 0)),
                "net_profit": -int(self.persist.get("loadout_cost", 0)),
                "kept_items": [],
                "lost_items": [],
                "settled": True,
            }

        # 失败兜底校验：任何撤离失败均严格只结算安全箱内物品价值，背包清零
        if not bool(raw_res.get("success", False)):
            safe_only = int(raw_res.get("safe_value", 0))
            raw_res["net_value"] = safe_only
            raw_res["net_profit"] = safe_only - int(raw_res.get("loadout_cost", 0))

        # 幂等防重入保护：同一局结果仅结算入库一次
        if not raw_res.get("settled", False):
            updated_stash, _ = self.stash_manager.record_run(
                net_value=raw_res.get("net_value", 0),
                success=bool(raw_res.get("success", False)),
            )
            raw_res["settled"] = True
            raw_res["updated_balance"] = updated_stash["balance"]
            self.stash_data = updated_stash
        else:
            self.stash_data, _ = self.stash_manager.load()
            if "updated_balance" not in raw_res:
                raw_res["updated_balance"] = self.stash_data["balance"]

        self.result = raw_res

    def _reset_run_persist_for_menu(self):
        """返回主菜单前干净重置单局数据，保留历史最高分 TOP_SCORE 与当前模式选择。"""
        self.persist[c.COIN_TOTAL] = 0
        self.persist[c.SCORE] = 0
        self.persist[c.LIVES] = 3
        self.persist[c.CURRENT_TIME] = 0.0
        self.persist[c.LEVEL_STATE] = None
        self.persist[c.CAMERA_START_X] = 0
        self.persist[c.MARIO_DEAD] = False
        for key in (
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
        ):
            self.persist.pop(key, None)
        self.persist["current_level"] = "1-1"

    def get_event(self, event):
        """响应结算页按键：传统模式按 ENTER/ESC/BACKSPACE 回主菜单；摸金模式 ENTER 进备战、ESC/BACKSPACE 回主菜单。"""
        if event.type != pg.KEYDOWN:
            return

        if self.game_mode != "extraction":
            if event.key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_ESCAPE, pg.K_BACKSPACE):
                self._reset_run_persist_for_menu()
                self.next = c.MAIN_MENU
                self.done = True
            return

        if event.key in (pg.K_RETURN, pg.K_KP_ENTER):
            self.next = c.PREP_SCREEN
            self.done = True
        elif event.key in (pg.K_ESCAPE, pg.K_BACKSPACE):
            self._reset_run_persist_for_menu()
            self.next = c.MAIN_MENU
            self.done = True

    def update(self, surface, keys, current_time):
        self.current_time = current_time
        self._ensure_fonts()
        if self.game_mode != "extraction":
            self._draw_classic(surface)
        else:
            self._draw_extraction(surface)

    def _draw_classic(self, surface):
        """绘制经典模式（Classic Mode）Game Over / 通关结算界面。"""
        surface.fill((14, 16, 26))

        cleared = bool(self.classic_summary.get("cleared", False))
        timeout = bool(self.classic_summary.get("timeout", False))
        banner_rect = pg.Rect(48, 36, 704, 82)
        if cleared:
            pg.draw.rect(surface, (22, 46, 34), banner_rect, border_radius=8)
            pg.draw.rect(surface, (95, 235, 145), banner_rect, 2, border_radius=8)
            title_txt = "VICTORY - ALL STAGES CLEARED"
            title_col = (120, 250, 160)
            sub_txt = "Congratulations! You cleared World 1-1, 1-2 & 1-3!"
        else:
            pg.draw.rect(surface, (52, 20, 26), banner_rect, border_radius=8)
            pg.draw.rect(surface, (235, 85, 85), banner_rect, 2, border_radius=8)
            title_txt = "GAME OVER - CLASSIC SUMMARY"
            title_col = (255, 110, 110)
            sub_txt = "Reason: Time Out (0 Lives Remaining)" if timeout else "Status: Out of Lives"

        t_surf = self._fonts["xl"].render(title_txt, True, title_col)
        s_surf = self._fonts["md"].render(sub_txt, True, (225, 232, 245))
        surface.blit(t_surf, ((surface.get_width() - t_surf.get_width()) // 2, 48))
        surface.blit(s_surf, ((surface.get_width() - s_surf.get_width()) // 2, 86))

        card_rect = pg.Rect(140, 152, 520, 290)
        pg.draw.rect(surface, (22, 28, 42), card_rect, border_radius=10)
        pg.draw.rect(surface, (85, 110, 155), card_rect, 2, border_radius=10)

        head_s = self._fonts["lg"].render("CLASSIC RUN RECORD", True, (135, 215, 255))
        surface.blit(head_s, ((surface.get_width() - head_s.get_width()) // 2, 174))
        pg.draw.line(surface, (70, 90, 125), (175, 208), (625, 208), 1)

        score = int(self.classic_summary.get("score", 0))
        coins = int(self.classic_summary.get("coins", 0))
        top_score = int(self.classic_summary.get("top_score", 0))

        rows = [
            ("SCORE", "{:06d}".format(score), (255, 235, 130)),
            ("COINS", "{:02d}".format(coins), (255, 205, 70)),
            ("TOP SCORE", "{:06d}".format(top_score), (125, 245, 165)),
        ]
        y = 236
        for label, val, col in rows:
            ls = self._fonts["lg"].render(label, True, (190, 205, 230))
            vs = self._fonts["xl"].render(val, True, col)
            surface.blit(ls, (190, y + 4))
            surface.blit(vs, (card_rect.right - vs.get_width() - 50, y))
            y += 64

        btn_rect = pg.Rect(160, 486, 480, 48)
        pg.draw.rect(surface, (28, 38, 58), btn_rect, border_radius=8)
        pg.draw.rect(surface, (245, 195, 70), btn_rect, 2, border_radius=8)
        hint = "[ENTER / ESC / BACKSPACE] Return to Main Menu"
        hint_s = self._fonts["md"].render(hint, True, (255, 230, 140))
        surface.blit(hint_s, ((surface.get_width() - hint_s.get_width()) // 2, 500))

    def _draw_extraction(self, surface):
        """绘制摸金模式（Extraction Mode）撤离结算界面。"""
        surface.fill((12, 16, 26))

        success = bool(self.result.get("success", False))
        banner_rect = pg.Rect(24, 18, 752, 68)
        if success:
            pg.draw.rect(surface, (20, 44, 34), banner_rect, border_radius=8)
            pg.draw.rect(surface, (95, 235, 145), banner_rect, 2, border_radius=8)
            title_txt = "EXTRACTION SUCCESSFUL"
            title_col = (120, 250, 160)
            sub_txt = "Extraction Point: {}".format(self.result.get("zone_label", "Pipe"))
        else:
            pg.draw.rect(surface, (48, 20, 24), banner_rect, border_radius=8)
            pg.draw.rect(surface, (235, 85, 85), banner_rect, 2, border_radius=8)
            title_txt = "MIA - EXTRACTION FAILED"
            title_col = (255, 105, 105)
            reason = self.result.get("failure_reason", "Eliminated in Raid")
            sub_txt = "Status: {}  (Safe Box Items Protected)".format(reason)

        t_surf = self._fonts["xl"].render(title_txt, True, title_col)
        s_surf = self._fonts["sm"].render(sub_txt, True, (220, 230, 240))
        surface.blit(t_surf, ((surface.get_width() - t_surf.get_width()) // 2, 26))
        surface.blit(s_surf, ((surface.get_width() - s_surf.get_width()) // 2, 60))

        # 左侧：战利品带出清单
        loot_rect = pg.Rect(24, 100, 408, 434)
        pg.draw.rect(surface, (20, 26, 40), loot_rect, border_radius=8)
        pg.draw.rect(surface, (75, 95, 130), loot_rect, 1, border_radius=8)

        loot_header = "EXTRACTED LOOT" if success else "SAFE BOX PROTECTED LOOT"
        lh_surf = self._fonts["md"].render(loot_header, True, (255, 215, 85))
        surface.blit(lh_surf, (40, 114))

        kept_items = self.result.get("kept_items", [])
        if not kept_items:
            empty_s = self._fonts["md"].render("No items extracted.", True, (130, 145, 170))
            surface.blit(empty_s, (40, 154))
        else:
            max_rows = 9
            y = 148
            for item in kept_items[:max_rows]:
                rarity = str(item.get("rarity", "common"))
                r_col = self.loot_manager.get_rarity_color(rarity)
                row_rect = pg.Rect(38, y, 380, 32)
                pg.draw.rect(surface, (28, 36, 52), row_rect, border_radius=4)
                pg.draw.rect(surface, r_col, (38, y, 5, 32), border_radius=2)

                tag = "[{}]".format(rarity[:4].upper())
                name_txt = str(item.get("name", "Item"))[:18]
                val_txt = "${}".format(int(item.get("value", 0)))

                tag_s = self._fonts["sm"].render(tag, True, r_col)
                name_s = self._fonts["sm"].render(name_txt, True, (230, 238, 248))
                val_s = self._fonts["md"].render(val_txt, True, (255, 225, 120))
                surface.blit(tag_s, (50, y + 8))
                surface.blit(name_s, (108, y + 8))
                surface.blit(val_s, (row_rect.right - val_s.get_width() - 10, y + 6))
                y += 37

            if len(kept_items) > max_rows:
                more_s = self._fonts["sm"].render("... +{} more items".format(len(kept_items) - max_rows), True, (165, 180, 205))
                surface.blit(more_s, (42, y + 4))

        lost_items = self.result.get("lost_items", [])
        if not success:
            lost_val = sum(int(it.get("value", 0)) for it in lost_items)
            lost_msg = "Lost in Backpack: {} items (${})".format(len(lost_items), lost_val)
            lost_s = self._fonts["sm"].render(lost_msg, True, (240, 120, 120))
            surface.blit(lost_s, (40, loot_rect.bottom - 28))

        # 右侧：财务明细表
        fin_rect = pg.Rect(446, 100, 330, 434)
        pg.draw.rect(surface, (20, 26, 40), fin_rect, border_radius=8)
        pg.draw.rect(surface, (75, 95, 130), fin_rect, 1, border_radius=8)

        fh_surf = self._fonts["md"].render("FINANCIAL SUMMARY", True, (130, 220, 255))
        surface.blit(fh_surf, (464, 114))

        gross = int(self.result.get("gross_value", 0))
        safe_val = int(self.result.get("safe_value", 0))
        fee_amt = int(self.result.get("fee_amount", 0))
        bonus_amt = int(self.result.get("bonus_amount", 0))
        payout = int(self.result.get("net_value", 0))
        loadout_cost = int(self.result.get("loadout_cost", 0))
        net_profit = payout - loadout_cost
        updated_bal = int(self.result.get("updated_balance", self.stash_data["balance"]))

        rows = [
            ("Carried Loot Gross", "${}".format(gross), (225, 235, 245)),
            ("Safe Box Value", "${}".format(safe_val), (255, 215, 80)),
        ]
        if fee_amt > 0:
            fee_pct = int(round(float(self.result.get("fee_rate", 0.0)) * 100))
            rows.append(("Extraction Fee ({}%)".format(fee_pct), "-${}".format(fee_amt), (255, 135, 120)))
        elif bonus_amt > 0:
            bonus_pct = int(round(float(self.result.get("bonus_rate", 0.0)) * 100))
            rows.append(("Perfect Bonus (+{}%)".format(bonus_pct), "+${}".format(bonus_amt), (110, 240, 155)))
        elif not success:
            bp_lost = int(self.result.get("backpack_value", 0))
            rows.append(("Backpack Lost (MIA)", "-${}".format(bp_lost), (255, 110, 110)))
        else:
            rows.append(("Extraction Fee", "$0", (175, 190, 210)))

        rows.append(("Extracted Payout", "+${}".format(payout), (120, 240, 165)))
        rows.append(("Loadout Cost", "-${}".format(loadout_cost), (240, 160, 130)))

        y = 158
        for label, val, col in rows:
            ls = self._fonts["sm"].render(label, True, (175, 190, 215))
            vs = self._fonts["md"].render(val, True, col)
            surface.blit(ls, (464, y + 2))
            surface.blit(vs, (fin_rect.right - vs.get_width() - 18, y))
            y += 38

        pg.draw.line(surface, (80, 100, 135), (464, y + 6), (fin_rect.right - 18, y + 6), 1)
        y += 22

        profit_col = (110, 245, 150) if net_profit >= 0 else (255, 105, 105)
        profit_txt = "+${}".format(net_profit) if net_profit >= 0 else "-${}".format(-net_profit)
        np_label = self._fonts["md"].render("NET PROFIT", True, (225, 235, 245))
        np_val = self._fonts["xl"].render(profit_txt, True, profit_col)
        surface.blit(np_label, (464, y))
        surface.blit(np_val, (fin_rect.right - np_val.get_width() - 18, y - 4))

        y += 58
        bal_box = pg.Rect(462, y, 298, 72)
        pg.draw.rect(surface, (28, 36, 52), bal_box, border_radius=6)
        pg.draw.rect(surface, (245, 195, 65), bal_box, 2, border_radius=6)
        bl_s = self._fonts["sm"].render("UPDATED STASH BALANCE", True, (215, 225, 240))
        bv_s = self._fonts["xl"].render("${}".format(updated_bal), True, (255, 220, 80))
        surface.blit(bl_s, (476, y + 10))
        surface.blit(bv_s, (476, y + 34))

        # 底部操作引导
        hint = "[ENTER] Prep Room (Next Raid)    |    [ESC / BACKSPACE] Main Menu"
        hint_s = self._fonts["sm"].render(hint, True, (225, 235, 250))
        surface.blit(hint_s, ((surface.get_width() - hint_s.get_width()) // 2, 558))
