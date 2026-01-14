#!/usr/bin/env python3
"""
Space Game - A terminal-based space shooter game.

Controls:
    Arrow keys or WASD: Move spaceship
    Space: Shoot
    P: Pause
    Q: Quit

Survive as long as possible, destroy enemies and asteroids, and get the highest score!
"""

import curses
import random
import time
from dataclasses import dataclass, field
from typing import List, Optional
from enum import Enum


class GameState(Enum):
    MENU = 1
    PLAYING = 2
    PAUSED = 3
    GAME_OVER = 4


@dataclass
class GameObject:
    x: float
    y: float
    char: str
    color: int = 1

    def get_pos(self) -> tuple:
        return (int(self.y), int(self.x))


@dataclass
class Player(GameObject):
    lives: int = 3
    invincible_until: float = 0

    def get_sprite(self) -> List[str]:
        return [
            "  ^  ",
            " /|\\ ",
            "/ | \\",
        ]


@dataclass
class Bullet(GameObject):
    dy: float = -1
    dx: float = 0

    def update(self):
        self.y += self.dy
        self.x += self.dx


@dataclass
class Enemy(GameObject):
    speed: float = 0.3
    health: int = 1
    points: int = 100
    shoot_chance: float = 0.01

    def get_sprite(self) -> List[str]:
        return [
            "\\_/",
            " V ",
        ]

    def update(self):
        self.y += self.speed


@dataclass
class Asteroid(GameObject):
    speed: float = 0.2
    size: int = 2  # 1=small, 2=medium, 3=large
    points: int = 50

    def get_sprite(self) -> List[str]:
        if self.size == 1:
            return ["o"]
        elif self.size == 2:
            return [
                " @ ",
                "@@@",
                " @ ",
            ]
        else:
            return [
                "  @@  ",
                " @@@@ ",
                "@@@@@@",
                " @@@@ ",
                "  @@  ",
            ]

    def update(self):
        self.y += self.speed


@dataclass
class Star(GameObject):
    speed: float = 0.1

    def update(self):
        self.y += self.speed


@dataclass
class Explosion:
    x: int
    y: int
    frame: int = 0
    max_frames: int = 5

    def get_sprite(self) -> Optional[List[str]]:
        frames = [
            ["*"],
            [" * ", "*+*", " * "],
            ["  *  ", " *** ", "*****", " *** ", "  *  "],
            [" . . ", ". . .", " . . "],
            ["  .  ", " . . ", "  .  "],
        ]
        if self.frame < len(frames):
            return frames[self.frame]
        return None

    def update(self) -> bool:
        self.frame += 1
        return self.frame < self.max_frames


@dataclass
class PowerUp(GameObject):
    power_type: str = "shield"  # shield, rapid_fire, extra_life
    speed: float = 0.15

    def get_sprite(self) -> List[str]:
        if self.power_type == "shield":
            return ["[S]"]
        elif self.power_type == "rapid_fire":
            return ["[R]"]
        else:
            return ["[+]"]

    def update(self):
        self.y += self.speed


class SpaceGame:
    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.setup_curses()

        self.height, self.width = stdscr.getmaxyx()
        self.state = GameState.MENU

        self.reset_game()

    def setup_curses(self):
        curses.curs_set(0)
        self.stdscr.nodelay(True)
        self.stdscr.keypad(True)

        curses.start_color()
        curses.use_default_colors()

        # Color pairs
        curses.init_pair(1, curses.COLOR_WHITE, -1)    # Default
        curses.init_pair(2, curses.COLOR_CYAN, -1)     # Player
        curses.init_pair(3, curses.COLOR_YELLOW, -1)   # Bullets
        curses.init_pair(4, curses.COLOR_RED, -1)      # Enemies
        curses.init_pair(5, curses.COLOR_MAGENTA, -1)  # Asteroids
        curses.init_pair(6, curses.COLOR_GREEN, -1)    # Power-ups
        curses.init_pair(7, curses.COLOR_WHITE, -1)    # Stars

    def reset_game(self):
        self.player = Player(
            x=self.width // 2,
            y=self.height - 5,
            char="^",
            color=2
        )

        self.bullets: List[Bullet] = []
        self.enemy_bullets: List[Bullet] = []
        self.enemies: List[Enemy] = []
        self.asteroids: List[Asteroid] = []
        self.powerups: List[PowerUp] = []
        self.explosions: List[Explosion] = []
        self.stars: List[Star] = []

        self.score = 0
        self.level = 1
        self.enemies_destroyed = 0
        self.rapid_fire_until = 0
        self.last_shot_time = 0
        self.spawn_timer = 0

        # Initialize stars
        for _ in range(30):
            self.stars.append(Star(
                x=random.randint(0, self.width - 1),
                y=random.randint(0, self.height - 1),
                char=random.choice([".", "*", "+"]),
                speed=random.uniform(0.05, 0.15)
            ))

    def draw_centered_text(self, y: int, text: str, color_pair: int = 1):
        x = (self.width - len(text)) // 2
        if 0 <= y < self.height and 0 <= x < self.width:
            try:
                self.stdscr.addstr(y, x, text[:self.width - x], curses.color_pair(color_pair))
            except curses.error:
                pass

    def draw_menu(self):
        self.stdscr.clear()

        title = [
            "  ___  ___   _   ___ ___    ___   _   __  __ ___ ",
            " / __|/ _ \\ /_\\ / __| __|  / __| /_\\ |  \\/  | __|",
            " \\__ \\ __// _ \\ (__| _|  | (_ |/ _ \\| |\\/| | _| ",
            " |___/\\___/_/ \\_\\___|___|  \\___/_/ \\_\\_|  |_|___|",
        ]

        start_y = self.height // 4
        for i, line in enumerate(title):
            self.draw_centered_text(start_y + i, line, 2)

        menu_y = self.height // 2
        self.draw_centered_text(menu_y, ">>> PRESS SPACE TO START <<<", 3)
        self.draw_centered_text(menu_y + 2, "Controls:", 1)
        self.draw_centered_text(menu_y + 4, "Arrow Keys / WASD - Move", 1)
        self.draw_centered_text(menu_y + 5, "Space - Shoot", 1)
        self.draw_centered_text(menu_y + 6, "P - Pause", 1)
        self.draw_centered_text(menu_y + 7, "Q - Quit", 1)

        self.draw_centered_text(self.height - 3, "Destroy enemies and asteroids!", 6)
        self.draw_centered_text(self.height - 2, "Collect power-ups to survive!", 6)

    def draw_game_over(self):
        self.stdscr.clear()

        game_over = [
            "  ____    _    __  __ _____    _____     _______ ____  ",
            " / ___|  / \\  |  \\/  | ____|  / _ \\ \\   / / ____|  _ \\ ",
            "| |  _  / _ \\ | |\\/| |  _|   | | | \\ \\ / /|  _| | |_) |",
            "| |_| |/ ___ \\| |  | | |___  | |_| |\\ V / | |___|  _ < ",
            " \\____/_/   \\_\\_|  |_|_____|  \\___/  \\_/  |_____|_| \\_\\",
        ]

        start_y = self.height // 4
        for i, line in enumerate(game_over):
            self.draw_centered_text(start_y + i, line, 4)

        stats_y = self.height // 2
        self.draw_centered_text(stats_y, f"FINAL SCORE: {self.score}", 3)
        self.draw_centered_text(stats_y + 2, f"Level Reached: {self.level}", 1)
        self.draw_centered_text(stats_y + 3, f"Enemies Destroyed: {self.enemies_destroyed}", 1)

        self.draw_centered_text(stats_y + 6, "Press SPACE to play again", 2)
        self.draw_centered_text(stats_y + 7, "Press Q to quit", 1)

    def draw_paused(self):
        pause_box = [
            "+------------------+",
            "|                  |",
            "|      PAUSED      |",
            "|                  |",
            "|  Press P to      |",
            "|  continue        |",
            "|                  |",
            "+------------------+",
        ]

        start_y = self.height // 2 - len(pause_box) // 2
        for i, line in enumerate(pause_box):
            self.draw_centered_text(start_y + i, line, 3)

    def draw_sprite(self, obj, sprite: List[str], color: int):
        for i, line in enumerate(sprite):
            y = int(obj.y) + i
            x = int(obj.x) - len(line) // 2
            if 0 <= y < self.height:
                for j, char in enumerate(line):
                    if char != ' ' and 0 <= x + j < self.width - 1:
                        try:
                            self.stdscr.addch(y, x + j, char, curses.color_pair(color))
                        except curses.error:
                            pass

    def draw_game(self):
        self.stdscr.clear()

        # Draw stars (background)
        for star in self.stars:
            y, x = int(star.y), int(star.x)
            if 0 <= y < self.height and 0 <= x < self.width - 1:
                try:
                    self.stdscr.addch(y, x, star.char, curses.color_pair(7) | curses.A_DIM)
                except curses.error:
                    pass

        # Draw power-ups
        for powerup in self.powerups:
            self.draw_sprite(powerup, powerup.get_sprite(), 6)

        # Draw asteroids
        for asteroid in self.asteroids:
            self.draw_sprite(asteroid, asteroid.get_sprite(), 5)

        # Draw enemies
        for enemy in self.enemies:
            self.draw_sprite(enemy, enemy.get_sprite(), 4)

        # Draw bullets
        for bullet in self.bullets:
            y, x = int(bullet.y), int(bullet.x)
            if 0 <= y < self.height and 0 <= x < self.width - 1:
                try:
                    self.stdscr.addch(y, x, '|', curses.color_pair(3) | curses.A_BOLD)
                except curses.error:
                    pass

        # Draw enemy bullets
        for bullet in self.enemy_bullets:
            y, x = int(bullet.y), int(bullet.x)
            if 0 <= y < self.height and 0 <= x < self.width - 1:
                try:
                    self.stdscr.addch(y, x, 'v', curses.color_pair(4))
                except curses.error:
                    pass

        # Draw player (with invincibility flash)
        current_time = time.time()
        if self.player.invincible_until > current_time:
            if int(current_time * 10) % 2 == 0:
                self.draw_sprite(self.player, self.player.get_sprite(), 2)
        else:
            self.draw_sprite(self.player, self.player.get_sprite(), 2)

        # Draw explosions
        for explosion in self.explosions:
            sprite = explosion.get_sprite()
            if sprite:
                for i, line in enumerate(sprite):
                    y = explosion.y + i - len(sprite) // 2
                    x = explosion.x - len(line) // 2
                    if 0 <= y < self.height:
                        for j, char in enumerate(line):
                            if char != ' ' and 0 <= x + j < self.width - 1:
                                try:
                                    self.stdscr.addch(y, x + j, char,
                                        curses.color_pair(3) | curses.A_BOLD)
                                except curses.error:
                                    pass

        # Draw HUD
        hud_color = curses.color_pair(1) | curses.A_BOLD
        try:
            self.stdscr.addstr(0, 2, f"Score: {self.score}", hud_color)
            self.stdscr.addstr(0, self.width // 2 - 5, f"Level: {self.level}", hud_color)

            # Draw lives
            lives_str = "Lives: " + "♥ " * self.player.lives
            self.stdscr.addstr(0, self.width - len(lives_str) - 2, lives_str,
                curses.color_pair(4) | curses.A_BOLD)

            # Draw power-up indicators
            if self.rapid_fire_until > time.time():
                remaining = int(self.rapid_fire_until - time.time())
                self.stdscr.addstr(1, 2, f"[RAPID FIRE: {remaining}s]", curses.color_pair(6))

            if self.player.invincible_until > time.time():
                remaining = int(self.player.invincible_until - time.time())
                self.stdscr.addstr(1, 25, f"[SHIELD: {remaining}s]", curses.color_pair(2))
        except curses.error:
            pass

    def handle_input(self) -> bool:
        try:
            key = self.stdscr.getch()
        except:
            return True

        if key == ord('q') or key == ord('Q'):
            return False

        if self.state == GameState.MENU:
            if key == ord(' '):
                self.state = GameState.PLAYING
                self.reset_game()

        elif self.state == GameState.GAME_OVER:
            if key == ord(' '):
                self.state = GameState.PLAYING
                self.reset_game()

        elif self.state == GameState.PAUSED:
            if key == ord('p') or key == ord('P'):
                self.state = GameState.PLAYING

        elif self.state == GameState.PLAYING:
            if key == ord('p') or key == ord('P'):
                self.state = GameState.PAUSED

            # Movement
            move_speed = 2
            if key == curses.KEY_LEFT or key == ord('a') or key == ord('A'):
                self.player.x = max(3, self.player.x - move_speed)
            elif key == curses.KEY_RIGHT or key == ord('d') or key == ord('D'):
                self.player.x = min(self.width - 4, self.player.x + move_speed)
            elif key == curses.KEY_UP or key == ord('w') or key == ord('W'):
                self.player.y = max(3, self.player.y - move_speed)
            elif key == curses.KEY_DOWN or key == ord('s') or key == ord('S'):
                self.player.y = min(self.height - 4, self.player.y + move_speed)

            # Shooting
            if key == ord(' '):
                current_time = time.time()
                cooldown = 0.1 if self.rapid_fire_until > current_time else 0.3

                if current_time - self.last_shot_time > cooldown:
                    self.bullets.append(Bullet(
                        x=self.player.x,
                        y=self.player.y - 2,
                        char='|',
                        color=3
                    ))
                    self.last_shot_time = current_time

        return True

    def spawn_entities(self):
        current_time = time.time()

        # Spawn enemies
        enemy_chance = 0.02 + (self.level * 0.005)
        if random.random() < enemy_chance:
            self.enemies.append(Enemy(
                x=random.randint(5, self.width - 5),
                y=-2,
                char='V',
                color=4,
                speed=0.2 + (self.level * 0.05),
                health=1 + self.level // 3,
                points=100 + (self.level * 10),
                shoot_chance=0.005 + (self.level * 0.002)
            ))

        # Spawn asteroids
        asteroid_chance = 0.015 + (self.level * 0.003)
        if random.random() < asteroid_chance:
            size = random.choices([1, 2, 3], weights=[0.5, 0.35, 0.15])[0]
            self.asteroids.append(Asteroid(
                x=random.randint(5, self.width - 5),
                y=-3,
                char='@',
                color=5,
                speed=0.15 + (self.level * 0.02) + (0.1 * (3 - size)),
                size=size,
                points=25 * size
            ))

        # Spawn power-ups (rare)
        if random.random() < 0.003:
            power_type = random.choice(["shield", "rapid_fire", "extra_life"])
            self.powerups.append(PowerUp(
                x=random.randint(10, self.width - 10),
                y=-1,
                char='?',
                color=6,
                power_type=power_type
            ))

        # Spawn stars
        if random.random() < 0.1:
            self.stars.append(Star(
                x=random.randint(0, self.width - 1),
                y=0,
                char=random.choice([".", "*", "+"]),
                speed=random.uniform(0.05, 0.15)
            ))

    def update(self):
        if self.state != GameState.PLAYING:
            return

        current_time = time.time()

        # Update stars
        for star in self.stars[:]:
            star.update()
            if star.y >= self.height:
                self.stars.remove(star)

        # Update bullets
        for bullet in self.bullets[:]:
            bullet.update()
            if bullet.y < 0:
                self.bullets.remove(bullet)

        # Update enemy bullets
        for bullet in self.enemy_bullets[:]:
            bullet.y += 0.5
            if bullet.y >= self.height:
                self.enemy_bullets.remove(bullet)

        # Update enemies
        for enemy in self.enemies[:]:
            enemy.update()
            if enemy.y >= self.height:
                self.enemies.remove(enemy)
            elif random.random() < enemy.shoot_chance:
                self.enemy_bullets.append(Bullet(
                    x=enemy.x,
                    y=enemy.y + 2,
                    char='v',
                    color=4
                ))

        # Update asteroids
        for asteroid in self.asteroids[:]:
            asteroid.update()
            if asteroid.y >= self.height:
                self.asteroids.remove(asteroid)

        # Update power-ups
        for powerup in self.powerups[:]:
            powerup.update()
            if powerup.y >= self.height:
                self.powerups.remove(powerup)

        # Update explosions
        for explosion in self.explosions[:]:
            if not explosion.update():
                self.explosions.remove(explosion)

        # Check collisions
        self.check_collisions()

        # Spawn new entities
        self.spawn_entities()

        # Level up based on score
        new_level = 1 + self.score // 1000
        if new_level > self.level:
            self.level = new_level

    def check_collisions(self):
        current_time = time.time()
        player_hitbox = (
            int(self.player.x) - 2,
            int(self.player.x) + 2,
            int(self.player.y),
            int(self.player.y) + 2
        )

        # Bullet vs Enemy
        for bullet in self.bullets[:]:
            bx, by = int(bullet.x), int(bullet.y)

            for enemy in self.enemies[:]:
                sprite = enemy.get_sprite()
                ex, ey = int(enemy.x), int(enemy.y)
                width = len(sprite[0]) if sprite else 3
                height = len(sprite)

                if (ex - width//2 <= bx <= ex + width//2 and
                    ey <= by <= ey + height):
                    enemy.health -= 1
                    if bullet in self.bullets:
                        self.bullets.remove(bullet)

                    if enemy.health <= 0:
                        self.score += enemy.points
                        self.enemies_destroyed += 1
                        self.explosions.append(Explosion(x=ex, y=ey))
                        if enemy in self.enemies:
                            self.enemies.remove(enemy)
                    break

            # Bullet vs Asteroid
            for asteroid in self.asteroids[:]:
                sprite = asteroid.get_sprite()
                ax, ay = int(asteroid.x), int(asteroid.y)
                width = len(sprite[0]) if sprite else 3
                height = len(sprite)

                if (ax - width//2 <= bx <= ax + width//2 and
                    ay <= by <= ay + height):
                    self.score += asteroid.points
                    self.explosions.append(Explosion(x=ax, y=ay))
                    if bullet in self.bullets:
                        self.bullets.remove(bullet)
                    if asteroid in self.asteroids:
                        self.asteroids.remove(asteroid)
                    break

        # Player vs Enemy/Asteroid/Enemy Bullet
        if current_time > self.player.invincible_until:
            # Check enemy collision
            for enemy in self.enemies[:]:
                sprite = enemy.get_sprite()
                ex, ey = int(enemy.x), int(enemy.y)
                width = len(sprite[0]) if sprite else 3
                height = len(sprite)

                if (player_hitbox[0] < ex + width//2 and
                    player_hitbox[1] > ex - width//2 and
                    player_hitbox[2] < ey + height and
                    player_hitbox[3] > ey):
                    self.player_hit()
                    self.enemies.remove(enemy)
                    self.explosions.append(Explosion(x=ex, y=ey))
                    break

            # Check asteroid collision
            for asteroid in self.asteroids[:]:
                sprite = asteroid.get_sprite()
                ax, ay = int(asteroid.x), int(asteroid.y)
                width = len(sprite[0]) if sprite else 3
                height = len(sprite)

                if (player_hitbox[0] < ax + width//2 and
                    player_hitbox[1] > ax - width//2 and
                    player_hitbox[2] < ay + height and
                    player_hitbox[3] > ay):
                    self.player_hit()
                    self.asteroids.remove(asteroid)
                    self.explosions.append(Explosion(x=ax, y=ay))
                    break

            # Check enemy bullet collision
            for bullet in self.enemy_bullets[:]:
                bx, by = int(bullet.x), int(bullet.y)
                if (player_hitbox[0] <= bx <= player_hitbox[1] and
                    player_hitbox[2] <= by <= player_hitbox[3]):
                    self.player_hit()
                    self.enemy_bullets.remove(bullet)
                    break

        # Player vs Power-up
        for powerup in self.powerups[:]:
            sprite = powerup.get_sprite()
            px, py = int(powerup.x), int(powerup.y)
            width = len(sprite[0]) if sprite else 3

            if (player_hitbox[0] < px + width//2 and
                player_hitbox[1] > px - width//2 and
                player_hitbox[2] < py + 1 and
                player_hitbox[3] > py):

                if powerup.power_type == "shield":
                    self.player.invincible_until = current_time + 5
                elif powerup.power_type == "rapid_fire":
                    self.rapid_fire_until = current_time + 8
                elif powerup.power_type == "extra_life":
                    self.player.lives = min(5, self.player.lives + 1)

                self.powerups.remove(powerup)
                self.score += 50

    def player_hit(self):
        self.player.lives -= 1
        self.player.invincible_until = time.time() + 2
        self.explosions.append(Explosion(x=int(self.player.x), y=int(self.player.y)))

        if self.player.lives <= 0:
            self.state = GameState.GAME_OVER

    def run(self):
        while True:
            if not self.handle_input():
                break

            self.update()

            if self.state == GameState.MENU:
                self.draw_menu()
            elif self.state == GameState.PLAYING:
                self.draw_game()
            elif self.state == GameState.PAUSED:
                self.draw_game()
                self.draw_paused()
            elif self.state == GameState.GAME_OVER:
                self.draw_game_over()

            self.stdscr.refresh()
            time.sleep(0.03)  # ~30 FPS


def main(stdscr):
    game = SpaceGame(stdscr)
    game.run()


if __name__ == "__main__":
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        pass
    print("\nThanks for playing Space Game!")
