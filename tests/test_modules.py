# -*- coding: utf-8 -*-
"""
《超级玛丽奥：蘑菇摸金计划》核心面向对象类独立单元测试套件。
约束：严禁导入 data.setup 或创建 Pygame 显示窗口，确保测试可在无 GUI 环境下快速独立运行。
"""

import json
import os
import sys
import tempfile
import unittest

import pygame as pg

# 确保从项目根目录或外部工作目录运行 unittest 时均可正确解析 data 包
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from data.components.hound import Hound
from data.components.inventory import Inventory
from data.components.loot import LootManager
from data.components.save_manager import SaveManager
from data.components.screenshot_manager import ScreenshotManager
from data.components.stash_manager import StashManager


class TestInventory(unittest.TestCase):
    """测试战利品背包与安全箱容器类 Inventory。"""

    @staticmethod
    def _item(item_id, name, rarity, value):
        return {"id": item_id, "name": name, "rarity": rarity, "value": value}

    def test_safe_box_priority_single_and_expanded(self):
        """验证单格(1)与扩容后(2)安全箱自动锁定最高价值物品，其余进入背包。"""
        # 1 格安全箱
        inv_1 = Inventory(max_slots=6, safe_capacity=1)
        samples = [
            self._item("c1", "Rusty Coin", "common", 50),
            self._item("e1", "Koopa Gold Tooth", "epic", 850),
            self._item("m1", "Princess Crown", "mythic", 3500),
            self._item("u1", "Herb Mushroom", "uncommon", 150),
        ]
        for item in samples:
            inv_1.add_item(item)

        self.assertEqual(len(inv_1.safe_items), 1)
        self.assertEqual(inv_1.safe_items[0]["id"], "m1")
        self.assertEqual(inv_1.get_safe_value(), 3500)
        self.assertEqual(sorted(it["value"] for it in inv_1.backpack), [50, 150, 850])

        # 扩容后 2 格安全箱
        inv_2 = Inventory(max_slots=6, safe_capacity=2)
        for item in samples:
            inv_2.add_item(item)

        self.assertEqual(len(inv_2.safe_items), 2)
        self.assertEqual([it["value"] for it in inv_2.safe_items], [3500, 850])
        self.assertEqual(inv_2.get_safe_value(), 4350)
        self.assertEqual(sorted(it["value"] for it in inv_2.backpack), [50, 150])

    def test_backpack_full_replacement(self):
        """验证满 6 格背包后高价值物品自动替换最便宜物品，低价值物品被拒绝。"""
        inv = Inventory(max_slots=6, safe_capacity=1)
        # 1 件最贵进安全箱，6 件进背包（价值 100..600）
        inv.add_item(self._item("safe", "Star Shard", "legendary", 2000))
        for val in (100, 200, 300, 400, 500, 600):
            res = inv.add_item(self._item("bp_{}".format(val), "Item {}".format(val), "common", val))
            self.assertTrue(res["accepted"])
            self.assertEqual(res["destination"], "backpack")

        self.assertEqual(len(inv.backpack), 6)

        # 加入更低价值物品（50 < 100）：应拒绝并保持原背包不变
        low_res = inv.add_item(self._item("cheap", "Cheap Coin", "common", 50))
        self.assertFalse(low_res["accepted"])
        self.assertEqual(low_res["destination"], "rejected")
        self.assertEqual(sorted(it["value"] for it in inv.backpack), [100, 200, 300, 400, 500, 600])

        # 加入更高价值物品（750 > 100）：应淘汰最便宜的 100
        high_res = inv.add_item(self._item("high", "Ruby Brick", "rare", 750))
        self.assertTrue(high_res["accepted"])
        self.assertEqual(high_res["destination"], "backpack")
        self.assertIsNotNone(high_res["replaced_item"])
        self.assertEqual(high_res["replaced_item"]["value"], 100)
        self.assertEqual(sorted(it["value"] for it in inv.backpack), [200, 300, 400, 500, 600, 750])

    def test_extraction_settlement_modes(self):
        """验证 15% 手续费水管撤离、0% 深度撤离及 MIA 失败保底结算口径。"""
        inv = Inventory(max_slots=6, safe_capacity=2)
        inv.add_item(self._item("s1", "Princess Crown", "mythic", 2000))
        inv.add_item(self._item("s2", "Star Shard", "legendary", 1000))
        inv.add_item(self._item("b1", "Sapphire Brick", "rare", 400))
        inv.add_item(self._item("b2", "Herb Mushroom", "uncommon", 200))
        # gross = 3600, safe = 3000, backpack = 600

        # 1. 普通水管撤离（15% 手续费 -> 3600 - 540 = 3060）
        early_res = inv.calculate_extraction_result(success=True, fee_rate=0.15)
        self.assertTrue(early_res["success"])
        self.assertEqual(early_res["gross_value"], 3600)
        self.assertEqual(early_res["fee_amount"], 540)
        self.assertEqual(early_res["net_value"], 3060)
        self.assertEqual(len(early_res["kept_items"]), 4)
        self.assertEqual(len(early_res["lost_items"]), 0)

        # 2. 深度撤离（0% 手续费 -> 全额 3600）
        deep_res = inv.calculate_extraction_result(success=True, fee_rate=0.0)
        self.assertTrue(deep_res["success"])
        self.assertEqual(deep_res["fee_amount"], 0)
        self.assertEqual(deep_res["net_value"], 3600)
        self.assertEqual(len(deep_res["kept_items"]), 4)

        # 3. 撤离失败 MIA（仅保底安全箱 2 件 = 3000，丢失背包 2 件 = 600）
        mia_res = inv.calculate_extraction_result(success=False, fee_rate=0.15)
        self.assertFalse(mia_res["success"])
        self.assertEqual(mia_res["net_value"], 3000)
        self.assertEqual(len(mia_res["kept_items"]), 2)
        self.assertEqual(len(mia_res["lost_items"]), 2)
        self.assertEqual(sum(it["value"] for it in mia_res["kept_items"]), 3000)
        self.assertEqual(sum(it["value"] for it in mia_res["lost_items"]), 600)

    def test_serialization_roundtrip(self):
        """验证 to_dict/from_dict 往返后物品、安全箱容量与估值完全一致。"""
        inv = Inventory(max_slots=6, safe_capacity=2)
        inv.add_item(self._item("a", "Crown", "mythic", 3000))
        inv.add_item(self._item("b", "Tooth", "epic", 900))
        inv.add_item(self._item("c", "Coin", "common", 50))

        dumped = inv.to_dict()
        restored = Inventory.from_dict(dumped)

        self.assertEqual(restored.safe_capacity, 2)
        self.assertEqual(restored.max_slots, 6)
        self.assertEqual(restored.safe_items, inv.safe_items)
        self.assertEqual(restored.backpack, inv.backpack)
        self.assertEqual(restored.get_safe_value(), inv.get_safe_value())
        self.assertEqual(restored.get_total_value(), inv.get_total_value())


class TestSaveManager(unittest.TestCase):
    """测试多槽位局内存档管理器 SaveManager。"""

    @staticmethod
    def _sample_state():
        return {
            "game_mode": "extraction",
            "loadout_cost": 1300,
            "game_info": {
                "coin total": 12,
                "score": 2400,
                "top score": 5000,
                "lives": 1,
                "camera start x": 0,
            },
            "camera": {"viewport_x": 640},
            "mario": {
                "x": 820,
                "bottom": 538,
                "x_vel": 2.5,
                "y_vel": 0.0,
                "facing_right": True,
                "crouching": False,
                "state": "walk",
                "big": True,
                "fire": False,
                "invincible": False,
                "losing_invincibility": False,
                "hurt_invincible": True,
                "invincible_ttl": 0,
                "hurt_invincible_ttl": 1450,
                "fireball_cooldown_ttl": 0,
            },
            "level": {
                "time": 128,
                "hud_tick_ttl": 280,
                "triggered_checkpoints": [0, 1],
                "bricks": [{"spawn_index": 0, "state": "resting"}],
                "coin_boxes": [{"spawn_index": 2, "state": "opened"}],
                "enemies": [{"name": "goomba", "x": 960, "bottom": 538}],
                "shells": [],
                "powerups": [],
                "loot_items": [],
            },
            "inventory": {
                "max_slots": 6,
                "safe_capacity": 2,
                "safe_items": [{"id": "crown", "name": "Princess Crown", "rarity": "mythic", "value": 3500}],
                "backpack": [{"id": "coin", "name": "Rusty Coin", "rarity": "common", "value": 50}],
            },
        }

    def test_save_and_load_roundtrip(self):
        """验证正常槽位存档保存后读取 100% 还原所有字段。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            sm = SaveManager(save_dir=tmpdir)
            payload = self._sample_state()

            ok, save_msg = sm.save_slot(1, payload)
            self.assertTrue(ok, save_msg)
            self.assertTrue(sm.has_slot(1))

            load_ok, loaded, load_msg = sm.load_slot(1)
            self.assertTrue(load_ok, load_msg)
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded["game_mode"], "extraction")
            self.assertEqual(loaded["loadout_cost"], 1300)
            self.assertEqual(loaded["camera"]["viewport_x"], 640)
            self.assertEqual(loaded["mario"]["x"], 820)
            self.assertEqual(loaded["mario"]["hurt_invincible_ttl"], 1450)
            self.assertEqual(loaded["level"]["time"], 128)
            self.assertEqual(loaded["inventory"]["safe_capacity"], 2)
            self.assertEqual(loaded["meta"]["slot"], 1)

    def test_load_error_tolerance(self):
        """验证空槽位、语法损坏 JSON、缺失关键字段时均返回 (False, ...) 且不崩溃。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            sm = SaveManager(save_dir=tmpdir)

            # 1. 空槽位
            ok_empty, data_empty, msg_empty = sm.load_slot(2)
            self.assertFalse(ok_empty)
            self.assertIsNone(data_empty)
            self.assertIn("Empty", msg_empty)

            # 2. 语法损坏 JSON
            corrupt_path = sm.get_slot_path(1)
            with open(corrupt_path, "w", encoding="utf-8") as fp:
                fp.write("{bad json syntax %%%")
            ok_bad, data_bad, msg_bad = sm.load_slot(1)
            self.assertFalse(ok_bad)
            self.assertIsNone(data_bad)
            self.assertIn("Corrupted", msg_bad)

            # 3. 缺失 mario 关键节
            no_mario = self._sample_state()
            no_mario["meta"] = {"version": SaveManager.SCHEMA_VERSION, "slot": 3}
            del no_mario["mario"]
            with open(sm.get_slot_path(3), "w", encoding="utf-8") as fp:
                json.dump(no_mario, fp)
            ok_missing_mario, data_missing_mario, msg_missing_mario = sm.load_slot(3)
            self.assertFalse(ok_missing_mario)
            self.assertIsNone(data_missing_mario)
            self.assertIn("mario", msg_missing_mario)

            # 4. 缺失 level 关键节
            no_level = self._sample_state()
            no_level["meta"] = {"version": SaveManager.SCHEMA_VERSION, "slot": 3}
            del no_level["level"]
            with open(sm.get_slot_path(3), "w", encoding="utf-8") as fp:
                json.dump(no_level, fp)
            ok_missing_level, data_missing_level, msg_missing_level = sm.load_slot(3)
            self.assertFalse(ok_missing_level)
            self.assertIsNone(data_missing_level)
            self.assertIn("level", msg_missing_level)


class TestStashManager(unittest.TestCase):
    """测试局外仓库资金与统计持久化管理器 StashManager。"""

    def test_stash_lifecycle_and_corruption_reset(self):
        """验证默认 1000 启动资金、扣减起装费、战绩累计及损坏自动安全重置。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            stash_file = os.path.join(tmpdir, "stash.json")
            sm = StashManager(stash_path=stash_file)

            # 1. 新建仓库默认赠送 1000
            data, msg = sm.load()
            self.assertEqual(data["balance"], 1000)
            self.assertEqual(data["total_runs"], 0)
            self.assertEqual(data["successful_extractions"], 0)
            self.assertEqual(data["best_run_value"], 0)
            self.assertIn("1000", msg)

            # 2. 扣减起装费（500 成功，1300 余额不足拦截）
            ok_buy, bought_data, _ = sm.spend(500)
            self.assertTrue(ok_buy)
            self.assertEqual(bought_data["balance"], 500)

            ok_fail, unchanged, fail_msg = sm.spend(1300)
            self.assertFalse(ok_fail)
            self.assertEqual(unchanged["balance"], 500)
            self.assertIn("Insufficient", fail_msg)

            # 3. 累计两局撤离战绩（1 次成功 2200，1 次失败 400）
            after_win, _ = sm.record_run(2200, success=True)
            self.assertEqual(after_win["balance"], 2700)
            self.assertEqual(after_win["total_runs"], 1)
            self.assertEqual(after_win["successful_extractions"], 1)
            self.assertEqual(after_win["best_run_value"], 2200)

            after_mia, _ = sm.record_run(400, success=False)
            self.assertEqual(after_mia["balance"], 3100)
            self.assertEqual(after_mia["total_runs"], 2)
            self.assertEqual(after_mia["successful_extractions"], 1)
            self.assertEqual(after_mia["best_run_value"], 2200)

            # 4. 损坏后自动安全重置为默认账户
            with open(stash_file, "w", encoding="utf-8") as fp:
                fp.write("NOT A JSON FILE")
            reset_data, reset_msg = sm.load()
            self.assertEqual(reset_data["balance"], 1000)
            self.assertEqual(reset_data["total_runs"], 0)
            self.assertIn("Reset", reset_msg)


class TestLootManager(unittest.TestCase):
    """测试战利品配置加载、区域抽取与缺失兜底机制 LootManager。"""

    def test_low_and_high_risk_roll_and_missing_fallback(self):
        """验证低危/高危区随机抽取字段完整性，以及配置缺失时默认兜底。"""
        config_path = os.path.join(PROJECT_ROOT, "data", "loot_config.json")
        lm = LootManager(config_path=config_path)

        required_keys = {"id", "name", "rarity", "value"}
        for source, spawn_x in (("brick", 500), ("coin_box", 1200), ("enemy", 600), ("enemy", 5200)):
            rolled = lm.roll_loot(source, spawn_x)
            self.assertIsInstance(rolled, dict)
            self.assertTrue(required_keys.issubset(rolled.keys()))
            self.assertIsInstance(rolled["value"], int)
            self.assertGreater(rolled["value"], 0)
            color = lm.get_rarity_color(rolled["rarity"])
            self.assertEqual(len(color), 3)

        self.assertFalse(lm.is_high_risk(4500))
        self.assertTrue(lm.is_high_risk(4501))

        # 缺失配置路径时安全回退内置 DEFAULT_LOOT_CONFIG
        with tempfile.TemporaryDirectory() as tmpdir:
            missing_path = os.path.join(tmpdir, "non_existent_loot.json")
            fallback_lm = LootManager(config_path=missing_path)
            fallback_item = fallback_lm.roll_loot("enemy", 5000)
            self.assertTrue(required_keys.issubset(fallback_item.keys()))
            self.assertGreater(fallback_item["value"], 0)
            self.assertEqual(fallback_lm.get_hound_config()["trigger_value"], 2000)

        hcfg = lm.get_hound_config()
        self.assertEqual(hcfg["trigger_value"], 2000)
        self.assertEqual(hcfg["max_hits"], 3)
        self.assertEqual(hcfg["stun_ms"], 5000)


class TestScreenshotManager(unittest.TestCase):
    """测试无显示窗口依赖的截图存档管理器 ScreenshotManager。"""

    def test_capture_offscreen_surface_and_error_handling(self):
        """验证离屏 Surface 保存非空 PNG 文件，以及非法路径容错与零窗口副作用。"""
        self.assertNotIn("data.setup", sys.modules)

        with tempfile.TemporaryDirectory() as tmpdir:
            mgr = ScreenshotManager(save_dir=tmpdir)
            surface = pg.Surface((160, 120))
            surface.fill((30, 144, 255))

            saved_path = mgr.capture(surface)
            self.assertIsNotNone(saved_path)
            self.assertTrue(os.path.isfile(saved_path))
            self.assertTrue(saved_path.lower().endswith(".png"))
            self.assertGreater(os.path.getsize(saved_path), 0)
            with open(saved_path, "rb") as fp:
                self.assertEqual(fp.read(8), b"\x89PNG\r\n\x1a\n")

            # 非法路径（以已存在的普通文件充当保存目录）应捕获异常且不崩溃
            blocking_file = os.path.join(tmpdir, "not_a_dir")
            with open(blocking_file, "w", encoding="utf-8") as fp:
                fp.write("blocker")
            bad_mgr = ScreenshotManager(save_dir=blocking_file)
            res = bad_mgr.capture(surface)
            self.assertIsNone(res)
            self.assertIsNotNone(bad_mgr.last_error)
            self.assertTrue(bad_mgr.toast_is_error)

            # None surface 容错
            self.assertIsNone(mgr.capture(None))

        self.assertNotIn("data.setup", sys.modules)


class TestHoundAndFailureSettlement(unittest.TestCase):
    """测试猎犬 3 击眩晕与恢复机制，以及死亡/超时失败仅结算安全箱逻辑。"""

    def test_hound_three_hit_stun_and_recovery_and_serialization(self):
        """验证猎犬追击、3 次受击眩晕 5 秒、恢复清零及 TTL 存档还原。"""
        self.assertNotIn("data.setup", sys.modules)
        hound = Hound(speed=3.5, max_hits=3, stun_duration_ms=5000, trigger_value=2000)
        self.assertFalse(hound.spawned)

        hound.wake_up(mario_x=900, mario_y=500, current_time=1000)
        self.assertTrue(hound.spawned)
        self.assertTrue(hound.can_harm_mario(1000))

        # 更新移动应朝马里奥靠近
        start_x = hound.pos_x
        hound.update(target_x=900, target_y=450, current_time=1016)
        self.assertGreater(hound.pos_x, start_x)

        # 前两次受击仍处于追击状态
        hit1 = hound.register_hit(1100, stomp=False)
        self.assertTrue(hit1["hit"])
        self.assertFalse(hit1["stunned_now"])
        self.assertEqual(hit1["hits"], 1)
        self.assertTrue(hound.can_harm_mario(1100))

        hit2 = hound.register_hit(1300, stomp=True)
        self.assertTrue(hit2["hit"])
        self.assertFalse(hit2["stunned_now"])
        self.assertEqual(hit2["hits"], 2)
        self.assertFalse(hound.can_harm_mario(1350))  # 踩踏后短暂保护窗口
        self.assertTrue(hound.can_harm_mario(1700))

        # 第 3 次受击立即进入 5000ms 眩晕，停止移动且不致死
        hit3 = hound.register_hit(2000, stomp=False)
        self.assertTrue(hit3["stunned_now"])
        self.assertTrue(hound.is_stunned(2000))
        self.assertFalse(hound.can_harm_mario(2000))
        stunned_x, stunned_y = hound.pos_x, hound.pos_y
        hound.update(target_x=1500, target_y=200, current_time=3500)
        self.assertEqual((hound.pos_x, hound.pos_y), (stunned_x, stunned_y))
        self.assertEqual(hound.get_stun_remaining_ms(3500), 3500)

        # 存档导出与反向恢复保留剩余眩晕 TTL
        snap = hound.export_save_state(3500)
        restored = Hound(speed=3.5, max_hits=3, stun_duration_ms=5000)
        restored.restore_save_state(snap, current_time=10000)
        self.assertTrue(restored.is_stunned(11000))
        self.assertEqual(restored.get_stun_remaining_ms(11000), 2500)

        # 5000ms 到期后自动恢复追击并清零受击计数
        self.assertFalse(restored.is_stunned(13500))
        self.assertEqual(restored.hits, 0)
        self.assertTrue(restored.can_harm_mario(13500))

    def test_death_and_timeout_only_settle_safe_box_value(self):
        """验证无论是死亡失败还是超时失败，背包全部清零，仅结算安全箱内物品价值。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            stash_file = os.path.join(tmpdir, "stash.json")
            sm = StashManager(stash_path=stash_file)
            sm.load()  # 默认 1000
            ok, _, _ = sm.spend(500)  # 起装花费 500 -> 剩余 500
            self.assertTrue(ok)

            inv = Inventory(max_slots=6, safe_capacity=1)
            inv.add_item({"id": "star_shard", "name": "Star Shard", "rarity": "legendary", "value": 1600})
            inv.add_item({"id": "ruby", "name": "Ember Ruby", "rarity": "epic", "value": 1000})
            inv.add_item({"id": "tooth", "name": "Koopa Gold Tooth", "rarity": "epic", "value": 500})
            # 安全箱=1600，普通背包=1500，总估值=3100
            self.assertEqual(inv.get_safe_value(), 1600)
            self.assertEqual(inv.get_total_value(), 3100)

            # 模拟死亡失败 & 超时失败（均 success=False）
            for _reason in ("Caught by The Hound", "Time Out"):
                res = inv.calculate_extraction_result(success=False, fee_rate=0.0, bonus_rate=0.0)
                self.assertFalse(res["success"])
                self.assertEqual(res["net_value"], 1600)
                self.assertEqual(len(res["kept_items"]), 1)
                self.assertEqual(res["kept_items"][0]["id"], "star_shard")
                self.assertEqual(len(res["lost_items"]), 2)
                self.assertEqual(res["net_value"] - 500, 1100)  # 净盈亏 = 安全箱 1600 - 起装 500

            # 实际入库一局失败收益，余额应从 500 精确变为 500 + 1600 = 2100（不含背包 1500）
            updated, _ = sm.record_run(net_value=1600, success=False)
            self.assertEqual(updated["balance"], 2100)
            self.assertEqual(updated["successful_extractions"], 0)
            self.assertEqual(updated["total_runs"], 1)

    def test_jump_constants_within_tuned_range(self):
        """验证微调后的起跳速度与跳跃高度提升幅度处于合理区间且未导入 data.setup。"""
        import data.constants as c
        self.assertNotIn("data.setup", sys.modules)
        self.assertAlmostEqual(c.JUMP_VEL, -10.7, places=2)
        self.assertAlmostEqual(c.JUMP_GRAVITY, 0.31, places=2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
