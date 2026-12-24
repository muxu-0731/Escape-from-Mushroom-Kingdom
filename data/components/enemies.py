__author__ = 'justinarmstrong'


import pygame as pg
from .. import setup
from .. import constants as c


class Enemy(pg.sprite.Sprite):
    """Base class for all enemies (Goombas, Koopas, etc.)"""
    def __init__(self):
        pg.sprite.Sprite.__init__(self)


    def setup_enemy(self, x, y, direction, name, setup_frames):
        """Sets up various values for enemy"""
        self.sprite_sheet = setup.GFX['smb_enemies_sheet']
        self.frames = []
        self.frame_index = 0
        self.animate_timer = 0
        self.death_timer = 0
        self.gravity = 1.5
        self.state = c.WALK

        self.name = name
        self.direction = direction
        setup_frames()

        self.image = self.frames[self.frame_index]
        self.rect = self.image.get_rect()
        self.rect.x = x
        self.rect.bottom = y
        self.set_velocity()


    def set_velocity(self):
        """Sets velocity vector based on direction"""
        if self.direction == c.LEFT:
            self.x_vel = -2
        else:
            self.x_vel = 2

        self.y_vel = 0


    def get_image(self, x, y, width, height):
        """Get the image frames from the sprite sheet"""
        image = pg.Surface([width, height]).convert()
        rect = image.get_rect()

        image.blit(self.sprite_sheet, (0, 0), (x, y, width, height))
        image.set_colorkey(c.BLACK)


        image = pg.transform.scale(image,
                                   (int(rect.width*c.SIZE_MULTIPLIER),
                                    int(rect.height*c.SIZE_MULTIPLIER)))
        return image


    def handle_state(self):
        """Enemy behavior based on state"""
        if self.state == c.WALK:
            self.walking()
        elif self.state == c.FALL:
            self.falling()
        elif self.state == c.JUMPED_ON:
            self.jumped_on()
        elif self.state == c.SHELL_SLIDE:
            self.shell_sliding()
        elif self.state == c.DEATH_JUMP:
            self.death_jumping()


    def walking(self):
        """Default state of moving sideways"""
        if (self.current_time - self.animate_timer) > 125:
            if self.frame_index == 0:
                self.frame_index += 1
            elif self.frame_index == 1:
                self.frame_index = 0

            self.animate_timer = self.current_time


    def falling(self):
        """For when it falls off a ledge"""
        if self.y_vel < 10:
            self.y_vel += self.gravity


    def jumped_on(self):
        """Placeholder for when the enemy is stomped on"""
        pass


    def death_jumping(self):
        """Death animation"""
        self.rect.y += self.y_vel
        self.rect.x += self.x_vel
        self.y_vel += self.gravity

        if self.rect.y > 600:
            self.kill()


    def start_death_jump(self, direction):
        """Transitions enemy into a DEATH JUMP state"""
        self.y_vel = -8
        if direction == c.RIGHT:
            self.x_vel = 2
        else:
            self.x_vel = -2
        self.gravity = .5
        self.frame_index = 3
        self.image = self.frames[self.frame_index]
        self.state = c.DEATH_JUMP


    def animation(self):
        """Basic animation, switching between two frames"""
        self.image = self.frames[self.frame_index]


    def update(self, game_info, *args):
        """Updates enemy behavior"""
        self.current_time = game_info[c.CURRENT_TIME]
        self.handle_state()
        self.animation()




class Goomba(Enemy):

    def __init__(self, y=c.GROUND_HEIGHT, x=0, direction=c.LEFT, name='goomba'):
        Enemy.__init__(self)
        self.setup_enemy(x, y, direction, name, self.setup_frames)


    def setup_frames(self):
        """Put the image frames in a list to be animated"""

        self.frames.append(
            self.get_image(0, 4, 16, 16))
        self.frames.append(
            self.get_image(30, 4, 16, 16))
        self.frames.append(
            self.get_image(61, 0, 16, 16))
        self.frames.append(pg.transform.flip(self.frames[1], False, True))


    def jumped_on(self):
        """When Mario squishes him"""
        self.frame_index = 2

        if (self.current_time - self.death_timer) > 500:
            self.kill()



class Koopa(Enemy):

    def __init__(self, y=c.GROUND_HEIGHT, x=0, direction=c.LEFT, name='koopa'):
        Enemy.__init__(self)
        self.setup_enemy(x, y, direction, name, self.setup_frames)


    def setup_frames(self):
        """Sets frame list"""
        self.frames.append(
            self.get_image(150, 0, 16, 24))
        self.frames.append(
            self.get_image(180, 0, 16, 24))
        self.frames.append(
            self.get_image(360, 5, 16, 15))
        self.frames.append(pg.transform.flip(self.frames[2], False, True))


    def jumped_on(self):
        """When Mario jumps on the Koopa and puts him in his shell"""
        self.x_vel = 0
        self.frame_index = 2
        shell_y = self.rect.bottom
        shell_x = self.rect.x
        self.rect = self.frames[self.frame_index].get_rect()
        self.rect.x = shell_x
        self.rect.bottom = shell_y


    def shell_sliding(self):
        """When the koopa is sliding along the ground in his shell"""
        if self.direction == c.RIGHT:
            self.x_vel = 10
        elif self.direction == c.LEFT:
            self.x_vel = -10


class PiranhaPlant(Enemy):
    """
    食人花：寄生在普通装饰水管口，周期性探头与缩回。
    - 马里奥紧贴该水管口时暂停探头，避免贴管无解受击；
    - 不可踩踏（can_stomp = False），可用火球或无敌星击杀；
    - 使用程序化像素风绘制，无需额外图片资源。
    """

    PHASE_HIDDEN = "hidden"
    PHASE_RISING = "rising"
    PHASE_UP = "up"
    PHASE_LOWERING = "lowering"

    def __init__(self, pipe_centerx=0, pipe_top=452, pipe_width=83, pipe_index=-1, name=c.PIRANHA_PLANT):
        Enemy.__init__(self)
        self.name = name
        self.can_stomp = False
        self.stays_in_pipe = True
        self.pipe_index = int(pipe_index)
        self.pipe_centerx = int(pipe_centerx)
        self.pipe_top = int(pipe_top)
        self.pipe_width = int(pipe_width)
        self.direction = c.LEFT
        self.x_vel = 0
        self.y_vel = 0
        self.gravity = 0
        self.state = c.WALK
        self.animate_timer = 0
        self.death_timer = 0
        self.frame_index = 0
        self.plant_h = 52
        self.plant_w = 38
        self.offset_y = float(self.plant_h)  # 0=完全露出，plant_h=完全缩入管内
        self.phase = self.PHASE_HIDDEN
        self.phase_timer = 0
        self.hide_duration_ms = 1400
        self.up_duration_ms = 1200
        self.rise_speed = 1.25

        self.frames = self._build_frames()
        self.image = self.frames[0]
        self.rect = self.image.get_rect()
        self.rect.centerx = self.pipe_centerx
        self.rect.top = self.pipe_top + int(round(self.offset_y))

    def _build_frames(self):
        """绘制张嘴/闭嘴两帧 + 翻身死亡帧。"""
        frames = []
        for idx in range(2):
            surf = pg.Surface((self.plant_w, self.plant_h), pg.SRCALPHA)
            cx = self.plant_w // 2
            # 绿色茎干与叶片
            pg.draw.rect(surf, (32, 168, 62), (cx - 4, 24, 8, 28))
            pg.draw.ellipse(surf, (46, 200, 78), (2, 34, 15, 11))
            pg.draw.ellipse(surf, (46, 200, 78), (self.plant_w - 17, 34, 15, 11))
            pg.draw.ellipse(surf, (18, 88, 34), (2, 34, 15, 11), 2)
            pg.draw.ellipse(surf, (18, 88, 34), (self.plant_w - 17, 34, 15, 11), 2)
            # 红色花苞头部与白斑
            head_rect = pg.Rect(4, 2, self.plant_w - 8, 26)
            pg.draw.ellipse(surf, (226, 44, 48), head_rect)
            pg.draw.ellipse(surf, (92, 18, 20), head_rect, 2)
            pg.draw.circle(surf, (255, 250, 245), (12, 16), 3)
            pg.draw.circle(surf, (255, 250, 245), (26, 16), 3)
            # 张嘴 / 闭嘴锯齿牙齿
            if idx == 0:
                mouth = [(11, 2), (cx, 13), (self.plant_w - 11, 2)]
                pg.draw.polygon(surf, (24, 12, 14), mouth)
                pg.draw.line(surf, (255, 255, 255), (12, 4), (cx - 3, 9), 2)
                pg.draw.line(surf, (255, 255, 255), (self.plant_w - 12, 4), (cx + 3, 9), 2)
            else:
                pg.draw.line(surf, (255, 255, 255), (11, 8), (self.plant_w - 11, 8), 3)
            frames.append(surf)
        frames.append(frames[0])  # [2] 占位
        frames.append(pg.transform.flip(frames[0], False, True))  # [3] 死亡翻转帧
        return frames

    def is_exposed(self):
        """仅当花苞露出水管口时才会伤害马里奥或被火球击中。"""
        return self.offset_y < (self.plant_h - 10)

    def _is_mario_blocking(self, mario_rect):
        if mario_rect is None:
            return False
        dx = abs(mario_rect.centerx - self.pipe_centerx)
        return dx < (self.pipe_width * 0.5 + 26) and mario_rect.bottom <= (self.pipe_top + 48)

    def update(self, game_info, mario_rect=None):
        self.current_time = game_info[c.CURRENT_TIME]
        if self.state == c.DEATH_JUMP:
            self.death_jumping()
            return

        if (self.current_time - self.animate_timer) > 160:
            self.frame_index = 1 - self.frame_index if self.frame_index in (0, 1) else 0
            self.animate_timer = self.current_time

        if self.phase_timer == 0:
            self.phase_timer = self.current_time

        if self.phase == self.PHASE_HIDDEN:
            self.offset_y = float(self.plant_h)
            if (self.current_time - self.phase_timer) >= self.hide_duration_ms:
                if not self._is_mario_blocking(mario_rect):
                    self.phase = self.PHASE_RISING
                    self.phase_timer = self.current_time
        elif self.phase == self.PHASE_RISING:
            self.offset_y = max(0.0, self.offset_y - self.rise_speed)
            if self.offset_y <= 0.0:
                self.phase = self.PHASE_UP
                self.phase_timer = self.current_time
        elif self.phase == self.PHASE_UP:
            self.offset_y = 0.0
            if (self.current_time - self.phase_timer) >= self.up_duration_ms:
                self.phase = self.PHASE_LOWERING
                self.phase_timer = self.current_time
        elif self.phase == self.PHASE_LOWERING:
            self.offset_y = min(float(self.plant_h), self.offset_y + self.rise_speed)
            if self.offset_y >= float(self.plant_h):
                self.phase = self.PHASE_HIDDEN
                self.phase_timer = self.current_time

        self.rect.centerx = self.pipe_centerx
        self.rect.top = self.pipe_top + int(round(self.offset_y)) - self.plant_h
        # 仅保留露在水管口上方的可见切片，避免管身外露穿模
        visible_h = max(1, self.plant_h - int(round(self.offset_y)))
        full_img = self.frames[self.frame_index]
        if self.offset_y >= self.plant_h - 1:
            self.image = pg.Surface((self.plant_w, 1), pg.SRCALPHA)
            self.rect = self.image.get_rect(midbottom=(self.pipe_centerx, self.pipe_top + 2))
        else:
            clipped = full_img.subsurface((0, 0, self.plant_w, visible_h)).copy()
            self.image = clipped
            self.rect = self.image.get_rect(midbottom=(self.pipe_centerx, self.pipe_top))

    def start_death_jump(self, direction):
        self.y_vel = -8
        self.x_vel = 2 if direction == c.RIGHT else -2
        self.gravity = 0.5
        self.frame_index = 3
        self.image = self.frames[3]
        self.state = c.DEATH_JUMP


class HoppingKoopa(Enemy):
    """
    跳跃红乌龟（Paratroopa）：
    - 拥有白色小翅膀，周期性起跳巡逻；
    - 踩踏一次失去翅膀（has_wings=False），变成普通行走红乌龟（再踩变成可踢龟壳）；
    - 也可直接用火球消灭。
    """

    def __init__(self, y=c.GROUND_HEIGHT, x=0, direction=c.LEFT, has_wings=True, name=c.HOPPING_KOOPA):
        Enemy.__init__(self)
        self.name = name
        self.can_stomp = True
        self.has_wings = bool(has_wings)
        self.direction = direction
        self.state = c.WALK
        self.frame_index = 0
        self.animate_timer = 0
        self.death_timer = 0
        self.gravity = 0.45
        self.jump_timer = 0
        self.jump_interval_ms = 650

        self.frames_winged = self._build_frames(winged=True)
        self.frames_walk = self._build_frames(winged=False)
        self.frames = self.frames_winged if self.has_wings else self.frames_walk
        self.image = self.frames[0]
        self.rect = self.image.get_rect()
        self.rect.x = int(x)
        self.rect.bottom = int(y)
        self.set_velocity()

    def _build_frames(self, winged=True):
        """绘制带翅膀/无翅膀红乌龟行走帧、龟壳帧与翻身死亡帧。"""
        base = []
        for idx in range(2):
            surf = pg.Surface((42, 48), pg.SRCALPHA)
            # 红色甲壳
            pg.draw.ellipse(surf, (214, 48, 44), (6, 16, 28, 22))
            pg.draw.ellipse(surf, (255, 160, 145), (10, 19, 12, 6))
            pg.draw.ellipse(surf, (88, 18, 16), (6, 16, 28, 22), 2)
            # 头部与眼睛
            head_x = 30 if idx % 2 == 0 else 29
            pg.draw.ellipse(surf, (252, 214, 152), (head_x - 6, 8, 14, 16))
            pg.draw.ellipse(surf, (96, 56, 24), (head_x - 6, 8, 14, 16), 2)
            pg.draw.circle(surf, (20, 20, 24), (head_x + 3, 14), 2)
            # 脚部迈步
            step = 3 if idx == 0 else -3
            pg.draw.rect(surf, (242, 186, 62), (10 + step, 36, 9, 10), border_radius=3)
            pg.draw.rect(surf, (242, 186, 62), (22 - step, 36, 9, 10), border_radius=3)
            if winged:
                wy = 6 if idx == 0 else 12
                wing_pts = [(16, 20), (1, wy), (6, wy + 13), (18, 24)]
                pg.draw.polygon(surf, (250, 252, 255), wing_pts)
                pg.draw.polygon(surf, (105, 120, 145), wing_pts, 2)
            base.append(surf)

        # [2] 红龟壳帧
        shell = pg.Surface((38, 30), pg.SRCALPHA)
        pg.draw.ellipse(shell, (214, 48, 44), (2, 4, 34, 24))
        pg.draw.ellipse(shell, (255, 225, 195), (6, 20, 26, 7))
        pg.draw.ellipse(shell, (88, 18, 16), (2, 4, 34, 24), 2)
        base.append(shell)
        # [3] 死亡翻转帧
        base.append(pg.transform.flip(shell, False, True))
        return base

    def strip_wings(self):
        """第一次踩踏后消除跳跃能力，切换为普通红乌龟继续行走。"""
        bottom = self.rect.bottom
        cx = self.rect.centerx
        self.has_wings = False
        self.frames = self.frames_walk
        self.frame_index = 0
        self.state = c.WALK
        self.y_vel = 0
        self.image = self.frames[0]
        self.rect = self.image.get_rect(midbottom=(cx, bottom))
        self.set_velocity()

    def jumped_on(self):
        """完全入壳。"""
        self.x_vel = 0
        self.has_wings = False
        self.frames = self.frames_walk
        self.frame_index = 2
        shell_y = self.rect.bottom
        shell_x = self.rect.x
        self.image = self.frames[2]
        self.rect = self.image.get_rect()
        self.rect.x = shell_x
        self.rect.bottom = shell_y

    def shell_sliding(self):
        self.x_vel = 10 if self.direction == c.RIGHT else -10

    def walking(self):
        super(HoppingKoopa, self).walking()
        if self.has_wings:
            if self.jump_timer == 0:
                self.jump_timer = self.current_time
            elif (self.current_time - self.jump_timer) >= self.jump_interval_ms:
                self.y_vel = -9.0
                self.state = c.JUMP
                self.jump_timer = self.current_time

    def handle_state(self):
        if self.state == c.JUMP:
            self.walking()
            self.y_vel = min(10.0, self.y_vel + self.gravity)
        else:
            super(HoppingKoopa, self).handle_state()

    def animation(self):
        img = self.frames[self.frame_index]
        if self.direction == c.LEFT and self.frame_index in (0, 1):
            img = pg.transform.flip(img, True, False)
        self.image = img


class Spiny(Enemy):
    """
    尖刺龟（Spiny）：
    - 背部带有白色尖刺，不可踩踏（can_stomp = False）；
    - 在平台/地面边缘自动折返巡逻而不掉入深坑；
    - 可用火焰花发射火球或无敌星击杀。
    """

    def __init__(self, y=c.GROUND_HEIGHT, x=0, direction=c.LEFT, name=c.SPINY):
        Enemy.__init__(self)
        self.name = name
        self.can_stomp = False
        self.turn_at_ledge = True
        self.direction = direction
        self.state = c.WALK
        self.frame_index = 0
        self.animate_timer = 0
        self.death_timer = 0
        self.gravity = 1.5

        self.frames = self._build_frames()
        self.image = self.frames[0]
        self.rect = self.image.get_rect()
        self.rect.x = int(x)
        self.rect.bottom = int(y)
        self.set_velocity()

    def _build_frames(self):
        frames = []
        for idx in range(2):
            surf = pg.Surface((40, 36), pg.SRCALPHA)
            # 红色甲壳本体
            pg.draw.ellipse(surf, (198, 34, 40), (3, 12, 34, 20))
            pg.draw.ellipse(surf, (80, 14, 18), (3, 12, 34, 20), 2)
            # 3 根白色尖刺
            spikes = [
                [(10, 14), (13, 2), (17, 13)],
                [(18, 12), (21, 0), (25, 12)],
                [(26, 14), (29, 3), (32, 15)],
            ]
            for pts in spikes:
                pg.draw.polygon(surf, (250, 252, 255), pts)
                pg.draw.polygon(surf, (70, 75, 88), pts, 1)
            # 眼神与短足
            pg.draw.circle(surf, (255, 232, 96), (31, 21), 3)
            pg.draw.circle(surf, (20, 20, 24), (32, 21), 1)
            step = 2 if idx == 0 else -2
            pg.draw.rect(surf, (238, 182, 74), (8 + step, 29, 8, 6), border_radius=2)
            pg.draw.rect(surf, (238, 182, 74), (24 - step, 29, 8, 6), border_radius=2)
            frames.append(surf)
        frames.append(frames[0])
        frames.append(pg.transform.flip(frames[0], False, True))
        return frames

    def set_velocity(self):
        self.x_vel = -1.8 if self.direction == c.LEFT else 1.8
        self.y_vel = 0

    def animation(self):
        img = self.frames[self.frame_index]
        if self.direction == c.LEFT and self.frame_index in (0, 1):
            img = pg.transform.flip(img, True, False)
        self.image = img




















