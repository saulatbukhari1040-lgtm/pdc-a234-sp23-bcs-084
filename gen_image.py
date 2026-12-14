"""Deterministic raw grayscale image generator (assignment Appendix B)."""
import random
import sys


def gen(roll, size=4096):
    rnd = random.Random(sum(ord(c) for c in roll))
    cx, cy = rnd.uniform(0.3, 0.7) * size, rnd.uniform(0.3, 0.7) * size
    pixels = bytearray(size * size)
    for y in range(size):
        for x in range(size):
            d = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
            v = int(127 + 127 * ((d % 97) / 97 - 0.5) * 2)
            pixels[y * size + x] = max(0, min(255, v))
    return pixels


if __name__ == "__main__":
    roll = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "image.raw"
    size = int(sys.argv[3]) if len(sys.argv) > 3 else 4096
    with open(out, "wb") as f:
        f.write(gen(roll, size))
    print(f"wrote {size}x{size} raw image to {out}")
