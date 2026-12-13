# -*- coding: utf-8 -*-
"""
《蘑菇摸金计划》高价值猎犬（Hound）追击实体模块。
注意：本模块严禁导入 data.setup，以便编写独立单元测试。
"""

import math
import os
import pygame as pg


class Hound(pg.sprite.Sprite):
    """
    高价值警报猎犬：
    - 当携带总估值首次达到阈值时苏醒，从玩家后方生成并全图无视地形追击；
    - 累积承受 3 次火球或正上方踩踏后进入 5 秒眩晕状态，恢复追击时受击计数清零；
    - 处于追击状态触碰马里奥时，按标准受击判定结算（大/火马里奥降级并闪烁无敌，小马里奥触发 MIA）。
    """

    STATE_HUNTING = "hunting"
    STATE_STUNNED = "stunned"

    WIDTH = 38
    HEIGHT = 30

    def __init__(
        self,
        x=0.0,
        y=0.0,
        speed=3.4,
        max_hits=3,
        stun_duration_ms=5000,
        trigger_value=2000,
    ):
        super(Hound, self).__init__()
        self.speed = max(0.5, float(speed))
        self.max_hits = max(1, int(max_hits))
        self.stun_duration_ms = max(500, int(stun_duration_ms))
        self.trigger_value = max(1, int(trigger_value))

        self.spawned = False
        self.pos_x = float(x)
        self.pos_y = float(y)
        self.hits = 0
        self.state = self.STATE_HUNTING
        self.stun_end_time = 0
        self.hit_flash_end_time = 0
        self.stomp_grace_end_time = 0
        self.alert_until = 0
        self.facing_right = True

        self._font_sm = None
        self.image = pg.Surface((self.WIDTH, self.HEIGHT), pg.SRCALPHA)
        self.rect = self.image.get_rect(center=(int(round(self.pos_x)), int(round(self.pos_y))))
        self._refresh_image(0)

    def _ensure_font(self):
        if self._font_sm is not None:
            return
        try:
            if not pg.font.get_init():
                pg.font.init()
            local_font = os.path.join("resources", "fonts", "Fixedsys500c.ttf")
            if os.path.isfile(local_font):
                self._font_sm = pg.font.Font(local_font, 12)
            else:
                self._font_sm = pg.font.SysFont("arial", 12, bold=True)
        except Exception:
            try:
                self._font_sm = pg.font.Font(None, 15)
            except Exception:
                self._font_sm = None

    def wake_up(self, mario_x, mario_y, current_time, level_width=9500, offset_x=360):
        """达到高价值阈值时在马里奥后方苏醒生成。"""
        self.spawned = True
        self.hits = 0
        self.state = self.STATE_HUNTING
        self.stun_end_time = 0
        self.hit_flash_end_time = 0
        self.stomp_grace_end_time = 0
        self.alert_until = int(current_time) + 4500

        if mario_x >= offset_x + 40:
            spawn_x = float(mario_x - offset_x)
        else:
            spawn_x = float(min(level_width - 40, mario_x + offset_x))
        spawn_y = float(max(110, min(480, int(mario_y) - 48)))

        self.pos_x = spawn_x
        self.pos_y = spawn_y
        self.facing_right = mario_x >= self.pos_x
        self.rect.center = (int(round(self.pos_x)), int(round(self.pos_y)))
        self._refresh_image(current_time)

    def is_stunned(self, current_time):
        """判断是否仍处于眩晕状态；若眩晕到期则自动恢复追击并清零受击计数。"""
        if self.state != self.STATE_STUNNED:
            return False
        if int(current_time) >= self.stun_end_time:
            self.state = self.STATE_HUNTING
            self.hits = 0
            self.stun_end_time = 0
            return False
        return True

    def get_stun_remaining_ms(self, current_time):
        """返回剩余眩晕毫秒数（未眩晕时为 0）。"""
        if not self.is_stunned(current_time):
            return 0
        return max(0, int(self.stun_end_time - int(current_time)))

    def can_harm_mario(self, current_time):
        """仅已生成、非眩晕且不在踩踏弹起保护窗口内才可致死。"""
        if not self.spawned:
            return False
        if self.is_stunned(current_time):
            return False
        return int(current_time) >= self.stomp_grace_end_time

    def register_hit(self, current_time, stomp=False):
        """
        记录一次来自火球或正上方踩踏的伤害；
        累计达到 max_hits(3) 次时立即眩晕 stun_duration_ms(5000ms)。
        """
        now = int(current_time)
        if not self.spawned or self.is_stunned(now):
            return {"hit": False, "stunned_now": False, "hits": self.hits}

        self.hits += 1
        self.hit_flash_end_time = now + 200
        if stomp:
            self.stomp_grace_end_time = now + 300

        if self.hits >= self.max_hits:
            self.state = self.STATE_STUNNED
            self.stun_end_time = now + self.stun_duration_ms
            self._refresh_image(now)
            return {"hit": True, "stunned_now": True, "hits": self.hits}

        self._refresh_image(now)
        return {"hit": True, "stunned_now": False, "hits": self.hits}

    def update(self, target_x, target_y, current_time):
        """无视地形平滑追踪目标中心坐标；眩晕期间停止移动。"""
        if not self.spawned:
            return
        now = int(current_time)
        if self.is_stunned(now):
            self._refresh_image(now)
            return

        dx = float(target_x) - self.pos_x
        dy = float(target_y) - self.pos_y
        dist = math.hypot(dx, dy)
        if dist > 1e-4:
            step = min(self.speed, dist)
            self.pos_x += (dx / dist) * step
            self.pos_y += (dy / dist) * step
            if abs(dx) > 1.5:
                self.facing_right = dx > 0

        self.rect.center = (int(round(self.pos_x)), int(round(self.pos_y)))
        self._refresh_image(now)

    def _refresh_image(self, current_time):
        """使用纯 Pygame 矢量图形绘制猎犬本体（追击红紫 / 受击闪烁 / 眩晕灰暗）。"""
        now = int(current_time)
        stunned = self.state == self.STATE_STUNNED and now < self.stun_end_time
        flashing = (not stunned) and now < self.hit_flash_end_time

        surf = self.image
        surf.fill((0, 0, 0, 0))

        if stunned:
            body_col = (115, 120, 130)
            outline_col = (210, 210, 220)
            eye_col = (255, 220, 80)
            aura_col = (150, 150, 165, 65)
        elif flashing:
            body_col = (255, 245, 235)
            outline_col = (255, 110, 90)
            eye_col = (255, 45, 45)
            aura_col = (255, 180, 120, 120)
        else:
            body_col = (175, 28, 42)
            outline_col = (255, 95, 95)
            eye_col = (255, 235, 75)
            aura_col = (255, 45, 45, 85)

        # 幽灵光环
        pg.draw.ellipse(surf, aura_col, (1, 3, self.WIDTH - 2, self.HEIGHT - 4))
        # 躯干
        body_rect = pg.Rect(5, 10, 26, 15)
        pg.draw.rect(surf, body_col, body_rect, border_radius=6)
        pg.draw.rect(surf, outline_col, body_rect, 2, border_radius=6)

        # 头部与尖耳朝向
        if self.facing_right:
            head_rect = pg.Rect(20, 5, 15, 14)
            ear_pts = [(22, 6), (25, 0), (29, 6)]
            eye_pos = (30, 10)
            tail_pts = [(6, 15), (1, 9), (7, 12)]
        else:
            head_rect = pg.Rect(3, 5, 15, 14)
            ear_pts = [(9, 6), (13, 0), (16, 6)]
            eye_pos = (8, 10)
            tail_pts = [(32, 15), (37, 9), (31, 12)]

        pg.draw.polygon(surf, body_col, ear_pts)
        pg.draw.polygon(surf, outline_col, ear_pts, 1)
        pg.draw.polygon(surf, outline_col, tail_pts)
        pg.draw.rect(surf, body_col, head_rect, border_radius=4)
        pg.draw.rect(surf, outline_col, head_rect, 2, border_radius=4)

        if stunned:
            # 眩晕 X 眼
            ex, ey = eye_pos
            pg.draw.line(surf, eye_col, (ex - 2, ey - 2), (ex + 2, ey + 2), 2)
            pg.draw.line(surf, eye_col, (ex - 2, ey + 2), (ex + 2, ey - 2), 2)
        else:
            pg.draw.circle(surf, eye_col, eye_pos, 2)

        # 四肢爪影
        leg_offset = 0 if stunned else ((now // 90) % 2) * 2
        pg.draw.line(surf, outline_col, (10, 24), (10 - leg_offset, 29), 2)
        pg.draw.line(surf, outline_col, (26, 24), (26 + leg_offset, 29), 2)

    def draw(self, surface, current_time):
        """绘制猎犬本体及其头顶韧性/眩晕倒计时进度条。"""
        if not self.spawned:
            return
        now = int(current_time)
        self._refresh_image(now)
        surface.blit(self.image, self.rect)
        self._ensure_font()

        bar_w = 48
        cx = self.rect.centerx
        top_y = self.rect.top - 18

        if self.is_stunned(now):
            rem_ms = self.get_stun_remaining_ms(now)
            ratio = min(1.0, max(0.0, rem_ms / float(self.stun_duration_ms)))
            bg = pg.Rect(cx - bar_w // 2, top_y + 4, bar_w, 8)
            pg.draw.rect(surface, (24, 28, 36), bg, border_radius=3)
            fill_w = int((bar_w - 2) * ratio)
            if fill_w > 0:
                pg.draw.rect(surface, (255, 215, 70), (bg.x + 1, bg.y + 1, fill_w, 6), border_radius=2)
            pg.draw.rect(surface, (220, 225, 235), bg, 1, border_radius=3)
            if self._font_sm is not None:
                lbl = self._font_sm.render("STUN {:.1f}s".format(rem_ms / 1000.0), True, (255, 230, 120))
                surface.blit(lbl, (cx - lbl.get_width() // 2, top_y - 11))
        else:
            # 3 格受击进度指示（绿色表示已积攒眩晕点，红色表示剩余韧性）
            seg_w = 12
            gap = 3
            total_w = self.max_hits * seg_w + (self.max_hits - 1) * gap
            sx = cx - total_w // 2
            for idx in range(self.max_hits):
                col = (255, 215, 75) if idx < self.hits else (235, 65, 65)
                seg_rect = pg.Rect(sx + idx * (seg_w + gap), top_y + 6, seg_w, 5)
                pg.draw.rect(surface, col, seg_rect, border_radius=2)
                pg.draw.rect(surface, (25, 20, 24), seg_rect, 1, border_radius=2)
            if self.hits > 0 and self._font_sm is not None:
                lbl = self._font_sm.render("{}/{}".format(self.hits, self.max_hits), True, (255, 190, 95))
                surface.blit(lbl, (cx - lbl.get_width() // 2, top_y - 10))

    def export_save_state(self, current_time):
        """导出猎犬状态字典（眩晕以剩余毫秒数 stun_ttl 保存）。"""
        return {
            "spawned": bool(self.spawned),
            "x": round(float(self.pos_x), 2),
            "y": round(float(self.pos_y), 2),
            "hits": int(self.hits),
            "stun_ttl": int(self.get_stun_remaining_ms(current_time)),
            "facing_right": bool(self.facing_right),
        }

    def restore_save_state(self, data, current_time):
        """从存档字典反向恢复猎犬位置、受击次数与剩余眩晕时长。"""
        now = int(current_time)
        self.spawned = bool(data.get("spawned", False))
        self.pos_x = float(data.get("x", 0.0))
        self.pos_y = float(data.get("y", 0.0))
        self.hits = max(0, min(self.max_hits, int(data.get("hits", 0))))
        self.facing_right = bool(data.get("facing_right", True))

        stun_ttl = max(0, int(data.get("stun_ttl", 0)))
        if self.spawned and stun_ttl > 0:
            self.state = self.STATE_STUNNED
            self.stun_end_time = now + min(self.stun_duration_ms, stun_ttl)
        else:
            self.state = self.STATE_HUNTING
            self.stun_end_time = 0

        self.hit_flash_end_time = 0
        self.stomp_grace_end_time = 0
        self.alert_until = (now + 2500) if self.spawned else 0
        self.rect.center = (int(round(self.pos_x)), int(round(self.pos_y)))
        self._refresh_image(now)
