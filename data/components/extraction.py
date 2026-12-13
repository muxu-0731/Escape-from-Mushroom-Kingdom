# -*- coding: utf-8 -*-
"""
摸金模式撤离点定义与读条撤离控制模块。
注意：本模块严禁导入 data.setup，以便独立测试。
"""

import os
import pygame as pg


class ExtractionZone(object):
    """描述单个撤离区域（绿色撤离水管或终点完美撤离区）的规则与几何范围。"""

    def __init__(self, zone_id, label, rect, fee_rate=0.0, bonus_rate=0.0, is_pipe=True):
        self.zone_id = zone_id
        self.label = label
        self.rect = rect
        self.fee_rate = float(fee_rate)
        self.bonus_rate = float(bonus_rate)
        self.is_pipe = bool(is_pipe)


class ExtractionManager(object):
    """
    管理关卡内的撤离点标定、站立+按键 2.5 秒读条、受击/松手/离开打断逻辑及光柱标识绘制。
    """

    HOLD_DURATION_MS = 2500

    def __init__(self, hold_duration_ms=HOLD_DURATION_MS):
        self.hold_duration_ms = int(hold_duration_ms)
        self.zones = []
        self.active_zone = None
        self.holding = False
        self.progress_ms = 0
        self.interrupted_reason = ""
        self._last_update_time = None
        self._prev_hurt_invincible = False
        self._font = None

    def setup_from_pipes(self, pipe_group, flag_x=8504):
        """
        从 Level1.pipe_group 中选取第 3 根水管（Early Extract, 15% 手续费）
        与第 5 根水管（Deep Extract, 0% 手续费）作为读条撤离点，并登记终点旗杆信息。
        """
        self.zones = []
        sorted_pipes = sorted(pipe_group.sprites(), key=lambda sp: sp.rect.x)

        # 第 3 根水管 (pipe3, x=1973, y=366, w=83, h=170)
        if len(sorted_pipes) >= 3:
            p3 = sorted_pipes[2]
            self.zones.append(
                ExtractionZone(
                    zone_id="early_pipe",
                    label="Early Extract (-15% Fee)",
                    rect=p3.rect.copy(),
                    fee_rate=0.15,
                    bonus_rate=0.0,
                    is_pipe=True,
                )
            )

        # 第 5 根水管 (pipe5, x=6989, y=452, w=83, h=82)
        if len(sorted_pipes) >= 5:
            p5 = sorted_pipes[4]
            self.zones.append(
                ExtractionZone(
                    zone_id="deep_pipe",
                    label="Deep Extract (0% Fee)",
                    rect=p5.rect.copy(),
                    fee_rate=0.0,
                    bonus_rate=0.0,
                    is_pipe=True,
                )
            )

        self.perfect_zone = ExtractionZone(
            zone_id="perfect_flagpole",
            label="Perfect Extract (+20% Bonus)",
            rect=pg.Rect(int(flag_x), 0, 60, 600),
            fee_rate=0.0,
            bonus_rate=0.20,
            is_pipe=False,
        )

    def reset_progress(self):
        """重置读条状态。"""
        self.holding = False
        self.progress_ms = 0

    def get_progress_ratio(self):
        """返回 [0.0, 1.0] 范围内的当前读条进度。"""
        if self.hold_duration_ms <= 0:
            return 1.0
        return max(0.0, min(1.0, float(self.progress_ms) / float(self.hold_duration_ms)))

    @staticmethod
    def _is_standing_on_pipe(mario, zone_rect):
        """判定马里奥是否稳定站立在指定水管顶部。"""
        horiz_overlap = (
            mario.rect.right > (zone_rect.left + 8)
            and mario.rect.left < (zone_rect.right - 8)
        )
        vert_aligned = abs(mario.rect.bottom - zone_rect.top) <= 4
        stable_y = abs(mario.y_vel) <= 1.0
        valid_state = mario.state not in ("jump", "fall", "death jump", "flag pole")
        return horiz_overlap and vert_aligned and stable_y and valid_state

    def update(self, mario, keys, down_key_code, current_time):
        """
        每帧更新撤离站立检测、按键读条与受击打断逻辑。
        返回: None 或 {"extracted": True, "zone": ExtractionZone}
        """
        if self._last_update_time is None:
            dt = 0
        else:
            dt = max(0, min(100, int(current_time - self._last_update_time)))
        self._last_update_time = current_time

        self.interrupted_reason = ""

        # 受击检测：死亡、缩水变小过程，或刚进入 hurt_invincible 上升沿均立刻打断
        hurt_rising = bool(mario.hurt_invincible) and not self._prev_hurt_invincible
        self._prev_hurt_invincible = bool(mario.hurt_invincible)

        if mario.dead or mario.state in ("big to small", "death jump") or hurt_rising:
            if self.progress_ms > 0:
                self.interrupted_reason = "Extraction Interrupted: Damaged!"
            self.reset_progress()
            self.active_zone = None
            return None

        # 检查是否站在任意撤离水管上
        found_zone = None
        for zone in self.zones:
            if zone.is_pipe and self._is_standing_on_pipe(mario, zone.rect):
                found_zone = zone
                break

        if found_zone is None:
            if self.progress_ms > 0:
                self.interrupted_reason = "Extraction Cancelled: Left Zone"
            self.active_zone = None
            self.reset_progress()
            return None

        self.active_zone = found_zone

        # 按住下蹲键 (DOWN / S / 自定义 down 键) 或 E 键即可开始读条
        hold_pressed = bool(
            keys[down_key_code]
            or keys[pg.K_DOWN]
            or keys[pg.K_s]
            or keys[pg.K_e]
        )

        if hold_pressed:
            self.holding = True
            self.progress_ms = min(self.hold_duration_ms, self.progress_ms + dt)
            if self.progress_ms >= self.hold_duration_ms:
                return {"extracted": True, "zone": found_zone}
        else:
            if self.progress_ms > 0:
                self.interrupted_reason = "Extraction Cancelled: Key Released"
            self.reset_progress()

        return None

    def _get_font(self):
        if self._font is not None:
            return self._font
        try:
            if not pg.font.get_init():
                pg.font.init()
            local_font = os.path.join("resources", "fonts", "Fixedsys500c.ttf")
            if os.path.isfile(local_font):
                self._font = pg.font.Font(local_font, 14)
            else:
                self._font = pg.font.SysFont("arial", 14, bold=True)
        except Exception:
            self._font = pg.font.Font(None, 16)
        return self._font

    def draw_zone_markers(self, level_surface, current_time):
        """在关卡画布上的撤离水管上方绘制呼吸光柱与费率标识。"""
        font = self._get_font()
        pulse = (int(current_time) // 250) % 2 == 0
        beam_alpha = 70 if pulse else 42

        for zone in self.zones:
            if not zone.is_pipe:
                continue
            r = zone.rect
            beam_h = 95
            beam = pg.Surface((r.width - 12, beam_h), pg.SRCALPHA)
            beam_color = (70, 235, 130, beam_alpha) if zone.fee_rate == 0 else (90, 200, 255, beam_alpha)
            beam.fill(beam_color)
            level_surface.blit(beam, (r.x + 6, r.y - beam_h))

            tag_text = "EXIT 0% FEE" if zone.fee_rate == 0 else "EXIT -15%"
            tag_color = (110, 255, 150) if zone.fee_rate == 0 else (120, 220, 255)
            txt = font.render(tag_text, True, tag_color)
            tag_bg = pg.Surface((txt.get_width() + 10, txt.get_height() + 6), pg.SRCALPHA)
            tag_bg.fill((15, 22, 30, 185))
            pg.draw.rect(tag_bg, tag_color, tag_bg.get_rect(), 1)
            tag_bg.blit(txt, (5, 3))
            level_surface.blit(tag_bg, (r.centerx - tag_bg.get_width() // 2, r.y - beam_h - 24))
