"""Original, silent artwork for the desktop pet's built-in demo."""

from math import pi, sin

from PIL import Image, ImageDraw


SIZE = (480, 640)
INK = "#251837"
CREAM = "#fff1cb"
PEACH = "#ef9c8b"
LAVENDER = "#a28ace"


def draw_ghost(draw, x, y, size, blink=False):
    def coords(points):
        return [(round(x + dx * size), round(y + dy * size)) for dx, dy in points]

    width = max(1, round(size * 0.055))
    tail = coords([(-0.82, 0.1), (-0.94, 0.92), (-0.49, 0.75), (-0.08, 0.98),
                   (0.30, 0.74), (0.66, 0.91), (0.80, 0.02)])
    draw.polygon(tail, fill=CREAM, outline=INK, width=width)
    draw.ellipse(coords([(-0.83, -0.82), (0.83, 0.68)]), fill=CREAM, outline=INK, width=width)
    for eye in (-0.28, 0.29):
        if blink:
            draw.line(coords([(eye - 0.07, -0.16), (eye + 0.07, -0.16)]), fill=INK, width=width)
        else:
            draw.ellipse(coords([(eye - 0.058, -0.26), (eye + 0.058, -0.08)]), fill=INK)
    for cheek in (-0.47, 0.47):
        draw.ellipse(coords([(cheek - 0.086, -0.02), (cheek + 0.086, 0.075)]), fill=PEACH)
    draw.arc(coords([(-0.12, -0.07), (0.12, 0.14)]), 14, 168, fill=INK, width=width)
    draw.polygon(coords([(-0.59, -0.63), (-0.32, -1.03), (-0.09, -0.64)]),
                 fill=LAVENDER, outline=INK, width=width)


def draw_door(peek=0):
    image = Image.new("RGBA", SIZE)
    draw = ImageDraw.Draw(image)
    if peek:
        draw_ghost(draw, 278 + 47 * peek, 298, 53)
    draw.rounded_rectangle((159, 190, 313, 433), radius=12, fill=INK)
    draw.rounded_rectangle((167, 198, 305, 425), radius=8, fill="#594368", outline=LAVENDER, width=4)
    for y in (213, 329):
        draw.rounded_rectangle((180, y, 292, y + 79), radius=9, fill="#674f7b", outline="#80658f", width=3)
    draw.ellipse((280, 303, 297, 321), fill="#ffc76f", outline=INK, width=3)
    draw.rounded_rectangle((262, 309, 292, 315), radius=3, fill=CREAM)
    return image


def demo_frames():
    """Return the same frame layout as a local import, with an original ghost."""
    door = draw_door()
    intro = [door] * 6 + [draw_door(min(1, index / 18)) for index in range(1, 36)]
    portraits = []
    for index in range(27):
        image = Image.new("RGBA", SIZE)
        draw = ImageDraw.Draw(image)
        bounce = 10 * sin(index * pi / 12)
        draw_ghost(draw, 223, 286 + bounce, 122, blink=index in (8, 9, 21))
        for x, y in ((72, 179), (373, 185), (359, 359)):
            radius = 9 + round(3 * sin(index * pi / 6 + x))
            draw.polygon([(x, y-radius), (x+radius//3, y-radius//3), (x+radius, y),
                          (x+radius//3, y+radius//3), (x, y+radius), (x-radius//3, y+radius//3),
                          (x-radius, y), (x-radius//3, y-radius//3)], fill="#ffc76f")
        portraits.append(image)
    return intro, portraits
