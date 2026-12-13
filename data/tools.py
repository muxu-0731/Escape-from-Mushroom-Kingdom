__author__ = 'justinarmstrong'

import os
import pygame as pg
from . import constants as c
from .components.toast_banner import ToastBanner
from .components.screenshot_manager import ScreenshotManager


def set_display_mode(size, fullscreen=False):
    """切换窗口或全屏模式：优先使用 pg.SCALED 保持逻辑分辨率(800x600)不变，不兼容时安全回退。"""
    scaled_flag = getattr(pg, "SCALED", 0)
    flags = (pg.FULLSCREEN | scaled_flag) if fullscreen else scaled_flag
    try:
        return pg.display.set_mode(size, flags)
    except pg.error:
        fallback_flags = pg.FULLSCREEN if fullscreen else 0
        return pg.display.set_mode(size, fallback_flags)

keybinding = {
    'action':pg.K_LSHIFT,
    'jump':pg.K_SPACE,
    'left':pg.K_a,
    'right':pg.K_d,
    'down':pg.K_s,
    'fireball_shoot':pg.K_c
}

class Control(object):
    """Control class for entire project. Contains the game loop, and contains
    the event_loop which passes events to States as needed. Logic for flipping
    states is also found here."""
    def __init__(self, caption):
        self.screen = pg.display.get_surface()
        self.done = False
        self.clock = pg.time.Clock()
        self.caption = caption
        self.fps = 60
        self.show_fps = False
        self.current_time = 0.0
        self.keys = pg.key.get_pressed()
        self.state_dict = {}
        self.state_name = None
        self.state = None
        self.toast = ToastBanner()
        self.screenshot_manager = ScreenshotManager(toast=self.toast)
        self.fullscreen = bool(
            self.screen is not None and (self.screen.get_flags() & pg.FULLSCREEN)
        )

    def is_fullscreen(self):
        """返回当前是否处于全屏显示模式。"""
        return bool(self.fullscreen)

    def toggle_fullscreen(self):
        """在窗口与全屏模式间安全切换，保持逻辑分辨率 800x600 不变并弹出提示。"""
        target = not self.fullscreen
        try:
            self.screen = set_display_mode(c.SCREEN_SIZE, fullscreen=target)
            self.fullscreen = target
            msg = "Display: Fullscreen" if self.fullscreen else "Display: Windowed"
            self.toast.show(msg, is_error=False)
        except Exception as exc:
            self.toast.show("Fullscreen Failed: {}".format(str(exc)[:24]), is_error=True)
        return self.fullscreen

    def setup_states(self, state_dict, start_state):
        self.state_dict = state_dict
        self.state_name = start_state
        for state in self.state_dict.values():
            state.toast = self.toast
            state.toggle_fullscreen_cb = self.toggle_fullscreen
            state.is_fullscreen_cb = self.is_fullscreen
        self.state = self.state_dict[self.state_name]

    def update(self):
        self.current_time = pg.time.get_ticks()
        if self.state.quit:
            self.done = True
        elif self.state.done:
            self.flip_state()
        self.state.update(self.screen, self.keys, self.current_time)
        self.screenshot_manager.draw_toast(self.screen)

    def flip_state(self):
        previous, self.state_name = self.state_name, self.state.next
        persist = self.state.cleanup()
        self.state = self.state_dict[self.state_name]
        self.state.toast = self.toast
        self.state.toggle_fullscreen_cb = self.toggle_fullscreen
        self.state.is_fullscreen_cb = self.is_fullscreen
        self.state.startup(self.current_time, persist)
        self.state.previous = previous


    def event_loop(self):
        for event in pg.event.get():
            if event.type == pg.QUIT:
                self.done = True
            elif event.type == pg.KEYDOWN:
                self.keys = pg.key.get_pressed()
                self.toggle_show_fps(event.key)
                if event.key == pg.K_F12:
                    self.screenshot_manager.capture(self.screen)
                elif event.key == pg.K_F8:
                    self.toggle_fullscreen()
                    continue
                elif event.key in (pg.K_RETURN, pg.K_KP_ENTER) and (event.mod & pg.KMOD_ALT):
                    # Alt+Enter 仅切换全屏，不向当前页面透传确认操作
                    self.toggle_fullscreen()
                    continue
            elif event.type == pg.KEYUP:
                self.keys = pg.key.get_pressed()
            self.state.get_event(event)


    def toggle_show_fps(self, key):
        # 由 F5 调整为 F3，避免与槽位 1 存档快捷键 F5 冲突
        if key == pg.K_F3:
            self.show_fps = not self.show_fps
            if not self.show_fps:
                pg.display.set_caption(self.caption)


    def main(self):
        """Main loop for entire program"""
        while not self.done:
            self.event_loop()
            self.update()
            pg.display.update()
            self.clock.tick(self.fps)
            if self.show_fps:
                fps = self.clock.get_fps()
                with_fps = "{} - {:.2f} FPS".format(self.caption, fps)
                pg.display.set_caption(with_fps)


class _State(object):
    def __init__(self):
        self.start_time = 0.0
        self.current_time = 0.0
        self.done = False
        self.quit = False
        self.next = None
        self.previous = None
        self.persist = {}
        self.toast = None
        self.toggle_fullscreen_cb = None
        self.is_fullscreen_cb = None

    def get_event(self, event):
        pass

    def startup(self, current_time, persistant):
        self.persist = persistant
        self.start_time = current_time

    def cleanup(self):
        self.done = False
        return self.persist

    def update(self, surface, keys, current_time):
        pass



def load_all_gfx(directory, colorkey=(255,0,255), accept=('.png', 'jpg', 'bmp')):
    graphics = {}
    for pic in os.listdir(directory):
        name, ext = os.path.splitext(pic)
        if ext.lower() in accept:
            img = pg.image.load(os.path.join(directory, pic))
            if img.get_alpha():
                img = img.convert_alpha()
            else:
                img = img.convert()
                img.set_colorkey(colorkey)
            graphics[name]=img
    return graphics


def load_all_music(directory, accept=('.wav', '.mp3', '.ogg', '.mdi')):
    songs = {}
    for song in os.listdir(directory):
        name,ext = os.path.splitext(song)
        if ext.lower() in accept:
            songs[name] = os.path.join(directory, song)
    return songs


def load_all_fonts(directory, accept=('.ttf')):
    return load_all_music(directory, accept)


def load_all_sfx(directory, accept=('.wav','.mpe','.ogg','.mdi')):
    effects = {}
    for fx in os.listdir(directory):
        name, ext = os.path.splitext(fx)
        if ext.lower() in accept:
            effects[name] = pg.mixer.Sound(os.path.join(directory, fx))
    return effects











