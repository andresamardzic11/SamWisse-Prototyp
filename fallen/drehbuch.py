"""Setzt zwoelf Bilder zur Drehbuch-Tafel zusammen: python drehbuch.py BILDERORDNER AUSGABE.jpg"""
import sys
from PIL import Image, ImageDraw, ImageFont
import plan as P
TAFEL = [(7, 'Der Fall'), (111, 'Kurz vor dem Aufprall'), (127, 'Landung auf der Snare'), (193, 'Durch das erste Tor'), (257, 'Dahinter bricht alles weg'), (357, 'Davor reißt eine Lücke auf'), (385, 'Der Sprung'), (457, 'Die Straße kippt kopfüber'), (541, 'Der Zerfall holt auf'), (641, 'Die letzte Platte'), (693, 'Auch sie bricht'), (753, 'Darunter das nächste Band')]
if __name__ == '__main__':
    S, out = sys.argv[1:3]; W, H, PAD, CAP = 720, 405, 16, 92; f = lambda n, s: ImageFont.truetype(f'/usr/share/fonts/opentype/inter/{n}.otf', s); fb, fr = f('Inter-Bold', 30), f('Inter-Regular', 34); im = Image.new('RGB', (2 * W + 3 * PAD, 6 * (H + CAP) + PAD), (18, 18, 18)); d = ImageDraw.Draw(im)
    for i, (n, c) in enumerate(TAFEL):
        x, y = PAD + i % 2 * (W + PAD), PAD + i // 2 * (H + CAP); im.paste(Image.open(f'{S}/{n:05d}.png').convert('RGB').resize((W, H), Image.LANCZOS), (x, y)); d.text((x + 4, y + H + 8), f'{i + 1}', font=fb, fill=(130, 130, 130)); d.text((x + 50, y + H + 8), f'{(n - 1) / P.BILDER:.1f} s'.replace('.', ','), font=fb, fill=(246, 206, 10)); d.text((x + 4, y + H + 44), c, font=fr, fill=(235, 235, 235))
    im.save(out, quality=90); print(im.size)
