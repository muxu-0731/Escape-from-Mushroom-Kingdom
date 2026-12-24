# -*- coding: utf-8 -*-
"""
完全解耦的多槽位局内进度存档与读档管理器。
注意：本模块禁止导入 data.setup 或触发 Pygame 窗口创建，仅依赖 Python 标准库，以便独立单元测试。
"""

import copy
import json
import os
from datetime import datetime


class SaveManager(object):
    """负责 3 个独立槽位的 JSON 存档读写、Schema 合法性校验与异常容错。"""

    SCHEMA_VERSION = 1
    DEFAULT_SLOTS = 3

    def __init__(self, save_dir="saves", max_slots=DEFAULT_SLOTS):
        self.save_dir = save_dir
        self.max_slots = max_slots

    def get_slot_path(self, slot):
        """返回指定槽位对应的 JSON 文件路径。"""
        return os.path.join(self.save_dir, "slot_{}.json".format(slot))

    def _is_valid_slot(self, slot):
        return isinstance(slot, int) and not isinstance(slot, bool) and 1 <= slot <= self.max_slots

    @staticmethod
    def _is_number(val):
        return isinstance(val, (int, float)) and not isinstance(val, bool)

    def has_slot(self, slot):
        """检查指定槽位存档文件是否存在。"""
        if not self._is_valid_slot(slot):
            return False
        return os.path.isfile(self.get_slot_path(slot))

    def save_slot(self, slot, state_data):
        """
        将关卡状态字典序列化保存至指定槽位 JSON 文件。
        返回: (success: bool, message: str)
        """
        if not self._is_valid_slot(slot):
            return False, "Save Failed: Invalid Slot {}".format(slot)

        if not isinstance(state_data, dict):
            return False, "[Slot {}] Save Failed: Invalid Data".format(slot)

        payload = copy.deepcopy(state_data)
        game_info = payload.get("game_info", {}) if isinstance(payload.get("game_info"), dict) else {}
        level_info = payload.get("level", {}) if isinstance(payload.get("level"), dict) else {}

        payload["meta"] = {
            "version": self.SCHEMA_VERSION,
            "slot": slot,
            "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "game_mode": str(payload.get("game_mode", "classic")),
            "current_level": str(payload.get("current_level", "1-1")),
            "score": int(game_info.get("score", 0)) if self._is_number(game_info.get("score", 0)) else 0,
            "coins": int(game_info.get("coin total", 0)) if self._is_number(game_info.get("coin total", 0)) else 0,
            "lives": int(game_info.get("lives", 0)) if self._is_number(game_info.get("lives", 0)) else 0,
            "time": int(level_info.get("time", 0)) if self._is_number(level_info.get("time", 0)) else 0,
        }

        try:
            self._validate_payload(payload)
        except (KeyError, TypeError, ValueError) as exc:
            return False, "[Slot {}] Save Failed: {}".format(slot, exc)

        filepath = self.get_slot_path(slot)
        temp_path = "{}.tmp".format(filepath)
        try:
            os.makedirs(self.save_dir, exist_ok=True)
            with open(temp_path, "w", encoding="utf-8") as fp:
                json.dump(payload, fp, ensure_ascii=False, indent=2)
            os.replace(temp_path, filepath)
            return True, "[Slot {}] Save Success".format(slot)
        except (OSError, PermissionError, TypeError, ValueError) as exc:
            # 清理可能残留的临时文件
            try:
                if os.path.exists(temp_path):
                    os.remove(temp_path)
            except OSError:
                pass
            return False, "[Slot {}] Save Failed: {}".format(slot, str(exc)[:32])

    def load_slot(self, slot):
        """
        从指定槽位加载并校验 JSON 存档。
        返回: (success: bool, data: dict | None, message: str)
        """
        if not self._is_valid_slot(slot):
            return False, None, "Load Failed: Invalid Slot {}".format(slot)

        filepath = self.get_slot_path(slot)
        try:
            with open(filepath, "r", encoding="utf-8") as fp:
                data = json.load(fp)
        except FileNotFoundError:
            return False, None, "[Slot {}] Slot Empty".format(slot)
        except json.JSONDecodeError:
            return False, None, "[Slot {}] Load Failed: File Corrupted".format(slot)
        except (OSError, PermissionError, UnicodeDecodeError) as exc:
            return False, None, "[Slot {}] Load Failed: {}".format(slot, str(exc)[:32])

        try:
            self._validate_payload(data)
        except (KeyError, TypeError, ValueError) as exc:
            return False, None, "[Slot {}] Load Failed: {}".format(slot, exc)

        return True, data, "[Slot {}] Load Success".format(slot)

    def _validate_payload(self, data):
        """严格校验存档结构与关键数值合法性，防止损坏/非法数据导致运行时崩溃。"""
        if not isinstance(data, dict):
            raise TypeError("Root must be JSON object")

        for section in ("meta", "game_info", "camera", "mario", "level"):
            if section not in data or not isinstance(data[section], dict):
                raise KeyError("Missing section '{}'".format(section))

        meta = data["meta"]
        if meta.get("version") != self.SCHEMA_VERSION:
            raise ValueError("Unsupported version")

        # 校验 game_info 关键数值非负
        game_info = data["game_info"]
        for key in ("coin total", "score", "top score", "lives", "camera start x"):
            if key not in game_info or not self._is_number(game_info[key]):
                raise ValueError("Invalid game_info '{}'".format(key))
            if game_info[key] < 0:
                raise ValueError("Negative game_info '{}'".format(key))

        # 校验摄像机位置
        camera = data["camera"]
        if "viewport_x" not in camera or not self._is_number(camera["viewport_x"]):
            raise ValueError("Invalid camera.viewport_x")
        if camera["viewport_x"] < 0 or camera["viewport_x"] > 12000:
            raise ValueError("camera.viewport_x out of bounds")

        # 校验马里奥属性与 TTL
        mario = data["mario"]
        required_num_fields = (
            "x",
            "bottom",
            "x_vel",
            "y_vel",
            "invincible_ttl",
            "hurt_invincible_ttl",
            "fireball_cooldown_ttl",
        )
        for field in required_num_fields:
            if field not in mario or not self._is_number(mario[field]):
                raise ValueError("Invalid mario.{}".format(field))

        if mario["x"] < -100 or mario["x"] > 12000:
            raise ValueError("mario.x out of bounds")
        if mario["bottom"] < -200 or mario["bottom"] > 700:
            raise ValueError("mario.bottom out of bounds")
        for ttl_field in ("invincible_ttl", "hurt_invincible_ttl", "fireball_cooldown_ttl"):
            if mario[ttl_field] < 0:
                raise ValueError("Negative {}".format(ttl_field))

        for bool_field in (
            "facing_right",
            "crouching",
            "big",
            "fire",
            "invincible",
            "losing_invincibility",
            "hurt_invincible",
        ):
            if bool_field not in mario or not isinstance(mario[bool_field], bool):
                raise ValueError("Invalid mario.{}".format(bool_field))

        if not isinstance(mario.get("state"), str) or not mario["state"]:
            raise ValueError("Invalid mario.state")

        # 校验关卡快照字段
        level = data["level"]
        if "time" not in level or not self._is_number(level["time"]):
            raise ValueError("Invalid level.time")
        if level["time"] < 0 or level["time"] > 999:
            raise ValueError("level.time out of bounds")

        if "hud_tick_ttl" not in level or not self._is_number(level["hud_tick_ttl"]):
            raise ValueError("Invalid level.hud_tick_ttl")
        if level["hud_tick_ttl"] < 0 or level["hud_tick_ttl"] > 1000:
            raise ValueError("level.hud_tick_ttl out of bounds")

        for list_field in (
            "triggered_checkpoints",
            "bricks",
            "coin_boxes",
            "enemies",
            "shells",
            "powerups",
        ):
            if list_field not in level or not isinstance(level[list_field], list):
                raise ValueError("Invalid level.{}".format(list_field))

        # 校验动态实体条目结构
        for brick in level["bricks"]:
            if not isinstance(brick, dict) or not self._is_number(brick.get("spawn_index")):
                raise ValueError("Invalid brick entry")
        for box in level["coin_boxes"]:
            if not isinstance(box, dict) or not self._is_number(box.get("spawn_index")):
                raise ValueError("Invalid coin_box entry")
        for enemy in level["enemies"]:
            if not isinstance(enemy, dict) or not isinstance(enemy.get("name"), str):
                raise ValueError("Invalid enemy entry")
            if not self._is_number(enemy.get("x")) or not self._is_number(enemy.get("bottom")):
                raise ValueError("Invalid enemy coords")
        for shell in level["shells"]:
            if not isinstance(shell, dict) or not self._is_number(shell.get("x")) or not self._is_number(shell.get("bottom")):
                raise ValueError("Invalid shell coords")
        for powerup in level["powerups"]:
            if not isinstance(powerup, dict) or not isinstance(powerup.get("name"), str):
                raise ValueError("Invalid powerup entry")
            if not self._is_number(powerup.get("x")) or not self._is_number(powerup.get("y")):
                raise ValueError("Invalid powerup coords")

        # 可选摸金模式与多关卡字段校验（保持向后兼容旧版 1-1 经典存档）
        if "game_mode" in data and data["game_mode"] not in ("classic", "extraction"):
            raise ValueError("Invalid game_mode")
        if "current_level" in data and data["current_level"] not in ("1-1", "1-2", "1-3"):
            raise ValueError("Invalid current_level")
        if "level_sequence" in data and data["level_sequence"] is not None:
            seq = data["level_sequence"]
            if not isinstance(seq, list) or len(seq) == 0 or not all(s in ("1-1", "1-2", "1-3") for s in seq):
                raise ValueError("Invalid level_sequence")
        if "stage_index" in data and data["stage_index"] is not None:
            sidx = data["stage_index"]
            if not isinstance(sidx, int) or isinstance(sidx, bool) or sidx < 0:
                raise ValueError("Invalid stage_index")
            if "level_sequence" in data and isinstance(data["level_sequence"], list) and sidx >= len(data["level_sequence"]):
                raise ValueError("stage_index out of range")
        if "inventory" in data and data["inventory"] is not None:
            inv = data["inventory"]
            if not isinstance(inv, dict) or not isinstance(inv.get("backpack", []), list):
                raise ValueError("Invalid inventory section")
            safe_cap = inv.get("safe_capacity", 1)
            if not isinstance(safe_cap, int) or isinstance(safe_cap, bool) or safe_cap < 1 or safe_cap > 4:
                raise ValueError("Invalid inventory.safe_capacity")
            safe_items = inv.get("safe_items")
            if safe_items is not None:
                if not isinstance(safe_items, list):
                    raise ValueError("Invalid inventory.safe_items")
                for s_item in safe_items:
                    if not isinstance(s_item, dict) or not self._is_number(s_item.get("value")):
                        raise ValueError("Invalid inventory.safe_items entry")
            safe_box = inv.get("safe_box")
            if safe_box is not None:
                if not isinstance(safe_box, dict) or not self._is_number(safe_box.get("value")):
                    raise ValueError("Invalid inventory.safe_box")
            for item in inv.get("backpack", []):
                if not isinstance(item, dict) or not self._is_number(item.get("value")):
                    raise ValueError("Invalid inventory.backpack item")
        if "loadout_cost" in data:
            if not self._is_number(data["loadout_cost"]) or data["loadout_cost"] < 0:
                raise ValueError("Invalid loadout_cost")
        if "loot_items" in level:
            if not isinstance(level["loot_items"], list):
                raise ValueError("Invalid level.loot_items")
            for loot in level["loot_items"]:
                if not isinstance(loot, dict) or not self._is_number(loot.get("x")) or not self._is_number(loot.get("bottom")):
                    raise ValueError("Invalid loot_item entry")
        if "dropped_bricks" in level and not isinstance(level["dropped_bricks"], list):
            raise ValueError("Invalid level.dropped_bricks")
        if "moving_platforms" in level and not isinstance(level["moving_platforms"], list):
            raise ValueError("Invalid level.moving_platforms")
        if "hound" in level and level["hound"] is not None:
            hound = level["hound"]
            if not isinstance(hound, dict):
                raise ValueError("Invalid level.hound")
            if not isinstance(hound.get("spawned"), bool):
                raise ValueError("Invalid level.hound.spawned")
            for num_k in ("x", "y", "hits", "stun_ttl"):
                if num_k not in hound or not self._is_number(hound[num_k]):
                    raise ValueError("Invalid level.hound.{}".format(num_k))
            if hound["hits"] < 0 or hound["stun_ttl"] < 0:
                raise ValueError("Negative level.hound counter")
            if "pending_respawn_ttl" in hound and (
                not self._is_number(hound["pending_respawn_ttl"]) or hound["pending_respawn_ttl"] < 0
            ):
                raise ValueError("Invalid level.hound.pending_respawn_ttl")
