# -*- coding: utf-8 -*-
"""
移动平台组件（MovingPlatform）。
支持水平往返或垂直升降移动，每帧记录精确位移 (dx, dy) 以便马里奥站立时平滑跟随。
注意：本模块严禁导入 data.setup，以便独立单元测试。
"""

import pygame as pg


class MovingPlatform(pg.sprite.Sprite):
    """支持水平往返 (axis='x') 或垂直升降 (axis='y') 的移动平台。"""

    def __init__(
        self,
        x,
        y,
        width=96,
        height=20,
        axis="x",
        travel=120,
        speed=1.8,
        direction=1,
        theme="sunset",
        platform_index=0,
    ):
        super(MovingPlatform, self).__init__()
        self.start_x = float(x)
        self.start_y = float(y)
        self.pos_x = float(x)
        self.pos_y = float(y)
        self.width = int(width)
        self.height = int(height)
        self.axis = "y" if str(axis).lower() == "y" else "x"
        self.travel = max(0.0, float(travel))
        self.speed = max(0.2, float(speed))
        self.direction = 1 if int(direction) >= 0 else -1
        self.theme = str(theme)
        self.platform_index = int(platform_index)

        self.dx = 0
        self.dy = 0

        self.image = self._build_surface()
        self.rect = self.image.get_rect(topleft=(int(round(self.pos_x)), int(round(self.pos_y))))

    def _build_surface(self):
        """按关卡主题绘制高辨识度的像素风移动平台。"""
        surf = pg.Surface((self.width, self.height), pg.SRCALPHA)
        if self.theme == "underground":
            body_col = (68, 128, 168)
            hi_col = (155, 228, 255)
            rim_col = (24, 48, 72)
            rivet_col = (225, 245, 255)
        else:
            body_col = (188, 118, 46)
            hi_col = (255, 220, 128)
            rim_col = (72, 36, 16)
            rivet_col = (255, 244, 196)

        pg.draw.rect(surf, body_col, (0, 0, self.width, self.height), border_radius=4)
        pg.draw.rect(surf, hi_col, (2, 2, self.width - 4, 5), border_radius=2)
        for sx in range(12, self.width - 8, 20):
            pg.draw.circle(surf, rivet_col, (sx, self.height // 2 + 2), 2)
        pg.draw.rect(surf, rim_col, (0, 0, self.width, self.height), 2, border_radius=4)
        return surf

    def update(self):
        """推进平台位置并更新本帧整数像素增量 (dx, dy)。"""
        old_left = self.rect.left
        old_top = self.rect.top

        if self.travel > 0:
            if self.axis == "x":
                self.pos_x += self.speed * self.direction
                if self.pos_x >= self.start_x + self.travel:
                    self.pos_x = self.start_x + self.travel
                    self.direction = -1
                elif self.pos_x <= self.start_x:
                    self.pos_x = self.start_x
                    self.direction = 1
            else:
                self.pos_y += self.speed * self.direction
                if self.pos_y >= self.start_y + self.travel:
                    self.pos_y = self.start_y + self.travel
                    self.direction = -1
                elif self.pos_y <= self.start_y:
                    self.pos_y = self.start_y
                    self.direction = 1

        self.rect.left = int(round(self.pos_x))
        self.rect.top = int(round(self.pos_y))
        self.dx = self.rect.left - old_left
        self.dy = self.rect.top - old_top

    def export_save_state(self):
        """导出平台当前位置与方向用于 JSON 存档。"""
        return {
            "platform_index": int(self.platform_index),
            "pos_x": round(float(self.pos_x), 2),
            "pos_y": round(float(self.pos_y), 2),
            "direction": int(self.direction),
        }

    def restore_save_state(self, data):
        """从存档字典恢复平台位置与方向。"""
        self.pos_x = float(data.get("pos_x", self.start_x))
        self.pos_y = float(data.get("pos_y", self.start_y))
        self.direction = 1 if int(data.get("direction", 1)) >= 0 else -1
        self.dx = 0
        self.dy = 0
        self.rect.left = int(round(self.pos_x))
        self.rect.top = int(round(self.pos_y))
