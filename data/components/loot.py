# -*- coding: utf-8 -*-
"""
摸金模式战利品掉落配置加载、掉落物物理实体与头顶彩色飘字组件。
注意：本模块严禁导入 data.setup，以便独立测试。
"""

import copy
import json
import os
import random
import pygame as pg


DEFAULT_LOOT_CONFIG = {
    "hound_trigger_value": 2000,
    "hound_speed": 3.4,
    "hound_max_hits": 3,
    "hound_stun_ms": 5000,
    "extraction_time_limit": 270,
    "rarities": {
        "common": {"label": "Common", "color": [235, 235, 235]},
        "uncommon": {"label": "Uncommon", "color": [90, 225, 110]},
        "rare": {"label": "Rare", "color": [80, 175, 255]},
        "epic": {"label": "Epic", "color": [195, 105, 255]},
        "legendary": {"label": "Legendary", "color": [255, 200, 45]},
        "mythic": {"label": "Mythic", "color": [255, 70, 70]},
    },
    "items": [
        {"id": "rusty_coin", "name": "Rusty Coin", "rarity": "common", "value": 50},
        {"id": "herb_mushroom", "name": "Herb Mushroom", "rarity": "uncommon", "value": 150},
        {"id": "sapphire_brick", "name": "Sapphire Brick", "rarity": "rare", "value": 400},
        {"id": "koopa_gold_tooth", "name": "Koopa Gold Tooth", "rarity": "epic", "value": 850},
        {"id": "star_shard", "name": "Star Shard", "rarity": "legendary", "value": 1600},
        {"id": "princess_crown", "name": "Princess Crown", "rarity": "mythic", "value": 3500},
    ],
    "drop_weights": {
        "brick": {"rusty_coin": 45, "herb_mushroom": 30, "sapphire_brick": 15, "koopa_gold_tooth": 8, "star_shard": 2},
        "coin_box": {"herb_mushroom": 25, "sapphire_brick": 35, "koopa_gold_tooth": 25, "star_shard": 12, "princess_crown": 3},
        "enemy_low": {"rusty_coin": 45, "herb_mushroom": 35, "sapphire_brick": 15, "koopa_gold_tooth": 5},
        "enemy_high": {"sapphire_brick": 20, "koopa_gold_tooth": 35, "star_shard": 30, "princess_crown": 15},
    },
}


class LootManager(object):
    """负责加载战利品配置并按来源和危险区坐标抽取掉落物。"""

    def __init__(self, config_path=None, high_risk_x=4500):
        if config_path is None:
            config_path = os.path.join("data", "loot_config.json")
        self.config_path = config_path
        self.high_risk_x = int(high_risk_x)
        self.config = self._load_config(config_path)
        self.rarities = self.config.get("rarities", DEFAULT_LOOT_CONFIG["rarities"])
        self.items_by_id = {
            item["id"]: item for item in self.config.get("items", DEFAULT_LOOT_CONFIG["items"])
        }
        self.drop_weights = self.config.get("drop_weights", DEFAULT_LOOT_CONFIG["drop_weights"])
        self.hound_trigger_value = max(1, int(self.config.get("hound_trigger_value", 2000)))
        self.hound_speed = max(0.5, float(self.config.get("hound_speed", 3.4)))
        self.hound_max_hits = max(1, int(self.config.get("hound_max_hits", 3)))
        self.hound_stun_ms = max(500, int(self.config.get("hound_stun_ms", 5000)))
        self.extraction_time_limit = max(30, int(self.config.get("extraction_time_limit", 270)))

    def get_hound_config(self):
        """返回猎犬机制相关配置参数字典。"""
        return {
            "trigger_value": self.hound_trigger_value,
            "speed": self.hound_speed,
            "max_hits": self.hound_max_hits,
            "stun_ms": self.hound_stun_ms,
        }

    @staticmethod
    def _load_config(config_path):
        """读取 JSON 配置，缺失或损坏时安全回退到内置默认配置。"""
        try:
            with open(config_path, "r", encoding="utf-8") as fp:
                data = json.load(fp)
            if isinstance(data, dict) and "items" in data and "drop_weights" in data:
                return data
        except Exception as exc:
            print("[LootManager] Fallback to default loot config ({})".format(exc))
        return copy.deepcopy(DEFAULT_LOOT_CONFIG)

    def is_high_risk(self, x):
        """判断坐标是否处于后半段高危区（x > 4500）。"""
        return x > self.high_risk_x

    def get_rarity_color(self, rarity):
        """获取稀有度对应的 RGB 颜色元组。"""
        info = self.rarities.get(rarity, {})
        color = info.get("color", [235, 235, 235])
        return (int(color[0]), int(color[1]), int(color[2]))

    def get_zone_info(self, stage_index=0, x=0):
        """按拼接阶段返回风险等级文案与配色（STAGE 1 NORMAL / STAGE 2 HIGH-RISK / STAGE 3 EXTREME）。"""
        s_idx = int(stage_index)
        if s_idx >= 2:
            return "ZONE: EXTREME", (255, 70, 95)
        if s_idx == 1 or self.is_high_risk(x):
            return "ZONE: HIGH-RISK", (255, 130, 80)
        return "ZONE: NORMAL", (110, 245, 145)

    def roll_loot(self, source, spawn_x, stage_index=0):
        """
        根据掉落来源、触发点 x 坐标与拼接阶段（0/1/2）按梯度抽取一件战利品字典。
        source: "brick" | "coin_box" | "enemy" | "enemy_low" | "enemy_high"
        """
        s_idx = max(0, min(2, int(stage_index)))
        high_risk = self.is_high_risk(spawn_x) or s_idx >= 1
        if source == "enemy":
            table_key = "enemy_high" if high_risk else "enemy_low"
        elif source == "coin_box":
            table_key = "enemy_high" if high_risk else "coin_box"
        else:
            table_key = source if source in self.drop_weights else "brick"

        raw_weights = self.drop_weights.get(table_key, {})
        candidates = []
        weights = []
        for item_id, w in raw_weights.items():
            if item_id in self.items_by_id and w > 0:
                item = self.items_by_id[item_id]
                rarity = item.get("rarity", "common")
                effective_w = float(w)

                if s_idx == 0:
                    if high_risk and table_key == "brick" and rarity in ("rare", "epic", "legendary", "mythic"):
                        effective_w *= 2.5
                elif s_idx == 1:
                    if rarity in ("common", "uncommon"):
                        effective_w *= 0.65
                    elif rarity in ("rare", "epic"):
                        effective_w *= 1.6
                    elif rarity in ("legendary", "mythic"):
                        effective_w *= 2.0
                else:
                    # STAGE 3 EXTREME：极危核心区大幅提高紫/金/大红掉率
                    if rarity in ("common", "uncommon"):
                        effective_w *= 0.3
                    elif rarity == "rare":
                        effective_w *= 1.1
                    elif rarity == "epic":
                        effective_w *= 2.5
                    elif rarity == "legendary":
                        effective_w *= 3.5
                    elif rarity == "mythic":
                        effective_w *= 4.8

                candidates.append(item)
                weights.append(effective_w)

        if not candidates:
            candidates = list(self.items_by_id.values())
            weights = [1.0] * len(candidates)

        chosen = random.choices(candidates, weights=weights, k=1)[0]
        return copy.deepcopy(chosen)


class LootItem(pg.sprite.Sprite):
    """摸金模式可拾取战利品实体，具备弹跳散射、重力落地与放宽后的离屏保留阈值。"""

    def __init__(self, x, y, item_data, rarity_color, x_vel=None, y_vel=None):
        super(LootItem, self).__init__()
        self.item_data = copy.deepcopy(item_data)
        self.rarity_color = tuple(rarity_color)
        self.image = self._build_icon_surface()
        self.rect = self.image.get_rect()
        self.rect.centerx = int(x)
        self.rect.bottom = int(y)

        self.x_vel = float(random.uniform(-1.8, 1.8) if x_vel is None else x_vel)
        self.y_vel = float(-8.5 if y_vel is None else y_vel)
        self.gravity = 0.48
        self.max_y_vel = 9.0
        self.on_ground = False

    def _build_icon_surface(self):
        """绘制带品级光晕边框的高辨识度像素战利品图标。"""
        size = 26
        surf = pg.Surface((size, size), pg.SRCALPHA)
        r, g, b = self.rarity_color

        # 外圈半透明光晕 + 深色底座 + 品级双层边框
        surf.fill((0, 0, 0, 0))
        pg.draw.rect(surf, (r, g, b, 90), (0, 0, size, size), border_radius=5)
        pg.draw.rect(surf, (22, 24, 34, 235), (2, 2, size - 4, size - 4), border_radius=4)
        pg.draw.rect(surf, (r, g, b, 255), (2, 2, size - 4, size - 4), 2, border_radius=4)

        # 按价值/品级绘制差异化中心标志
        rarity = self.item_data.get("rarity", "common")
        cx, cy = size // 2, size // 2
        if rarity in ("legendary", "mythic"):
            # 星芒 / 皇冠菱形
            pts = [(cx, 5), (cx + 3, cy - 2), (size - 5, cy), (cx + 3, cy + 2),
                   (cx, size - 5), (cx - 3, cy + 2), (5, cy), (cx - 3, cy - 2)]
            pg.draw.polygon(surf, (r, g, b), pts)
            pg.draw.circle(surf, (255, 255, 230), (cx, cy), 3)
        elif rarity in ("rare", "epic"):
            # 切面宝石菱形
            pts = [(cx, 6), (size - 6, cy), (cx, size - 6), (6, cy)]
            pg.draw.polygon(surf, (r, g, b), pts)
            pg.draw.polygon(surf, (255, 255, 255), [(cx, 8), (cx + 3, cy), (cx, cy)], 1)
        else:
            # 物资圆币 / 箱块
            pg.draw.circle(surf, (r, g, b), (cx, cy), 6)
            pg.draw.circle(surf, (255, 255, 255), (cx - 2, cy - 2), 2)

        return surf

    def update(self, solid_group, viewport, level_width=9500):
        """更新掉落物抛物线与地面碰撞；仅当掉入深坑或超出关卡世界边界时才销毁。"""
        # 水平位移与障碍反弹
        self.rect.x += round(self.x_vel)
        x_hit = pg.sprite.spritecollideany(self, solid_group)
        if x_hit:
            if self.x_vel > 0:
                self.rect.right = x_hit.rect.left
            elif self.x_vel < 0:
                self.rect.left = x_hit.rect.right
            self.x_vel = -self.x_vel * 0.5

        # 垂直重力与落地停稳
        if not self.on_ground:
            self.y_vel = min(self.max_y_vel, self.y_vel + self.gravity)

        self.rect.y += round(self.y_vel)
        y_hit = pg.sprite.spritecollideany(self, solid_group)
        if y_hit:
            if self.y_vel >= 0:
                self.rect.bottom = y_hit.rect.top
                self.y_vel = 0
                self.on_ground = True
                # 落地后迅速减速停稳，方便马里奥拾取
                self.x_vel *= 0.7
                if abs(self.x_vel) < 0.25:
                    self.x_vel = 0.0
            else:
                self.rect.top = y_hit.rect.bottom
                self.y_vel = 1.0
        else:
            self.rect.y += 1
            if pg.sprite.spritecollideany(self, solid_group) is None:
                self.on_ground = False
            self.rect.y -= 1

        # 支持双向自由镜头：不随 viewport.x 左移销毁遗留物资，仅掉坑或越出世界边界才清理
        if (
            self.rect.y > (viewport.bottom + 100)
            or self.rect.right < 0
            or self.rect.left > int(level_width)
        ):
            self.kill()


class FloatingText(object):
    """拾取物资或打断撤离时在世界/屏幕坐标飘起的彩色提示字。"""

    _font = None

    def __init__(self, x, y, text, color, current_time, duration_ms=1100):
        self.x = float(x)
        self.y = float(y)
        self.text = str(text)
        self.color = tuple(color)
        self.start_time = current_time
        self.duration_ms = int(duration_ms)
        self.alive = True
        self._surface = self._render_surface()

    @classmethod
    def _get_font(cls):
        if cls._font is not None:
            return cls._font
        try:
            if not pg.font.get_init():
                pg.font.init()
            local_font = os.path.join("resources", "fonts", "Fixedsys500c.ttf")
            if os.path.isfile(local_font):
                cls._font = pg.font.Font(local_font, 15)
            else:
                cls._font = pg.font.SysFont("arial", 15, bold=True)
        except Exception:
            cls._font = pg.font.Font(None, 18)
        return cls._font

    def _render_surface(self):
        font = self._get_font()
        fg = font.render(self.text, True, self.color)
        shadow = font.render(self.text, True, (15, 15, 20))
        surf = pg.Surface((fg.get_width() + 2, fg.get_height() + 2), pg.SRCALPHA)
        surf.blit(shadow, (2, 2))
        surf.blit(fg, (0, 0))
        return surf

    def update(self, current_time):
        elapsed = current_time - self.start_time
        if elapsed >= self.duration_ms:
            self.alive = False
            return
        self.y -= 0.7

    def draw(self, level_surface):
        if not self.alive:
            return
        dest_x = int(self.x - self._surface.get_width() // 2)
        dest_y = int(self.y)
        level_surface.blit(self._surface, (dest_x, dest_y))
