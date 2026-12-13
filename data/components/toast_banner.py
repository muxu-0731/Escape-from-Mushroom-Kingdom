# -*- coding: utf-8 -*-
"""
通用轻量右上角 Toast 提示条组件。
注意：本模块禁止导入 data.setup 或在导入时触发 Pygame 窗口创建，以支持独立单元测试。
"""

import os
import pygame as pg


class ToastBanner(object):
    """负责在画面右上角绘制带半透明背景的操作反馈提示条。"""

    def __init__(self, default_duration_ms=2000):
        self.default_duration_ms = default_duration_ms
        self.message = ""
        self.is_error = False
        self.expire_time = 0
        self._font = None

    def show(self, message, is_error=False, duration_ms=None):
        """设置当前提示文案、错误状态与自动消失时间。"""
        self.message = str(message)
        self.is_error = bool(is_error)
        duration = self.default_duration_ms if duration_ms is None else int(duration_ms)
        now_ticks = pg.time.get_ticks() if pg.get_init() else 0
        self.expire_time = now_ticks + max(0, duration)

    def clear(self):
        """立即清空当前提示。"""
        self.message = ""
        self.is_error = False
        self.expire_time = 0

    def _get_font(self):
        """安全懒加载提示字体，避免缺少中文字体时产生方框乱码。"""
        if self._font is not None:
            return self._font

        try:
            if not pg.font.get_init():
                pg.font.init()

            local_font = os.path.join("resources", "fonts", "Fixedsys500c.ttf")
            if os.path.isfile(local_font):
                self._font = pg.font.Font(local_font, 16)
            else:
                self._font = pg.font.SysFont("arial", 16)
        except Exception:
            try:
                self._font = pg.font.Font(None, 20)
            except Exception:
                self._font = None
        return self._font

    def draw(self, screen):
        """在屏幕右上角绘制半透明提示框，超时后自动清除。"""
        if screen is None or not self.message:
            return

        now_ticks = pg.time.get_ticks() if pg.get_init() else 0
        if now_ticks > self.expire_time:
            self.message = ""
            return

        font = self._get_font()
        if font is None:
            return

        text_color = (255, 220, 220) if self.is_error else (235, 255, 235)
        bg_color = (80, 20, 20, 210) if self.is_error else (20, 26, 36, 200)
        border_color = (235, 80, 80) if self.is_error else (80, 220, 120)

        text_surf = font.render(self.message, True, text_color)
        pad_x, pad_y = 12, 8
        box_w = text_surf.get_width() + pad_x * 2
        box_h = text_surf.get_height() + pad_y * 2

        toast_surf = pg.Surface((box_w, box_h), pg.SRCALPHA)
        toast_surf.fill(bg_color)
        pg.draw.rect(toast_surf, border_color, toast_surf.get_rect(), 2)
        toast_surf.blit(text_surf, (pad_x, pad_y))

        dest_x = max(10, screen.get_width() - box_w - 14)
        dest_y = 14
        screen.blit(toast_surf, (dest_x, dest_y))
