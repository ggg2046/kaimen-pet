"""Remove the video's connected black backdrop from extracted PNG frames."""

from collections import deque
from pathlib import Path
import sys

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
asset_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "assets"
for path in sorted(asset_dir.glob("frame_*.png")):
    image = Image.open(path).convert("RGB")
    width, height = image.size
    pixels = image.load()
    visited = bytearray(width * height)
    queue = deque()

    def add(x, y):
        index = y * width + x
        if visited[index]:
            return
        r, g, b = pixels[x, y]
        if max(r, g, b) > 35:
            return
        visited[index] = 1
        queue.append((x, y))

    for x in range(width):
        add(x, 0)
        add(x, height - 1)
    for y in range(height):
        add(0, y)
        add(width - 1, y)
    while queue:
        x, y = queue.popleft()
        if x:
            add(x - 1, y)
        if x + 1 < width:
            add(x + 1, y)
        if y:
            add(x, y - 1)
        if y + 1 < height:
            add(x, y + 1)
    result = image.convert("RGBA")
    output = result.load()
    for y in range(height):
        for x in range(width):
            if visited[y * width + x]:
                output[x, y] = (0, 0, 0, 0)
    result.save(path, optimize=True)

print("Processed video frames.")
