"""Generate RidersOfBrohan/Media/arrow.tga - a 128x128 32-bit arrow pointing UP.

White fill (tinted in-game with SetVertexColor) and a dark outline, anti-aliased by
4x4 supersampling. Pure standard library.
Run:  python -I tools/make_arrow.py
"""
import os
import struct

SIZE = 128
SS = 4  # supersampling


def inside_arrow(x, y):
    """x, y in [0,1], y down. Arrow: triangle head + shaft."""
    # head: apex (0.5, 0.06), base corners (0.12, 0.52) and (0.88, 0.52)
    if 0.06 <= y <= 0.52:
        half = (y - 0.06) / (0.52 - 0.06) * 0.38
        if abs(x - 0.5) <= half:
            return True
    # notch-free shaft
    if 0.50 <= y <= 0.94 and abs(x - 0.5) <= 0.13:
        return True
    return False


def coverage(px, py, shrink):
    hits = 0
    for sy in range(SS):
        for sx in range(SS):
            x = (px + (sx + 0.5) / SS) / SIZE
            y = (py + (sy + 0.5) / SS) / SIZE
            # shrink toward the shape centre to build the inner fill
            cx, cy = 0.5, 0.52
            x2 = cx + (x - cx) / shrink
            y2 = cy + (y - cy) / shrink
            if inside_arrow(x2, y2):
                hits += 1
    return hits / (SS * SS)


def main():
    out = os.path.join(os.path.dirname(__file__), "..", "RidersOfBrohan", "Media", "arrow.tga")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    pixels = bytearray()
    for py in range(SIZE):
        for px in range(SIZE):
            outer = coverage(px, py, 1.0)
            inner = coverage(px, py, 0.86)
            # BGRA: fill white, outline near-black
            v = int(255 * inner + 25 * (1 - inner))
            a = int(255 * outer)
            pixels += bytes((v, v, v, a))
    # TGA header: uncompressed true-colour, 32bpp, top-left origin (descriptor 0x28)
    header = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, SIZE, SIZE, 32, 0x28)
    with open(out, "wb") as f:
        f.write(header + bytes(pixels))
    print("wrote", os.path.abspath(out))


if __name__ == "__main__":
    main()
