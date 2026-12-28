"""Génère les emojis PNG du projet avec la bibliothèque standard Python."""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

SIZE = 256
OUTPUT_SIZE = 128
NAVY = (12, 31, 54, 255)
BLUE = (42, 154, 224, 255)
PALE = (233, 246, 255, 255)
GREEN = (77, 201, 145, 255)
RED = (226, 76, 80, 255)


class Canvas:
    def __init__(self) -> None:
        self.pixels = bytearray(SIZE * SIZE * 4)

    def pixel(self, x: int, y: int, color: tuple[int, int, int, int]) -> None:
        if 0 <= x < SIZE and 0 <= y < SIZE:
            offset = (y * SIZE + x) * 4
            self.pixels[offset : offset + 4] = bytes(color)

    def circle(self, cx: float, cy: float, radius: float, color: tuple[int, int, int, int]) -> None:
        r = int(radius)
        for y in range(max(0, int(cy) - r), min(SIZE, int(cy) + r + 1)):
            for x in range(max(0, int(cx) - r), min(SIZE, int(cx) + r + 1)):
                if (x - cx) ** 2 + (y - cy) ** 2 <= radius**2:
                    self.pixel(x, y, color)

    def line(
        self,
        start: tuple[float, float],
        end: tuple[float, float],
        width: float,
        color: tuple[int, int, int, int],
    ) -> None:
        x1, y1 = start
        x2, y2 = end
        steps = max(1, int(math.hypot(x2 - x1, y2 - y1)))
        for step in range(steps + 1):
            ratio = step / steps
            self.circle(x1 + (x2 - x1) * ratio, y1 + (y2 - y1) * ratio, width / 2, color)

    def polygon(self, points: list[tuple[float, float]], color: tuple[int, int, int, int]) -> None:
        min_y = max(0, int(min(y for _, y in points)))
        max_y = min(SIZE - 1, int(max(y for _, y in points)))
        for y in range(min_y, max_y + 1):
            intersections: list[float] = []
            for index, (x1, y1) in enumerate(points):
                x2, y2 = points[(index + 1) % len(points)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    intersections.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            intersections.sort()
            for left, right in zip(intersections[::2], intersections[1::2]):
                for x in range(max(0, int(left)), min(SIZE, int(right) + 1)):
                    self.pixel(x, y, color)

    def downsample(self) -> bytes:
        result = bytearray()
        for y in range(OUTPUT_SIZE):
            for x in range(OUTPUT_SIZE):
                samples = [
                    self.pixels[((y * 2 + dy) * SIZE + x * 2 + dx) * 4 : ((y * 2 + dy) * SIZE + x * 2 + dx) * 4 + 4]
                    for dy in range(2)
                    for dx in range(2)
                ]
                result.extend(sum(sample[channel] for sample in samples) // 4 for channel in range(4))
        return bytes(result)


def shield(canvas: Canvas, color: tuple[int, int, int, int]) -> None:
    canvas.polygon([(128, 24), (204, 50), (193, 145), (128, 220), (63, 145), (52, 50)], color)


def foundation() -> Canvas:
    canvas = Canvas()
    canvas.circle(128, 128, 102, NAVY)
    canvas.circle(128, 128, 83, BLUE)
    canvas.circle(128, 128, 66, NAVY)
    for angle in range(0, 360, 45):
        radians = math.radians(angle)
        start = (128 + math.cos(radians) * 30, 128 + math.sin(radians) * 30)
        end = (128 + math.cos(radians) * 74, 128 + math.sin(radians) * 74)
        canvas.line(start, end, 12, PALE)
    canvas.circle(128, 128, 24, BLUE)
    canvas.circle(128, 128, 10, PALE)
    return canvas


def security() -> Canvas:
    canvas = Canvas()
    shield(canvas, NAVY)
    canvas.line((128, 48), (128, 173), 16, BLUE)
    canvas.line((85, 94), (171, 94), 16, BLUE)
    canvas.line((96, 149), (117, 169), 13, PALE)
    canvas.line((117, 169), (161, 119), 13, PALE)
    return canvas


def medical() -> Canvas:
    canvas = Canvas()
    shield(canvas, NAVY)
    canvas.polygon([(109, 62), (147, 62), (147, 108), (193, 108), (193, 146), (147, 146), (147, 192), (109, 192), (109, 146), (63, 146), (63, 108), (109, 108)], GREEN)
    return canvas


def scp_file() -> Canvas:
    canvas = Canvas()
    canvas.polygon([(57, 39), (145, 39), (199, 92), (199, 216), (57, 216)], NAVY)
    canvas.polygon([(145, 39), (145, 93), (199, 93)], BLUE)
    canvas.line((82, 124), (174, 124), 10, PALE)
    canvas.line((82, 153), (160, 153), 10, PALE)
    canvas.line((82, 182), (141, 182), 10, RED)
    return canvas


def write_png(path: Path, rgba: bytes) -> None:
    raw = b"".join(b"\x00" + rgba[row * OUTPUT_SIZE * 4 : (row + 1) * OUTPUT_SIZE * 4] for row in range(OUTPUT_SIZE))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">2I5B", OUTPUT_SIZE, OUTPUT_SIZE, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )
    path.write_bytes(png)


def main() -> None:
    output_dir = Path(__file__).resolve().parent
    for filename, draw in (
        ("foundation.png", foundation),
        ("security.png", security),
        ("medical.png", medical),
        ("scp_file.png", scp_file),
    ):
        write_png(output_dir / filename, draw().downsample())


if __name__ == "__main__":
    main()
