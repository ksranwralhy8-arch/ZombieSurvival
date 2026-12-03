# Zombie Survival - Android / Kivy prototype
# Controls: left joystick = move, right side = aim, FIRE = shoot, RELOAD = reload
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle, Ellipse, Line
from kivy.metrics import dp
from kivy.uix.widget import Widget
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.properties import NumericProperty, BooleanProperty
from random import uniform, randint
from math import hypot, atan2, cos, sin
from time import time

WORLD_W, WORLD_H = 2200, 1600
PLAYER_SPEED = 245.0
ZOMBIE_SPEED = 68.0
MAG_SIZE = 12
RELOAD_SECONDS = 1.15


class Zombie:
    def __init__(self, x, y, hp=2):
        self.x, self.y = x, y
        self.hp = hp
        self.attack_cd = 0.0
        self.flash = 0.0


class Bullet:
    def __init__(self, x, y, vx, vy):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.life = 1.25


class SurvivalGame(FloatLayout):
    health = NumericProperty(100)
    ammo = NumericProperty(MAG_SIZE)
    score = NumericProperty(0)
    wave = NumericProperty(1)
    game_over = BooleanProperty(False)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.player_x, self.player_y = WORLD_W / 2, WORLD_H / 2
        self.player_angle = 0.0
        self.zombies, self.bullets = [], []
        self.joy_touch = None
        self.fire_touch = None
        self.aim_touch = None
        self.joy_x = self.joy_y = 0.0
        self.fire_held = False
        self.reload_until = 0.0
        self.last_shot = 0.0
        self.shot_cooldown = 0.22
        self.camera_x = self.camera_y = 0.0
        self.keys = set()
        self._spawn_wave()
        self.hud = Label(text="", size_hint=(None, None), size=(dp(250), dp(44)),
                         pos_hint={"x": 0.02, "top": 0.99},
                         halign="left", valign="middle", bold=True,
                         font_size="15sp", color=(1, 1, 1, 1))
        self.add_widget(self.hud)
        self.message = Label(text="", size_hint=(None, None), size=(dp(260), dp(60)),
                             pos_hint={"center_x": .5, "center_y": .72},
                             bold=True, font_size="20sp", color=(1, .85, .3, 1))
        self.add_widget(self.message)
        self.fire_btn = Button(text="FIRE", size_hint=(None, None), size=(dp(92), dp(92)),
                               pos_hint={"right": .97, "y": .04},
                               background_normal="", background_color=(.65, .12, .10, .88),
                               bold=True)
        self.fire_btn.bind(on_press=lambda *_: self._set_fire(True),
                           on_release=lambda *_: self._set_fire(False))
        self.add_widget(self.fire_btn)
        self.reload_btn = Button(text="RELOAD", size_hint=(None, None), size=(dp(82), dp(42)),
                                 pos_hint={"right": .97, "top": .98},
                                 background_normal="", background_color=(.15, .2, .28, .9))
        self.reload_btn.bind(on_press=lambda *_: self.reload())
        self.add_widget(self.reload_btn)
        self.run_btn = Button(text="RUN", size_hint=(None, None), size=(dp(70), dp(42)),
                              pos_hint={"right": .80, "top": .98},
                              background_normal="", background_color=(.12, .32, .2, .9))
        self.run_btn.bind(on_press=lambda *_: setattr(self, "running", True),
                          on_release=lambda *_: setattr(self, "running", False))
        self.add_widget(self.run_btn)
        self.running = False
        Window.bind(on_key_down=self._key_down, on_key_up=self._key_up)
        Clock.schedule_interval(self.update, 1 / 60)
        Clock.schedule_interval(self.redraw, 1 / 30)

    def _spawn_wave(self):
        count = min(5 + self.wave * 2, 28)
        for _ in range(count):
            side = randint(0, 3)
            if side == 0: x, y = uniform(0, WORLD_W), 35
            elif side == 1: x, y = uniform(0, WORLD_W), WORLD_H - 35
            elif side == 2: x, y = 35, uniform(0, WORLD_H)
            else: x, y = WORLD_W - 35, uniform(0, WORLD_H)
            self.zombies.append(Zombie(x, y, 2 + self.wave // 4))

    def _key_down(self, window, key, scancode, codepoint, modifiers):
        self.keys.add(key)
        if key == 114: self.reload()
        if key == 32: self._set_fire(True)
        return True

    def _key_up(self, window, key, scancode):
        self.keys.discard(key)
        if key == 32: self._set_fire(False)
        return True

    def _set_fire(self, value):
        self.fire_held = value

    def reload(self):
        if self.ammo < MAG_SIZE and time() >= self.reload_until:
            self.reload_until = time() + RELOAD_SECONDS
            self.message.text = "RELOADING..."

    def shoot(self):
        if self.game_over or time() < self.reload_until or self.ammo <= 0:
            return
        now = time()
        if now - self.last_shot < self.shot_cooldown:
            return
        self.last_shot = now
        self.ammo -= 1
        dx, dy = cos(self.player_angle), sin(self.player_angle)
        self.bullets.append(Bullet(self.player_x + dx * 25, self.player_y + dy * 25,
                                   dx * 620, dy * 620))
        if self.ammo == 0:
            self.message.text = "OUT OF AMMO - RELOAD"

    def on_touch_down(self, touch):
        if self.game_over:
            if abs(touch.x - self.width / 2) < dp(150) and abs(touch.y - self.height / 2) < dp(90):
                self.restart()
                return True
        # Left bottom region is the virtual joystick.
        if touch.x < self.width * .42 and touch.y < self.height * .58:
            self.joy_touch = touch.uid
            self._update_joystick(touch)
            return True
        # Right half aims; fire button itself is handled by Button.
        if touch.x > self.width * .48 and touch.y < self.height * .72:
            self.aim_touch = touch.uid
            self._aim_at_screen(touch.x, touch.y)
            return True
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if touch.uid == self.joy_touch:
            self._update_joystick(touch)
            return True
        if touch.uid == self.aim_touch:
            self._aim_at_screen(touch.x, touch.y)
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if touch.uid == self.joy_touch:
            self.joy_touch = None
            self.joy_x = self.joy_y = 0.0
            return True
        if touch.uid == self.aim_touch:
            self.aim_touch = None
            return True
        return super().on_touch_up(touch)

    def _update_joystick(self, touch):
        cx, cy = dp(105), dp(105)
        dx, dy = touch.x - cx, touch.y - cy
        length = max(1.0, hypot(dx, dy))
        limit = dp(62)
        self.joy_x = max(-1, min(1, dx / limit))
        self.joy_y = max(-1, min(1, dy / limit))

    def _aim_at_screen(self, sx, sy):
        wx = sx - self.width / 2 + self.camera_x
        wy = sy - self.height / 2 + self.camera_y
        self.player_angle = atan2(wy - self.player_y, wx - self.player_x)

    def update(self, dt):
        dt = min(dt, 0.04)
        if self.game_over:
            return
        if time() >= self.reload_until and self.reload_until:
            self.ammo = MAG_SIZE
            self.reload_until = 0
            self.message.text = ""
        mx = self.joy_x
        my = self.joy_y
        if 97 in self.keys or 276 in self.keys: mx -= 1
        if 100 in self.keys or 275 in self.keys: mx += 1
        if 119 in self.keys or 273 in self.keys: my += 1
        if 115 in self.keys or 274 in self.keys: my -= 1
        length = hypot(mx, my)
        if length > 1:
            mx, my = mx / length, my / length
        speed = PLAYER_SPEED * (1.55 if self.running or 304 in self.keys or 303 in self.keys else 1)
        self.player_x = max(25, min(WORLD_W - 25, self.player_x + mx * speed * dt))
        self.player_y = max(25, min(WORLD_H - 25, self.player_y + my * speed * dt))
        self.camera_x = self.player_x - self.width / 2
        self.camera_y = self.player_y - self.height / 2
        if self.fire_held:
            self.shoot()
        for b in self.bullets[:]:
            b.x += b.vx * dt
            b.y += b.vy * dt
            b.life -= dt
            hit = False
            for z in self.zombies[:]:
                if hypot(b.x - z.x, b.y - z.y) < 24:
                    z.hp -= 1
                    z.flash = .12
                    hit = True
                    if z.hp <= 0:
                        self.zombies.remove(z)
                        self.score += 10
                    break
            if hit or b.life <= 0:
                if b in self.bullets: self.bullets.remove(b)
        for z in self.zombies:
            dx, dy = self.player_x - z.x, self.player_y - z.y
            dist = max(1, hypot(dx, dy))
            z.x += dx / dist * ZOMBIE_SPEED * (1 + self.wave * .025) * dt
            z.y += dy / dist * ZOMBIE_SPEED * (1 + self.wave * .025) * dt
            z.attack_cd -= dt
            if dist < 34 and z.attack_cd <= 0:
                self.health = max(0, self.health - 8)
                z.attack_cd = .7
            z.flash = max(0, z.flash - dt)
        if not self.zombies:
            self.wave += 1
            self._spawn_wave()
            self.health = min(100, self.health + 12)
            self.message.text = "WAVE " + str(self.wave)
        if self.health <= 0:
            self.game_over = True
            self.message.text = "GAME OVER - TAP CENTER TO RESTART"

    def restart(self):
        self.health, self.ammo, self.score, self.wave = 100, MAG_SIZE, 0, 1
        self.player_x, self.player_y = WORLD_W / 2, WORLD_H / 2
        self.zombies.clear()
        self.bullets.clear()
        self.game_over = False
        self.message.text = ""
        self._spawn_wave()

    def redraw(self, dt):
        self.canvas.clear()
        with self.canvas:
            # Ground and subtle pixel-grid tiles
            Color(.17, .20, .17, 1)
            Rectangle(pos=(0, 0), size=self.size)
            tile = 64
            start_x = int(self.camera_x // tile) * tile
            start_y = int(self.camera_y // tile) * tile
            for x in range(start_x, int(self.camera_x + self.width) + tile, tile):
                for y in range(start_y, int(self.camera_y + self.height) + tile, tile):
                    sx, sy = x - self.camera_x, y - self.camera_y
                    shade = ((x // tile + y // tile) % 2) * .018
                    Color(.20 + shade, .23 + shade, .19 + shade, 1)
                    Rectangle(pos=(sx, sy), size=(tile, tile))
            # Ruined buildings as simple obstacles/visual landmarks
            for bx, by, bw, bh in [(250,260,260,170),(700,180,210,280),(1250,350,330,180),
                                   (350,1050,300,220),(1050,1100,250,190),(1750,850,240,300)]:
                sx, sy = bx-self.camera_x, by-self.camera_y
                if -bw < sx < self.width and -bh < sy < self.height:
                    Color(.25, .26, .24, 1); Rectangle(pos=(sx, sy), size=(bw, bh))
                    Color(.11, .12, .11, 1); Line(rectangle=(sx, sy, bw, bh), width=2)
                    Color(.38, .34, .27, 1)
                    for wx in range(int(sx+25), int(sx+bw-20), 55):
                        for wy in range(int(sy+25), int(sy+bh-20), 55):
                            Rectangle(pos=(wx, wy), size=(20, 18))
            # Player aim line and player
            px, py = self.player_x-self.camera_x, self.player_y-self.camera_y
            Color(.9, .8, .25, .45)
            Line(points=[px, py, px+cos(self.player_angle)*45, py+sin(self.player_angle)*45], width=2)
            Color(.18, .48, .85, 1); Ellipse(pos=(px-15, py-15), size=(30, 30))
            Color(.06, .08, .1, 1); Ellipse(pos=(px-5, py-5), size=(10, 10))
            # Zombies
            for z in self.zombies:
                sx, sy = z.x-self.camera_x, z.y-self.camera_y
                if -30 < sx < self.width+30 and -30 < sy < self.height+30:
                    Color(1, .35, .25, 1) if z.flash else Color(.36, .58, .27, 1)
                    Ellipse(pos=(sx-14, sy-14), size=(28, 28))
                    Color(.08, .10, .07, 1)
                    Ellipse(pos=(sx-6, sy+2), size=(4, 4))
                    Ellipse(pos=(sx+3, sy+2), size=(4, 4))
            # Bullets
            Color(1, .82, .25, 1)
            for b in self.bullets:
                Ellipse(pos=(b.x-self.camera_x-4, b.y-self.camera_y-4), size=(8, 8))
            # Joystick base and knob
            Color(.05, .06, .07, .42); Ellipse(pos=(dp(40), dp(40)), size=(dp(130), dp(130)))
            Color(.65, .68, .68, .55)
            Ellipse(pos=(dp(105)+self.joy_x*dp(40)-dp(22),
                         dp(105)+self.joy_y*dp(40)-dp(22)), size=(dp(44), dp(44)))
        self.hud.text = f"HP {int(self.health)}    AMMO {int(self.ammo)}/{MAG_SIZE}    SCORE {self.score}    WAVE {self.wave}"
        if self.game_over:
            self.message.text = "GAME OVER\nTAP CENTER TO RESTART"


class ZombieSurvivalApp(App):
    def build(self):
        self.title = "Zombie Survival"
        Window.clearcolor = (.12, .14, .12, 1)
        return SurvivalGame()


if __name__ == "__main__":
    ZombieSurvivalApp().run()
