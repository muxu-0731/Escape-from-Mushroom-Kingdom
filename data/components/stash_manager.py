# -*- coding: utf-8 -*-
"""
局外仓库持久化管理模块（StashManager）。
注意：本模块严禁导入 data.setup 或 pygame，仅依赖 Python 标准库，以便独立单元测试。
"""

import copy
import json
import os


class StashManager(object):
    """负责玩家局外仓库资金与出击统计数据的读写、校验与损坏重置兜底。"""

    DEFAULT_STASH_PATH = os.path.join("saves", "stash.json")
    DEFAULT_BALANCE = 1000

    def __init__(self, stash_path=DEFAULT_STASH_PATH):
        self.stash_path = stash_path

    @classmethod
    def default_data(cls):
        """返回默认初始账户数据（赠送 1000 启动资金）。"""
        return {
            "balance": cls.DEFAULT_BALANCE,
            "total_runs": 0,
            "successful_extractions": 0,
            "best_run_value": 0,
        }

    @staticmethod
    def _is_non_negative_int(val):
        return isinstance(val, int) and not isinstance(val, bool) and val >= 0

    @classmethod
    def _validate_and_normalize(cls, raw):
        """校验账户字段类型与非负合法性，不合法时抛出异常触发安全重置。"""
        if not isinstance(raw, dict):
            raise ValueError("Stash root must be a JSON object")

        required_keys = (
            "balance",
            "total_runs",
            "successful_extractions",
            "best_run_value",
        )
        normalized = {}
        for key in required_keys:
            if key not in raw:
                raise KeyError("Missing key '{}'".format(key))
            val = raw[key]
            if not cls._is_non_negative_int(val):
                raise ValueError("Invalid non-negative integer for '{}'".format(key))
            normalized[key] = int(val)

        if normalized["successful_extractions"] > normalized["total_runs"]:
            raise ValueError("successful_extractions cannot exceed total_runs")

        return normalized

    def load(self):
        """
        加载局外仓库数据；若文件缺失则自动初始化，若损坏或非法则安全重置为默认数据。
        返回: (data: dict, message: str)
        """
        try:
            with open(self.stash_path, "r", encoding="utf-8") as fp:
                raw = json.load(fp)
            data = self._validate_and_normalize(raw)
            return data, "Stash Loaded"
        except FileNotFoundError:
            default = self.default_data()
            self.save(default)
            return default, "Stash Initialized ($1000)"
        except (json.JSONDecodeError, ValueError, KeyError, TypeError, UnicodeDecodeError):
            default = self.default_data()
            self.save(default)
            return default, "Stash Corrupted: Reset to Default ($1000)"
        except OSError as exc:
            return self.default_data(), "Stash Read Error: {}".format(str(exc)[:32])

    def save(self, data):
        """
        以临时文件 + os.replace 原子方式写入 stash.json，失败时不抛出未捕获异常。
        返回: (success: bool, message: str)
        """
        try:
            normalized = self._validate_and_normalize(data)
        except (ValueError, KeyError, TypeError) as exc:
            return False, "Stash Save Invalid: {}".format(exc)

        parent_dir = os.path.dirname(self.stash_path)
        temp_path = "{}.tmp".format(self.stash_path)
        try:
            if parent_dir:
                os.makedirs(parent_dir, exist_ok=True)
            with open(temp_path, "w", encoding="utf-8") as fp:
                json.dump(normalized, fp, ensure_ascii=False, indent=2)
            os.replace(temp_path, self.stash_path)
            return True, "Stash Saved"
        except OSError as exc:
            try:
                if os.path.exists(temp_path):
                    os.remove(temp_path)
            except OSError:
                pass
            return False, "Stash Save Error: {}".format(str(exc)[:32])

    def spend(self, amount):
        """
        购买战前起装扣款；余额不足时拒绝扣款并返回提示。
        返回: (ok: bool, data: dict, message: str)
        """
        cost = int(amount)
        if cost < 0:
            data, _ = self.load()
            return False, data, "Invalid Cost"

        data, _ = self.load()
        if data["balance"] < cost:
            return False, data, "Insufficient Balance (Need ${}, Have ${})".format(cost, data["balance"])

        if cost == 0:
            return True, data, "Naked Run Ready ($0)"

        updated = copy.deepcopy(data)
        updated["balance"] -= cost
        ok, save_msg = self.save(updated)
        if not ok:
            return False, data, save_msg
        return True, updated, "Loadout Purchased (-${})".format(cost)

    def record_run(self, net_value, success):
        """
        结算一局摸金出击，累计资产与统计指标并持久化。
        返回: (updated_data: dict, message: str)
        """
        data, _ = self.load()
        payout = max(0, int(net_value))
        updated = copy.deepcopy(data)
        updated["balance"] += payout
        updated["total_runs"] += 1
        if success:
            updated["successful_extractions"] += 1
        if payout > updated["best_run_value"]:
            updated["best_run_value"] = payout

        ok, save_msg = self.save(updated)
        if not ok:
            return updated, save_msg
        return updated, "Stash Updated (+${})".format(payout)

    @staticmethod
    def get_extraction_rate(data):
        """计算撤离成功率（百分比 0.0~100.0）。"""
        total = int(data.get("total_runs", 0))
        if total <= 0:
            return 0.0
        wins = int(data.get("successful_extractions", 0))
        return round((float(wins) / float(total)) * 100.0, 1)
