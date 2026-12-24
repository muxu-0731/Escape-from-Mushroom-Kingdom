from __future__ import division


import pygame as pg
from .. import setup, tools
from .. import constants as c
from .. import game_sound
from .. components import mario
from .. components import collider
from .. components import bricks
from .. components import coin_box
from .. components import enemies
from .. components import checkpoint
from .. components import flagpole
from .. components import info
from .. components import score
from .. components import castle_flag
from .. components import powerups
from .. components.save_manager import SaveManager
from .. components.inventory import Inventory
from .. components.loot import LootManager, LootItem, FloatingText
from .. components.extraction import ExtractionManager
from .. components.loot_hud import LootHUD
from .. components.hound import Hound
from .. components.portal import Portal
from .. components.moving_platform import MovingPlatform
from .. level_configs import STAGE_ORDER, get_level_config, get_next_level
from .. level_renderer import render_level_background


SAVE_KEY_SLOTS = {
    pg.K_F5: 1, pg.K_1: 1, pg.K_KP1: 1,
    pg.K_F6: 2, pg.K_2: 2, pg.K_KP2: 2,
    pg.K_F7: 3, pg.K_3: 3, pg.K_KP3: 3,
}

LOAD_KEY_SLOTS = {
    pg.K_F9: 1, pg.K_4: 1, pg.K_KP4: 1,
    pg.K_F10: 2, pg.K_5: 2, pg.K_KP5: 2,
    pg.K_F11: 3, pg.K_6: 3, pg.K_KP6: 3,
}


class Level1(tools._State):
    def __init__(self):
        tools._State.__init__(self)
        self.save_manager = SaveManager()
        self._hint_font = None

    def startup(self, current_time, persist):
        """Called when the State object is created"""
        self.game_info = persist
        self.persist = self.game_info
        self.current_time = current_time
        self.game_info[c.CURRENT_TIME] = current_time
        self.game_info[c.LEVEL_STATE] = c.NOT_FROZEN
        self.game_info[c.MARIO_DEAD] = False
        self.level_cfg = get_level_config(self.game_info.get("current_level", "1-1"))
        self.current_level = self.level_cfg["id"]
        self.game_info["current_level"] = self.current_level

        if self.is_extraction_mode():
            raw_seq = self.game_info.get("level_sequence")
            if isinstance(raw_seq, list) and len(raw_seq) >= 1 and all(isinstance(s, str) for s in raw_seq):
                self.level_sequence = list(raw_seq)
            else:
                self.level_sequence = list(STAGE_ORDER)
            self.stage_index = max(0, min(len(self.level_sequence) - 1, int(self.game_info.get("stage_index", 0))))
            self.level_cfg = get_level_config(self.level_sequence[self.stage_index])
            self.current_level = self.level_cfg["id"]
            self.game_info["level_sequence"] = list(self.level_sequence)
            self.game_info["stage_index"] = self.stage_index
            self.game_info["current_level"] = self.current_level
            self.is_portal_stage = self.stage_index < (len(self.level_sequence) - 1)
        else:
            self.level_sequence = list(STAGE_ORDER)
            self.stage_index = STAGE_ORDER.index(self.current_level) if self.current_level in STAGE_ORDER else 0
            self.is_portal_stage = False

        self.portal = None
        self.hound_pending_respawn_at = 0
        self.hound_pending_hits = 0

        self.state = c.NOT_FROZEN
        self.death_timer = 0
        self.flag_timer = 0
        self.flag_score = None
        self.flag_score_total = 0
        self.time_out_death = False
        self.hound_death = False
        self.loadout_cost = 0

        self.moving_score_list = []
        self.overhead_info_display = info.OverheadInfo(self.game_info, c.LEVEL)
        self.overhead_info_display.time = int(self.level_cfg.get("time_limit", 401))
        self.sound_manager = game_sound.Sound(self.overhead_info_display)

        self.setup_background()
        self.setup_ground()
        self.setup_pipes()
        self.setup_steps()
        self.setup_moving_platforms()
        self.setup_bricks()
        self.setup_coin_boxes()
        self.setup_flag_pole()
        self.setup_enemies()
        self.setup_mario()
        self.setup_checkpoints()
        self.setup_spritegroups()

        pending_save = self.game_info.pop("pending_save_data", None)
        pending_msg = self.game_info.pop("pending_save_msg", None)
        self._init_mode_systems(apply_loadout=(pending_save is None))

        if pending_save is not None:
            self.restore_save_state(pending_save, current_time)
            if pending_msg:
                self._show_toast(pending_msg, is_error=False)
        elif not self.is_extraction_mode():
            # 经典模式连关时继承上一关的大小/火焰形态
            if bool(self.game_info.get("carry_fire", False)):
                self.mario.apply_fire_form()
                self.convert_mushrooms_to_fireflowers()
            elif bool(self.game_info.get("carry_big", False)):
                self.mario.apply_big_form()
                self.convert_mushrooms_to_fireflowers()

    def is_extraction_mode(self):
        """判断当前关卡是否处于摸金（搜打撤）模式。"""
        return self.game_info.get("game_mode", "classic") == "extraction"

    def _init_mode_systems(self, apply_loadout=True):
        """根据 game_mode 初始化摸金模式专属容器、掉落、撤离、HUD、猎犬与跨传送门继承状态。"""
        self.hound_death = False
        self.hound_pending_respawn_at = 0
        self.hound_pending_hits = 0
        if self.is_extraction_mode():
            self.loot_manager = LootManager()
            is_portal_entry = bool(self.game_info.pop("portal_transition", False))
            safe_cap = max(1, min(4, int(self.game_info.get("safe_capacity", 1))))
            self.loadout_cost = max(0, int(self.game_info.get("loadout_cost", 0)))
            self.game_info[c.LIVES] = 1

            self.extraction_manager = ExtractionManager()
            self.extraction_manager.setup_from_pipes(
                self.pipe_group, flag_x=int(self.level_cfg["flag_x"])
            )
            self.loot_hud = LootHUD(self.loot_manager)
            hcfg = self.loot_manager.get_hound_config()
            self.hound = Hound(
                speed=hcfg["speed"],
                max_hits=hcfg["max_hits"],
                stun_duration_ms=hcfg["stun_ms"],
                trigger_value=hcfg["trigger_value"],
            )
            self.loot_group = pg.sprite.Group()
            self.floating_texts = []

            if is_portal_entry:
                # 跨传送门无缝继承时间、背包安全箱、形态与猎犬追击（2.5s 出生缓冲）
                self.overhead_info_display.time = max(
                    1, int(self.game_info.pop("carry_time", self.loot_manager.extraction_time_limit))
                )
                inv_dict = self.game_info.pop("carry_inventory", None)
                if isinstance(inv_dict, dict):
                    self.inventory = Inventory.from_dict(inv_dict)
                    self.game_info["safe_capacity"] = self.inventory.safe_capacity
                else:
                    self.inventory = Inventory(max_slots=6, safe_capacity=safe_cap)

                carry_fire = bool(self.game_info.pop("carry_fire", False))
                carry_big = bool(self.game_info.pop("carry_big", False)) or carry_fire
                if carry_fire:
                    self.mario.apply_fire_form()
                    self.convert_mushrooms_to_fireflowers()
                elif carry_big:
                    self.mario.apply_big_form()
                    self.convert_mushrooms_to_fireflowers()

                if bool(self.game_info.pop("carry_hound_spawned", False)):
                    self.hound_pending_respawn_at = int(self.current_time) + 2500
                    self.hound_pending_hits = max(
                        0, min(self.hound.max_hits - 1, int(self.game_info.pop("carry_hound_hits", 0)))
                    )
                    self.floating_texts.append(
                        FloatingText(
                            self.mario.rect.centerx,
                            self.mario.rect.top - 22,
                            "HOUND INBOUND (2.5s)!",
                            (255, 110, 90),
                            self.current_time,
                        )
                    )
                else:
                    self.game_info.pop("carry_hound_hits", None)
            else:
                self.overhead_info_display.time = int(self.loot_manager.extraction_time_limit)
                self.inventory = Inventory(max_slots=6, safe_capacity=safe_cap)
                if apply_loadout:
                    self._apply_extraction_loadout()

            self.overhead_info_display.sync_display(self.game_info)
        else:
            self.loadout_cost = 0
            self.inventory = None
            self.loot_manager = None
            self.extraction_manager = None
            self.loot_hud = None
            self.hound = None
            self.loot_group = pg.sprite.Group()
            self.floating_texts = []

    def _apply_extraction_loadout(self):
        """将 PrepState 购买的起装（大马里奥/火焰花）原子化同步到马里奥形态与碰撞盒。"""
        want_fire = bool(self.game_info.get("loadout_fire", False))
        want_big = bool(self.game_info.get("loadout_big", False)) or want_fire
        if not want_big:
            return

        if want_fire:
            self.mario.apply_fire_form()
        else:
            self.mario.apply_big_form()
        self.convert_mushrooms_to_fireflowers()


    def setup_background(self):
        """按关卡配置加载原版背景图或程序化预渲染地下洞穴/黄昏栈桥背景。"""
        bg_key = self.level_cfg.get("use_image_bg")
        if bg_key and bg_key in setup.GFX:
            raw_bg = setup.GFX[bg_key]
            raw_rect = raw_bg.get_rect()
            self.background = pg.transform.scale(
                raw_bg,
                (int(raw_rect.width * c.BACKGROUND_MULTIPLER),
                 int(raw_rect.height * c.BACKGROUND_MULTIPLER)),
            )
        else:
            self.background = render_level_background(
                self.level_cfg, setup.GFX.get("tile_set")
            )
        self.back_rect = self.background.get_rect()
        width = self.back_rect.width
        height = self.back_rect.height

        self.level = pg.Surface((width, height)).convert()
        self.level_rect = self.level.get_rect()
        self.viewport = setup.SCREEN.get_rect(bottom=self.level_rect.bottom)
        max_cam = max(0, self.level_rect.w - self.viewport.w)
        self.viewport.x = max(0, min(max_cam, int(self.game_info[c.CAMERA_START_X])))
        self._camera_x = float(self.viewport.x)


    def setup_ground(self):
        """按当前关卡配置创建地面、悬空栈桥及地下洞穴顶部岩顶碰撞体。"""
        rects = [
            collider.Collider(x, y, w, h)
            for (x, y, w, h) in self.level_cfg.get("ground", [])
        ]
        for (x, y, w, h) in self.level_cfg.get("ceiling_segments", []):
            rects.append(collider.Collider(x, y, w, h))
        self.ground_group = pg.sprite.Group(*rects)


    def setup_pipes(self):
        """按当前关卡配置创建水管碰撞体。"""
        pipe_list = [
            collider.Collider(x, y, w, h)
            for (x, y, w, h) in self.level_cfg.get("pipes", [])
        ]
        self.pipe_group = pg.sprite.Group(*pipe_list)


    def setup_steps(self):
        """按当前关卡配置创建阶梯与平台石块碰撞体。"""
        step_list = [
            collider.Collider(x, y, w, h)
            for (x, y, w, h) in self.level_cfg.get("steps", [])
        ]
        self.step_group = pg.sprite.Group(*step_list)

    def setup_moving_platforms(self):
        """按当前关卡配置创建水平往返/垂直升降移动平台。"""
        theme = self.level_cfg.get("theme", "sunset")
        plats = []
        for idx, pcfg in enumerate(self.level_cfg.get("moving_platforms", [])):
            plat = MovingPlatform(
                x=pcfg["x"],
                y=pcfg["y"],
                width=pcfg.get("width", 90),
                height=pcfg.get("height", 18),
                axis=pcfg.get("axis", "x"),
                travel=pcfg.get("travel", 120),
                speed=pcfg.get("speed", 1.6),
                direction=pcfg.get("direction", 1),
                theme=theme,
                platform_index=idx,
            )
            plats.append(plat)
        self.initial_moving_platforms = plats
        self.moving_platform_group = pg.sprite.Group(*plats)


    def setup_bricks(self):
        """按当前关卡配置创建可击碎/含道具砖块并分配唯一 spawn_index。"""
        self.coin_group = pg.sprite.Group()
        self.powerup_group = pg.sprite.Group()
        self.brick_pieces_group = pg.sprite.Group()

        brick_list = []
        for idx, (bx, by, contents) in enumerate(self.level_cfg.get("bricks", [])):
            if contents == c.SIXCOINS:
                sp = bricks.Brick(bx, by, contents, self.coin_group)
            elif contents is not None:
                sp = bricks.Brick(bx, by, contents, self.powerup_group)
            else:
                sp = bricks.Brick(bx, by)
            sp.spawn_index = idx
            sp.loot_dropped = False
            sp._explicit_fireflower = (contents == c.FIREFLOWER)
            brick_list.append(sp)
        self.initial_bricks = brick_list
        self.brick_group = pg.sprite.Group(*brick_list)


    def setup_coin_boxes(self):
        """按当前关卡配置创建问号宝箱并分配唯一 spawn_index。"""
        coin_box_list = []
        for idx, (cx, cy, contents) in enumerate(self.level_cfg.get("coin_boxes", [])):
            target_group = self.coin_group if contents == c.COIN else self.powerup_group
            box = coin_box.Coin_box(cx, cy, contents, target_group)
            box.spawn_index = idx
            box._explicit_fireflower = (contents == c.FIREFLOWER)
            coin_box_list.append(box)
        self.initial_coin_boxes = coin_box_list
        self.coin_box_group = pg.sprite.Group(*coin_box_list)


    def setup_flag_pole(self):
        """摸金前两关终点生成交互式传送门，最终关与经典模式正常生成结束旗杆。"""
        fx = int(self.level_cfg["flag_x"])
        if getattr(self, "is_portal_stage", False):
            self.flag = None
            self.flag_pole_group = pg.sprite.Group()
            next_idx = self.stage_index + 1
            next_lvl = self.level_sequence[next_idx]
            self.portal = Portal(
                fx,
                c.GROUND_HEIGHT,
                next_level=next_lvl,
                next_stage_num=next_idx + 1,
                total_stages=len(self.level_sequence),
            )
            return

        self.portal = None
        self.flag = flagpole.Flag(fx, 100)

        poles = [
            flagpole.Pole(fx, py)
            for py in (97, 137, 177, 217, 257, 297, 337, 377, 417, 450)
        ]
        finial = flagpole.Finial(fx + 2, 97)
        self.flag_pole_group = pg.sprite.Group(self.flag, finial, *poles)


    def _create_enemy(self, e_type, y_bottom, x=0, direction=c.LEFT):
        """按怪物类型常量实例化对应敌怪对象。"""
        if e_type == c.KOOPA:
            return enemies.Koopa(y=y_bottom, x=x, direction=direction)
        if e_type == c.HOPPING_KOOPA:
            return enemies.HoppingKoopa(y=y_bottom, x=x, direction=direction, has_wings=True)
        if e_type == c.SPINY:
            return enemies.Spiny(y=y_bottom, x=x, direction=direction)
        return enemies.Goomba(y=y_bottom, x=x, direction=direction)

    def setup_enemies(self):
        """按当前关卡配置创建分段敌人编队与非撤离水管食人花。"""
        self.enemy_group_list = []
        for _spawn_x, specs in self.level_cfg.get("enemies", []):
            grp = pg.sprite.Group()
            for e_type, y_bottom in specs:
                grp.add(self._create_enemy(e_type, y_bottom))
            self.enemy_group_list.append(grp)

        # 在非撤离装饰水管口挂载食人花（双重保险：严禁出现在摸金模式第 3/5 根撤离水管索引 2, 4）
        self.piranha_group = pg.sprite.Group()
        sorted_pipes = sorted(self.pipe_group.sprites(), key=lambda sp: sp.rect.x)
        forbidden = {2, 4} if self.is_extraction_mode() else set()
        for pipe_idx in self.level_cfg.get("piranha_plants", []):
            if pipe_idx in forbidden or not (0 <= pipe_idx < len(sorted_pipes)):
                continue
            p_sprite = sorted_pipes[pipe_idx]
            plant = enemies.PiranhaPlant(
                pipe_centerx=p_sprite.rect.centerx,
                pipe_top=p_sprite.rect.top,
                pipe_width=p_sprite.rect.width,
                pipe_index=pipe_idx,
            )
            self.piranha_group.add(plant)


    def setup_mario(self):
        """将马里奥放置在当前关卡起始位置。"""
        self.mario = mario.Mario()
        self.mario.rect.x = self.viewport.x + int(self.level_cfg.get("mario_start_x", 110))
        self.mario.rect.bottom = int(self.level_cfg.get("mario_start_bottom", c.GROUND_HEIGHT))


    def setup_checkpoints(self):
        """按当前关卡配置创建刷怪、旗杆、城堡及隐藏蘑菇触发点。"""
        checkpoint_list = []
        for idx, (cp_x, _specs) in enumerate(self.level_cfg.get("enemies", []), start=1):
            checkpoint_list.append(checkpoint.Checkpoint(cp_x, str(idx)))

        if not getattr(self, "is_portal_stage", False):
            checkpoint_list.append(checkpoint.Checkpoint(int(self.level_cfg["flag_cp_x"]), "11", 5, 6))
            checkpoint_list.append(checkpoint.Checkpoint(int(self.level_cfg["castle_x"]), "12"))

        for extra in self.level_cfg.get("extra_checkpoints", []):
            ex_x, ex_name, ex_y, ex_w, ex_h = extra
            checkpoint_list.append(checkpoint.Checkpoint(ex_x, ex_name, ex_y, ex_w, ex_h))

        for idx, cp in enumerate(checkpoint_list):
            cp.spawn_index = idx
        self.initial_checkpoints = checkpoint_list
        self.check_point_group = pg.sprite.Group(*checkpoint_list)


    def setup_spritegroups(self):
        """Sprite groups created for convenience"""
        self.sprites_about_to_die_group = pg.sprite.Group()
        self.shell_group = pg.sprite.Group()
        self.enemy_group = pg.sprite.Group()

        self.ground_step_pipe_group = pg.sprite.Group(self.ground_group,
                                                      self.pipe_group,
                                                      self.step_group)

        self.mario_and_enemy_group = pg.sprite.Group(self.mario,
                                                     self.enemy_group)
        self._mario_platform = None


    def update(self, surface, keys, current_time):
        """Updates Entire level using states.  Called by the control object"""
        self.game_info[c.CURRENT_TIME] = self.current_time = current_time
        self.handle_states(keys)
        self.check_if_time_out()
        self.blit_everything(surface)
        self.sound_manager.update(self.game_info, self.mario)



    def handle_states(self, keys):
        """If the level is in a FROZEN state, only mario will update"""
        if self.state == c.FROZEN:
            self.update_during_transition_state(keys)
        elif self.state == c.NOT_FROZEN:
            self.update_all_sprites(keys)
        elif self.state == c.IN_CASTLE:
            self.update_while_in_castle()
        elif self.state == c.FLAG_AND_FIREWORKS:
            self.update_flag_and_fireworks()


    def update_during_transition_state(self, keys):
        """Updates mario in a transition state (like becoming big, small,
         or dies). Checks if he leaves the transition state or dies to
         change the level state back"""
        self.mario.update(keys, self.game_info, self.powerup_group)
        for score in self.moving_score_list:
            score.update(self.moving_score_list, self.game_info)
        if self.flag_score:
            self.flag_score.update(None, self.game_info)
            self.check_to_add_flag_score()
        self.coin_box_group.update(self.game_info)
        self.flag_pole_group.update(self.game_info)
        self.check_if_mario_in_transition_state()
        self.check_flag()
        self.check_for_mario_death()
        if self.is_extraction_mode() and self.extraction_manager is not None:
            self.extraction_manager.update(self.mario, keys, tools.keybinding['down'], self.current_time)
            if self.extraction_manager.interrupted_reason:
                self.floating_texts.append(
                    FloatingText(self.mario.rect.centerx, self.mario.rect.top - 18,
                                 self.extraction_manager.interrupted_reason, (255, 95, 95), self.current_time)
                )
        self.overhead_info_display.update(self.game_info, self.mario)


    def check_if_mario_in_transition_state(self):
        """If mario is in a transition state, the level will be in a FREEZE
        state"""
        if self.mario.in_transition_state:
            self.game_info[c.LEVEL_STATE] = self.state = c.FROZEN
        elif self.mario.in_transition_state == False:
            if self.state == c.FROZEN:
                self.game_info[c.LEVEL_STATE] = self.state = c.NOT_FROZEN


    def update_all_sprites(self, keys):
        """Updates the location of all sprites on the screen."""
        self.mario.update(keys, self.game_info, self.powerup_group)
        for score in self.moving_score_list:
            score.update(self.moving_score_list, self.game_info)
        if self.flag_score:
            self.flag_score.update(None, self.game_info)
            self.check_to_add_flag_score()
        self.flag_pole_group.update()
        self.check_points_check()
        self.moving_platform_group.update()
        self._carry_mario_on_platforms()
        self.enemy_group.update(self.game_info)
        self.piranha_group.update(self.game_info, self.mario.rect)
        self.sprites_about_to_die_group.update(self.game_info, self.viewport)
        self.shell_group.update(self.game_info)
        self.brick_group.update()
        self.coin_box_group.update(self.game_info)
        self.powerup_group.update(self.game_info, self.viewport)
        self.coin_group.update(self.game_info, self.viewport)
        self.brick_pieces_group.update()
        self.adjust_sprite_positions()
        self.check_if_mario_in_transition_state()
        self.check_for_mario_death()
        self.update_viewport()
        if self.is_extraction_mode():
            self._update_extraction_systems(keys)
        self.overhead_info_display.update(self.game_info, self.mario)

    def _update_extraction_systems(self, keys):
        """更新摸金模式下掉落物物理、背包拾取、猎犬追击、飘字与撤离点读条逻辑。"""
        if self.mario.dead or self.time_out_death:
            return

        solid_group = pg.sprite.Group(
            self.ground_step_pipe_group, self.brick_group, self.coin_box_group, self.moving_platform_group
        )
        self.loot_group.update(solid_group, self.viewport, self.level_rect.w)

        picked = pg.sprite.spritecollide(self.mario, self.loot_group, True)
        for loot_sprite in picked:
            res = self.inventory.add_item(loot_sprite.item_data)
            item = res["item"]
            r_col = self.loot_manager.get_rarity_color(item["rarity"])
            if res["accepted"]:
                if res["destination"] == "safe_box" or item["rarity"] in ("rare", "epic", "legendary", "mythic"):
                    setup.SFX["powerup"].play()
                else:
                    setup.SFX["coin"].play()
                tag = " [SAFE!]" if res["destination"] == "safe_box" else ""
                label = "+${} {}{}".format(item["value"], item["name"], tag)
                self.floating_texts.append(
                    FloatingText(self.mario.rect.centerx, self.mario.rect.top - 16, label, r_col, self.current_time)
                )
            else:
                setup.SFX["bump"].play()
                self.floating_texts.append(
                    FloatingText(self.mario.rect.centerx, self.mario.rect.top - 16,
                                 "Bag Full (<${})".format(item["value"]), (190, 190, 200), self.current_time)
                )

        self._update_hound()
        if self.mario.dead:
            return

        for ft in self.floating_texts:
            ft.update(self.current_time)
        self.floating_texts = [ft for ft in self.floating_texts if ft.alive]

        ext_res = self.extraction_manager.update(
            self.mario, keys, tools.keybinding["down"], self.current_time
        )
        if self.extraction_manager.interrupted_reason:
            self.floating_texts.append(
                FloatingText(self.mario.rect.centerx, self.mario.rect.top - 20,
                             self.extraction_manager.interrupted_reason, (255, 95, 95), self.current_time)
            )
        if ext_res and ext_res.get("extracted") and not self.mario.dead and not self.time_out_death:
            self._finish_extraction(success=True, zone=ext_res["zone"])

    def _update_hound(self):
        """处理高价值猎犬苏醒、全图追击、火球/踩踏三击眩晕与触碰秒杀。"""
        if self.hound is None:
            return

        if not self.hound.spawned:
            if getattr(self, "hound_pending_respawn_at", 0) > 0:
                if int(self.current_time) >= self.hound_pending_respawn_at:
                    self.hound_pending_respawn_at = 0
                    self.hound.wake_up(
                        self.mario.rect.centerx,
                        self.mario.rect.centery,
                        self.current_time,
                        level_width=self.level_rect.w,
                    )
                    self.hound.hits = getattr(self, "hound_pending_hits", 0)
                    self.hound_pending_hits = 0
                    setup.SFX["powerup_appears"].play()
                    self.floating_texts.append(
                        FloatingText(
                            self.mario.rect.centerx,
                            self.mario.rect.top - 24,
                            "THE HOUND FOUND YOU!",
                            (255, 70, 70),
                            self.current_time,
                        )
                    )
                else:
                    return
            elif self.inventory.get_total_value() >= self.hound.trigger_value:
                self.hound.wake_up(
                    self.mario.rect.centerx,
                    self.mario.rect.centery,
                    self.current_time,
                    level_width=self.level_rect.w,
                )
                setup.SFX["powerup_appears"].play()
                self.floating_texts.append(
                    FloatingText(
                        self.mario.rect.centerx,
                        self.mario.rect.top - 24,
                        "DANGER: HOUND AWAKENED!",
                        (255, 70, 70),
                        self.current_time,
                    )
                )
            else:
                return

        self.hound.update(self.mario.rect.centerx, self.mario.rect.centery, self.current_time)

        # 1. 火球击中未眩晕的猎犬 -> 受击 +1（3 击眩晕 5 秒）
        for item in list(self.powerup_group):
            if getattr(item, "name", None) == c.FIREBALL and pg.sprite.collide_rect(item, self.hound):
                if not self.hound.is_stunned(self.current_time):
                    item.kill()
                    self.sprites_about_to_die_group.add(item)
                    item.explode_transition()
                    setup.SFX["kick"].play()
                    hit_res = self.hound.register_hit(self.current_time, stomp=False)
                    if hit_res["stunned_now"]:
                        self.floating_texts.append(
                            FloatingText(
                                self.hound.rect.centerx,
                                self.hound.rect.top - 18,
                                "HOUND STUNNED 5.0s!",
                                (255, 220, 75),
                                self.current_time,
                            )
                        )
                    else:
                        self.floating_texts.append(
                            FloatingText(
                                self.hound.rect.centerx,
                                self.hound.rect.top - 18,
                                "HOUND {}/{}".format(hit_res["hits"], self.hound.max_hits),
                                (255, 145, 75),
                                self.current_time,
                            )
                        )

        # 2. 马里奥与猎犬碰撞：正上方踩踏优先（弹跳+1）；非眩晕追击状态按标准敌人受击降级/无敌保护结算
        if not self.mario.dead and pg.sprite.collide_rect(self.mario, self.hound):
            stomp_from_above = (
                not self.hound.is_stunned(self.current_time)
                and self.mario.y_vel > 0
                and self.mario.rect.bottom <= (self.hound.rect.centery + 12)
            )
            if stomp_from_above:
                setup.SFX["stomp"].play()
                self.mario.rect.bottom = self.hound.rect.top - 2
                self.mario.y_vel = -8
                self.mario.state = c.JUMP
                hit_res = self.hound.register_hit(self.current_time, stomp=True)
                msg = (
                    "HOUND STUNNED 5.0s!"
                    if hit_res["stunned_now"]
                    else "STOMP {}/{}".format(hit_res["hits"], self.hound.max_hits)
                )
                col = (255, 220, 75) if hit_res["stunned_now"] else (255, 165, 80)
                self.floating_texts.append(
                    FloatingText(self.hound.rect.centerx, self.hound.rect.top - 18, msg, col, self.current_time)
                )
            elif self.hound.can_harm_mario(self.current_time):
                if (
                    self.mario.invincible
                    or self.mario.hurt_invincible
                    or self.mario.state == c.BIG_TO_SMALL
                ):
                    pass
                elif self.mario.big:
                    setup.SFX["pipe"].play()
                    self.mario.fire = False
                    self.mario.y_vel = -1
                    self.mario.state = c.BIG_TO_SMALL
                    self.mario.in_transition_state = True
                    self.mario.hurt_invincible = True
                    self.convert_fireflowers_to_mushrooms()
                    self.floating_texts.append(
                        FloatingText(
                            self.mario.rect.centerx,
                            self.mario.rect.top - 18,
                            "HOUND HIT!",
                            (255, 130, 95),
                            self.current_time,
                        )
                    )
                else:
                    self.hound_death = True
                    self.mario.start_death_jump(self.game_info)
                    self.state = c.FROZEN

    def _spawn_loot_at(self, source, x, y):
        """在摸金模式下按来源、坐标与当前阶段（0/1/2）生成战利品掉落实体。"""
        if not self.is_extraction_mode() or self.loot_manager is None:
            return
        item_data = self.loot_manager.roll_loot(source, x, stage_index=self.stage_index)
        r_col = self.loot_manager.get_rarity_color(item_data["rarity"])
        self.loot_group.add(LootItem(x, y, item_data, r_col))

    def _enter_portal(self):
        """玩家主动按下 E/UP 进入传送门，无缝携带全部局内状态前往下一张随机拼接地图。"""
        next_idx = self.stage_index + 1
        if next_idx >= len(self.level_sequence):
            return
        next_level = self.level_sequence[next_idx]
        hound_active = bool(
            self.hound is not None
            and (self.hound.spawned or getattr(self, "hound_pending_respawn_at", 0) > 0)
        )
        hound_hits = (
            int(self.hound.hits)
            if (self.hound is not None and self.hound.spawned)
            else int(getattr(self, "hound_pending_hits", 0))
        )

        self.persist["game_mode"] = "extraction"
        self.persist["level_sequence"] = list(self.level_sequence)
        self.persist["stage_index"] = next_idx
        self.persist["current_level"] = next_level
        self.persist["portal_transition"] = True
        self.persist["carry_inventory"] = self.inventory.to_dict()
        self.persist["carry_time"] = max(1, int(self.overhead_info_display.time))
        self.persist["carry_big"] = bool(self.mario.big)
        self.persist["carry_fire"] = bool(self.mario.fire)
        self.persist["carry_hound_spawned"] = hound_active
        self.persist["carry_hound_hits"] = hound_hits
        self.persist["safe_capacity"] = int(self.inventory.safe_capacity)
        self.persist["loadout_cost"] = int(getattr(self, "loadout_cost", 0))
        self.game_info[c.CAMERA_START_X] = 0

        self.sound_manager.stop_music()
        self._show_toast(
            "Stage {}/{} [{}]".format(next_idx + 1, len(self.level_sequence), next_level),
            is_error=False,
        )
        self.next = c.LOAD_SCREEN
        self.done = True

    def _finish_extraction(self, success, zone=None):
        """生成本局摸金结算明细并切换至 ResultState（局外结算界面）。"""
        fee_rate = (zone.fee_rate if zone is not None else 0.0) if success else 0.0
        bonus_rate = (zone.bonus_rate if zone is not None else 0.0) if success else 0.0
        zone_label = zone.label if (success and zone is not None) else "Failed"
        loadout_cost = int(getattr(self, "loadout_cost", self.game_info.get("loadout_cost", 0)))

        if success:
            failure_reason = ""
        elif getattr(self, "hound_death", False):
            failure_reason = "Caught by The Hound"
        elif getattr(self, "time_out_death", False):
            failure_reason = "Time Out"
        else:
            failure_reason = "Eliminated in Raid"

        result = self.inventory.calculate_extraction_result(
            success=success, fee_rate=fee_rate, bonus_rate=bonus_rate
        )
        result["zone_label"] = zone_label
        result["failure_reason"] = failure_reason
        result["loadout_cost"] = loadout_cost
        result["net_profit"] = int(result["net_value"]) - loadout_cost
        result["settled"] = False

        self.persist["extraction_result"] = result
        self.persist["last_extraction_result"] = result
        self.game_info[c.CAMERA_START_X] = 0
        self.sound_manager.stop_music()

        if success:
            self._show_toast("Extracted! +${}".format(result["net_value"]), is_error=False)
        else:
            self._show_toast("MIA! Safe Box: ${}".format(result["net_value"]), is_error=True)

        self.next = c.RESULT_SCREEN
        self.done = True


    def check_points_check(self):
        """Detect if checkpoint collision occurs, delete checkpoint,
        add enemies to self.enemy_group"""
        checkpoint = pg.sprite.spritecollideany(self.mario,
                                                 self.check_point_group)
        if checkpoint:
            checkpoint.kill()

            for i in range(1, len(self.enemy_group_list) + 1):
                if checkpoint.name == str(i):
                    for index, enemy in enumerate(self.enemy_group_list[i - 1]):
                        enemy.rect.x = self.viewport.right + (index * 60)
                    self.enemy_group.add(self.enemy_group_list[i - 1])

            if checkpoint.name == '11' and self.flag is not None:
                self.mario.state = c.FLAGPOLE
                self.mario.invincible = False
                self.mario.flag_pole_right = checkpoint.rect.right
                if self.mario.rect.bottom < self.flag.rect.y:
                    self.mario.rect.bottom = self.flag.rect.y
                self.flag.state = c.SLIDE_DOWN
                self.create_flag_points()

            elif checkpoint.name == '12':
                self.state = c.IN_CASTLE
                self.mario.kill()
                # 修复历史Bug：原代码误写为比较语句 self.mario.state == c.STAND，未能真正重置马里奥状态
                self.mario.state = c.STAND
                self.mario.in_castle = True
                self.overhead_info_display.state = c.FAST_COUNT_DOWN


            elif checkpoint.name == 'secret_mushroom' and self.mario.y_vel < 0:
                mushroom_box = coin_box.Coin_box(checkpoint.rect.x,
                                        checkpoint.rect.bottom - 40,
                                        '1up_mushroom',
                                        self.powerup_group)
                mushroom_box.start_bump(self.moving_score_list)
                self.coin_box_group.add(mushroom_box)

                self.mario.y_vel = 7
                self.mario.rect.y = mushroom_box.rect.bottom
                self.mario.state = c.FALL

            self.mario_and_enemy_group.add(self.enemy_group)


    def create_flag_points(self):
        """Creates the points that appear when Mario touches the
        flag pole"""
        x = int(self.level_cfg["flag_x"]) + 13
        y = c.GROUND_HEIGHT - 60
        mario_bottom = self.mario.rect.bottom

        if mario_bottom > (c.GROUND_HEIGHT - 40 - 40):
            self.flag_score = score.Score(x, y, 100, True)
            self.flag_score_total = 100
        elif mario_bottom > (c.GROUND_HEIGHT - 40 - 160):
            self.flag_score = score.Score(x, y, 400, True)
            self.flag_score_total = 400
        elif mario_bottom > (c.GROUND_HEIGHT - 40 - 240):
            self.flag_score = score.Score(x, y, 800, True)
            self.flag_score_total = 800
        elif mario_bottom > (c.GROUND_HEIGHT - 40 - 360):
            self.flag_score = score.Score(x, y, 2000, True)
            self.flag_score_total = 2000
        else:
            self.flag_score = score.Score(x, y, 5000, True)
            self.flag_score_total = 5000


    def adjust_sprite_positions(self):
        """Adjusts sprites by their x and y velocities and collisions"""
        self.adjust_mario_position()
        self.adjust_enemy_position()
        self.adjust_shell_position()
        self.adjust_powerup_position()


    def adjust_mario_position(self):
        """Adjusts Mario's position based on his x, y velocities and
        potential collisions"""
        self.last_x_position = self.mario.rect.right
        self.mario.rect.x += round(self.mario.x_vel)
        self.check_mario_x_collisions()

        if self.mario.in_transition_state == False:
            self.mario.rect.y += round(self.mario.y_vel)
            self.check_mario_y_collisions()

        # 仅限制在关卡世界左右边界内，解除原本随 viewport.x 左移的空气墙
        if self.mario.rect.x < 0:
            self.mario.rect.x = 0
        elif self.mario.rect.right > self.level_rect.w:
            self.mario.rect.right = self.level_rect.w


    def check_mario_x_collisions(self):
        """Check for collisions after Mario is moved on the x axis"""
        collider = pg.sprite.spritecollideany(self.mario, self.ground_step_pipe_group)
        coin_box = pg.sprite.spritecollideany(self.mario, self.coin_box_group)
        brick = pg.sprite.spritecollideany(self.mario, self.brick_group)
        enemy = pg.sprite.spritecollideany(self.mario, self.enemy_group)
        if enemy is None:
            for plant in self.piranha_group:
                if plant.is_exposed() and pg.sprite.collide_rect(self.mario, plant):
                    enemy = plant
                    break
        shell = pg.sprite.spritecollideany(self.mario, self.shell_group)
        powerup = pg.sprite.spritecollideany(self.mario, self.powerup_group)

        if coin_box:
            self.adjust_mario_for_x_collisions(coin_box)

        elif brick:
            self.adjust_mario_for_x_collisions(brick)

        elif collider:
            self.adjust_mario_for_x_collisions(collider)

        elif enemy:
            self._handle_mario_enemy_contact(enemy)

        elif shell:
            self.adjust_mario_for_x_shell_collisions(shell)

        elif powerup:
            self._collect_powerup(powerup)

    def _carry_mario_on_platforms(self):
        """若马里奥站立在移动平台上，则同步跟随平台像素增量 (dx, dy) 位移，防止滑落与穿模。"""
        plat = getattr(self, "_mario_platform", None)
        if plat is None or plat not in self.moving_platform_group:
            self._mario_platform = None
            return
        if self.mario.dead or self.mario.state == c.JUMP or self.mario.y_vel < 0:
            self._mario_platform = None
            return
        horiz_ok = (
            self.mario.rect.right > plat.rect.left + 2
            and self.mario.rect.left < plat.rect.right - 2
        )
        old_top = plat.rect.top - plat.dy
        vert_ok = abs(self.mario.rect.bottom - old_top) <= 6 or abs(self.mario.rect.bottom - plat.rect.top) <= 6
        if horiz_ok and vert_ok:
            self.mario.rect.x += plat.dx
            self.mario.rect.x = max(0, min(self.level_rect.w - self.mario.rect.width, self.mario.rect.x))
            self.mario.rect.bottom = plat.rect.top
            self.mario.y_vel = 0
        else:
            self._mario_platform = None

    def _handle_mario_enemy_contact(self, enemy):
        """统一处理马里奥被敌人（含食人花/尖刺龟/跳跃红乌龟）侧面或不可踩踏部位撞击。"""
        if self.mario.invincible:
            setup.SFX['kick'].play()
            self.game_info[c.SCORE] += 100
            self.moving_score_list.append(
                score.Score(self.mario.rect.right - self.viewport.x,
                            self.mario.rect.y, 100))
            enemy.kill()
            enemy.start_death_jump(c.RIGHT)
            self.sprites_about_to_die_group.add(enemy)
            self._spawn_loot_at("enemy", enemy.rect.centerx, enemy.rect.top)
        elif self.mario.big:
            setup.SFX['pipe'].play()
            self.mario.fire = False
            self.mario.y_vel = -1
            self.mario.state = c.BIG_TO_SMALL
            self.convert_fireflowers_to_mushrooms()
        elif self.mario.hurt_invincible:
            pass
        else:
            self.mario.start_death_jump(self.game_info)
            self.state = c.FROZEN

    def _collect_powerup(self, powerup):
        """统一处理马里奥拾取道具逻辑；小马里奥拾取火焰花立即直接变身火焰形态。"""
        if powerup.name == c.STAR:
            setup.SFX['powerup'].play()
            self.game_info[c.SCORE] += 1000
            self.moving_score_list.append(
                score.Score(self.mario.rect.centerx - self.viewport.x,
                            self.mario.rect.y, 1000))
            self.mario.invincible = True
            self.mario.invincible_start_timer = self.current_time
        elif powerup.name == c.MUSHROOM:
            setup.SFX['powerup'].play()
            self.game_info[c.SCORE] += 1000
            self.moving_score_list.append(
                score.Score(self.mario.rect.centerx - self.viewport.x,
                            self.mario.rect.y - 20, 1000))
            self.mario.y_vel = -1
            self.mario.state = c.SMALL_TO_BIG
            self.mario.in_transition_state = True
            self.convert_mushrooms_to_fireflowers()
        elif powerup.name == c.LIFE_MUSHROOM:
            self.moving_score_list.append(
                score.Score(powerup.rect.right - self.viewport.x,
                            powerup.rect.y,
                            c.ONEUP))
            self.game_info[c.LIVES] += 1
            setup.SFX['one_up'].play()
        elif powerup.name == c.FIREFLOWER:
            setup.SFX['powerup'].play()
            self.game_info[c.SCORE] += 1000
            self.moving_score_list.append(
                score.Score(self.mario.rect.centerx - self.viewport.x,
                            self.mario.rect.y, 1000))
            # 解除体型前置限制：无论大小马里奥拾取火焰花后均立即直接变身为火焰形态
            self.mario.apply_fire_form()
            self.mario.in_transition_state = False
            self.convert_mushrooms_to_fireflowers()

        if powerup.name != c.FIREBALL:
            powerup.kill()


    def convert_mushrooms_to_fireflowers(self):
        """When Mario becomes big, converts mushroom powerups to fireflower powerups"""
        for brick in self.brick_group:
            if brick.contents == c.MUSHROOM:
                brick.contents = c.FIREFLOWER
        for coin_box in self.coin_box_group:
            if coin_box.contents == c.MUSHROOM:
                coin_box.contents = c.FIREFLOWER


    def convert_fireflowers_to_mushrooms(self):
        """When Mario becomes small, revert upgraded boxes but keep explicit FIREFLOWER boxes intact."""
        for brick in self.brick_group:
            if brick.contents == c.FIREFLOWER and not getattr(brick, "_explicit_fireflower", False):
                brick.contents = c.MUSHROOM
        for coin_box in self.coin_box_group:
            if coin_box.contents == c.FIREFLOWER and not getattr(coin_box, "_explicit_fireflower", False):
                coin_box.contents = c.MUSHROOM


    def adjust_mario_for_x_collisions(self, collider):
        """Puts Mario flush next to the collider after moving on the x axis"""
        if self.mario.rect.x < collider.rect.x:
            self.mario.rect.right = collider.rect.left
        else:
            self.mario.rect.left = collider.rect.right

        self.mario.x_vel = 0


    def adjust_mario_for_x_shell_collisions(self, shell):
        """Deals with Mario if he hits a shell moving on the x axis"""
        if shell.state == c.JUMPED_ON:
            if self.mario.rect.x < shell.rect.x:
                self.game_info[c.SCORE] += 400
                self.moving_score_list.append(
                    score.Score(shell.rect.centerx - self.viewport.x,
                                shell.rect.y,
                                400))
                self.mario.rect.right = shell.rect.left
                shell.direction = c.RIGHT
                shell.x_vel = 5
                shell.rect.x += 5

            else:
                self.mario.rect.left = shell.rect.right
                shell.direction = c.LEFT
                shell.x_vel = -5
                shell.rect.x += -5

            shell.state = c.SHELL_SLIDE

        elif shell.state == c.SHELL_SLIDE:
            if self.mario.big and not self.mario.invincible:
                self.mario.state = c.BIG_TO_SMALL
            elif self.mario.invincible:
                self.game_info[c.SCORE] += 200
                self.moving_score_list.append(
                    score.Score(shell.rect.right - self.viewport.x,
                                shell.rect.y, 200))
                shell.kill()
                self.sprites_about_to_die_group.add(shell)
                shell.start_death_jump(c.RIGHT)
                self._spawn_loot_at("enemy", shell.rect.centerx, shell.rect.top)
            else:
                if not self.mario.hurt_invincible and not self.mario.invincible:
                    self.state = c.FROZEN
                    self.mario.start_death_jump(self.game_info)


    def _pick_closest_y_target(self, sprite_group):
        """从所有 Y 轴相交的砖块/宝箱中挑选与马里奥水平中心最近的一个；顶撞时尽量避免邻接已开启块抢占可碎块。"""
        hits = pg.sprite.spritecollide(self.mario, sprite_group, False)
        if not hits:
            return None
        if len(hits) == 1:
            return hits[0]

        mario_cx = self.mario.rect.centerx
        # 若马里奥处于上升顶撞状态且同时蹭到可顶块与已开启块，优先从 RESTING 块中取最近者
        if self.mario.y_vel < 0:
            resting_hits = [sp for sp in hits if getattr(sp, "state", None) == c.RESTING]
            if resting_hits:
                return min(resting_hits, key=lambda sp: abs(mario_cx - sp.rect.centerx))
        return min(hits, key=lambda sp: abs(mario_cx - sp.rect.centerx))

    def check_mario_y_collisions(self):
        """Checks for collisions when Mario moves along the y-axis"""
        ground_step_or_pipe = pg.sprite.spritecollideany(self.mario, self.ground_step_pipe_group)
        moving_plat = None
        if self.mario.y_vel >= 0:
            for plat in self.moving_platform_group:
                if pg.sprite.collide_rect(self.mario, plat) and (self.mario.rect.bottom - self.mario.y_vel) <= (plat.rect.top + 12):
                    moving_plat = plat
                    break
        enemy = pg.sprite.spritecollideany(self.mario, self.enemy_group)
        if enemy is None:
            for plant in self.piranha_group:
                if plant.is_exposed() and pg.sprite.collide_rect(self.mario, plant):
                    enemy = plant
                    break
        shell = pg.sprite.spritecollideany(self.mario, self.shell_group)
        brick = self._pick_closest_y_target(self.brick_group)
        coin_box = self._pick_closest_y_target(self.coin_box_group)
        powerup = pg.sprite.spritecollideany(self.mario, self.powerup_group)

        brick, coin_box = self.prevent_collision_conflict(brick, coin_box)

        if coin_box:
            self.adjust_mario_for_y_coin_box_collisions(coin_box)

        elif brick:
            self.adjust_mario_for_y_brick_collisions(brick)

        elif moving_plat is not None:
            self.mario.y_vel = 0
            self.mario.rect.bottom = moving_plat.rect.top
            self.mario.state = c.WALK
            self._mario_platform = moving_plat

        elif ground_step_or_pipe:
            self._mario_platform = None
            self.adjust_mario_for_y_ground_pipe_collisions(ground_step_or_pipe)

        elif enemy:
            if self.mario.invincible:
                setup.SFX['kick'].play()
                enemy.kill()
                self.sprites_about_to_die_group.add(enemy)
                enemy.start_death_jump(c.RIGHT)
                self._spawn_loot_at("enemy", enemy.rect.centerx, enemy.rect.top)
            else:
                self.adjust_mario_for_y_enemy_collisions(enemy)

        elif shell:
            self.adjust_mario_for_y_shell_collisions(shell)

        elif powerup:
            self._collect_powerup(powerup)

        self.test_if_mario_is_falling()


    def prevent_collision_conflict(self, obstacle1, obstacle2):
        """当马里奥同时碰撞砖块和问号箱时择优保留其一，避免接缝误挡可触发块。"""
        if obstacle1 and obstacle2:
            # 上升顶撞相邻砖块与问号箱接缝时，若一侧为未开启 RESTING 而另一侧已开启，优先响应可触发块
            if self.mario.y_vel < 0:
                ob1_resting = getattr(obstacle1, "state", None) == c.RESTING
                ob2_resting = getattr(obstacle2, "state", None) == c.RESTING
                if ob1_resting and not ob2_resting:
                    return obstacle1, False
                if ob2_resting and not ob1_resting:
                    return False, obstacle2

            obstacle1_distance = abs(self.mario.rect.centerx - obstacle1.rect.centerx)
            obstacle2_distance = abs(self.mario.rect.centerx - obstacle2.rect.centerx)

            if obstacle1_distance < obstacle2_distance:
                obstacle2 = False
            else:
                obstacle1 = False

        return obstacle1, obstacle2


    def adjust_mario_for_y_coin_box_collisions(self, coin_box):
        """Mario collisions with coin boxes on the y-axis"""
        if self.mario.rect.y > coin_box.rect.y:
            if coin_box.state == c.RESTING:
                if coin_box.contents == c.COIN:
                    self.game_info[c.SCORE] += 200
                    coin_box.start_bump(self.moving_score_list)
                    if coin_box.contents == c.COIN:
                        self.game_info[c.COIN_TOTAL] += 1
                else:
                    coin_box.start_bump(self.moving_score_list)
                self._spawn_loot_at("coin_box", coin_box.rect.centerx, coin_box.rect.top - 4)

            elif coin_box.state == c.OPENED:
                pass
            setup.SFX['bump'].play()
            self.mario.y_vel = 7
            self.mario.rect.y = coin_box.rect.bottom
            self.mario.state = c.FALL
        else:
            self.mario.y_vel = 0
            self.mario.rect.bottom = coin_box.rect.top
            self.mario.state = c.WALK


    def adjust_mario_for_y_brick_collisions(self, brick):
        """Mario collisions with bricks on the y-axis"""
        if self.mario.rect.y > brick.rect.y:
            if brick.state == c.RESTING:
                if self.mario.big and brick.contents is None:
                    setup.SFX['brick_smash'].play()
                    self.check_if_enemy_on_brick(brick)
                    if self.is_extraction_mode() and not getattr(brick, "loot_dropped", False):
                        brick.loot_dropped = True
                        self._spawn_loot_at("brick", brick.rect.centerx, brick.rect.top - 4)
                    brick.kill()
                    self.brick_pieces_group.add(
                        bricks.BrickPiece(brick.rect.x,
                                               brick.rect.y - (brick.rect.height/2),
                                               -2, -12),
                        bricks.BrickPiece(brick.rect.right,
                                               brick.rect.y - (brick.rect.height/2),
                                               2, -12),
                        bricks.BrickPiece(brick.rect.x,
                                               brick.rect.y,
                                               -2, -6),
                        bricks.BrickPiece(brick.rect.right,
                                               brick.rect.y,
                                               2, -6))
                else:
                    setup.SFX['bump'].play()
                    if brick.coin_total > 0:
                        self.game_info[c.COIN_TOTAL] += 1
                        self.game_info[c.SCORE] += 200
                    self.check_if_enemy_on_brick(brick)
                    if self.is_extraction_mode() and not getattr(brick, "loot_dropped", False):
                        brick.loot_dropped = True
                        self._spawn_loot_at("brick", brick.rect.centerx, brick.rect.top - 4)
                    brick.start_bump(self.moving_score_list)
            elif brick.state == c.OPENED:
                setup.SFX['bump'].play()
            self.mario.y_vel = 7
            self.mario.rect.y = brick.rect.bottom
            self.mario.state = c.FALL

        else:
            self.mario.y_vel = 0
            self.mario.rect.bottom = brick.rect.top
            self.mario.state = c.WALK


    def check_if_enemy_on_brick(self, brick):
        """Kills enemy if on a bumped or broken brick"""
        brick.rect.y -= 5

        enemy = pg.sprite.spritecollideany(brick, self.enemy_group)

        if enemy:
            setup.SFX['kick'].play()
            self.game_info[c.SCORE] += 100
            self.moving_score_list.append(
                score.Score(enemy.rect.centerx - self.viewport.x,
                            enemy.rect.y,
                            100))
            enemy.kill()
            self.sprites_about_to_die_group.add(enemy)
            if self.mario.rect.centerx > brick.rect.centerx:
                enemy.start_death_jump('right')
            else:
                enemy.start_death_jump('left')
            self._spawn_loot_at("enemy", enemy.rect.centerx, enemy.rect.top)

        brick.rect.y += 5



    def adjust_mario_for_y_ground_pipe_collisions(self, collider):
        """Mario collisions with pipes on the y-axis"""
        if collider.rect.bottom > self.mario.rect.bottom:
            self.mario.y_vel = 0
            self.mario.rect.bottom = collider.rect.top
            if self.mario.state == c.END_OF_LEVEL_FALL:
                self.mario.state = c.WALKING_TO_CASTLE
            else:
                self.mario.state = c.WALK
        elif collider.rect.top < self.mario.rect.top:
            self.mario.y_vel = 7
            self.mario.rect.top = collider.rect.bottom
            self.mario.state = c.FALL


    def test_if_mario_is_falling(self):
        """Changes Mario to a FALL state if more than a pixel above a pipe,
        ground, step or box"""
        self.mario.rect.y += 1
        test_collide_group = pg.sprite.Group(self.ground_step_pipe_group,
                                                 self.brick_group,
                                                 self.coin_box_group,
                                                 self.moving_platform_group)


        if pg.sprite.spritecollideany(self.mario, test_collide_group) is None:
            if self.mario.state != c.JUMP \
                and self.mario.state != c.DEATH_JUMP \
                and self.mario.state != c.SMALL_TO_BIG \
                and self.mario.state != c.BIG_TO_FIRE \
                and self.mario.state != c.BIG_TO_SMALL \
                and self.mario.state != c.FLAGPOLE \
                and self.mario.state != c.WALKING_TO_CASTLE \
                and self.mario.state != c.END_OF_LEVEL_FALL:
                self.mario.state = c.FALL
            elif self.mario.state == c.WALKING_TO_CASTLE or \
                self.mario.state == c.END_OF_LEVEL_FALL:
                self.mario.state = c.END_OF_LEVEL_FALL

        self.mario.rect.y -= 1


    def adjust_mario_for_y_enemy_collisions(self, enemy):
        """Mario collisions with all enemies on the y-axis"""
        # 食人花与尖刺龟不可踩踏：从上方落碰也触发标准受击逻辑
        if not getattr(enemy, "can_stomp", True):
            self._handle_mario_enemy_contact(enemy)
            return

        if self.mario.y_vel > 0:
            setup.SFX['stomp'].play()
            self.game_info[c.SCORE] += 100
            self.moving_score_list.append(
                score.Score(enemy.rect.centerx - self.viewport.x,
                            enemy.rect.y, 100))

            # 跳跃红乌龟首次踩踏：消除翅膀/跳跃能力变为普通行走红乌龟
            if enemy.name == c.HOPPING_KOOPA and getattr(enemy, "has_wings", False):
                enemy.strip_wings()
            else:
                enemy.state = c.JUMPED_ON
                enemy.kill()
                if enemy.name == c.GOOMBA:
                    enemy.death_timer = self.current_time
                    self.sprites_about_to_die_group.add(enemy)
                    self._spawn_loot_at("enemy", enemy.rect.centerx, enemy.rect.top)
                elif enemy.name in (c.KOOPA, c.HOPPING_KOOPA):
                    self.shell_group.add(enemy)

            self.mario.rect.bottom = enemy.rect.top
            self.mario.state = c.JUMP
            self.mario.y_vel = -7
        


    def adjust_mario_for_y_shell_collisions(self, shell):
        """Mario collisions with Koopas in their shells on the y axis"""
        if self.mario.y_vel > 0:
            self.game_info[c.SCORE] += 400
            self.moving_score_list.append(
                score.Score(self.mario.rect.centerx - self.viewport.x,
                            self.mario.rect.y, 400))
            if shell.state == c.JUMPED_ON:
                setup.SFX['kick'].play()
                shell.state = c.SHELL_SLIDE
                if self.mario.rect.centerx < shell.rect.centerx:
                    shell.direction = c.RIGHT
                    shell.rect.left = self.mario.rect.right + 5
                else:
                    shell.direction = c.LEFT
                    shell.rect.right = self.mario.rect.left - 5
            else:
                shell.state = c.JUMPED_ON


    def adjust_enemy_position(self):
        """Moves all enemies along the x, y axes and check for collisions"""
        for enemy in list(self.enemy_group):
            if getattr(enemy, "stays_in_pipe", False):
                continue
            # 尖刺龟（Spiny）在平台边缘自动折返巡逻而不掉入深坑
            if getattr(enemy, "turn_at_ledge", False) and enemy.state == c.WALK:
                probe_x = enemy.rect.right + 4 if enemy.direction == c.RIGHT else enemy.rect.left - 4
                probe_rect = pg.Rect(probe_x - 2, enemy.rect.bottom + 2, 4, 10)
                has_floor = False
                for grp in (self.ground_step_pipe_group, self.brick_group, self.coin_box_group, self.moving_platform_group):
                    for sp in grp:
                        if sp.rect.colliderect(probe_rect):
                            has_floor = True
                            break
                    if has_floor:
                        break
                if not has_floor:
                    enemy.direction = c.LEFT if enemy.direction == c.RIGHT else c.RIGHT
                    enemy.set_velocity()

            enemy.rect.x += enemy.x_vel
            self.check_enemy_x_collisions(enemy)

            enemy.rect.y += enemy.y_vel
            self.check_enemy_y_collisions(enemy)
            self.delete_if_off_screen(enemy)


    def check_enemy_x_collisions(self, enemy):
        """Enemy collisions along the x axis.  Removes enemy from enemy group
        in order to check against all other enemies then adds it back."""
        enemy.kill()

        collider = pg.sprite.spritecollideany(enemy, self.ground_step_pipe_group)
        enemy_collider = pg.sprite.spritecollideany(enemy, self.enemy_group)

        if collider:
            if enemy.direction == c.RIGHT:
                enemy.rect.right = collider.rect.left
                enemy.direction = c.LEFT
                enemy.x_vel = -2
            elif enemy.direction == c.LEFT:
                enemy.rect.left = collider.rect.right
                enemy.direction = c.RIGHT
                enemy.x_vel = 2


        elif enemy_collider:
            if enemy.direction == c.RIGHT:
                enemy.rect.right = enemy_collider.rect.left
                enemy.direction = c.LEFT
                enemy_collider.direction = c.RIGHT
                enemy.x_vel = -2
                enemy_collider.x_vel = 2
            elif enemy.direction == c.LEFT:
                enemy.rect.left = enemy_collider.rect.right
                enemy.direction = c.RIGHT
                enemy_collider.direction = c.LEFT
                enemy.x_vel = 2
                enemy_collider.x_vel = -2

        self.enemy_group.add(enemy)
        self.mario_and_enemy_group.add(self.enemy_group)


    def check_enemy_y_collisions(self, enemy):
        """Enemy collisions on the y axis"""
        collider = pg.sprite.spritecollideany(enemy, self.ground_step_pipe_group)
        brick = pg.sprite.spritecollideany(enemy, self.brick_group)
        coin_box = pg.sprite.spritecollideany(enemy, self.coin_box_group)

        if collider:
            if enemy.rect.bottom > collider.rect.bottom:
                enemy.y_vel = 7
                enemy.rect.top = collider.rect.bottom
                enemy.state = c.FALL
            elif enemy.rect.bottom < collider.rect.bottom:

                enemy.y_vel = 0
                enemy.rect.bottom = collider.rect.top
                enemy.state = c.WALK

        elif brick:
            if brick.state == c.BUMPED:
                enemy.kill()
                self.sprites_about_to_die_group.add(enemy)
                if self.mario.rect.centerx > brick.rect.centerx:
                    enemy.start_death_jump('right')
                else:
                    enemy.start_death_jump('left')
                self._spawn_loot_at("enemy", enemy.rect.centerx, enemy.rect.top)

            elif enemy.rect.x > brick.rect.x:
                enemy.y_vel = 7
                enemy.rect.top = brick.rect.bottom
                enemy.state = c.FALL
            else:
                enemy.y_vel = 0
                enemy.rect.bottom = brick.rect.top
                enemy.state = c.WALK

        elif coin_box:
            if coin_box.state == c.BUMPED:
                self.game_info[c.SCORE] += 100
                self.moving_score_list.append(
                    score.Score(enemy.rect.centerx - self.viewport.x,
                                enemy.rect.y, 100))
                enemy.kill()
                self.sprites_about_to_die_group.add(enemy)
                if self.mario.rect.centerx > coin_box.rect.centerx:
                    enemy.start_death_jump('right')
                else:
                    enemy.start_death_jump('left')
                self._spawn_loot_at("enemy", enemy.rect.centerx, enemy.rect.top)

            elif enemy.rect.x > coin_box.rect.x:
                enemy.y_vel = 7
                enemy.rect.top = coin_box.rect.bottom
                enemy.state = c.FALL
            else:
                enemy.y_vel = 0
                enemy.rect.bottom = coin_box.rect.top
                enemy.state = c.WALK


        else:
            enemy.rect.y += 1
            test_group = pg.sprite.Group(self.ground_step_pipe_group,
                                         self.coin_box_group,
                                         self.brick_group,
                                         self.moving_platform_group)
            if pg.sprite.spritecollideany(enemy, test_group) is None:
                if enemy.state != c.JUMP:
                    enemy.state = c.FALL

            enemy.rect.y -= 1


    def adjust_shell_position(self):
        """Moves any koopa in a shell along the x, y axes and checks for
        collisions"""
        for shell in self.shell_group:
            shell.rect.x += shell.x_vel
            self.check_shell_x_collisions(shell)

            shell.rect.y += shell.y_vel
            self.check_shell_y_collisions(shell)
            self.delete_if_off_screen(shell)


    def check_shell_x_collisions(self, shell):
        """Shell collisions along the x axis"""
        collider = pg.sprite.spritecollideany(shell, self.ground_step_pipe_group)
        enemy = pg.sprite.spritecollideany(shell, self.enemy_group)

        if collider:
            setup.SFX['bump'].play()
            if shell.x_vel > 0:
                shell.direction = c.LEFT
                shell.rect.right = collider.rect.left
            else:
                shell.direction = c.RIGHT
                shell.rect.left = collider.rect.right

        if enemy:
            setup.SFX['kick'].play()
            self.game_info[c.SCORE] += 100
            self.moving_score_list.append(
                score.Score(enemy.rect.right - self.viewport.x,
                            enemy.rect.y, 100))
            enemy.kill()
            self.sprites_about_to_die_group.add(enemy)
            enemy.start_death_jump(shell.direction)
            self._spawn_loot_at("enemy", enemy.rect.centerx, enemy.rect.top)


    def check_shell_y_collisions(self, shell):
        """Shell collisions along the y axis"""
        collider = pg.sprite.spritecollideany(shell, self.ground_step_pipe_group)

        if collider:
            shell.y_vel = 0
            shell.rect.bottom = collider.rect.top
            shell.state = c.SHELL_SLIDE

        else:
            shell.rect.y += 1
            if pg.sprite.spritecollideany(shell, self.ground_step_pipe_group) is None:
                shell.state = c.FALL
            shell.rect.y -= 1


    def adjust_powerup_position(self):
        """Moves mushrooms, stars and fireballs along the x, y axes"""
        for powerup in self.powerup_group:
            if powerup.name == c.MUSHROOM:
                self.adjust_mushroom_position(powerup)
            elif powerup.name == c.STAR:
                self.adjust_star_position(powerup)
            elif powerup.name == c.FIREBALL:
                self.adjust_fireball_position(powerup)
            elif powerup.name == '1up_mushroom':
                self.adjust_mushroom_position(powerup)


    def adjust_mushroom_position(self, mushroom):
        """Moves mushroom along the x, y axes. Never cull by viewport left/right."""
        if mushroom.state != c.REVEAL:
            mushroom.rect.x += mushroom.x_vel
            self.check_mushroom_x_collisions(mushroom)

            mushroom.rect.y += mushroom.y_vel
            self.check_mushroom_y_collisions(mushroom)
            self.delete_if_out_of_world(mushroom)


    def check_mushroom_x_collisions(self, mushroom):
        """Mushroom collisions along the x axis"""
        collider = pg.sprite.spritecollideany(mushroom, self.ground_step_pipe_group)
        brick = pg.sprite.spritecollideany(mushroom, self.brick_group)
        coin_box = pg.sprite.spritecollideany(mushroom, self.coin_box_group)

        if collider:
            self.adjust_mushroom_for_collision_x(mushroom, collider)

        elif brick:
            self.adjust_mushroom_for_collision_x(mushroom, brick)

        elif coin_box:
            self.adjust_mushroom_for_collision_x(mushroom, coin_box)


    def check_mushroom_y_collisions(self, mushroom):
        """Mushroom collisions along the y axis"""
        collider = pg.sprite.spritecollideany(mushroom, self.ground_step_pipe_group)
        brick = pg.sprite.spritecollideany(mushroom, self.brick_group)
        coin_box = pg.sprite.spritecollideany(mushroom, self.coin_box_group)

        if collider:
            self.adjust_mushroom_for_collision_y(mushroom, collider)
        elif brick:
            self.adjust_mushroom_for_collision_y(mushroom, brick)
        elif coin_box:
            self.adjust_mushroom_for_collision_y(mushroom, coin_box)
        else:
            self.check_if_falling(mushroom, self.ground_step_pipe_group)
            self.check_if_falling(mushroom, self.brick_group)
            self.check_if_falling(mushroom, self.coin_box_group)


    def adjust_mushroom_for_collision_x(self, item, collider):
        """Changes mushroom direction if collision along x axis"""
        if item.rect.x < collider.rect.x:
            item.rect.right = collider.rect.x
            item.direction = c.LEFT
        else:
            item.rect.x = collider.rect.right
            item.direction = c.RIGHT


    def adjust_mushroom_for_collision_y(self, item, collider):
        """Changes mushroom state to SLIDE after hitting ground from fall"""
        item.rect.bottom = collider.rect.y
        item.state = c.SLIDE
        item.y_vel = 0


    def adjust_star_position(self, star):
        """Moves invincible star along x, y axes. Never cull by viewport left/right."""
        if star.state == c.BOUNCE:
            star.rect.x += star.x_vel
            self.check_mushroom_x_collisions(star)
            star.rect.y += star.y_vel
            self.check_star_y_collisions(star)
            star.y_vel += star.gravity
            self.delete_if_out_of_world(star)


    def check_star_y_collisions(self, star):
        """Invincible star collisions along y axis"""
        collider = pg.sprite.spritecollideany(star, self.ground_step_pipe_group)
        brick = pg.sprite.spritecollideany(star, self.brick_group)
        coin_box = pg.sprite.spritecollideany(star, self.coin_box_group)

        if collider:
            self.adjust_star_for_collision_y(star, collider)
        elif brick:
            self.adjust_star_for_collision_y(star, brick)
        elif coin_box:
            self.adjust_star_for_collision_y(star, coin_box)


    def adjust_star_for_collision_y(self, star, collider):
        """Allows for a star bounce off the ground and on the bottom of a
        box"""
        if star.rect.y > collider.rect.y:
            star.rect.y = collider.rect.bottom
            star.y_vel = 0
        else:
            star.rect.bottom = collider.rect.top
            star.start_bounce(-8)


    def adjust_fireball_position(self, fireball):
        """Moves fireball along the x, y axes and checks for collisions"""
        if fireball.state == c.FLYING:
            fireball.rect.x += fireball.x_vel
            self.check_fireball_x_collisions(fireball)
            fireball.rect.y += fireball.y_vel
            self.check_fireball_y_collisions(fireball)
        elif fireball.state == c.BOUNCING:
            fireball.rect.x += fireball.x_vel
            self.check_fireball_x_collisions(fireball)
            fireball.rect.y += fireball.y_vel
            self.check_fireball_y_collisions(fireball)
            fireball.y_vel += fireball.gravity
        self.delete_if_off_screen(fireball)


    def bounce_fireball(self, fireball):
        """Simulates fireball bounce off ground"""
        fireball.y_vel = -8
        if fireball.direction == c.RIGHT:
            fireball.x_vel = 15
        else:
            fireball.x_vel = -15

        if fireball in self.powerup_group:
            fireball.state = c.BOUNCING


    def check_fireball_x_collisions(self, fireball):
        """Fireball collisions along x axis"""
        collide_group = pg.sprite.Group(self.ground_group,
                                        self.pipe_group,
                                        self.step_group,
                                        self.coin_box_group,
                                        self.brick_group)

        collider = pg.sprite.spritecollideany(fireball, collide_group)

        enemy = pg.sprite.spritecollideany(fireball, self.enemy_group)
        if enemy is None:
            for plant in self.piranha_group:
                if plant.is_exposed() and pg.sprite.collide_rect(fireball, plant):
                    enemy = plant
                    break
        shell = pg.sprite.spritecollideany(fireball, self.shell_group)

        if (collider or enemy or shell) and (fireball in self.powerup_group):
            if enemy:
                self.fireball_kill(fireball, enemy)
            elif shell:
                self.fireball_kill(fireball, shell)
            else:
                fireball.kill()
                self.sprites_about_to_die_group.add(fireball)
                fireball.explode_transition()



    def check_fireball_y_collisions(self, fireball):
        """Fireball collisions along y axis"""
        collide_group = pg.sprite.Group(self.ground_group,
                                        self.pipe_group,
                                        self.step_group,
                                        self.coin_box_group,
                                        self.brick_group)

        collider = pg.sprite.spritecollideany(fireball, collide_group)
        enemy = pg.sprite.spritecollideany(fireball, self.enemy_group)
        if enemy is None:
            for plant in self.piranha_group:
                if plant.is_exposed() and pg.sprite.collide_rect(fireball, plant):
                    enemy = plant
                    break
        shell = pg.sprite.spritecollideany(fireball, self.shell_group)

        if collider and (fireball in self.powerup_group):
            fireball.rect.bottom = collider.rect.y
            self.bounce_fireball(fireball)

        elif enemy:
            self.fireball_kill(fireball, enemy)

        elif shell:
            self.fireball_kill(fireball, shell)


    def fireball_kill(self, fireball, enemy):
        """Kills enemy if hit with fireball"""
        setup.SFX['kick'].play()
        self.game_info[c.SCORE] += 100
        self.moving_score_list.append(
            score.Score(enemy.rect.centerx - self.viewport.x,
                        enemy.rect.y,100))
        fireball.kill()
        enemy.kill()
        self.sprites_about_to_die_group.add(enemy, fireball)
        enemy.start_death_jump(fireball.direction)
        fireball.explode_transition()
        self._spawn_loot_at("enemy", enemy.rect.centerx, enemy.rect.top)


    def check_if_falling(self, sprite, sprite_group):
        """Checks if sprite should enter a falling state"""
        sprite.rect.y += 1

        if pg.sprite.spritecollideany(sprite, sprite_group) is None:
            if sprite.state != c.JUMP:
                sprite.state = c.FALL

        sprite.rect.y -= 1


    def delete_if_out_of_world(self, entity):
        """成长/消耗类道具（蘑菇/火焰花/无敌星）与战利品仅在掉坑或越出关卡世界边界时销毁。"""
        if entity.rect.y > (c.SCREEN_HEIGHT + 100):
            entity.kill()
        elif entity.rect.right < 0 or entity.rect.left > self.level_rect.w:
            entity.kill()

    def delete_if_off_screen(self, enemy):
        """支持双向自由镜头：仅当实体掉出屏幕底部深坑或超出关卡世界左右边界时才销毁。"""
        self.delete_if_out_of_world(enemy)


    def check_flag(self):
        """Adjusts mario's state when the flag is at the bottom"""
        # 摸金模式前两关使用传送门替代终点旗杆，self.flag 为 None，需先判空防止变小/受伤过渡帧崩溃
        if (self.flag is not None
            and self.flag.state == c.BOTTOM_OF_POLE
            and self.mario.state == c.FLAGPOLE):
            self.mario.set_state_to_bottom_of_pole()


    def check_to_add_flag_score(self):
        """Adds flag score if at top"""
        if self.flag_score.y_vel == 0:
            self.game_info[c.SCORE] += self.flag_score_total
            self.flag_score_total = 0


    def check_for_mario_death(self):
        """Restarts the level if Mario is dead"""
        if self.mario.rect.y > c.SCREEN_HEIGHT and not self.mario.in_castle:
            self.mario.dead = True
            self.mario.x_vel = 0
            self.state = c.FROZEN
            self.game_info[c.MARIO_DEAD] = True

        if self.mario.dead:
            self.play_death_song()


    def play_death_song(self):
        wait_ms = 1200 if getattr(self, "hound_death", False) else 3000
        if self.death_timer == 0:
            self.death_timer = self.current_time
        elif (self.current_time - self.death_timer) > wait_ms:
            if self.is_extraction_mode():
                self._finish_extraction(success=False, zone=None)
                return
            self.set_game_info_values()
            self.done = True


    def set_game_info_values(self):
        """sets the new game values after a player's death"""
        if self.game_info[c.SCORE] > self.persist[c.TOP_SCORE]:
            self.persist[c.TOP_SCORE] = self.game_info[c.SCORE]
        if self.mario.dead:
            self.persist[c.LIVES] -= 1

        if self.persist[c.LIVES] == 0:
            self.persist["classic_cleared"] = False
            self.persist["classic_timeout"] = bool(getattr(self, "time_out_death", False))
            self.persist.pop("carry_big", None)
            self.persist.pop("carry_fire", None)
            self.next = c.GAME_OVER
            self.game_info[c.CAMERA_START_X] = 0
        elif self.mario.dead == False:
            # 通关阶段由 end_game() 决定进入下一关（1-1 -> 1-2 -> 1-3）或胜利结算
            self.game_info[c.CAMERA_START_X] = 0
        elif self.overhead_info_display.time == 0:
            self.persist.pop("carry_big", None)
            self.persist.pop("carry_fire", None)
            self.next = c.TIME_OUT
        else:
            self.persist.pop("carry_big", None)
            self.persist.pop("carry_fire", None)
            if self.current_level == "1-1" \
                    and self.mario.rect.x > 3670 \
                    and self.game_info[c.CAMERA_START_X] == 0:
                self.game_info[c.CAMERA_START_X] = 3440
            self.next = c.LOAD_SCREEN


    def check_if_time_out(self):
        """Check if time has run down to 0"""
        if self.overhead_info_display.time <= 0 \
                and not self.mario.dead \
                and not self.mario.in_castle:
            self.time_out_death = True
            self.state = c.FROZEN
            self.mario.start_death_jump(self.game_info)


    def update_viewport(self):
        """双向自由镜头：向右越过中心线推进视口，向左越过左三分之一线回退视口，并严格钳位至关卡边界。"""
        highest = self.level_rect.w - self.viewport.w
        left_follow = self.viewport.x + self.viewport.w // 3
        right_follow = self.viewport.x + self.viewport.w // 2
        mario_center = self.mario.rect.centerx

        if self.mario.x_vel > 0 and mario_center >= right_follow:
            mult = 0.5 if mario_center < (right_follow + 40) else 1.0
            self._camera_x = min(float(highest), self._camera_x + mult * self.mario.x_vel)
        elif self.mario.x_vel < 0 and mario_center <= left_follow:
            mult = 0.5 if mario_center > (left_follow - 40) else 1.0
            self._camera_x = max(0.0, self._camera_x + mult * self.mario.x_vel)

        self.viewport.x = max(0, min(highest, int(round(self._camera_x))))


    def update_while_in_castle(self):
        """Updates while Mario is in castle at the end of the level"""
        for score in self.moving_score_list:
            score.update(self.moving_score_list, self.game_info)
        self.overhead_info_display.update(self.game_info)

        if self.overhead_info_display.state == c.END_OF_LEVEL:
            self.state = c.FLAG_AND_FIREWORKS
            self.flag_pole_group.add(
                castle_flag.Flag(int(self.level_cfg["castle_flag_x"]), 322)
            )


    def update_flag_and_fireworks(self):
        """Updates the level for the fireworks and castle flag"""
        for score in self.moving_score_list:
            score.update(self.moving_score_list, self.game_info)
        self.overhead_info_display.update(self.game_info)
        self.flag_pole_group.update()

        self.end_game()


    def end_game(self):
        """End the level: 摸金模式进撤离结算，经典模式按 1-1 -> 1-2 -> 1-3 依次推进，全通后胜利结算。"""
        if self.flag_timer == 0:
            self.flag_timer = self.current_time
        elif (self.current_time - self.flag_timer) > 2000:
            if self.is_extraction_mode():
                self._finish_extraction(success=True, zone=self.extraction_manager.perfect_zone)
                return

            if self.game_info[c.SCORE] > self.persist[c.TOP_SCORE]:
                self.persist[c.TOP_SCORE] = self.game_info[c.SCORE]
            self.game_info[c.CAMERA_START_X] = 0

            next_lvl = get_next_level(self.current_level)
            if next_lvl is not None:
                self.persist["current_level"] = next_lvl
                self.persist["carry_big"] = bool(self.mario.big)
                self.persist["carry_fire"] = bool(self.mario.fire)
                self.persist["classic_cleared"] = False
                self.persist["classic_timeout"] = False
                self.next = c.LOAD_SCREEN
            else:
                self.persist["classic_cleared"] = True
                self.persist["classic_timeout"] = False
                self.persist.pop("carry_big", None)
                self.persist.pop("carry_fire", None)
                self.next = c.GAME_OVER

            self.sound_manager.stop_music()
            self.done = True


    def blit_everything(self, surface):
        """Blit all sprites to the main surface"""
        self.level.blit(self.background, self.viewport, self.viewport)
        if self.is_extraction_mode() and self.extraction_manager is not None:
            self.extraction_manager.draw_zone_markers(self.level, self.current_time)
        if self.is_extraction_mode() and getattr(self, "portal", None) is not None:
            self.portal.draw(self.level, self.current_time)
        if self.flag_score:
            self.flag_score.draw(self.level)
        self.powerup_group.draw(self.level)
        self.coin_group.draw(self.level)
        self.moving_platform_group.draw(self.level)
        self.piranha_group.draw(self.level)
        self.brick_group.draw(self.level)
        self.coin_box_group.draw(self.level)
        self.sprites_about_to_die_group.draw(self.level)
        self.shell_group.draw(self.level)
        #self.check_point_group.draw(self.level)
        self.brick_pieces_group.draw(self.level)
        self.flag_pole_group.draw(self.level)
        self.mario_and_enemy_group.draw(self.level)
        if self.is_extraction_mode():
            self.loot_group.draw(self.level)
            if self.hound is not None and self.hound.spawned:
                self.hound.draw(self.level, self.current_time)
            for ft in self.floating_texts:
                ft.draw(self.level)

        surface.blit(self.level, (0,0), self.viewport)
        self.overhead_info_display.draw(surface)
        for score in self.moving_score_list:
            score.draw(surface)
        if self.is_extraction_mode() and self.loot_hud is not None:
            if getattr(self, "portal", None) is not None:
                self.portal.draw_prompt(surface, self.mario, self.viewport)
            pending_ms = max(0, int(getattr(self, "hound_pending_respawn_at", 0)) - int(self.current_time))
            self.loot_hud.draw(
                surface,
                self.mario,
                self.viewport,
                self.inventory,
                self.extraction_manager,
                hound=self.hound,
                current_time=self.current_time,
                stage_index=self.stage_index,
                total_stages=len(self.level_sequence),
                current_level=self.current_level,
                hound_pending_ms=pending_ms,
            )
        else:
            self._draw_control_hints(surface)

    def _draw_control_hints(self, surface):
        """在关卡底部非遮挡区域绘制简明存档/读档/截图快捷键提示。"""
        if self._hint_font is None:
            try:
                self._hint_font = pg.font.Font(setup.FONTS["Fixedsys500c"], 13)
            except Exception:
                self._hint_font = pg.font.Font(None, 16)
        hint_text = "C: Shoot Fireball | 1-3/F5-F7: Save | 4-6/F9-F11: Load | F12: Screenshot"
        text_surf = self._hint_font.render(hint_text, True, (245, 245, 245))
        bg = pg.Surface((text_surf.get_width() + 14, text_surf.get_height() + 6), pg.SRCALPHA)
        bg.fill((0, 0, 0, 120))
        bg.blit(text_surf, (7, 3))
        surface.blit(bg, (10, c.SCREEN_HEIGHT - bg.get_height() - 6))

    def get_event(self, event):
        """响应关卡内存档/读档双套快捷键以及摸金模式传送门主动交互（E / UP）。"""
        if event.type != pg.KEYDOWN:
            return
        if event.key in (pg.K_e, pg.K_UP):
            if (
                self.is_extraction_mode()
                and getattr(self, "is_portal_stage", False)
                and getattr(self, "portal", None) is not None
                and self._can_save()
                and self.portal.is_player_in_range(self.mario.rect)
            ):
                self._enter_portal()
                return
        if event.key in SAVE_KEY_SLOTS:
            self._handle_save(SAVE_KEY_SLOTS[event.key])
        elif event.key in LOAD_KEY_SLOTS:
            self._handle_load(LOAD_KEY_SLOTS[event.key])

    def _show_toast(self, message, is_error=False):
        if getattr(self, "toast", None) is not None:
            self.toast.show(message, is_error=is_error)

    def _can_save(self):
        """仅在正常游玩状态且马里奥未死亡/未触发终点过关动画时允许存档。"""
        blocked_mario_states = (
            c.DEATH_JUMP,
            c.FLAGPOLE,
            c.BOTTOM_OF_POLE,
            c.WALKING_TO_CASTLE,
            c.END_OF_LEVEL_FALL,
        )
        return (
            not self.mario.dead
            and not self.mario.in_castle
            and self.state == c.NOT_FROZEN
            and self.mario.state not in blocked_mario_states
        )

    def _can_load(self):
        """非过关结算阶段均允许读档恢复进度。"""
        return self.state not in (c.IN_CASTLE, c.FLAG_AND_FIREWORKS)

    def _handle_save(self, slot):
        if not self._can_save():
            self._show_toast("[Slot {}] Save Unavailable Now".format(slot), is_error=True)
            return
        now = pg.time.get_ticks()
        state_data = self.export_save_state(now)
        ok, msg = self.save_manager.save_slot(slot, state_data)
        self._show_toast(msg, is_error=not ok)

    def _handle_load(self, slot):
        if not self._can_load():
            self._show_toast("[Slot {}] Load Unavailable Now".format(slot), is_error=True)
            return
        ok, save_data, msg = self.save_manager.load_slot(slot)
        if not ok or save_data is None:
            self._show_toast(msg, is_error=True)
            return
        now = pg.time.get_ticks()
        self.restore_save_state(save_data, now)
        self._show_toast(msg, is_error=False)

    def export_save_state(self, current_time):
        """抽取当前关卡完整运行时状态字典用于持久化。"""
        tick_interval = 1000 if self.is_extraction_mode() else 400
        if self.overhead_info_display.current_time > 0:
            elapsed_hud = max(0, current_time - self.overhead_info_display.current_time)
            hud_tick_ttl = max(0, tick_interval - elapsed_hud)
        else:
            hud_tick_ttl = tick_interval

        triggered_checkpoints = [
            cp.spawn_index
            for cp in self.initial_checkpoints
            if cp not in self.check_point_group
        ]

        bricks_state = []
        for brick in self.initial_bricks:
            if brick in self.brick_group:
                bricks_state.append({
                    "spawn_index": brick.spawn_index,
                    "state": brick.state,
                    "contents": brick.contents,
                    "coin_total": int(brick.coin_total),
                    "powerup_in_box": bool(brick.powerup_in_box),
                    "y": int(brick.rect.y),
                    "y_vel": float(brick.y_vel),
                    "frame_index": int(brick.frame_index),
                    "loot_dropped": bool(getattr(brick, "loot_dropped", False)),
                })

        coin_boxes_state = []
        for box in self.initial_coin_boxes:
            if box in self.coin_box_group:
                coin_boxes_state.append({
                    "spawn_index": box.spawn_index,
                    "state": box.state,
                    "contents": box.contents,
                    "y": int(box.rect.y),
                    "y_vel": float(box.y_vel),
                    "frame_index": int(box.frame_index),
                })

        enemies_state = []
        for enemy in self.enemy_group:
            entry = {
                "name": enemy.name,
                "x": int(enemy.rect.x),
                "bottom": int(enemy.rect.bottom),
                "direction": enemy.direction,
                "state": enemy.state,
                "x_vel": float(enemy.x_vel),
                "y_vel": float(enemy.y_vel),
            }
            if enemy.name == c.HOPPING_KOOPA:
                entry["has_wings"] = bool(getattr(enemy, "has_wings", False))
            enemies_state.append(entry)

        for plant in self.piranha_group:
            enemies_state.append({
                "name": plant.name,
                "x": int(plant.rect.x),
                "bottom": int(plant.rect.bottom),
                "direction": plant.direction,
                "state": plant.state,
                "x_vel": 0.0,
                "y_vel": 0.0,
                "pipe_index": int(plant.pipe_index),
                "phase": str(plant.phase),
                "offset_y": round(float(plant.offset_y), 2),
            })

        moving_platforms_state = [
            plat.export_save_state() for plat in self.moving_platform_group
        ]

        shells_state = [
            {
                "name": shell.name,
                "x": int(shell.rect.x),
                "bottom": int(shell.rect.bottom),
                "direction": shell.direction,
                "state": shell.state,
                "x_vel": float(shell.x_vel),
                "y_vel": float(shell.y_vel),
            }
            for shell in self.shell_group
        ]

        powerups_state = []
        for item in self.powerup_group:
            if item.name in (c.MUSHROOM, c.LIFE_MUSHROOM, c.FIREFLOWER, c.STAR):
                powerups_state.append({
                    "name": item.name,
                    "x": int(item.rect.centerx),
                    "y": int(item.rect.y),
                    "direction": item.direction,
                    "state": item.state,
                    "x_vel": float(item.x_vel),
                    "y_vel": float(item.y_vel),
                    "box_height": int(item.box_height),
                })

        loot_items_state = []
        if self.is_extraction_mode():
            for loot in self.loot_group:
                loot_items_state.append({
                    "x": int(loot.rect.centerx),
                    "bottom": int(loot.rect.bottom),
                    "x_vel": float(loot.x_vel),
                    "y_vel": float(loot.y_vel),
                    "item_data": dict(loot.item_data),
                })

        payload = {
            "game_mode": self.game_info.get("game_mode", "classic"),
            "current_level": self.current_level,
            "game_info": {
                c.COIN_TOTAL: int(self.game_info[c.COIN_TOTAL]),
                c.SCORE: int(self.game_info[c.SCORE]),
                c.TOP_SCORE: int(self.game_info[c.TOP_SCORE]),
                c.LIVES: int(self.game_info[c.LIVES]),
                c.CAMERA_START_X: int(self.game_info[c.CAMERA_START_X]),
            },
            "camera": {
                "viewport_x": int(self.viewport.x),
            },
            "mario": self.mario.export_save_state(current_time),
            "level": {
                "time": int(self.overhead_info_display.time),
                "hud_tick_ttl": int(hud_tick_ttl),
                "triggered_checkpoints": triggered_checkpoints,
                "bricks": bricks_state,
                "coin_boxes": coin_boxes_state,
                "enemies": enemies_state,
                "shells": shells_state,
                "powerups": powerups_state,
                "moving_platforms": moving_platforms_state,
                "loot_items": loot_items_state,
            },
        }
        if self.is_extraction_mode() and self.inventory is not None:
            payload["level_sequence"] = list(self.level_sequence)
            payload["stage_index"] = int(self.stage_index)
            payload["inventory"] = self.inventory.to_dict()
            payload["loadout_cost"] = int(getattr(self, "loadout_cost", self.game_info.get("loadout_cost", 0)))
            if self.hound is not None:
                h_state = self.hound.export_save_state(current_time)
                pending_ttl = max(0, int(getattr(self, "hound_pending_respawn_at", 0)) - int(current_time))
                h_state["pending_respawn_ttl"] = pending_ttl
                h_state["pending_hits"] = int(getattr(self, "hound_pending_hits", 0))
                payload["level"]["hound"] = h_state
        return payload

    def restore_save_state(self, save_data, current_time):
        """从已校验的存档字典差量重建关卡实体、马里奥、HUD 与音频状态。"""
        saved_game = save_data["game_info"]
        self.game_info["game_mode"] = save_data.get("game_mode", "classic")
        self.level_cfg = get_level_config(save_data.get("current_level", "1-1"))
        self.current_level = self.level_cfg["id"]
        self.game_info["current_level"] = self.current_level
        if self.is_extraction_mode():
            saved_seq = save_data.get("level_sequence")
            if isinstance(saved_seq, list) and len(saved_seq) >= 1:
                self.level_sequence = list(saved_seq)
            else:
                self.level_sequence = list(STAGE_ORDER)
            self.stage_index = max(0, min(len(self.level_sequence) - 1, int(save_data.get("stage_index", 0))))
            self.is_portal_stage = self.stage_index < (len(self.level_sequence) - 1)
            self.game_info["level_sequence"] = list(self.level_sequence)
            self.game_info["stage_index"] = self.stage_index
        else:
            self.level_sequence = list(STAGE_ORDER)
            self.stage_index = STAGE_ORDER.index(self.current_level) if self.current_level in STAGE_ORDER else 0
            self.is_portal_stage = False
        self.portal = None
        self.hound_pending_respawn_at = 0
        self.hound_pending_hits = 0
        self.game_info[c.COIN_TOTAL] = int(saved_game[c.COIN_TOTAL])
        self.game_info[c.SCORE] = int(saved_game[c.SCORE])
        self.game_info[c.TOP_SCORE] = int(saved_game[c.TOP_SCORE])
        self.game_info[c.LIVES] = int(saved_game[c.LIVES])
        self.game_info[c.CAMERA_START_X] = int(saved_game[c.CAMERA_START_X])
        self.game_info[c.CURRENT_TIME] = current_time
        self.game_info[c.LEVEL_STATE] = c.NOT_FROZEN
        self.game_info[c.MARIO_DEAD] = False
        if "loadout_cost" in save_data:
            self.game_info["loadout_cost"] = int(save_data["loadout_cost"])
        self.persist = self.game_info

        self.current_time = current_time
        self.state = c.NOT_FROZEN
        self.death_timer = 0
        self.flag_timer = 0
        self.flag_score = None
        self.flag_score_total = 0
        self.time_out_death = False
        self.hound_death = False
        self.moving_score_list = []

        # 重新构建基础地形与实体（保证引用 coin_group / powerup_group 一致）
        self.setup_background()
        self.setup_ground()
        self.setup_pipes()
        self.setup_steps()
        self.setup_moving_platforms()
        self.setup_bricks()
        self.setup_coin_boxes()
        self.setup_flag_pole()
        self.setup_enemies()
        self.setup_mario()
        self.setup_checkpoints()
        self.setup_spritegroups()
        self._init_mode_systems(apply_loadout=False)

        self.viewport.x = int(save_data["camera"]["viewport_x"])
        self._camera_x = float(self.viewport.x)
        level_data = save_data["level"]

        # 1. 差量恢复砖块（未在存档中的视为已被顶碎并移除）
        brick_map = {int(item["spawn_index"]): item for item in level_data["bricks"]}
        for brick in self.initial_bricks:
            entry = brick_map.get(brick.spawn_index)
            if entry is None:
                brick.kill()
            else:
                brick.state = entry.get("state", c.RESTING)
                brick.contents = entry.get("contents", brick.contents)
                brick.coin_total = int(entry.get("coin_total", brick.coin_total))
                brick.powerup_in_box = bool(entry.get("powerup_in_box", brick.powerup_in_box))
                brick.rect.y = int(entry.get("y", brick.rest_height))
                brick.y_vel = float(entry.get("y_vel", 0))
                fidx = max(0, min(len(brick.frames) - 1, int(entry.get("frame_index", 0))))
                brick.frame_index = fidx
                brick.image = brick.frames[fidx]
                brick.loot_dropped = bool(entry.get("loot_dropped", False))

        # 2. 差量恢复问号宝箱
        box_map = {int(item["spawn_index"]): item for item in level_data["coin_boxes"]}
        for box in self.initial_coin_boxes:
            entry = box_map.get(box.spawn_index)
            if entry is None:
                box.kill()
            else:
                box.state = entry.get("state", c.RESTING)
                box.contents = entry.get("contents", box.contents)
                box.rect.y = int(entry.get("y", box.rest_height))
                box.y_vel = float(entry.get("y_vel", 0))
                fidx = max(0, min(len(box.frames) - 1, int(entry.get("frame_index", 0))))
                box.frame_index = fidx
                box.image = box.frames[fidx]

        # 3. 剔除已触发过的刷怪与事件 Checkpoint
        triggered_set = set(int(idx) for idx in level_data["triggered_checkpoints"])
        for cp in self.initial_checkpoints:
            if cp.spawn_index in triggered_set:
                cp.kill()

        # 4. 重建当前活跃敌人、食人花、移动平台、龟壳与道具
        self.piranha_group.empty()
        sorted_pipes = sorted(self.pipe_group.sprites(), key=lambda sp: sp.rect.x)
        for e_data in level_data["enemies"]:
            ename = e_data["name"]
            if ename == c.PIRANHA_PLANT:
                pidx = int(e_data.get("pipe_index", -1))
                if 0 <= pidx < len(sorted_pipes):
                    ps = sorted_pipes[pidx]
                    plant = enemies.PiranhaPlant(
                        pipe_centerx=ps.rect.centerx,
                        pipe_top=ps.rect.top,
                        pipe_width=ps.rect.width,
                        pipe_index=pidx,
                    )
                    plant.phase = str(e_data.get("phase", enemies.PiranhaPlant.PHASE_HIDDEN))
                    plant.offset_y = max(0.0, min(float(plant.plant_h), float(e_data.get("offset_y", plant.plant_h))))
                    plant.phase_timer = current_time
                    self.piranha_group.add(plant)
                continue
            enemy = self._create_enemy(
                ename,
                y_bottom=int(e_data["bottom"]),
                x=int(e_data["x"]),
                direction=e_data.get("direction", c.LEFT),
            )
            if ename == c.HOPPING_KOOPA and not bool(e_data.get("has_wings", True)):
                enemy.strip_wings()
            enemy.state = e_data.get("state", c.WALK)
            enemy.x_vel = float(e_data.get("x_vel", enemy.x_vel))
            enemy.y_vel = float(e_data.get("y_vel", 0))
            self.enemy_group.add(enemy)

        plat_map = {
            int(p["platform_index"]): p
            for p in level_data.get("moving_platforms", [])
            if isinstance(p, dict) and "platform_index" in p
        }
        for plat in self.initial_moving_platforms:
            if plat.platform_index in plat_map:
                plat.restore_save_state(plat_map[plat.platform_index])

        for s_data in level_data["shells"]:
            sname = s_data.get("name", c.KOOPA)
            if sname == c.HOPPING_KOOPA:
                shell = enemies.HoppingKoopa(y=int(s_data["bottom"]), x=int(s_data["x"]), direction=s_data.get("direction", c.LEFT), has_wings=False)
            else:
                shell = enemies.Koopa(y=int(s_data["bottom"]), x=int(s_data["x"]), direction=s_data.get("direction", c.LEFT))
            shell.jumped_on()
            shell.image = shell.frames[shell.frame_index]
            shell.rect.x = int(s_data["x"])
            shell.rect.bottom = int(s_data["bottom"])
            shell.state = s_data.get("state", c.JUMPED_ON)
            shell.x_vel = float(s_data.get("x_vel", 0))
            shell.y_vel = float(s_data.get("y_vel", 0))
            self.shell_group.add(shell)

        for p_data in level_data["powerups"]:
            pname = p_data["name"]
            px, py = int(p_data["x"]), int(p_data["y"])
            if pname == c.MUSHROOM:
                item = powerups.Mushroom(px, py)
            elif pname == c.LIFE_MUSHROOM:
                item = powerups.LifeMushroom(px, py)
            elif pname == c.FIREFLOWER:
                item = powerups.FireFlower(px, py)
            elif pname == c.STAR:
                item = powerups.Star(px, py)
            else:
                continue
            item.direction = p_data.get("direction", c.RIGHT)
            item.state = p_data.get("state", c.SLIDE)
            item.x_vel = float(p_data.get("x_vel", 0))
            item.y_vel = float(p_data.get("y_vel", 0))
            item.box_height = int(p_data.get("box_height", py))
            self.powerup_group.add(item)

        # 4.5 若为摸金模式，恢复背包安全箱与场上未拾取战利品
        if self.is_extraction_mode():
            inv_data = save_data.get("inventory")
            if inv_data is not None:
                self.inventory = Inventory.from_dict(inv_data)
                self.game_info["safe_capacity"] = self.inventory.safe_capacity
            self.loadout_cost = int(save_data.get("loadout_cost", self.game_info.get("loadout_cost", 0)))
            self.game_info["loadout_cost"] = self.loadout_cost
            self.loot_group.empty()
            for l_data in level_data.get("loot_items", []):
                idata = l_data["item_data"]
                r_col = self.loot_manager.get_rarity_color(idata.get("rarity", "common"))
                loot = LootItem(
                    int(l_data["x"]),
                    int(l_data["bottom"]),
                    idata,
                    r_col,
                    x_vel=float(l_data.get("x_vel", 0)),
                    y_vel=float(l_data.get("y_vel", 0)),
                )
                self.loot_group.add(loot)
            if self.hound is not None and level_data.get("hound") is not None:
                h_data = level_data["hound"]
                self.hound.restore_save_state(h_data, current_time)
                p_ttl = max(0, int(h_data.get("pending_respawn_ttl", 0)))
                if not self.hound.spawned and p_ttl > 0:
                    self.hound_pending_respawn_at = int(current_time) + p_ttl
                    self.hound_pending_hits = max(0, int(h_data.get("pending_hits", 0)))

        # 5. 恢复马里奥并重新绑定到 mario_and_enemy_group
        self.mario.restore_save_state(save_data["mario"], current_time)
        self.mario_and_enemy_group.empty()
        self.mario_and_enemy_group.add(self.mario, self.enemy_group)

        # 6. 同步 HUD 倒计时 TTL 与文本显示
        tick_interval = 1000 if self.is_extraction_mode() else 400
        hud_ttl = max(0, min(tick_interval, int(level_data["hud_tick_ttl"])))
        self.overhead_info_display.time = int(level_data["time"])
        self.overhead_info_display.current_time = current_time - (tick_interval - hud_ttl)
        self.overhead_info_display.state = c.LEVEL
        self.overhead_info_display.sync_display(self.game_info)

        # 7. 同步背景音乐与音效状态
        self.sound_manager.sfx_dict["count_down"].stop()
        if self.mario.invincible and not self.mario.losing_invincibility:
            if self.sound_manager.state != c.MARIO_INVINCIBLE:
                self.sound_manager.play_music("invincible", c.MARIO_INVINCIBLE)
        elif self.overhead_info_display.time <= 100:
            if self.sound_manager.state != c.SPED_UP_NORMAL:
                self.sound_manager.play_music("main_theme_sped_up", c.SPED_UP_NORMAL)
        else:
            if self.sound_manager.state != c.NORMAL:
                self.sound_manager.play_music("main_theme", c.NORMAL)


