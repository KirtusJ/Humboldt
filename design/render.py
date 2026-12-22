#!/usr/bin/env python3
"""Draws the Humboldt emblem and wordmarks. The colours of the plates, the two grounds, the lettering
size and the layout follow design/relief in the Emperor repository, so that the three marks sit together.

usage: pip install cairocffi numpy pillow fonttools, then render.py LibreBodoni-Regular.ttf"""
import re, sys
import cairocffi as cairo, numpy as np
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
from PIL import Image

N, S = 512, 4  # size, and samples across a pixel
# Each paint gives the cool and warm corners of one enamel field.
INK = {
    'line': ((0x14, 0x37, 0x54), (0x08, 0x15, 0x28)), 'ice': ((0xd6, 0xf4, 0xf5), (0x93, 0xca, 0xcc)),
    'white': ((0xff, 0xfe, 0xfa), (0xf5, 0xf9, 0xf5)), 'cape': ((0x50, 0x3a, 0x3c), (0x1d, 0x10, 0x18)),
    'sheen': ((0x8a, 0x64, 0x58), (0x46, 0x2c, 0x2e)), 'face': ((0x50, 0x3a, 0x3c), (0x1d, 0x10, 0x18)),
    'pink': ((0xff, 0xb4, 0xb8), (0xf0, 0x5f, 0x7e)), 'rose': ((0xf2, 0x72, 0x88), (0xc2, 0x36, 0x5c)),
    'bill': ((0x4a, 0x56, 0x66), (0x12, 0x1a, 0x2a)), 'horn': ((0xe4, 0xee, 0xee), (0x9f, 0xb4, 0xba)),
    'pupil': ((0x06, 0x17, 0x26), (0x03, 0x0a, 0x20)),
}
# Contours in a square of 1000 units: M, L and C as in SVG. Later plates cover earlier ones.
BIRD = [
    ('ice', 'M 70 764 C 96 604 170 492 246 398 C 206 196 344 38 534 38 C 652 38 744 92 784 180 C 862 180 942 210 976 280 C 990 316 978 348 944 364 C 886 378 830 396 776 420 C 754 440 750 462 760 490 C 824 562 892 652 894 780 C 814 884 676 962 520 990 C 338 968 170 888 70 764 Z'),
    ('line', 'M 94 760 C 118 610 192 498 270 402 C 228 206 356 60 534 60 C 646 60 734 112 770 202 C 852 200 926 226 954 284 C 964 312 956 334 932 344 C 872 358 814 376 760 402 C 728 430 724 464 740 498 C 802 570 868 658 872 772 C 796 868 664 940 520 968 C 350 948 190 872 94 760 Z'),
    # The cape runs from the brow over the crown and down the back.
    ('cape', 'M 122 754 C 146 618 220 508 300 412 C 250 226 370 86 534 86 C 628 86 700 128 736 192 C 600 128 388 164 388 330 C 392 420 446 466 428 540 C 392 648 282 702 262 852 C 206 826 160 794 122 754 Z'),
    ('sheen', 'M 300 412 C 250 226 370 86 534 86 C 610 86 672 114 710 158 C 540 108 372 176 346 330 C 342 372 326 396 300 412 Z'),
    # White: the band around the face, the throat and the chest are one plate.
    ('white', 'M 740 212 C 610 146 416 182 416 334 C 418 420 470 464 454 546 C 420 660 306 714 288 864 C 356 900 438 926 520 938 C 646 914 768 852 842 764 C 836 668 776 586 712 512 C 698 478 698 444 716 412 L 620 408 C 530 394 474 338 480 278 C 492 196 628 172 730 226 Z'),
    ('ice', 'M 842 764 C 768 852 646 914 520 938 C 640 850 742 744 784 604 C 818 652 838 706 842 764 Z'),
    # The band across the chest, drawn as an isotherm.
    ('cape', 'M 452 560 C 520 520 590 600 664 566 C 690 552 708 538 722 526 C 736 542 746 556 758 572 C 734 598 706 618 670 630 C 588 654 520 576 468 624 C 408 680 374 772 366 896 C 350 890 334 884 318 878 C 328 742 374 634 452 560 Z'),
    ('face', 'M 734 232 C 632 182 506 206 496 284 C 490 344 552 384 630 392 C 676 396 716 392 748 380 C 720 336 712 282 734 232 Z'),
    ('pink', 'M 762 222 C 716 214 688 232 684 262 C 680 288 700 298 696 322 C 692 340 672 346 660 358 C 688 384 732 388 774 372 C 780 318 778 270 762 222 Z'),
    ('rose', 'M 660 358 C 688 384 732 388 774 372 C 776 356 778 340 777 326 C 744 354 700 366 660 358 Z'),
    ('bill', 'M 766 226 C 844 222 908 244 932 288 C 940 308 936 320 922 326 C 868 338 820 352 776 368 C 784 318 782 270 766 226 Z'),
    ('horn', 'M 862 236 C 878 240 892 246 904 254 C 912 280 912 306 904 330 C 890 333 876 336 862 340 C 874 306 874 270 862 236 Z'),
    ('line', 'M 778 300 C 830 290 884 292 936 306 C 936 312 933 318 928 322 C 880 306 830 306 779 316 Z'),
]
DOTS = [('pink', 612, 282, 40), ('pupil', 614, 282, 29), ('white', 624, 272, 10),
        ('cape', 566, 706, 13), ('cape', 648, 696, 12), ('cape', 610, 772, 12), ('cape', 700, 752, 11), ('cape', 524, 806, 12)]


def trace(c, path):
    t = re.findall(r'[MLCZ]|-?\d+', path); i = 0
    while i < len(t):
        k = t[i]; i += 1
        n = {'M': 2, 'L': 2, 'C': 6, 'Z': 0}[k]
        while True:
            p = [int(v) for v in t[i:i + n]]; i += n
            {'M': c.move_to, 'L': c.line_to, 'C': c.curve_to, 'Z': c.close_path}[k](*p)
            if i >= len(t) or t[i].isalpha(): break


def plates():
    """The number of the plate seen by every sample. Not antialiased: samples are averaged later."""
    s = cairo.ImageSurface(cairo.FORMAT_A8, N * S, N * S); c = cairo.Context(s); c.set_antialias(cairo.ANTIALIAS_NONE)
    c.scale(N * S / 1000); c.set_operator(cairo.OPERATOR_SOURCE); names = [None]
    for k, *g in BIRD + DOTS:
        names.append(k); c.set_source_rgba(0, 0, 0, (len(names) - 1) / 255)
        trace(c, g[0]) if len(g) == 1 else c.arc(*g, 0, 7)
        c.fill()
    s.flush(); return np.frombuffer(s.get_data(), np.uint8).reshape(N * S, s.get_stride())[:, :N * S].copy(), names


def emblem():
    ids, names = plates(); mid = ids[S // 2::S, S // 2::S]
    # Distance to the edge of each plate, in thirds of a pixel, up to 16 pixels.
    same = np.ones((N, N), bool)
    for a, d in ((0, 1), (0, -1), (1, 1), (1, -1)): same &= np.roll(mid, d, a) == mid
    big = 10 ** 6; dist = np.where(same & (mid > 0), big, 0)
    for _ in range(26):
        for dy, dx, w in ((0, 1, 3), (0, -1, 3), (1, 0, 3), (-1, 0, 3), (1, 1, 4), (1, -1, 4), (-1, 1, 4), (-1, -1, 4)):
            dist = np.minimum(dist, np.roll(dist, (dy, dx), (0, 1)) + w)
    d = np.minimum(dist, 48).astype(float); h = np.where(mid > 0, d * (96 - d) / 2304 * 3.4, 0)
    # Light from above left, compared with a flat plate, then smoothed inside each plate.
    gy, gx = np.gradient(h); light = (.72 + gx * .42 + gy * .55) / np.sqrt(gx * gx + gy * gy + 1) / .72
    k = np.array([1, 6, 15, 20, 15, 6, 1]); num = np.zeros((N, N)); den = np.zeros((N, N))
    for v in range(-3, 4):
        for u in range(-3, 4):
            m = (np.roll(mid, (v, u), (0, 1)) == mid) * (k[v + 3] * k[u + 3]); num += m * np.roll(light, (v, u), (0, 1)); den += m
    light = num / den
    y, x = np.mgrid[0:N, 0:N]; ramp = np.minimum((2 * y + x) / 6 / 256, 1)[..., None]
    colour = np.zeros((len(names), N, N, 3))
    for i, name in enumerate(names):
        if name:
            a, b = (np.array(c, float) for c in INK[name]); base = a * (1 - ramp) + b * ramp
            q = 1 + (light - 1)[..., None] * (.30 if name in ('line', 'pupil') else .58)
            colour[i] = np.clip(base * q + np.maximum(q - 1.012, 0) * (255 - base) * .62, 0, 255)
    out = np.zeros((N, N, 4)); block = ids.reshape(N, S, N, S).transpose(0, 2, 1, 3).reshape(N, N, S * S)
    for j in range(S * S):
        i = block[..., j]; on = i > 0
        out[..., :3] += np.where(on[..., None], colour[i, y, x], 0); out[..., 3] += on
    n = np.maximum(out[..., 3:], 1); return np.concatenate([out[..., :3] / n, out[..., 3:] / S / S * 255], 2).round().astype(np.uint8)


def wordmark(logo, font, dark, name='Humboldt'):
    W, H, em, side, gap = 1440, 360, 211, 304, 48
    f = TTFont(font); g = f.getGlyphSet(); cmap = f.getBestCmap(); u = f['head'].unitsPerEm
    glyphs = [g[cmap[ord(c)]] for c in name]; width = sum(q.width - 6 * u / 1000 for q in glyphs) * em / u
    y, x = np.mgrid[0:H, 0:W]; r = ((3 * x + 2 * y) / (3 * W + 2 * H))[..., None]
    (a, b), ink = (((0x14, 0x2f, 0x45), (0x08, 0x17, 0x26)), (0xf8, 0xf6, 0xef)) if dark else (((0xf2, 0xf5, 0xf4), (0xff, 0xfc, 0xf5)), (0x10, 0x24, 0x37))
    im = np.array(a) * (1 - r) + np.array(b) * r
    s = cairo.ImageSurface(cairo.FORMAT_A8, W * S, H * S); c = cairo.Context(s); c.scale(S); left = (W - side - gap - width) / 2; at = left + side + gap
    for q in glyphs:
        pen = DecomposingRecordingPen(g); q.draw(pen); c.save(); c.translate(at, 239); c.scale(em / u, -em / u); now = (0, 0)
        for op, p in pen.value:
            if op == 'moveTo': c.move_to(*p[0]); now = p[0]
            elif op == 'lineTo': c.line_to(*p[0]); now = p[0]
            elif op == 'curveTo': c.curve_to(*p[0], *p[1], *p[2]); now = p[2]
            elif op == 'qCurveTo':
                p = list(p)
                for i in range(len(p) - 1):
                    e = p[-1] if i == len(p) - 2 else ((p[i][0] + p[i + 1][0]) / 2, (p[i][1] + p[i + 1][1]) / 2); m = p[i]
                    c.curve_to(now[0] + 2 / 3 * (m[0] - now[0]), now[1] + 2 / 3 * (m[1] - now[1]), e[0] + 2 / 3 * (m[0] - e[0]), e[1] + 2 / 3 * (m[1] - e[1]), *e); now = e
            else: c.close_path()
        c.restore(); c.fill(); at += (q.width - 6 * u / 1000) * em / u
    s.flush(); m = np.frombuffer(s.get_data(), np.uint8).reshape(H * S, -1)[:, :W * S].reshape(H, S, W, S).mean((1, 3))[..., None] / 255
    im = im * (1 - m) + np.array(ink) * m
    p = np.array(Image.fromarray(logo, 'RGBA').convert('RGBa').resize((side, side), Image.LANCZOS)).astype(float); l = round(left)
    part = im[28:28 + side, l:l + side]; part[:] = part * (1 - p[..., 3:] / 255) + p[..., :3]
    return Image.fromarray(im.clip(0, 255).round().astype(np.uint8), 'RGB')


if __name__ == '__main__':
    if len(sys.argv) != 2: sys.exit(__doc__)
    logo = emblem(); Image.fromarray(logo, 'RGBA').save('mascot.png')
    Image.fromarray(logo, 'RGBA').convert('RGBa').resize((64, 64), Image.LANCZOS).convert('RGBA').save('icon.png')
    for dark in (False, True): wordmark(logo, sys.argv[1], dark).save('dark.png' if dark else 'light.png')
