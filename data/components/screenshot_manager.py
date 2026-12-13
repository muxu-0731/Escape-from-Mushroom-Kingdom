# -*- coding: utf-8 -*-
"""
完全解耦的游戏窗口截图存档模块。
注意：本模块禁止导入 data.setup 或触发 Pygame 窗口创建，以支持独立单元测试。
"""

import os
from datetime import datetime
import pygame as pg
from .toast_banner import ToastBanner


class ScreenshotManager(object):
    """负责游戏画面截图保存，并复用 ToastBanner 渲染右上角提示。"""

    def __init__(self, save_dir="screenshots", toast_duration_ms=2000, toast=None):
        self.save_dir = save_dir
        self.toast_duration_ms = toast_duration_ms
        self.toast = toast if toast is not None else ToastBanner(toast_duration_ms)
        self.last_saved_path = None
        self.last_error = None

    @property
    def toast_message(self):
        return self.toast.message

    @toast_message.setter
    def toast_message(self, value):
        self.toast.message = value

    @property
    def toast_is_error(self):
        return self.toast.is_error

    @property
    def toast_expire_time(self):
        return self.toast.expire_time

    def capture(self, screen):
        """
        将当前游戏画布保存为带毫秒时间戳的 PNG 图片。
        发生权限或磁盘写入异常时安全捕获并反馈至提示条，不中断主循环。
        """
        if screen is None:
            self.toast.show("Screenshot failed: invalid screen", is_error=True, duration_ms=self.toast_duration_ms)
            self.last_error = "invalid screen surface"
            return None

        try:
            os.makedirs(self.save_dir, exist_ok=True)
            now = datetime.now()
            filename = "mario_{}_{:03d}.png".format(
                now.strftime("%Y%m%d_%H%M%S"),
                now.microsecond // 1000,
            )
            filepath = os.path.join(self.save_dir, filename)
            pg.image.save(screen, filepath)

            self.last_saved_path = filepath
            self.last_error = None
            self.toast.show("Saved: {}".format(filename), is_error=False, duration_ms=self.toast_duration_ms)
            return filepath
        except Exception as exc:
            self.last_error = str(exc)
            short_err = str(exc).replace("\n", " ")[:36]
            self.toast.show("Save failed: {}".format(short_err), is_error=True, duration_ms=self.toast_duration_ms)
            print("[ScreenshotManager] Failed to save screenshot: {}".format(exc))
            return None

    def draw_toast(self, screen):
        """委托通用 ToastBanner 绘制提示框。"""
        self.toast.draw(screen)
