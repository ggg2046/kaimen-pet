"""A small Windows desktop pet made from the supplied video frames."""

import ctypes
import json
import math
import random
import sys
import tkinter as tk
from pathlib import Path

from PIL import Image, ImageDraw, ImageTk
from demo import demo_frames


ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
SETTINGS = (Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else ROOT) / "settings.json"
FRAME_MS = 125
KEY_COLOR = "#ff00ff"
CHARACTER_SCALE = 2.0
DOOR_ZOOM = 1.25
BASE_SIZE = (240, 320)
DOOR_CROP = (68, 84, 205, 227)
HANDLE = (145, 155)
CHARACTER_HAND = (110, 150)
RETREAT_SCALES = (0.96, 0.90, 0.81, 0.70, 0.58, 0.46, 0.34, 0.23, 0.13, 0.06)
RETREAT_DOOR_FRAMES = (38, 32, 24, 18, 15, 12, 9, 6, 0)
KNOCK_RADII = (9, 17, 21, 19, 14, 8)
SOUND_ALIAS = "kaimen_video"


class VideoAudio:
    def __init__(self, path):
        self.available = False
        self.send = ctypes.WinDLL("winmm").mciSendStringW
        self.send.argtypes = (ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p)
        self.send.restype = ctypes.c_uint
        if path.is_file() and self.command(f'open "{path}" type waveaudio alias {SOUND_ALIAS}') is not None:
            self.available = self.command(f"set {SOUND_ALIAS} time format milliseconds") is not None
            if not self.available:
                self.command(f"close {SOUND_ALIAS}")

    def command(self, command):
        result = ctypes.create_unicode_buffer(128)
        if self.send(command, result, len(result), None) == 0:
            return result.value
        return None

    def transport(self, action):
        verb, _, options = action.partition(" ")
        return self.available and self.command(f"{verb} {SOUND_ALIAS} {options}".rstrip()) is not None

    def position(self):
        position = self.command(f"status {SOUND_ALIAS} position")
        return int(position) if position and position.isdecimal() else None


def panel_bounds(image):
    scale = image.width // BASE_SIZE[0]
    def is_panel(pixel):
        r, g, b, _ = pixel
        return min(r, g, b) > 67 and max(r, g, b) - min(r, g, b) < 57

    columns = [x for x in range(65 * scale, 170 * scale) if is_panel(image.getpixel((x, 120 * scale)))]
    rows = [y for y in range(75 * scale, 235 * scale) if is_panel(image.getpixel((100 * scale, y)))]
    return columns[0], rows[0], columns[-1], rows[-1]


def stabilize_door(image, closed_image, fixed_bounds):
    left, top, right, bottom = panel_bounds(image)
    fixed_left, fixed_top, fixed_right, fixed_bottom = fixed_bounds
    sx = (right - left) / (fixed_right - fixed_left)
    sy = (bottom - top) / (fixed_bottom - fixed_top)
    result = image.transform(
        image.size, Image.Transform.AFFINE,
        (sx, 0, left - sx * fixed_left, 0, sy, top - sy * fixed_top),
        resample=Image.Resampling.BICUBIC,
    )
    # Keep the panel and lock plate identical to the closed frame.
    panel = (fixed_left - 1, fixed_top - 1, fixed_right + 2, fixed_bottom + 2)
    result.paste(closed_image.crop(panel), panel[:2])
    return result


class Pet:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("开门桌宠")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=KEY_COLOR)
        if sys.platform == "win32":
            self.root.wm_attributes("-transparentcolor", KEY_COLOR)

        picture_dir = ASSETS / "hd" if (ASSETS / "hd" / ".ready").is_file() else ASSETS
        sound = picture_dir / "source-audio.wav"
        if not sound.is_file():
            sound = ASSETS / "source-audio.wav"
        self.audio_active = False
        door_paths = sorted(picture_dir.glob("door_*.png"))[:41]
        portrait_paths = sorted(picture_dir.glob("frame_*.png"))
        self.audio = None
        if door_paths and portrait_paths:
            if sys.platform == "win32":
                self.audio = VideoAudio(sound)
            self.intro_count = len(door_paths)
            self.original = [Image.open(path).convert("RGBA") for path in door_paths + portrait_paths]
            closed = self.original[0]
            bounds = panel_bounds(closed)
            self.door_bounds = tuple(edge * BASE_SIZE[0] / closed.width for edge in bounds)
            for frame in range(1, self.intro_count):
                self.original[frame] = stabilize_door(self.original[frame], closed, bounds)
        else:
            intro, portraits = demo_frames()
            self.intro_count = len(intro)
            self.original = intro + portraits
            self.door_bounds = (80, 95, 156, 216)
        self.scale = 1.0
        self.frame_index = 0
        self.retreat_step = 0
        self.door_state = "closed" if self.intro_count else "playing"
        self.playing = True
        self.walking = False
        self.direction = 1
        self.drag_start = None
        self.pending_knock = None
        self.knock_job = None
        self.knock_step = 0
        self.knock_point = (0, 0)
        self.load_settings()
        self.resize_frames()

        self.label = tk.Label(self.root, bg=KEY_COLOR, borderwidth=0)
        self.show_frame()
        self.label.bind("<ButtonPress-1>", self.begin_drag)
        self.label.bind("<B1-Motion>", self.drag)
        self.label.bind("<ButtonRelease-1>", self.end_drag)
        self.label.bind("<Button-3>", self.show_menu)

        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label="回到门前", command=self.reset_door)
        self.menu.add_command(label="暂停 / 播放", command=self.toggle_play)
        self.menu.add_command(label="沿屏幕移动 / 停止", command=self.toggle_walk)
        self.menu.add_command(label="缩小", command=lambda: self.change_scale(-0.2))
        self.menu.add_command(label="放大", command=lambda: self.change_scale(0.2))
        self.menu.add_separator()
        self.menu.add_command(label="退出", command=self.close)

        x = self.root.winfo_screenwidth() - self.width - 40
        y = self.root.winfo_screenheight() - self.height - 70
        self.x = max(0, int(self.settings.get("x", x)))
        self.y = max(0, int(self.settings.get("y", y)))
        self.move()
        self.root.after(FRAME_MS, self.tick)

    def load_settings(self):
        try:
            self.settings = json.loads(SETTINGS.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            self.settings = {}
        self.scale = max(0.4, min(1.6, float(self.settings.get("scale", 1.0))))

    def resize_frames(self):
        base_width, base_height = BASE_SIZE
        self.character_scale = min(self.scale * CHARACTER_SCALE, self.root.winfo_screenwidth() / base_width,
                                   (self.root.winfo_screenheight() - 48) / base_height)
        self.door_scale = self.character_scale * DOOR_ZOOM
        self.width = round(base_width * self.character_scale)
        self.height = round(base_height * self.character_scale)
        if hasattr(self, "label"):
            self.show_frame()
            self.move()

    def show_frame(self):
        image = self.original[self.frame_index]
        x = y = 0
        size = self.width, self.height
        if self.frame_index < self.intro_count:
            image, (x, y) = self.door_backdrop(image)
            size = image.size
        elif self.door_state == "retreating":
            scale = RETREAT_SCALES[self.retreat_step]
            x = round(CHARACTER_HAND[0] * self.character_scale * (1 - scale))
            y = round(CHARACTER_HAND[1] * self.character_scale * (1 - scale))
            size = round(self.width * scale), round(self.height * scale)
        if image.size != size:
            image = image.resize(size, Image.Resampling.LANCZOS)
        if self.door_state == "retreating" and self.frame_index >= self.intro_count:
            backdrop = Image.new("RGBA", (self.width, self.height))
            door, door_position = self.door_backdrop(self.original[0])
            backdrop.alpha_composite(door, door_position)
            backdrop.alpha_composite(image, (x, y))
            image = backdrop
            x = y = 0
        if self.door_state == "knocking":
            padding = round(23 * self.door_scale)
            effect = Image.new("RGBA", (image.width + 2 * padding, image.height + 2 * padding))
            effect.paste(image, (padding, padding))
            self.draw_knock(effect, padding)
            image = effect
            x -= padding
            y -= padding
        self.photo = ImageTk.PhotoImage(image)
        self.label.configure(image=self.photo)
        self.label.place(x=x, y=y)

    def door_backdrop(self, door):
        left, top, right, bottom = DOOR_CROP
        source_scale = door.width // BASE_SIZE[0]
        door = door.crop(tuple(edge * source_scale for edge in DOOR_CROP))
        size = round((right - left) * self.door_scale), round((bottom - top) * self.door_scale)
        x = round(CHARACTER_HAND[0] * self.character_scale - (HANDLE[0] - left) * self.door_scale)
        y = round(CHARACTER_HAND[1] * self.character_scale - (HANDLE[1] - top) * self.door_scale)
        return door.resize(size, Image.Resampling.LANCZOS), (x, y)

    def draw_knock(self, image, padding):
        draw = ImageDraw.Draw(image)
        scale = self.door_scale
        crop_x, crop_y = (edge - padding / scale for edge in DOOR_CROP[:2])
        x, y = ((self.knock_point[0] - crop_x) * scale, (self.knock_point[1] - crop_y) * scale)
        step = min(self.knock_step, len(KNOCK_RADII) - 1)
        if step < 4:
            left, top, right, bottom = self.door_bounds
            color = ("#ffd77e", "#fff4cb", "#ffca81", "#a46d58")[step]
            draw.rectangle(((left - crop_x) * scale, (top - crop_y) * scale,
                            (right - crop_x) * scale, (bottom - crop_y) * scale),
                           outline=color, width=max(1, round((4 - step) * scale / 2)))
        radius = KNOCK_RADII[step] * scale
        points = []
        for index in range(16):
            angle = index * math.pi / 8
            distance = radius * (1 if index % 2 == 0 else 0.55)
            points.append((round(x + math.cos(angle) * distance), round(y + math.sin(angle) * distance)))
        draw.polygon(points, fill="#ffcf67", outline="#fff5dd", width=max(1, round(scale)))
        draw.ellipse((x - radius * 0.17, y - radius * 0.17, x + radius * 0.17, y + radius * 0.17), fill="#fff5dd")

    def move(self):
        self.x = max(0, min(self.x, self.root.winfo_screenwidth() - self.width))
        self.y = max(0, min(self.y, self.root.winfo_screenheight() - self.height))
        self.root.geometry(f"{self.width}x{self.height}+{self.x}+{self.y}")

    def tick(self):
        if self.playing and self.door_state == "playing":
            self.advance_frame()
        elif self.playing and self.door_state == "retreating":
            self.advance_retreat()
        if self.walking and self.drag_start is None and self.door_state != "knocking":
            self.x += self.direction * 2
            screen_width = self.root.winfo_screenwidth()
            if self.x <= 0 or self.x + self.width >= screen_width:
                self.direction *= -1
                self.x = max(0, min(self.x, screen_width - self.width))
            self.move()
        self.root.after(75 if self.door_state == "retreating" else FRAME_MS, self.tick)

    def advance_frame(self):
        next_frame = self.frame_index + 1
        if self.audio_active:
            position = self.audio.position()
            if position is None:
                self.audio.transport("stop")
                self.audio_active = False
            elif self.audio.command(f"status {SOUND_ALIAS} mode") == "stopped":
                self.start_retreat()
                return
            else:
                next_frame = max(self.frame_index, position // FRAME_MS)
                next_frame = min(next_frame, len(self.original) - 1)
        if next_frame >= len(self.original):
            self.start_retreat()
        elif next_frame != self.frame_index:
            self.frame_index = next_frame
            self.show_frame()

    def start_retreat(self):
        if not self.intro_count or len(self.original) <= self.intro_count:
            self.reset_door()
            return
        if self.audio_active:
            self.audio.transport("stop")
            self.audio_active = False
        self.door_state = "retreating"
        self.retreat_step = 0
        self.frame_index = len(self.original) - 1
        self.show_frame()

    def advance_retreat(self):
        self.retreat_step += 1
        door_step = self.retreat_step - len(RETREAT_SCALES)
        if door_step >= 0:
            self.frame_index = min(RETREAT_DOOR_FRAMES[door_step], self.intro_count - 1)
            if self.frame_index == 0:
                self.reset_door()
                return
        self.show_frame()

    def begin_drag(self, event):
        self.pending_knock = self.door_point(event) if self.door_state == "closed" else None
        self.drag_start = (event.x_root - self.x, event.y_root - self.y)

    def door_point(self, event):
        x = event.x / self.door_scale + DOOR_CROP[0]
        y = event.y / self.door_scale + DOOR_CROP[1]
        left, top, right, bottom = self.door_bounds
        return (x, y) if left <= x <= right and top <= y <= bottom else None

    def advance_knock(self):
        self.knock_job = None
        if self.knock_step == len(KNOCK_RADII):
            self.door_state = "playing"
            self.playing = True
            self.audio_active = bool(self.audio and self.audio.transport("play from 0"))
            self.show_frame()
            return
        self.show_frame()
        self.knock_step += 1
        self.knock_job = self.root.after(55, self.advance_knock)

    def reset_door(self):
        if self.knock_job is not None:
            self.root.after_cancel(self.knock_job)
            self.knock_job = None
        if self.audio_active:
            self.audio.transport("stop")
            self.audio_active = False
        self.door_state = "closed" if self.intro_count else "playing"
        self.frame_index = 0
        self.show_frame()

    def drag(self, event):
        if self.drag_start:
            x = event.x_root - self.drag_start[0]
            y = event.y_root - self.drag_start[1]
            if self.pending_knock is not None and max(abs(x - self.x), abs(y - self.y)) < 5:
                return
            self.pending_knock = None
            self.x, self.y = x, y
            self.move()

    def end_drag(self, event):
        self.drag_start = None
        if self.pending_knock is not None and self.door_state == "closed" and self.door_point(event) is not None:
            self.door_state = "knocking"
            self.knock_step = 0
            self.knock_point = self.pending_knock
            self.advance_knock()
        self.pending_knock = None

    def show_menu(self, event):
        self.menu.tk_popup(event.x_root, event.y_root)
        self.menu.grab_release()

    def toggle_play(self):
        if self.audio_active:
            self.audio.transport("pause" if self.playing else "resume")
        self.playing = not self.playing

    def toggle_walk(self):
        self.walking = not self.walking
        self.direction = random.choice((-1, 1))

    def change_scale(self, delta):
        self.scale = max(0.4, min(1.6, round(self.scale + delta, 1)))
        self.resize_frames()

    def close(self):
        if self.audio:
            self.audio.transport("close")
        SETTINGS.write_text(json.dumps({"x": self.x, "y": self.y, "scale": self.scale}, ensure_ascii=False), encoding="utf-8")
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    if sys.platform == "win32":
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
        kernel.CreateMutexW.restype = wintypes.HANDLE
        mutex = kernel.CreateMutexW(None, False, r"Local\KaimentPet.SingleInstance")
        error = ctypes.get_last_error()
        if not mutex:
            raise ctypes.WinError(error)
        if error == 183:
            sys.exit(0)
    Pet().run()
