# -*- coding: utf-8 -*-
"""
摸金模式独立战术 HUD 渲染组件（危险等级、总估值、安全箱+6格背包、撤离读条）。
注意：本模块严禁导入 data.setup，使用 pg.font.Font 安全回退绘制叠加层。
"""

import os
import pygame as pg


class LootHUD(object):
    """负责绘制《蘑菇摸金计划》局内战术界面与撤离进度条。"""

    def __init__(self, loot_manager):
        self.loot_manager = loot_manager
        self._font_sm = None
        self._font_md = None
        self._font_lg = None

    def _ensure_fonts(self):
        if self._font_sm is not None:
            return
        try:
            if not pg.font.get_init():
                pg.font.init()
            local_font = os.path.join("resources", "fonts", "Fixedsys500c.ttf")
            if os.path.isfile(local_font):
                self._font_sm = pg.font.Font(local_font, 12)
                self._font_md = pg.font.Font(local_font, 15)
                self._font_lg = pg.font.Font(local_font, 18)
            else:
                self._font_sm = pg.font.SysFont("arial", 12, bold=True)
                self._font_md = pg.font.SysFont("arial", 15, bold=True)
                self._font_lg = pg.font.SysFont("arial", 18, bold=True)
        except Exception:
            self._font_sm = pg.font.Font(None, 15)
            self._font_md = pg.font.Font(None, 18)
            self._font_lg = pg.font.Font(None, 22)

    @staticmethod
    def _abbreviate_name(name, max_len=7):
        parts = str(name).split()
        if len(parts) >= 2:
            short = parts[0][:3] + "." + parts[-1][:3]
        else:
            short = str(name)[:max_len]
        return short[:max_len]

    def draw(
        self,
        surface,
        mario,
        viewport,
        inventory,
        extraction_manager,
        hound=None,
        current_time=0,
        stage_index=0,
        total_stages=3,
        current_level="1-1",
        hound_pending_ms=0,
    ):
        """在主屏上绘制顶部战术区状态、猎犬警报、底部背包栏以及头顶撤离进度条。"""
        self._ensure_fonts()
        self._draw_top_tactical_bar(
            surface,
            mario,
            inventory,
            hound,
            current_time,
            stage_index=stage_index,
            total_stages=total_stages,
            current_level=current_level,
            hound_pending_ms=hound_pending_ms,
        )
        self._draw_hound_alert_banner(surface, hound, current_time)
        self._draw_bottom_inventory_bar(surface, inventory)
        self._draw_extraction_bar(surface, mario, viewport, extraction_manager)

    def _draw_top_tactical_bar(
        self,
        surface,
        mario,
        inventory,
        hound=None,
        current_time=0,
        stage_index=0,
        total_stages=3,
        current_level="1-1",
        hound_pending_ms=0,
    ):
        """在原有 OverheadInfo 下方绘制拼接阶段进度、危险等级、猎犬状态与携带估值条。"""
        zone_label, zone_color = self.loot_manager.get_zone_info(stage_index, mario.rect.centerx)
        stage_text = "STAGE {}/{} [{}] | {}".format(
            int(stage_index) + 1, int(total_stages), current_level, zone_label
        )

        total_val = inventory.get_total_value()
        safe_val = inventory.get_safe_value()

        bar_w = surface.get_width() - 24
        bar_h = 26
        bar = pg.Surface((bar_w, bar_h), pg.SRCALPHA)
        bar.fill((16, 20, 30, 180))
        hound_active = hound is not None and hound.spawned
        border_col = (245, 65, 65) if (hound_active and not hound.is_stunned(current_time)) else (
            (255, 70, 95) if stage_index >= 2 else (
                (220, 115, 70) if stage_index == 1 else (75, 150, 210)
            )
        )
        pg.draw.rect(bar, border_col, bar.get_rect(), 1, border_radius=4)

        zone_surf = self._font_sm.render(stage_text, True, zone_color)
        total_surf = self._font_md.render("TOTAL: ${}".format(total_val), True, (255, 225, 110))
        safe_surf = self._font_md.render("SAFE: ${}".format(safe_val), True, (255, 195, 65))

        if hound_active:
            if hound.is_stunned(current_time):
                rem_s = hound.get_stun_remaining_ms(current_time) / 1000.0
                mid_text = "HOUND STUN {:.1f}s".format(rem_s)
                mid_col = (255, 225, 95)
            else:
                mid_text = "HOUND ({}/{})".format(hound.hits, hound.max_hits)
                mid_col = (255, 95, 95)
        elif hound_pending_ms > 0:
            mid_text = "HOUND IN {:.1f}s".format(hound_pending_ms / 1000.0)
            mid_col = (255, 145, 75)
        else:
            trig = getattr(self.loot_manager, "hound_trigger_value", 2000)
            mid_text = "C:Fire | >${}".format(trig)
            mid_col = (175, 210, 235)
        mid_surf = self._font_sm.render(mid_text, True, mid_col)

        bar.blit(zone_surf, (8, 6))
        right_edge = bar_w - safe_surf.get_width() - total_surf.get_width() - 26
        mid_x = max(zone_surf.get_width() + 18, min(right_edge - mid_surf.get_width() - 8, (bar_w - mid_surf.get_width()) // 2 + 24))
        bar.blit(mid_surf, (mid_x, 6))
        bar.blit(safe_surf, (bar_w - safe_surf.get_width() - total_surf.get_width() - 22, 4))
        bar.blit(total_surf, (bar_w - total_surf.get_width() - 10, 4))
        surface.blit(bar, (12, 84))

    def _draw_hound_alert_banner(self, surface, hound, current_time):
        """猎犬苏醒时在顶部弹出醒目的红色闪烁警报条。"""
        if hound is None or not hound.spawned:
            return
        if int(current_time) >= getattr(hound, "alert_until", 0):
            return
        pulse = (int(current_time) // 220) % 2 == 0
        txt = "DANGER: THE HOUND IS HUNTING YOU!  (C: Shoot x3 / Stomp x3)"
        text_surf = self._font_md.render(txt, True, (255, 245, 245))
        box_w = min(surface.get_width() - 24, text_surf.get_width() + 28)
        box_h = 26
        box = pg.Surface((box_w, box_h), pg.SRCALPHA)
        box.fill((145, 18, 24, 215) if pulse else (95, 16, 22, 195))
        pg.draw.rect(box, (255, 215, 85) if pulse else (255, 80, 80), box.get_rect(), 2, border_radius=5)
        box.blit(text_surf, ((box_w - text_surf.get_width()) // 2, 4))
        surface.blit(box, ((surface.get_width() - box_w) // 2, 114))

    def _draw_bottom_inventory_bar(self, surface, inventory):
        """在屏幕底端绘制动态格数（1 或 2 格）金色安全箱 + 6 格背包槽位。"""
        panel_w = 788
        panel_h = 52
        panel = pg.Surface((panel_w, panel_h), pg.SRCALPHA)
        panel.fill((14, 18, 26, 205))
        pg.draw.rect(panel, (95, 110, 140), panel.get_rect(), 1, border_radius=6)

        safe_cap = max(1, int(getattr(inventory, "safe_capacity", 1)))
        bag_cap = max(1, int(getattr(inventory, "backpack_capacity", 6)))
        total_slots = safe_cap + bag_cap

        tip_area_w = 88
        left_pad = 8
        gap = 4
        avail_w = panel_w - left_pad - tip_area_w - 6
        slot_w = max(68, (avail_w - gap * (total_slots - 1)) // total_slots)

        cur_x = left_pad
        safe_items = getattr(inventory, "safe_items", [])
        for i in range(safe_cap):
            item = safe_items[i] if i < len(safe_items) else None
            title = "SAFE BOX" if safe_cap == 1 else "SAFE {}".format(i + 1)
            self._draw_slot_box(
                panel,
                x=cur_x,
                y=5,
                w=slot_w,
                h=42,
                title=title,
                item=item,
                default_border=(245, 195, 55),
                title_color=(255, 215, 80),
                is_safe=True,
            )
            cur_x += slot_w + gap

        # 安全箱与普通背包之间略加分隔空隙
        cur_x += 2
        for i in range(bag_cap):
            item = inventory.backpack[i] if i < len(inventory.backpack) else None
            self._draw_slot_box(
                panel,
                x=cur_x,
                y=5,
                w=slot_w,
                h=42,
                title="BAG {}".format(i + 1),
                item=item,
                default_border=(105, 115, 135),
                title_color=(175, 185, 205),
                is_safe=False,
            )
            cur_x += slot_w + gap

        # 右侧操作提示
        tip_x = panel_w - tip_area_w + 2
        tip1 = self._font_sm.render("EXIT PIPE:", True, (130, 235, 165))
        tip2 = self._font_sm.render("Hold S/E", True, (220, 230, 240))
        panel.blit(tip1, (tip_x, 10))
        panel.blit(tip2, (tip_x, 28))

        surface.blit(panel, ((surface.get_width() - panel_w) // 2, surface.get_height() - panel_h - 4))

    def _draw_slot_box(self, panel, x, y, w, h, title, item, default_border, title_color, is_safe=False):
        rect = pg.Rect(x, y, w, h)
        if item is not None:
            rarity = item.get("rarity", "common")
            r_col = self.loot_manager.get_rarity_color(rarity)
            # 安全箱保留金框高光，背包使用稀有度色框
            border = default_border if is_safe else r_col
            pg.draw.rect(panel, (28, 34, 48, 235), rect, border_radius=4)
            pg.draw.rect(panel, border, rect, 2, border_radius=4)
            # 左侧色标条
            pg.draw.rect(panel, r_col, (x + 3, y + 3, 4, h - 6), border_radius=2)

            max_chars = 7 if w < 86 else 8
            name_txt = self._abbreviate_name(item["name"], max_len=max_chars)
            val_txt = "${}".format(item["value"])
            s1 = self._font_sm.render(name_txt, True, r_col)
            s2 = self._font_sm.render(val_txt, True, (250, 240, 175))
            panel.blit(s1, (x + 9, y + 5))
            panel.blit(s2, (x + 9, y + 22))
        else:
            pg.draw.rect(panel, (20, 24, 34, 190), rect, border_radius=4)
            pg.draw.rect(panel, default_border, rect, 1, border_radius=4)
            s_title = self._font_sm.render(title, True, title_color)
            s_empty = self._font_sm.render("EMPTY", True, (105, 115, 130))
            panel.blit(s_title, (x + 5, y + 5))
            panel.blit(s_empty, (x + 5, y + 22))

    def _draw_extraction_bar(self, surface, mario, viewport, extraction_manager):
        """当马里奥站在撤离水管上时，在其头顶绘制操作提示与 2.5 秒进度条。"""
        zone = extraction_manager.active_zone
        if zone is None:
            return

        screen_x = mario.rect.centerx - viewport.x
        screen_y = max(118, mario.rect.top - 48)

        bar_w = 190
        bar_h = 30
        box_x = max(10, min(surface.get_width() - bar_w - 10, screen_x - bar_w // 2))
        box_y = screen_y

        box = pg.Surface((bar_w, bar_h), pg.SRCALPHA)
        box.fill((16, 22, 32, 220))

        ratio = extraction_manager.get_progress_ratio()
        if extraction_manager.holding and ratio > 0:
            border_col = (80, 235, 130)
            fill_w = int((bar_w - 8) * ratio)
            pg.draw.rect(box, (45, 75, 55), (4, 16, bar_w - 8, 10), border_radius=3)
            if fill_w > 0:
                pg.draw.rect(box, (80, 235, 130), (4, 16, fill_w, 10), border_radius=3)
            sec = extraction_manager.progress_ms / 1000.0
            label = "EXTRACTING {:.1f}s/2.5s".format(sec)
            txt = self._font_sm.render(label, True, (220, 255, 230))
            box.blit(txt, (6, 2))
        else:
            border_col = (100, 210, 255)
            txt1 = self._font_sm.render(zone.label[:24], True, (140, 225, 255))
            txt2 = self._font_sm.render("Hold DOWN/S/E to Extract", True, (240, 245, 255))
            box.blit(txt1, (6, 2))
            box.blit(txt2, (6, 15))

        pg.draw.rect(box, border_col, box.get_rect(), 2, border_radius=4)
        surface.blit(box, (box_x, box_y))
