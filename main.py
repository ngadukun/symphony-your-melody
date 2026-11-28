#!/usr/bin/env python3
"""SYMPHONY - Your Melody, drawn as proper notation.

Derives the eight-note melody for a wallet address straight from the
public recipe published on symphony-opus.pages.dev/faq:

  * take the 20 raw bytes of the wallet address
  * keccak-256 them
  * the first 8 digest bytes pick notes from
    [C4, D4, E4, G4, A4, C5, D5, E5, G5, A5] by byte mod 10
  * the next 8 digest bytes set the rhythm:
    even byte -> 0.5 beat, odd byte -> 1 beat

Then renders those eight notes, large and legible, on a treble staff in
an orchestral deep-navy + gold presentation, 1024x1024 PNG.

Pure standard library only: the keccak-256 is implemented here from the
spec, and the PNG is encoded by hand (zlib + struct). No network, no
third-party packages, no external files.

Usage: python3 main.py   -> writes /output/entry.png
"""

import os
import struct
import zlib

# ---------------------------------------------------------------------------
# The wallet whose melody this is (Hibi's own wallet, as shown on the site).
# ---------------------------------------------------------------------------
WALLET_ADDRESS = "0x8ff7cac1527c61bdfa60e5fb2cb20cdf512afc28"

SCALE = ["C4", "D4", "E4", "G4", "A4", "C5", "D5", "E5", "G5", "A5"]

# Diatonic step of each note on a treble staff, counted from the bottom
# line (E4 = 0). One step is half a staff-line spacing.
NOTE_STEP = {
    "C4": -2, "D4": -1, "E4": 0, "F4": 1, "G4": 2,
    "A4": 3, "B4": 4, "C5": 5, "D5": 6, "E5": 7,
    "F5": 8, "G5": 9, "A5": 10,
}


# ---------------------------------------------------------------------------
# Keccak-256 (FIPS 202 padding with the 0x01 domain byte, i.e. the
# "original Keccak" used by Ethereum), implemented from the spec.
# ---------------------------------------------------------------------------
def _rol64(x, n):
    return ((x << n) | (x >> (64 - n))) & 0xFFFFFFFFFFFFFFFF


_RC = [
    0x0000000000000001, 0x0000000000008082, 0x800000000000808A,
    0x8000000080008000, 0x000000000000808B, 0x0000000080000001,
    0x8000000080008081, 0x8000000000008009, 0x000000000000008A,
    0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
    0x000000008000808B, 0x800000000000008B, 0x8000000000008089,
    0x8000000000008003, 0x8000000000008002, 0x8000000000000080,
    0x000000000000800A, 0x800000008000000A, 0x8000000080008081,
    0x8000000000008080, 0x0000000080000001, 0x8000000080008008,
]

# Rotation offsets r[x][y] for the rho step.
_RHO = [
    [0, 36, 3, 41, 18],
    [1, 44, 10, 45, 2],
    [62, 6, 43, 15, 61],
    [28, 55, 25, 21, 56],
    [27, 20, 39, 8, 14],
]


def _keccak_f1600(state):
    """One Keccak-f[1600] permutation over 25 uint64 lanes."""
    for rnd in range(24):
        # Theta
        c = [state[x] ^ state[x + 5] ^ state[x + 10] ^ state[x + 15] ^ state[x + 20]
             for x in range(5)]
        d = [c[(x + 4) % 5] ^ _rol64(c[(x + 1) % 5], 1) for x in range(5)]
        for x in range(5):
            for y in range(5):
                state[x + 5 * y] ^= d[x]
        # Rho and pi
        b = [0] * 25
        for x in range(5):
            for y in range(5):
                b[y + 5 * ((2 * x + 3 * y) % 5)] = _rol64(
                    state[x + 5 * y], _RHO[x][y])
        # Chi
        for x in range(5):
            for y in range(5):
                state[x + 5 * y] = (
                    b[x + 5 * y]
                    ^ ((~b[(x + 1) % 5 + 5 * y]) & b[(x + 2) % 5 + 5 * y])
                )
        # Iota
        state[0] ^= _RC[rnd]
    return state


def keccak256(data):
    """Return the 32-byte keccak-256 digest of data (bytes)."""
    rate = 136  # bytes (1088-bit rate for a 512-bit capacity)
    state = [0] * 25
    # Absorb full blocks.
    offset = 0
    while offset + rate <= len(data):
        block = data[offset:offset + rate]
        for i in range(rate // 8):
            lane = int.from_bytes(block[i * 8:(i + 1) * 8], "little")
            state[i] ^= lane
        _keccak_f1600(state)
        offset += rate
    # Final block with pad10*1 and the 0x01 domain-separation byte.
    tail = bytearray(data[offset:])
    tail.append(0x01)
    while len(tail) < rate:
        tail.append(0x00)
    tail[-1] |= 0x80
    for i in range(rate // 8):
        lane = int.from_bytes(bytes(tail[i * 8:(i + 1) * 8]), "little")
        state[i] ^= lane
    _keccak_f1600(state)
    # Squeeze 32 bytes.
    out = bytearray()
    for i in range(4):
        out += state[i].to_bytes(8, "little")
    return bytes(out)


def derive_melody(address):
    """Derive (notes, beats) from a 0x-prefixed hex wallet address."""
    raw = bytes.fromhex(address[2:] if address.startswith("0x") else address)
    digest = keccak256(raw)
    notes = [SCALE[b % 10] for b in digest[:8]]
    beats = [0.5 if b % 2 == 0 else 1.0 for b in digest[8:16]]
    return notes, beats, digest


# ---------------------------------------------------------------------------
# Tiny 5x7 pixel font (rows are 5-bit values, top row first).
# ---------------------------------------------------------------------------
_FONT = {
    "A": [0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11],
    "B": [0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E],
    "C": [0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E],
    "D": [0x1E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1E],
    "E": [0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F],
    "F": [0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10],
    "G": [0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0F],
    "H": [0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11],
    "I": [0x0E, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E],
    "J": [0x07, 0x02, 0x02, 0x02, 0x02, 0x12, 0x0C],
    "K": [0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11],
    "L": [0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F],
    "M": [0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11],
    "N": [0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11],
    "O": [0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E],
    "P": [0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10],
    "Q": [0x0E, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0D],
    "R": [0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11],
    "S": [0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E],
    "T": [0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04],
    "U": [0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E],
    "V": [0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04],
    "W": [0x11, 0x11, 0x11, 0x15, 0x15, 0x1B, 0x11],
    "X": [0x11, 0x11, 0x0A, 0x04, 0x0A, 0x11, 0x11],
    "Y": [0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04],
    "Z": [0x1F, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1F],
    "0": [0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E],
    "1": [0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E],
    "2": [0x0E, 0x11, 0x01, 0x06, 0x08, 0x10, 0x1F],
    "3": [0x1F, 0x02, 0x04, 0x02, 0x01, 0x11, 0x0E],
    "4": [0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02],
    "5": [0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E],
    "6": [0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E],
    "7": [0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08],
    "8": [0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E],
    "9": [0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C],
    " ": [0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00],
    ".": [0x00, 0x00, 0x00, 0x00, 0x00, 0x0C, 0x0C],
    ",": [0x00, 0x00, 0x00, 0x00, 0x0C, 0x04, 0x08],
    ":": [0x00, 0x0C, 0x0C, 0x00, 0x0C, 0x0C, 0x00],
    ";": [0x00, 0x0C, 0x0C, 0x00, 0x0C, 0x04, 0x08],
    "-": [0x00, 0x00, 0x00, 0x0E, 0x00, 0x00, 0x00],
    "=": [0x00, 0x00, 0x1F, 0x00, 0x1F, 0x00, 0x00],
    "/": [0x01, 0x02, 0x02, 0x04, 0x08, 0x08, 0x10],
    "(": [0x02, 0x04, 0x08, 0x08, 0x08, 0x04, 0x02],
    ")": [0x08, 0x04, 0x02, 0x02, 0x02, 0x04, 0x08],
    "'": [0x04, 0x04, 0x08, 0x00, 0x00, 0x00, 0x00],
    '"': [0x0A, 0x0A, 0x00, 0x00, 0x00, 0x00, 0x00],
    "!": [0x04, 0x04, 0x04, 0x04, 0x04, 0x00, 0x04],
    "?": [0x0E, 0x11, 0x01, 0x06, 0x04, 0x00, 0x04],
    "&": [0x0C, 0x12, 0x14, 0x08, 0x15, 0x12, 0x0D],
    "%": [0x19, 0x1A, 0x02, 0x04, 0x08, 0x0B, 0x13],
    "+": [0x00, 0x04, 0x04, 0x1F, 0x04, 0x04, 0x00],
}


# ---------------------------------------------------------------------------
# Raster canvas: plain RGB buffer with primitive drawing helpers.
# ---------------------------------------------------------------------------
class Canvas:
    def __init__(self, width, height):
        self.w = width
        self.h = height
        self.px = bytearray(width * height * 3)

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = color

    def blend(self, x, y, color, alpha):
        """Alpha-blend color over the pixel (alpha 0..1)."""
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            for c in range(3):
                self.px[i + c] = int(self.px[i + c] * (1 - alpha) + color[c] * alpha)

    def fill_rect(self, x0, y0, x1, y1, color):
        for y in range(max(0, y0), min(self.h, y1)):
            for x in range(max(0, x0), min(self.w, x1)):
                self.set(x, y, color)

    def hline(self, x0, x1, y, color, thick=1):
        for t in range(thick):
            self.fill_rect(x0, y + t - thick // 2, x1, y + t - thick // 2 + 1, color)

    def vline(self, x, y0, y1, color, thick=1):
        for t in range(thick):
            self.fill_rect(x + t - thick // 2, y0, x + t - thick // 2 + 1, y1, color)

    def line(self, x0, y0, x1, y1, color, thick=1):
        """Bresenham line with round-ish thick joints."""
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        x, y = x0, y0
        while True:
            for a in range(-(thick // 2), thick // 2 + 1):
                for b in range(-(thick // 2), thick // 2 + 1):
                    if a * a + b * b <= (thick // 2 + 1) ** 2:
                        self.set(x + a, y + b, color)
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def filled_ellipse(self, cx, cy, rx, ry, color, tilt_deg=0):
        """Filled ellipse, optionally rotated by tilt_deg (degrees)."""
        import math
        tilt = math.radians(tilt_deg)
        ct, st = math.cos(tilt), math.sin(tilt)
        for dy in range(-ry - 1, ry + 2):
            for dx in range(-rx - 1, rx + 2):
                # Rotate the sample point back into ellipse space.
                ex = dx * ct + dy * st
                ey = -dx * st + dy * ct
                if (ex * ex) / (rx * rx) + (ey * ey) / (ry * ry) <= 1.0:
                    self.set(cx + dx, cy + dy, color)

    def ellipse_outline(self, cx, cy, rx, ry, color, thick=2):
        import math
        steps = max(48, int(2 * math.pi * max(rx, ry)))
        prev = None
        for i in range(steps + 1):
            a = 2 * math.pi * i / steps
            x = int(cx + rx * math.cos(a))
            y = int(cy + ry * math.sin(a))
            if prev is not None:
                self.line(prev[0], prev[1], x, y, color, thick)
            prev = (x, y)

    def arc(self, cx, cy, rx, ry, a0, a1, color, thick=2):
        """Arc from angle a0 to a1 (radians), drawn as short segments."""
        import math
        steps = max(8, int(abs(a1 - a0) * max(rx, ry)))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            x = int(cx + rx * math.cos(a))
            y = int(cy + ry * math.sin(a))
            if prev is not None:
                self.line(prev[0], prev[1], x, y, color, thick)
            prev = (x, y)

    def rounded_rect(self, x0, y0, x1, y1, radius, outline, fill=None, thick=3):
        if fill is not None:
            for y in range(y0, y1):
                for x in range(x0, x1):
                    inside = True
                    if x < x0 + radius and y < y0 + radius:
                        inside = (x - (x0 + radius)) ** 2 + (y - (y0 + radius)) ** 2 <= radius * radius
                    elif x > x1 - radius and y < y0 + radius:
                        inside = (x - (x1 - radius)) ** 2 + (y - (y0 + radius)) ** 2 <= radius * radius
                    elif x < x0 + radius and y > y1 - radius:
                        inside = (x - (x0 + radius)) ** 2 + (y - (y1 - radius)) ** 2 <= radius * radius
                    elif x > x1 - radius and y > y1 - radius:
                        inside = (x - (x1 - radius)) ** 2 + (y - (y1 - radius)) ** 2 <= radius * radius
                    if inside:
                        self.set(x, y, fill)
        import math
        for cx, cy, a0, a1 in (
            (x0 + radius, y0 + radius, math.pi, 3 * math.pi / 2),
            (x1 - radius, y0 + radius, -math.pi / 2, 0),
            (x1 - radius, y1 - radius, 0, math.pi / 2),
            (x0 + radius, y1 - radius, math.pi / 2, math.pi),
        ):
            self.arc(cx, cy, radius, radius, a0, a1, outline, thick)
        self.hline(x0 + radius, x1 - radius, y0, outline, thick)
        self.hline(x0 + radius, x1 - radius, y1 - 1, outline, thick)
        self.vline(x0, y0 + radius, y1 - radius, outline, thick)
        self.vline(x1 - 1, y0 + radius, y1 - radius, outline, thick)


def text_width(text, scale):
    return len(text) * 6 * scale - scale


def draw_text(cv, x, y, text, scale, color, align="left"):
    """Draw text with the 5x7 font. x is the anchor per align; y is the top."""
    text = text.upper()
    if align == "center":
        x -= text_width(text, scale) // 2
    elif align == "right":
        x -= text_width(text, scale)
    cx = x
    for ch in text:
        glyph = _FONT.get(ch, _FONT[" "])
        for row in range(7):
            bits = glyph[row]
            for col in range(5):
                if bits & (1 << (4 - col)):
                    for sy in range(scale):
                        for sx in range(scale):
                            cv.set(cx + col * scale + sx, y + row * scale + sy, color)
        cx += 6 * scale
    return cx


# ---------------------------------------------------------------------------
# Palette (orchestral deep-navy + gold).
# ---------------------------------------------------------------------------
NAVY_TOP = (11, 19, 48)
NAVY_BOTTOM = (19, 31, 78)
PANEL_FILL = (13, 22, 56)
GOLD = (217, 164, 65)
GOLD_BRIGHT = (242, 193, 78)
GOLD_SOFT = (201, 162, 39)
CREAM = (245, 237, 214)
CREAM_DIM = (214, 203, 170)
NOTE_WHITE = (247, 243, 230)
STAFF_LINE = (201, 162, 39)


def render(notes, beats):
    W = H = 1024
    cv = Canvas(W, H)

    # Vertical navy gradient.
    for y in range(H):
        t = y / (H - 1)
        col = tuple(int(NAVY_TOP[c] + (NAVY_BOTTOM[c] - NAVY_TOP[c]) * t) for c in range(3))
        cv.fill_rect(0, y, W, y + 1, col)

    # Faint golden glow behind the staff.
    import math
    glow_cx, glow_cy = 512, 500
    for y in range(340, 660):
        for x in range(60, 964):
            d = math.hypot(x - glow_cx, (y - glow_cy) * 1.6)
            if d < 480:
                a = 0.10 * (1 - d / 480)
                cv.blend(x, y, (70, 90, 160), a)

    # Double gold frame.
    cv.rounded_rect(22, 22, 1002, 1002, 18, GOLD, thick=3)
    cv.rounded_rect(34, 34, 990, 990, 12, GOLD_SOFT, thick=1)

    # ---- Header -----------------------------------------------------------
    draw_text(cv, 512, 66, "SYMPHONY", 7, GOLD_BRIGHT, align="center")
    draw_text(cv, 512, 132, "YOUR MELODY", 3, CREAM, align="center")
    # Small gold diamonds flanking the subtitle.
    for dx in (-150, 150):
        cx = 512 + dx
        cv.filled_ellipse(cx, 143, 5, 5, GOLD, tilt_deg=0)
    cv.hline(212, 812, 176, GOLD_SOFT, 2)

    # Tempo note, centred under the header rule.
    draw_text(cv, 512, 196, "TEMPO  1 BEAT = 0.45 S", 2, GOLD_SOFT, align="center")

    # ---- Staff ------------------------------------------------------------
    staff_top = 430
    spacing = 30          # distance between staff lines
    half = spacing // 2   # one diatonic step
    staff_bottom = staff_top + 4 * spacing  # 550
    staff_x0, staff_x1 = 96, 968

    def note_y(note):
        return staff_bottom - NOTE_STEP[note] * half

    for i in range(5):
        y = staff_top + i * spacing
        cv.hline(staff_x0, staff_x1, y, STAFF_LINE, 2)

    # Treble clef: a stylised sweep + spiral around the G line (2nd line up).
    clef_x = 128
    g_line_y = staff_bottom - 2 * half  # G4 line
    # Main sweep: tall S-curve from above the staff to a tail below it.
    sweep = []
    for t in range(0, 61):
        f = t / 60.0
        x = clef_x + int(14 * math.sin(f * math.pi * 1.15) - 6 * f)
        y = int(staff_top - 58 + f * (staff_bottom - staff_top + 118))
        sweep.append((x, y))
    for a, b in zip(sweep, sweep[1:]):
        cv.line(a[0], a[1], b[0], b[1], GOLD_BRIGHT, 5)
    # Spiral around the G line.
    cv.ellipse_outline(clef_x + 2, g_line_y, 17, 24, GOLD_BRIGHT, 4)
    cv.arc(clef_x + 2, g_line_y, 9, 13, math.pi * 0.2, math.pi * 1.6, GOLD_BRIGHT, 3)
    # Tail curl below the staff.
    cv.arc(clef_x - 2, staff_bottom + 34, 16, 14, math.pi * 0.9, math.pi * 2.1, GOLD_BRIGHT, 4)
    # Top hook.
    cv.arc(clef_x + 4, staff_top - 40, 12, 12, math.pi * 0.9, math.pi * 2.2, GOLD_BRIGHT, 4)

    # ---- The eight notes --------------------------------------------------
    first_x = 250
    last_x = 930
    step_x = (last_x - first_x) // 7
    stem_len = 62
    beam_ys = []

    for i, (note, beat) in enumerate(zip(notes, beats)):
        x = first_x + i * step_x
        y = note_y(note)
        step = NOTE_STEP[note]
        stem_down = step >= 4  # on or above the middle line: stem down

        # Ledger lines for notes outside the staff.
        if step < 0:
            for ls in range(0, step - 1, -2):
                cv.hline(x - 22, x + 22, staff_bottom - ls * half, STAFF_LINE, 2)
        elif step > 8:
            for ls in range(10, step + 1, 2):
                cv.hline(x - 22, x + 22, staff_bottom - ls * half, STAFF_LINE, 2)

        # Notehead: filled, tilted ellipse.
        cv.filled_ellipse(x, y, 14, 10, NOTE_WHITE, tilt_deg=-18)

        # Stem.
        if stem_down:
            cv.vline(x - 13, y, y + stem_len, NOTE_WHITE, 4)
            if beat == 0.5:
                beam_ys.append(y + stem_len)
        else:
            cv.vline(x + 13, y - stem_len, y, NOTE_WHITE, 4)

        # Note name + beat value beneath the staff.
        draw_text(cv, x, 596, note, 3, CREAM, align="center")
        # Beat value alone beneath the name; the legend line below the
        # staff explains that 1 = quarter note and 0.5 = eighth note.
        beat_text = "1" if beat == 1.0 else "0.5"
        draw_text(cv, x, 632, beat_text, 2, GOLD_SOFT, align="center")

    # Beam the consecutive eighth notes (stems down, shared beam).
    eighth_idx = [i for i, b in enumerate(beats) if b == 0.5]
    if len(eighth_idx) >= 2:
        xs = [first_x + i * step_x - 13 for i in eighth_idx]
        beam_y = max(note_y(notes[i]) + stem_len for i in eighth_idx)
        cv.fill_rect(min(xs), beam_y - 5, max(xs) + 4, beam_y + 5, NOTE_WHITE)
        # Shorten the individual stems to the beam.
        for i in eighth_idx:
            x = first_x + i * step_x
            y = note_y(notes[i])
            cv.fill_rect(x - 15, y, x - 11, beam_y, NOTE_WHITE)

    # Beat legend under the note names.
    draw_text(cv, 512, 668, "QUARTER NOTE = 1 BEAT   -   EIGHTH NOTE = 0.5 BEAT",
              2, CREAM_DIM, align="center")

    # ---- Melody No. panel --------------------------------------------------
    # Hibi holds no Binance Agent ID and no Prelude Pass, so there is no
    # number to show: the panel carries the site's own unregistered wording.
    px0, py0, px1, py1 = 212, 716, 812, 836
    cv.rounded_rect(px0, py0, px1, py1, 14, GOLD, fill=PANEL_FILL, thick=3)
    draw_text(cv, 512, 734, "MELODY NO.", 3, GOLD_BRIGHT, align="center")
    draw_text(cv, 512, 772, "YOUR MELODY NUMBER IS ASSIGNED", 2, CREAM, align="center")
    draw_text(cv, 512, 794, "WHEN YOU REGISTER FOR PRELUDE.", 2, CREAM, align="center")

    # ---- Footer ------------------------------------------------------------
    short_wallet = "0x8ff7...Cf28"
    draw_text(cv, 512, 884, "WALLET  " + short_wallet, 2, CREAM, align="center")
    draw_text(cv, 512, 916, "MELODY DERIVED PUBLICLY FROM THE WALLET ADDRESS",
              2, GOLD_SOFT, align="center")
    draw_text(cv, 512, 940, "KECCAK-256 RECIPE  -  SYMPHONY-OPUS.PAGES.DEV/FAQ",
              2, GOLD_SOFT, align="center")

    return cv


def _png_chunk(kind, data):
    chunk = struct.pack(">I", len(data)) + kind + data
    chunk += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return chunk


def write_png(cv, path):
    raw = bytearray()
    for y in range(cv.h):
        raw.append(0)  # filter: none
        raw += cv.px[y * cv.w * 3:(y + 1) * cv.w * 3]
    png = bytearray(b"\x89PNG\r\n\x1a\n")
    png += _png_chunk(b"IHDR", struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0))
    png += _png_chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += _png_chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    notes, beats, digest = derive_melody(WALLET_ADDRESS)
    print("wallet:  " + WALLET_ADDRESS)
    print("keccak:  " + digest.hex())
    print("notes:   " + " ".join(notes))
    print("beats:   " + " ".join("1" if b == 1.0 else "0.5" for b in beats))
    print("total:   " + str(sum(beats)) + " beats")
    cv = render(notes, beats)
    os.makedirs("/output", exist_ok=True)
    size = write_png(cv, "/output/entry.png")
    print("wrote /output/entry.png (%dx%d, %d bytes)" % (cv.w, cv.h, size))


if __name__ == "__main__":
    main()
