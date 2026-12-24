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


class TestMultiLevelAndFireLoadout(unittest.TestCase):
    """测试多关卡配置可达性、程序化背景渲染、存档关卡恢复与火焰花起装形态。"""

    def test_level_configs_progression_and_reachability(self):
        """验证 1-1/1-2/1-3 顺序推进、坑宽<=160px、高差<=120px 及终点坐标合法性。"""
        from data.level_configs import STAGE_ORDER, get_level_config, get_next_level

        self.assertEqual(STAGE_ORDER, ("1-1", "1-2", "1-3"))
        self.assertEqual(get_next_level("1-1"), "1-2")
        self.assertEqual(get_next_level("1-2"), "1-3")
        self.assertIsNone(get_next_level("1-3"))
        self.assertEqual(get_level_config("unknown")["id"], "1-1")

        for lid in ("1-2", "1-3"):
            cfg = get_level_config(lid)
            self.assertLess(cfg["flag_x"], cfg["castle_x"])
            self.assertLess(cfg["castle_x"], cfg["width"])
            self.assertGreaterEqual(len(cfg["pipes"]), 5)
            segs = cfg["ground"]
            for i in range(len(segs) - 1):
                x1, y1, w1, _h1 = segs[i]
                x2, y2, _w2, _h2 = segs[i + 1]
                gap = x2 - (x1 + w1)
                rise = y1 - y2  # 正值表示向右升高
                self.assertLessEqual(gap, 160, "{} gap {} too wide".format(lid, gap))
                self.assertLessEqual(rise, 120, "{} rise {} too high".format(lid, rise))

    def test_procedural_backgrounds_and_save_level_id(self):
        """验证 1-2 与 1-3 程序化背景无图片依赖正常渲染，且存档能保留/校验 current_level。"""
        from data.level_configs import get_level_config
        from data.level_renderer import render_level_background

        bg_12 = render_level_background(get_level_config("1-2"))
        bg_13 = render_level_background(get_level_config("1-3"))
        self.assertEqual(bg_12.get_size(), (6400, 600))
        self.assertEqual(bg_13.get_size(), (6800, 600))
        self.assertNotEqual(bg_12.get_at((100, 100)), bg_13.get_at((100, 100)))

        with tempfile.TemporaryDirectory() as tmpdir:
            sm = SaveManager(save_dir=tmpdir)
            payload = TestSaveManager._sample_state()
            payload["current_level"] = "1-2"
            ok, msg = sm.save_slot(1, payload)
            self.assertTrue(ok, msg)
            ok_l, loaded, _ = sm.load_slot(1)
            self.assertTrue(ok_l)
            self.assertEqual(loaded["current_level"], "1-2")
            self.assertEqual(loaded["meta"]["current_level"], "1-2")

            bad_payload = TestSaveManager._sample_state()
            bad_payload["current_level"] = "9-9"
            ok_bad, _ = sm.save_slot(2, bad_payload)
            self.assertFalse(ok_bad)

    def test_fire_loadout_sets_big_and_fire(self):
        """在隔离子进程中实测火焰花起装同时激活 mario.big 与 mario.fire 且未污染当前测试进程。"""
        import subprocess
        env = dict(os.environ)
        env["SDL_VIDEODRIVER"] = "dummy"
        env["SDL_AUDIODRIVER"] = "dummy"
        code = (
            "import sys; sys.path.insert(0, r'" + PROJECT_ROOT.replace("\\", "\\\\") + "');"
            "from data import setup, tools, constants as c;"
            "from data.states.level1 import Level1;"
            "lvl = Level1();"
            "p = {c.COIN_TOTAL:0,c.SCORE:0,c.LIVES:1,c.TOP_SCORE:0,c.CURRENT_TIME:0,"
            "c.LEVEL_STATE:None,c.CAMERA_START_X:0,c.MARIO_DEAD:False,"
            "'game_mode':'extraction','current_level':'1-1','loadout_big':False,'loadout_fire':True,"
            "'safe_capacity':1,'loadout_cost':1200};"
            "lvl.startup(1000, p);"
            "assert lvl.mario.big is True and lvl.mario.fire is True;"
            "assert lvl.mario.right_frames is lvl.mario.fire_frames[0];"
            "lvl.update(setup.SCREEN, tools.pg.key.get_pressed(), 1016);"
            "assert lvl.mario.big is True and lvl.mario.fire is True;"
            "print('FIRE_LOADOUT_SUBPROC_OK')"
        )
        out = subprocess.check_output([sys.executable, "-B", "-c", code], cwd=PROJECT_ROOT, env=env, text=True)
        self.assertIn("FIRE_LOADOUT_SUBPROC_OK", out)
        self.assertNotIn("data.setup", sys.modules)


class TestPortalAndRandomRaid(unittest.TestCase):
    """测试随机三关拼接、传送门组件、阶段爆率梯度与跨关状态继承。"""

    def test_portal_range_and_offscreen_render(self):
        """验证传送门交互判定及无窗口离屏渲染正常。"""
        from data.components.portal import Portal

        self.assertNotIn("data.setup", sys.modules)
        portal = Portal(1000, ground_y=538, next_level="1-2", next_stage_num=2, total_stages=3)
        near_rect = pg.Rect(980, 460, 40, 80)
        far_rect = pg.Rect(500, 460, 40, 80)
        self.assertTrue(portal.is_player_in_range(near_rect))
        self.assertFalse(portal.is_player_in_range(far_rect))

        surf = pg.Surface((1400, 600))
        portal.draw(surf, 1200)

    def test_stage_zone_info_and_loot_tier_scaling(self):
        """验证 270s 初始时限、三阶段风险标签以及极危区平均掉价值显著高于常规区。"""
        import random
        config_path = os.path.join(PROJECT_ROOT, "data", "loot_config.json")
        lm = LootManager(config_path=config_path)
        self.assertEqual(lm.extraction_time_limit, 270)
        self.assertIn("NORMAL", lm.get_zone_info(0, 300)[0])
        self.assertIn("HIGH-RISK", lm.get_zone_info(1, 300)[0])
        self.assertIn("EXTREME", lm.get_zone_info(2, 300)[0])

        random.seed(42)
        s0_avg = sum(lm.roll_loot("enemy", 300, stage_index=0)["value"] for _ in range(400)) / 400.0
        s2_avg = sum(lm.roll_loot("enemy", 300, stage_index=2)["value"] for _ in range(400)) / 400.0
        self.assertGreater(s2_avg, s0_avg * 2.0)

    def test_save_manager_level_sequence_validation(self):
        """验证存档保存/读取 level_sequence、stage_index 与猎犬延迟重生 TTL，并拦截越界值。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            sm = SaveManager(save_dir=tmpdir)
            payload = TestSaveManager._sample_state()
            payload["level_sequence"] = ["1-2", "1-3", "1-1"]
            payload["stage_index"] = 1
            payload["current_level"] = "1-3"
            payload["level"]["hound"] = {
                "spawned": False,
                "x": 0,
                "y": 0,
                "hits": 1,
                "stun_ttl": 0,
                "pending_respawn_ttl": 1800,
                "pending_hits": 1,
            }
            ok, msg = sm.save_slot(1, payload)
            self.assertTrue(ok, msg)
            ok_l, loaded, _ = sm.load_slot(1)
            self.assertTrue(ok_l)
            self.assertEqual(loaded["level_sequence"], ["1-2", "1-3", "1-1"])
            self.assertEqual(loaded["stage_index"], 1)
            self.assertEqual(loaded["level"]["hound"]["pending_respawn_ttl"], 1800)

            bad = TestSaveManager._sample_state()
            bad["level_sequence"] = ["1-1", "1-2"]
            bad["stage_index"] = 2
            ok_bad, _ = sm.save_slot(2, bad)
            self.assertFalse(ok_bad)

    def test_random_raid_portal_transition_and_final_flag_subprocess(self):
        """在隔离子进程中验证随机三关序列、前两关传送门继承与最终关终点旗杆。"""
        import subprocess
        env = dict(os.environ)
        env["SDL_VIDEODRIVER"] = "dummy"
        env["SDL_AUDIODRIVER"] = "dummy"
        script = "\n".join([
            "import os, shutil, sys, tempfile, pygame as pg",
            "sys.path.insert(0, {!r})".format(PROJECT_ROOT),
            "from data import setup, constants as c",
            "from data.states import prep_screen, level1",
            "from data.components.stash_manager import StashManager",
            "td = tempfile.mkdtemp()",
            "try:",
            "    sm = StashManager(os.path.join(td, 'stash.json'))",
            "    sm.load()",
            "    sm.record_run(10000, True)",
            "    ps = prep_screen.PrepState()",
            "    ps.stash_manager = sm",
            "    seqs = []",
            "    for _ in range(5):",
            "        p = {c.COIN_TOTAL:0, c.SCORE:0, c.LIVES:3, c.TOP_SCORE:0, c.CURRENT_TIME:0.0, c.LEVEL_STATE:None, c.CAMERA_START_X:0, c.MARIO_DEAD:False}",
            "        ps.startup(0, p)",
            "        ps.selected_gear = 2",
            "        ps._confirm_deploy()",
            "        seq = p['level_sequence']",
            "        assert len(seq) == 3 and set(seq) == {'1-1', '1-2', '1-3'}",
            "        assert p['stage_index'] == 0 and p['current_level'] == seq[0]",
            "        seqs.append(tuple(seq))",
            "    lvl = level1.Level1()",
            "    lvl.save_manager.save_dir = td",
            "    lvl.startup(1000, ps.persist)",
            "    assert lvl.overhead_info_display.time == 270",
            "    assert lvl.is_portal_stage is True and lvl.portal is not None and lvl.flag is None",
            "    assert lvl.mario.big is True and lvl.mario.fire is True",
            "    lvl.inventory.add_item({'id':'crown', 'name':'Princess Crown', 'rarity':'mythic', 'value':3500})",
            "    lvl.update(setup.SCREEN, pg.key.get_pressed(), 1050)",
            "    assert lvl.hound.spawned is True",
            "    lvl.overhead_info_display.time = 215",
            "    lvl.mario.rect.center = lvl.portal.rect.center",
            "    lvl.get_event(pg.event.Event(pg.KEYDOWN, {'key': pg.K_e, 'mod': 0}))",
            "    assert lvl.done and lvl.next == c.LOAD_SCREEN and lvl.persist['stage_index'] == 1",
            "    lvl.done = False",
            "    lvl.startup(5000, lvl.persist)",
            "    assert lvl.current_level == seq[1] and lvl.is_portal_stage is True and lvl.portal is not None and lvl.flag is None",
            "    assert lvl.overhead_info_display.time == 215",
            "    assert lvl.inventory.get_safe_value() == 3500",
            "    assert lvl.mario.big is True and lvl.mario.fire is True",
            "    assert not lvl.hound.spawned and lvl.hound_pending_respawn_at == 7500",
            "    lvl.update(setup.SCREEN, pg.key.get_pressed(), 6000)",
            "    assert not lvl.hound.spawned",
            "    lvl.update(setup.SCREEN, pg.key.get_pressed(), 7600)",
            "    assert lvl.hound.spawned",
            "    snap = lvl.export_save_state(7600)",
            "    assert lvl.save_manager.save_slot(1, snap)[0]",
            "    lvl.overhead_info_display.time = 180",
            "    lvl.mario.rect.center = lvl.portal.rect.center",
            "    lvl.get_event(pg.event.Event(pg.KEYDOWN, {'key': pg.K_UP, 'mod': 0}))",
            "    assert lvl.done and lvl.persist['stage_index'] == 2",
            "    lvl.done = False",
            "    lvl.startup(9000, lvl.persist)",
            "    assert lvl.current_level == seq[2] and lvl.is_portal_stage is False and lvl.portal is None and lvl.flag is not None",
            "    assert lvl.overhead_info_display.time == 180 and lvl.inventory.get_safe_value() == 3500",
            "    lvl.flag_timer = 9000",
            "    lvl.current_time = 11500",
            "    lvl.end_game()",
            "    assert lvl.next == c.RESULT_SCREEN and lvl.persist['extraction_result']['success'] is True",
            "    assert lvl.persist['extraction_result']['bonus_amount'] == 700",
            "    ok_l, loaded, _ = lvl.save_manager.load_slot(1)",
            "    assert ok_l",
            "    lvl.restore_save_state(loaded, 12000)",
            "    assert lvl.stage_index == 1 and lvl.current_level == seq[1] and lvl.portal is not None and lvl.flag is None",
            "    print('RANDOM_RAID_PORTAL_E2E_OK', len(set(seqs)))",
            "finally:",
            "    shutil.rmtree(td, ignore_errors=True)",
        ])
        out = subprocess.check_output([sys.executable, "-B", "-c", script], cwd=PROJECT_ROOT, env=env, text=True)
        self.assertIn("RANDOM_RAID_PORTAL_E2E_OK", out)
        self.assertNotIn("data.setup", sys.modules)


class TestLevelSelectScreen(unittest.TestCase):
    """测试经典模式关卡选择界面 LevelSelectState 与主菜单/过场/连关路由。"""

    def test_level_select_keyboard_selection_and_cancel(self):
        """验证 UP/DOWN、数字键 1-3 选择、ENTER 初始化经典模式与 ESC 返回主菜单（无 data.setup 依赖）。"""
        import pygame as pg
        from data import constants as c
        from data.states.level_select_screen import LevelSelectState

        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        pg.init()
        try:
            ls = LevelSelectState()
            persist = {
                c.COIN_TOTAL: 25,
                c.SCORE: 9999,
                c.LIVES: 1,
                c.TOP_SCORE: 12345,
                c.CURRENT_TIME: 5000.0,
                c.LEVEL_STATE: c.FROZEN,
                c.CAMERA_START_X: 400,
                c.MARIO_DEAD: True,
                "game_mode": "extraction",
                "current_level": "1-1",
                "carry_big": True,
                "carry_fire": True,
                "level_sequence": ["1-3", "1-1", "1-2"],
                "stage_index": 2,
                "pending_save_data": {"dummy": 1},
            }
            ls.startup(100, persist)
            ls._wait_key_release = False
            self.assertEqual(ls.cursor_index, 0)

            # 方向键循环选择：0 -> 2 -> 0 -> 1
            ls.get_event(pg.event.Event(pg.KEYDOWN, {"key": pg.K_UP, "mod": 0}))
            self.assertEqual(ls.cursor_index, 2)
            ls.get_event(pg.event.Event(pg.KEYDOWN, {"key": pg.K_DOWN, "mod": 0}))
            self.assertEqual(ls.cursor_index, 0)
            ls.get_event(pg.event.Event(pg.KEYDOWN, {"key": pg.K_2, "mod": 0}))
            self.assertEqual(ls.cursor_index, 1)

            # 离屏绘制不报错
            surf = pg.Surface(c.SCREEN_SIZE)
            ls.update(surf, pg.key.get_pressed(), 120)

            # 确认进入 1-2：应干净重置经典数据并保留 TOP_SCORE
            ls.get_event(pg.event.Event(pg.KEYDOWN, {"key": pg.K_RETURN, "mod": 0}))
            self.assertTrue(ls.done)
            self.assertEqual(ls.next, c.LOAD_SCREEN)
            self.assertEqual(persist["game_mode"], "classic")
            self.assertEqual(persist["current_level"], "1-2")
            self.assertEqual(persist[c.LIVES], 3)
            self.assertEqual(persist[c.SCORE], 0)
            self.assertEqual(persist[c.COIN_TOTAL], 0)
            self.assertEqual(persist[c.TOP_SCORE], 12345)
            self.assertEqual(persist[c.CAMERA_START_X], 0)
            self.assertFalse(persist[c.MARIO_DEAD])
            self.assertNotIn("carry_fire", persist)
            self.assertNotIn("level_sequence", persist)
            self.assertNotIn("pending_save_data", persist)

            # 按 3 选中后按 ESC 取消返回主菜单
            ls.startup(200, persist)
            ls._wait_key_release = False
            ls.get_event(pg.event.Event(pg.KEYDOWN, {"key": pg.K_3, "mod": 0}))
            self.assertEqual(ls.cursor_index, 2)
            ls.get_event(pg.event.Event(pg.KEYDOWN, {"key": pg.K_ESCAPE, "mod": 0}))
            self.assertTrue(ls.done)
            self.assertEqual(ls.next, c.MAIN_MENU)

            # 按 SPACE 也能确认进入 1-3
            ls.startup(300, persist)
            ls._wait_key_release = False
            ls.get_event(pg.event.Event(pg.KEYDOWN, {"key": pg.K_3, "mod": 0}))
            ls.get_event(pg.event.Event(pg.KEYDOWN, {"key": pg.K_SPACE, "mod": 0}))
            self.assertTrue(ls.done)
            self.assertEqual(ls.next, c.LOAD_SCREEN)
            self.assertEqual(persist["current_level"], "1-3")
        finally:
            self.assertNotIn("data.setup", sys.modules)

    def test_classic_level_select_routing_and_load_screen_subprocess(self):
        """在隔离子进程中验证主菜单路由、LoadScreen 动态 WORLD 编号及从 1-2 直通 1-3 胜利结算。"""
        import subprocess
        env = dict(os.environ)
        env["SDL_VIDEODRIVER"] = "dummy"
        env["SDL_AUDIODRIVER"] = "dummy"
        script = "\n".join([
            "import sys, pygame as pg",
            "sys.path.insert(0, {!r})".format(PROJECT_ROOT),
            "from data import setup, constants as c",
            "from data.states import main_menu, level_select_screen, load_screen, level1, result_screen",
            "menu = main_menu.Menu()",
            "menu._wait_key_release = False",
            "# CLASSIC MODE -> START GAME 进入 LEVEL_SELECT",
            "assert menu.game_info['game_mode'] == 'classic'",
            "menu.get_event(pg.event.Event(pg.KEYDOWN, {'key': pg.K_RETURN, 'mod': 0}))",
            "assert menu.done and menu.next == c.LEVEL_SELECT",
            "# EXTRACTION MODE -> START GAME 仍进入 PREP_SCREEN",
            "menu.done = False",
            "menu.game_info['game_mode'] = 'extraction'",
            "menu.get_event(pg.event.Event(pg.KEYDOWN, {'key': pg.K_RETURN, 'mod': 0}))",
            "assert menu.done and menu.next == c.PREP_SCREEN",
            "# 从关卡选择页选 1-2 -> LoadScreen 顶部与中心均显示 1-2 -> 进入 Level1(1-2)",
            "menu.game_info['game_mode'] = 'classic'",
            "ls = level_select_screen.LevelSelectState()",
            "ls.startup(100, menu.persist)",
            "ls._wait_key_release = False",
            "ls.get_event(pg.event.Event(pg.KEYDOWN, {'key': pg.K_2, 'mod': 0}))",
            "ls.get_event(pg.event.Event(pg.KEYDOWN, {'key': pg.K_RETURN, 'mod': 0}))",
            "assert ls.done and ls.next == c.LOAD_SCREEN and ls.persist['current_level'] == '1-2'",
            "ld = load_screen.LoadScreen()",
            "ld.startup(200, ls.persist)",
            "assert ld.overhead_info._get_level_label() == '1-2'",
            "assert len(ld.overhead_info.center_labels[1]) == 3",
            "assert ld.overhead_info.center_labels[1][2].image == ld.overhead_info.image_dict['2']",
            "assert ld.overhead_info.stage_label[2].image == ld.overhead_info.image_dict['2']",
            "lvl = level1.Level1()",
            "lvl.startup(300, ld.persist)",
            "assert lvl.current_level == '1-2' and lvl.overhead_info_display._get_level_label() == '1-2'",
            "# 1-2 通关后推进 1-3",
            "lvl.flag_timer = 1000; lvl.current_time = 3500; lvl.end_game()",
            "assert lvl.done and lvl.next == c.LOAD_SCREEN and lvl.persist['current_level'] == '1-3'",
            "ld.startup(4000, lvl.persist)",
            "assert ld.overhead_info.center_labels[1][2].image == ld.overhead_info.image_dict['3']",
            "lvl.done = False; lvl.startup(4500, ld.persist)",
            "assert lvl.current_level == '1-3'",
            "# 1-3 通关后进 GAME_OVER -> RESULT_SCREEN（classic_cleared=True）",
            "lvl.flag_timer = 5000; lvl.current_time = 7500; lvl.end_game()",
            "assert lvl.done and lvl.next == c.GAME_OVER and lvl.persist['classic_cleared'] is True",
            "rs = result_screen.ResultState()",
            "rs.startup(8000, lvl.persist)",
            "assert rs.game_mode == 'classic' and rs.classic_summary['cleared'] is True",
            "print('LEVEL_SELECT_E2E_OK')",
        ])
        out = subprocess.check_output([sys.executable, "-B", "-c", script], cwd=PROJECT_ROOT, env=env, text=True)
        self.assertIn("LEVEL_SELECT_E2E_OK", out)
        self.assertNotIn("data.setup", sys.modules)

    def test_fire_mario_hit_enemy_on_portal_stage_subprocess(self):
        """回归测试：摸金模式传送门关卡（self.flag=None）下火焰花碰怪降级不崩溃。"""
        import subprocess
        env = dict(os.environ)
        env["SDL_VIDEODRIVER"] = "dummy"
        env["SDL_AUDIODRIVER"] = "dummy"
        script = "\n".join([
            "import sys, pygame as pg",
            "sys.path.insert(0, {!r})".format(PROJECT_ROOT),
            "from data import setup, constants as c",
            "from data.states import level1",
            "from data.components import enemies",
            "persist = {",
            "    c.COIN_TOTAL: 0, c.SCORE: 0, c.LIVES: 1, c.TOP_SCORE: 0,",
            "    c.CURRENT_TIME: 0.0, c.LEVEL_STATE: None, c.CAMERA_START_X: 0,",
            "    c.MARIO_DEAD: False, 'game_mode': 'extraction',",
            "    'level_sequence': ['1-1', '1-2', '1-3'], 'stage_index': 0,",
            "    'current_level': '1-1', 'loadout_big': True, 'loadout_fire': True,",
            "    'safe_capacity': 1, 'loadout_cost': 1200,",
            "}",
            "lvl = level1.Level1()",
            "lvl.startup(1000, persist)",
            "assert lvl.is_portal_stage is True and lvl.flag is None",
            "assert lvl.mario.big is True and lvl.mario.fire is True",
            "# 放置一只板栗仔与火焰马里奥侧面碰撞，触发 BIG_TO_SMALL -> FROZEN -> check_flag()",
            "g = enemies.Goomba(y=lvl.mario.rect.bottom, x=lvl.mario.rect.centerx, direction=c.LEFT, name='goomba')",
            "g.rect.midbottom = (lvl.mario.rect.centerx + 4, lvl.mario.rect.bottom)",
            "lvl.enemy_group.add(g)",
            "lvl.mario_and_enemy_group.add(g)",
            "keys = pg.key.get_pressed()",
            "t = 1050",
            "lvl.update(setup.SCREEN, keys, t)",
            "assert lvl.mario.state == c.BIG_TO_SMALL, f'state={lvl.mario.state}'",
            "t += 20",
            "lvl.update(setup.SCREEN, keys, t)",
            "assert lvl.state == c.FROZEN, f'level_state={lvl.state}, mario_state={lvl.mario.state}'",
            "# 推进过渡帧直至完整降级为小马里奥并恢复 NOT_FROZEN",
            "for _ in range(90):",
            "    t += 20",
            "    lvl.update(setup.SCREEN, keys, t)",
            "    if lvl.state == c.NOT_FROZEN:",
            "        break",
            "assert lvl.state == c.NOT_FROZEN, f'stuck in {lvl.state}'",
            "assert lvl.mario.big is False and lvl.mario.fire is False",
            "assert lvl.mario.dead is False",
            "assert lvl.mario.hurt_invincible is True",
            "print('FIRE_HIT_PORTAL_STAGE_OK')",
        ])
        out = subprocess.check_output([sys.executable, "-B", "-c", script], cwd=PROJECT_ROOT, env=env, text=True)
        self.assertIn("FIRE_HIT_PORTAL_STAGE_OK", out)
        self.assertNotIn("data.setup", sys.modules)


class TestNewEnemiesAndPowerupFixes(unittest.TestCase):
    """验证道具离屏保留、火焰花直接变身、3 种新怪物、移动平台及三关存档兼容。"""

    def test_moving_platform_patrol_and_serialization(self):
        """验证 MovingPlatform 往返位移 (dx/dy) 及存档导出/还原（无 data.setup 依赖）。"""
        from data.components.moving_platform import MovingPlatform

        plat = MovingPlatform(x=100, y=300, width=80, height=18, axis="x", travel=10, speed=4.0, platform_index=2)
        plat.update()
        self.assertEqual(plat.dx, 4)
        self.assertEqual(plat.rect.left, 104)
        snap = plat.export_save_state()
        for _ in range(2):
            plat.update()
        self.assertEqual(plat.direction, -1)
        self.assertEqual(plat.rect.left, 110)
        plat.restore_save_state(snap)
        self.assertEqual(plat.rect.left, 104)
        self.assertEqual(plat.direction, 1)

    def test_level_configs_piranha_never_on_extraction_pipes(self):
        """验证 1-1/1-2/1-3 中食人花严禁挂载在撤离水管索引 2 与 4 上。"""
        from data.level_configs import get_level_config

        for lid in ("1-1", "1-2", "1-3"):
            cfg = get_level_config(lid)
            for pidx in cfg.get("piranha_plants", []):
                self.assertNotIn(pidx, (2, 4), f"{lid} put piranha on extraction pipe {pidx}")

    def test_powerups_fireflower_enemies_and_save_subprocess(self):
        """隔离子进程端到端验证：道具离屏保留/火球照常销毁、小马里奥吃火焰花直变、新怪物行为与三关存档往返。"""
        import subprocess
        env = dict(os.environ)
        env["SDL_VIDEODRIVER"] = "dummy"
        env["SDL_AUDIODRIVER"] = "dummy"
        script = "\n".join([
            "import os, shutil, sys, tempfile, pygame as pg",
            "sys.path.insert(0, {!r})".format(PROJECT_ROOT),
            "from data import setup, constants as c",
            "from data.states import level1",
            "from data.components import powerups, enemies",
            "td = tempfile.mkdtemp()",
            "try:",
            "    for lid in ('1-1', '1-2', '1-3'):",
            "        p = {c.COIN_TOTAL:0, c.SCORE:0, c.LIVES:3, c.TOP_SCORE:0, c.CURRENT_TIME:0.0, c.LEVEL_STATE:None, c.CAMERA_START_X:0, c.MARIO_DEAD:False, 'game_mode':'extraction', 'level_sequence':['1-1','1-2','1-3'], 'stage_index':('1-1','1-2','1-3').index(lid), 'current_level':lid}",
            "        lvl = level1.Level1()",
            "        lvl.save_manager.save_dir = td",
            "        lvl.startup(1000, p)",
            "        # 摸金模式下食人花绝不在索引 2 / 4 撤离水管上",
            "        for pl in lvl.piranha_group:",
            "            assert pl.pipe_index not in (2, 4)",
            "        if lid == '1-1':",
            "            # 1. 小马里奥拾取火焰花立即直接变身 big=True & fire=True，且底边锚点不变",
            "            old_bottom = lvl.mario.rect.bottom",
            "            assert lvl.mario.big is False and lvl.mario.fire is False",
            "            fl = powerups.FireFlower(lvl.mario.rect.centerx, lvl.mario.rect.y)",
            "            lvl.powerup_group.add(fl)",
            "            lvl._collect_powerup(fl)",
            "            assert lvl.mario.big is True and lvl.mario.fire is True",
            "            assert lvl.mario.rect.bottom == old_bottom",
            "            # 显式火焰花宝箱在降级小马里奥后仍保留 FIREFLOWER",
            "            lvl.convert_fireflowers_to_mushrooms()",
            "            explicit_boxes = [b for b in lvl.coin_box_group if getattr(b, '_explicit_fireflower', False)]",
            "            assert len(explicit_boxes) >= 1 and all(b.contents == c.FIREFLOWER for b in explicit_boxes)",
            "            # 2. 道具在当前 viewport 左侧/右侧但处于关卡世界内不被销毁；掉坑或越世界才销毁",
            "            lvl.viewport.x = 2000",
            "            m_keep = powerups.Mushroom(300, 400)",
            "            m_keep.state = c.SLIDE",
            "            f_keep = powerups.FireFlower(400, 400)",
            "            s_keep = powerups.Star(500, 400)",
            "            s_keep.state = c.BOUNCE",
            "            m_pit = powerups.Mushroom(300, c.SCREEN_HEIGHT + 150)",
            "            lvl.powerup_group.add(m_keep, f_keep, s_keep, m_pit)",
            "            lvl.delete_if_out_of_world(m_keep); lvl.delete_if_out_of_world(f_keep)",
            "            lvl.delete_if_out_of_world(s_keep); lvl.delete_if_out_of_world(m_pit)",
            "            assert m_keep in lvl.powerup_group and f_keep in lvl.powerup_group and s_keep in lvl.powerup_group",
            "            assert m_pit not in lvl.powerup_group",
            "            # 3. FireBall 离开 viewport 依然立即销毁释放名额",
            "            fb = powerups.FireBall(lvl.viewport.right + 40, 300, True)",
            "            lvl.powerup_group.add(fb)",
            "            fb.update(lvl.game_info, lvl.viewport)",
            "            assert fb not in lvl.powerup_group",
            "            # 4. HoppingKoopa 踩踏一次失翅变为普通行走红乌龟",
            "            hk = enemies.HoppingKoopa(y=538, x=2200, has_wings=True)",
            "            lvl.enemy_group.add(hk)",
            "            lvl.mario.y_vel = 5",
            "            lvl.adjust_mario_for_y_enemy_collisions(hk)",
            "            assert hk.has_wings is False and hk in lvl.enemy_group",
            "            # 5. Spiny 不可踩踏 -> 火焰马里奥降级（不直接消灭 Spiny）",
            "            sp = enemies.Spiny(y=538, x=2400)",
            "            lvl.enemy_group.add(sp)",
            "            lvl.mario.invincible = False; lvl.mario.big = True; lvl.mario.fire = True; lvl.mario.hurt_invincible = False",
            "            lvl.adjust_mario_for_y_enemy_collisions(sp)",
            "            assert lvl.mario.state == c.BIG_TO_SMALL and sp in lvl.enemy_group",
            "            # 6. PiranhaPlant 不可踩踏且贴管口不探头",
            "            pl = enemies.PiranhaPlant(pipe_centerx=3000, pipe_top=450, pipe_width=83, pipe_index=3)",
            "            assert pl._is_mario_blocking(pg.Rect(2990, 400, 30, 40)) is True",
            "            assert pl.can_stomp is False",
            "        # 7. 新怪物与移动平台存档导出/恢复校验（覆盖 1-2/1-3 移动平台）",
            "        if lid in ('1-2', '1-3'):",
            "            assert len(lvl.moving_platform_group) >= 2",
            "            for plat in lvl.moving_platform_group: plat.update()",
            "        hk_s = enemies.HoppingKoopa(y=538, x=600, has_wings=True)",
            "        sp_s = enemies.Spiny(y=538, x=700)",
            "        lvl.enemy_group.add(hk_s, sp_s)",
            "        snap = lvl.export_save_state(1500)",
            "        assert lvl.save_manager.save_slot(1, snap)[0], lvl.save_manager.save_slot(1, snap)[1]",
            "        ok_l, loaded, msg_l = lvl.save_manager.load_slot(1)",
            "        assert ok_l, msg_l",
            "        lvl.restore_save_state(loaded, 2000)",
            "        names = {e.name for e in lvl.enemy_group}",
            "        assert c.HOPPING_KOOPA in names and c.SPINY in names",
            "    print('NEW_ENEMIES_AND_POWERUPS_E2E_OK')",
            "finally:",
            "    shutil.rmtree(td, ignore_errors=True)",
        ])
        out = subprocess.check_output([sys.executable, "-B", "-c", script], cwd=PROJECT_ROOT, env=env, text=True)
        self.assertIn("NEW_ENEMIES_AND_POWERUPS_E2E_OK", out)
        self.assertNotIn("data.setup", sys.modules)


if __name__ == "__main__":
    unittest.main(verbosity=2)
