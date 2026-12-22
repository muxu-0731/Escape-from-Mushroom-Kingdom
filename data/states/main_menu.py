__author__ = 'justinarmstrong'

import pygame as pg
from .. import setup, tools
from .. import constants as c
from .. components import info, mario
from .. components.save_manager import SaveManager


MENU_LOAD_KEY_SLOTS = {
    pg.K_F9: 1, pg.K_4: 1, pg.K_KP4: 1,
    pg.K_F10: 2, pg.K_5: 2, pg.K_KP5: 2,
    pg.K_F11: 3, pg.K_6: 3, pg.K_KP6: 3,
}


class Menu(tools._State):
    def __init__(self):
        """Initializes the state"""
        tools._State.__init__(self)
        self.save_manager = SaveManager()
        self._hint_font = None
        self._menu_font = None
        self.menu_index = 0
        persist = {c.COIN_TOTAL: 0,
                   c.SCORE: 0,
                   c.LIVES: 3,
                   c.TOP_SCORE: 0,
                   c.CURRENT_TIME: 0.0,
                   c.LEVEL_STATE: None,
                   c.CAMERA_START_X: 0,
                   c.MARIO_DEAD: False,
                   "game_mode": "classic"}
        self.startup(0.0, persist)

    def startup(self, current_time, persist):
        """Called every time the game's state becomes this one.  Initializes
        certain values"""
        self.persist = persist
        self.game_info = persist
        if "game_mode" not in self.game_info:
            self.game_info["game_mode"] = "classic"
        self.next = c.PREP_SCREEN if self.game_info["game_mode"] == "extraction" else c.LEVEL_SELECT
        self.menu_index = 0
        # 若切入主菜单时上一状态的确认键尚未松开，等待松开后再响应，防止连跳
        pressed = pg.key.get_pressed() if pg.get_init() else None
        self._wait_key_release = bool(
            pressed and (pressed[pg.K_RETURN] or pressed[pg.K_KP_ENTER] or pressed[pg.K_SPACE])
        )
        self.overhead_info = info.OverheadInfo(self.game_info, c.MAIN_MENU)
        if len(self.overhead_info.main_menu_labels) >= 2:
            self.overhead_info.main_menu_labels[0] = []
            self.overhead_info.main_menu_labels[1] = []

        self.sprite_sheet = setup.GFX['title_screen']
        self.setup_background()
        self.setup_mario()
        self.setup_cursor()


    def setup_cursor(self):
        """Creates the mushroom cursor to navigate the 3 main menu options"""
        self.cursor = pg.sprite.Sprite()
        dest = (248, 342)
        self.cursor.image, self.cursor.rect = self.get_image(
            24, 160, 8, 8, dest, setup.GFX['item_objects'])
        self.cursor.state = "START GAME"


    def setup_mario(self):
        """Places Mario at the beginning of the level"""
        self.mario = mario.Mario()
        self.mario.rect.x = 110
        self.mario.rect.bottom = c.GROUND_HEIGHT


    def setup_background(self):
        """Setup the background image to blit"""
        self.background = setup.GFX['level_1']
        self.background_rect = self.background.get_rect()
        self.background = pg.transform.scale(self.background,
                                   (int(self.background_rect.width*c.BACKGROUND_MULTIPLER),
                                    int(self.background_rect.height*c.BACKGROUND_MULTIPLER)))
        self.viewport = setup.SCREEN.get_rect(bottom=setup.SCREEN_RECT.bottom)

        self.image_dict = {}
        self.image_dict['GAME_NAME_BOX'] = self.get_image(
            1, 60, 176, 88, (170, 100), setup.GFX['title_screen'])



    def get_image(self, x, y, width, height, dest, sprite_sheet):
        """Returns images and rects to blit onto the screen"""
        image = pg.Surface([width, height])
        rect = image.get_rect()

        image.blit(sprite_sheet, (0, 0), (x, y, width, height))
        if sprite_sheet == setup.GFX['title_screen']:
            image.set_colorkey((255, 0, 220))
            image = pg.transform.scale(image,
                                   (int(rect.width*c.SIZE_MULTIPLIER),
                                    int(rect.height*c.SIZE_MULTIPLIER)))
        else:
            image.set_colorkey(c.BLACK)
            image = pg.transform.scale(image,
                                   (int(rect.width*3),
                                    int(rect.height*3)))

        rect = image.get_rect()
        rect.x = dest[0]
        rect.y = dest[1]
        return (image, rect)


    def update(self, surface, keys, current_time):
        """Updates the state every refresh"""
        self.current_time = current_time
        self.game_info[c.CURRENT_TIME] = self.current_time
        self.update_cursor(keys)
        self.overhead_info.update(self.game_info)

        surface.blit(self.background, self.viewport, self.viewport)
        surface.blit(self.image_dict['GAME_NAME_BOX'][0],
                     self.image_dict['GAME_NAME_BOX'][1])
        surface.blit(self.mario.image, self.mario.rect)
        self._draw_menu_items(surface)
        surface.blit(self.cursor.image, self.cursor.rect)
        self.overhead_info.draw(surface)
        self._draw_mode_badge(surface)
        self._draw_shortcut_hint(surface)

    def _ensure_menu_font(self):
        if self._menu_font is not None:
            return
        try:
            self._menu_font = pg.font.Font(setup.FONTS["Fixedsys500c"], 18)
        except Exception:
            self._menu_font = pg.font.Font(None, 24)

    def _is_fullscreen_active(self):
        if callable(getattr(self, "is_fullscreen_cb", None)):
            return bool(self.is_fullscreen_cb())
        surf = pg.display.get_surface()
        return bool(surf is not None and (surf.get_flags() & pg.FULLSCREEN))

    def _get_menu_items(self):
        fs_label = "FULLSCREEN: ON" if self._is_fullscreen_active() else "FULLSCREEN: OFF"
        return ["START GAME", "CONTROLS", fs_label]

    def _draw_menu_items(self, surface):
        """在主菜单中央使用干净背景板动态绘制 3 个真实可用的目录选项。"""
        self._ensure_menu_font()
        panel_rect = pg.Rect(228, 326, 344, 124)
        panel = pg.Surface(panel_rect.size, pg.SRCALPHA)
        panel.fill((14, 20, 34, 185))
        is_ext = self.game_info.get("game_mode", "classic") == "extraction"
        border_col = (240, 190, 60) if is_ext else (95, 175, 235)
        pg.draw.rect(panel, border_col, panel.get_rect(), 2, border_radius=8)
        surface.blit(panel, panel_rect.topleft)

        items = self._get_menu_items()
        for idx, label in enumerate(items):
            selected = (idx == self.menu_index)
            color = (255, 225, 95) if selected else (235, 240, 250)
            txt_surf = self._menu_font.render(label, True, color)
            surface.blit(txt_surf, (286, 342 + idx * 36))

    def _draw_mode_badge(self, surface):
        """在主菜单显示当前游戏模式及 TAB 切换提示。"""
        if self._hint_font is None:
            try:
                self._hint_font = pg.font.Font(setup.FONTS["Fixedsys500c"], 14)
            except Exception:
                self._hint_font = pg.font.Font(None, 18)

        mode = self.game_info.get("game_mode", "classic")
        if mode == "extraction":
            label = "MODE: EXTRACTION (LOOT & EXTRACT)  [TAB: Switch]"
            fg_col = (255, 220, 90)
            border_col = (245, 190, 55)
        else:
            label = "MODE: CLASSIC (STANDARD)  [TAB: Switch]"
            fg_col = (150, 220, 255)
            border_col = (95, 175, 235)

        txt = self._hint_font.render(label, True, fg_col)
        bg = pg.Surface((txt.get_width() + 20, txt.get_height() + 8), pg.SRCALPHA)
        bg.fill((16, 22, 34, 195))
        pg.draw.rect(bg, border_col, bg.get_rect(), 2, border_radius=4)
        bg.blit(txt, (10, 4))
        dest_x = (surface.get_width() - bg.get_width()) // 2
        surface.blit(bg, (dest_x, 504))

    def _draw_shortcut_hint(self, surface):
        """在主菜单底部显示存档、读档与截图快捷键指引。"""
        if self._hint_font is None:
            try:
                self._hint_font = pg.font.Font(setup.FONTS["Fixedsys500c"], 13)
            except Exception:
                self._hint_font = pg.font.Font(None, 17)
        hint = "C: Shoot | 1-3: Save | 4-6: Load | F8: Fullscreen | F12: Screenshot"
        text_surf = self._hint_font.render(hint, True, c.WHITE)
        bg = pg.Surface((text_surf.get_width() + 18, text_surf.get_height() + 8), pg.SRCALPHA)
        bg.fill((0, 0, 0, 140))
        bg.blit(text_surf, (9, 4))
        dest_x = (surface.get_width() - bg.get_width()) // 2
        surface.blit(bg, (dest_x, surface.get_height() - bg.get_height() - 12))

    def _activate_menu_item(self):
        """执行当前光标选中的真实主菜单目录功能。"""
        if self.menu_index == 0:
            self.reset_game_info()
            mode = self.game_info.get("game_mode", "classic")
            self.next = c.PREP_SCREEN if mode == "extraction" else c.LEVEL_SELECT
            self.done = True
        elif self.menu_index == 1:
            self.next = c.CONTROLS_SCREEN
            self.done = True
        elif self.menu_index == 2:
            if callable(getattr(self, "toggle_fullscreen_cb", None)):
                self.toggle_fullscreen_cb()
            else:
                tools.set_display_mode(c.SCREEN_SIZE, fullscreen=not self._is_fullscreen_active())

    def get_event(self, event):
        """处理主菜单目录导航、TAB 切换模式及快捷读档。"""
        if event.type != pg.KEYDOWN:
            return
        if event.key == pg.K_TAB:
            cur = self.game_info.get("game_mode", "classic")
            nxt = "extraction" if cur == "classic" else "classic"
            self.game_info["game_mode"] = nxt
            self.persist["game_mode"] = nxt
            if getattr(self, "toast", None) is not None:
                label = "EXTRACTION MODE" if nxt == "extraction" else "CLASSIC MODE"
                self.toast.show("Switched: {}".format(label), is_error=False)
            return

        if event.key in MENU_LOAD_KEY_SLOTS:
            slot = MENU_LOAD_KEY_SLOTS[event.key]
            ok, save_data, msg = self.save_manager.load_slot(slot)
            if not ok or save_data is None:
                if getattr(self, "toast", None) is not None:
                    self.toast.show(msg, is_error=True)
                return
            self.reset_game_info()
            self.persist["game_mode"] = save_data.get("game_mode", "classic")
            self.persist["current_level"] = save_data.get("current_level", "1-1")
            if "level_sequence" in save_data:
                self.persist["level_sequence"] = list(save_data["level_sequence"])
            if "stage_index" in save_data:
                self.persist["stage_index"] = int(save_data["stage_index"])
            self.persist["pending_save_data"] = save_data
            self.persist["pending_save_msg"] = msg
            self.next = c.LEVEL1
            self.done = True
            return

        if event.key in (pg.K_UP, pg.K_w):
            self.menu_index = (self.menu_index - 1) % 3
        elif event.key in (pg.K_DOWN, pg.K_s):
            self.menu_index = (self.menu_index + 1) % 3
        elif event.key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE):
            if not getattr(self, "_wait_key_release", False):
                self._activate_menu_item()


    def update_cursor(self, keys):
        """同步蘑菇光标位置并清理切屏按键松手锁。"""
        confirm_keys = (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE)
        if getattr(self, "_wait_key_release", False):
            if not any(keys[k] for k in confirm_keys):
                self._wait_key_release = False

        items = self._get_menu_items()
        self.cursor.state = items[self.menu_index]
        self.cursor.rect.x = 248
        self.cursor.rect.y = 342 + self.menu_index * 36


    def reset_game_info(self):
        """Resets the game info in case of a Game Over and restart"""
        self.game_info[c.COIN_TOTAL] = 0
        self.game_info[c.SCORE] = 0
        self.game_info[c.LIVES] = 3
        self.game_info[c.CURRENT_TIME] = 0.0
        self.game_info[c.LEVEL_STATE] = None
        self.game_info[c.CAMERA_START_X] = 0
        self.game_info[c.MARIO_DEAD] = False
        for key in (
            "pending_save_data",
            "pending_save_msg",
            "extraction_result",
            "classic_cleared",
            "classic_timeout",
            "carry_big",
            "carry_fire",
            "carry_inventory",
            "carry_time",
            "carry_hound_spawned",
            "carry_hound_hits",
            "portal_transition",
            "level_sequence",
            "stage_index",
            "loadout_big",
            "loadout_fire",
            "safe_capacity",
            "loadout_cost",
        ):
            self.game_info.pop(key, None)
        self.game_info["current_level"] = "1-1"

        self.persist = self.game_info
















