# -*- coding: utf-8 -*-
"""
纯 Python 战利品背包与安全箱管理模块。
注意：本模块严禁导入 data.setup 或 pygame，以便后续编写独立单元测试。
"""

import copy


class Inventory(object):
    """
    摸金模式容器：支持动态安全箱格数（默认 1 格，扩容后 2 格）+ 普通背包（默认 6 格）。
    支持拾取时自动择优入安全箱、满包自动替换最便宜物品以及撤离结算与序列化。
    """

    DEFAULT_BACKPACK_CAPACITY = 6
    DEFAULT_SAFE_CAPACITY = 1

    def __init__(self, max_slots=DEFAULT_BACKPACK_CAPACITY, safe_capacity=DEFAULT_SAFE_CAPACITY, backpack_capacity=None):
        cap = backpack_capacity if backpack_capacity is not None else max_slots
        self.backpack_capacity = max(1, int(cap))
        self.max_slots = self.backpack_capacity
        self.safe_capacity = max(1, int(safe_capacity))
        self.safe_items = []
        self.backpack = []

    @property
    def safe_box(self):
        """兼容单格访问属性：返回安全箱中价值最高的物品（空则 None）。"""
        return self.safe_items[0] if self.safe_items else None

    @staticmethod
    def _normalize_item(item):
        """校验并规范化战利品字典，避免引用污染。"""
        if not isinstance(item, dict):
            raise TypeError("Loot item must be a dict")
        if "id" not in item or "name" not in item or "value" not in item:
            raise KeyError("Loot item missing required keys: id/name/value")
        val = int(item["value"])
        if val < 0:
            raise ValueError("Loot item value cannot be negative")
        return {
            "id": str(item["id"]),
            "name": str(item["name"]),
            "rarity": str(item.get("rarity", "common")),
            "value": val,
        }

    def add_item(self, item):
        """
        将新战利品放入容器并执行自动择优/替换逻辑：
        - 优先填满 safe_capacity 个安全箱格位，始终保留价值最高的 safe_capacity 件物品；
        - 被挤出的物品与低价值物品进入普通背包，满包时仅替换最便宜的一件。
        """
        new_item = self._normalize_item(item)

        # 1. 安全箱尚有空位 -> 直接放入并按价值降序排列
        if len(self.safe_items) < self.safe_capacity:
            self.safe_items.append(new_item)
            self.safe_items.sort(key=lambda it: it["value"], reverse=True)
            return {
                "accepted": True,
                "destination": "safe_box",
                "replaced_item": None,
                "item": new_item,
            }

        # 2. 安全箱已满，若新物品比安全箱中价值最低的那件更贵 -> 挤出最便宜的入背包
        min_safe_item = self.safe_items[-1]
        if new_item["value"] > min_safe_item["value"]:
            displaced = self.safe_items.pop()
            self.safe_items.append(new_item)
            self.safe_items.sort(key=lambda it: it["value"], reverse=True)
            bp_res = self._insert_into_backpack(displaced)
            return {
                "accepted": True,
                "destination": "safe_box",
                "replaced_item": bp_res["replaced_item"],
                "item": new_item,
            }

        # 3. 否则尝试放入普通背包
        bp_res = self._insert_into_backpack(new_item)
        return {
            "accepted": bp_res["accepted"],
            "destination": "backpack" if bp_res["accepted"] else "rejected",
            "replaced_item": bp_res["replaced_item"],
            "item": new_item,
        }

    def _insert_into_backpack(self, item):
        """向普通背包插入物品，满包时仅当新物品更贵才替换最便宜的一件。"""
        if len(self.backpack) < self.backpack_capacity:
            self.backpack.append(item)
            return {"accepted": True, "replaced_item": None}

        if not self.backpack:
            return {"accepted": False, "replaced_item": item}

        cheapest_idx = min(range(len(self.backpack)), key=lambda idx: self.backpack[idx]["value"])
        if item["value"] > self.backpack[cheapest_idx]["value"]:
            dropped = self.backpack[cheapest_idx]
            self.backpack[cheapest_idx] = item
            return {"accepted": True, "replaced_item": dropped}

        return {"accepted": False, "replaced_item": item}

    def get_safe_value(self):
        """返回安全箱内所有保底物品的总价值。"""
        return sum(int(item["value"]) for item in self.safe_items)

    def get_backpack_value(self):
        """返回普通背包总价值。"""
        return sum(int(item["value"]) for item in self.backpack)

    def get_total_value(self):
        """返回安全箱 + 普通背包携带总估值。"""
        return self.get_safe_value() + self.get_backpack_value()

    def get_item_count(self):
        """返回当前携带物品总件数。"""
        return len(self.safe_items) + len(self.backpack)

    def calculate_extraction_result(self, success, fee_rate=0.0, bonus_rate=0.0):
        """
        计算本局撤离结算结果：
        - success=True：带走安全箱 + 背包全部物品，按 (1 - fee_rate + bonus_rate) 结算净收益。
        - success=False（死亡/超时）：背包物品全部丢失，仅带出安全箱内所有保底物品（免手续费、无奖金）。
        """
        safe_val = self.get_safe_value()
        backpack_val = self.get_backpack_value()
        gross_val = safe_val + backpack_val

        if success:
            safe_rate = max(0.0, float(fee_rate))
            extra_rate = max(0.0, float(bonus_rate))
            fee_amount = int(round(gross_val * safe_rate))
            bonus_amount = int(round(gross_val * extra_rate))
            net_value = max(0, gross_val - fee_amount + bonus_amount)
            kept_items = copy.deepcopy(self.safe_items) + copy.deepcopy(self.backpack)
            lost_items = []
        else:
            fee_amount = 0
            bonus_amount = 0
            net_value = safe_val
            kept_items = copy.deepcopy(self.safe_items)
            lost_items = copy.deepcopy(self.backpack)

        return {
            "success": bool(success),
            "safe_value": safe_val,
            "backpack_value": backpack_val,
            "gross_value": gross_val,
            "fee_rate": float(fee_rate) if success else 0.0,
            "bonus_rate": float(bonus_rate) if success else 0.0,
            "fee_amount": fee_amount,
            "bonus_amount": bonus_amount,
            "net_value": net_value,
            "kept_items": kept_items,
            "lost_items": lost_items,
        }

    def to_dict(self):
        """导出可 JSON 序列化的背包状态（同时兼容单格 safe_box 与多格 safe_items）。"""
        return {
            "max_slots": self.backpack_capacity,
            "backpack_capacity": self.backpack_capacity,
            "safe_capacity": self.safe_capacity,
            "safe_items": copy.deepcopy(self.safe_items),
            "safe_box": copy.deepcopy(self.safe_box),
            "backpack": copy.deepcopy(self.backpack),
        }

    @classmethod
    def from_dict(cls, data):
        """从字典恢复 Inventory 实例，兼容旧单格存档与多格安全箱存档。"""
        if not isinstance(data, dict):
            raise TypeError("Inventory data must be a dict")
        cap = int(data.get("max_slots", data.get("backpack_capacity", cls.DEFAULT_BACKPACK_CAPACITY)))
        if cap <= 0 or cap > 30:
            raise ValueError("Invalid max_slots")
        safe_cap = int(data.get("safe_capacity", cls.DEFAULT_SAFE_CAPACITY))
        if safe_cap <= 0 or safe_cap > 4:
            raise ValueError("Invalid safe_capacity")

        inv = cls(max_slots=cap, safe_capacity=safe_cap)

        raw_safe_items = data.get("safe_items")
        if isinstance(raw_safe_items, list):
            for s_item in raw_safe_items[:safe_cap]:
                inv.safe_items.append(cls._normalize_item(s_item))
            inv.safe_items.sort(key=lambda it: it["value"], reverse=True)
        else:
            safe_item = data.get("safe_box")
            if safe_item is not None:
                inv.safe_items.append(cls._normalize_item(safe_item))

        raw_bp = data.get("backpack", [])
        if not isinstance(raw_bp, list):
            raise TypeError("Inventory backpack must be a list")
        for item in raw_bp[:cap]:
            inv.backpack.append(cls._normalize_item(item))

        return inv
