"""Append Hangul (+ common symbols) glyphs to LDtk's bitmap fonts (Font XML format, Heaps FontParser)."""
import glob, re, subprocess, sys
from xml.sax.saxutils import quoteattr
from PIL import Image, ImageDraw, ImageFont

LDTK = '/Users/devcjkim/Workspace/Centell/Projects/Tools/ldtk/res/fonts/'
KR = '/System/Library/Fonts/AppleSDGothicNeo.ttc'
# (font base name, Apple SD Gothic Neo face index, atlas width)
FONTS = [
    ('noto_sans_display_semicondensed_medium_12', 2, 2048),
    ('noto_sans_display_semicondensed_medium_19', 2, 2048),
    ('noto_sans_display_semicondensed_light_30', 8, 4096),
]

chars = set(chr(c) for c in range(0xAC00, 0xD7A4))           # Hangul syllables
chars |= set(chr(c) for c in range(0x3131, 0x318F))          # compatibility jamo
chars |= set(chr(c) for c in range(0x2010, 0x2028))          # dashes, quotes, bullets, ellipsis
chars |= set(chr(c) for c in range(0x2190, 0x2200))          # arrows
chars |= set(chr(c) for c in range(0x2460, 0x2474))          # circled numbers
chars |= set(chr(c) for c in range(0x3000, 0x3020))          # CJK punctuation 「」 etc.
chars |= set('·×○●□■△▲▽▼◇◆☆★♪♥✓✗※～')
# every non-ASCII char actually used in the game's levels
for p in glob.glob('/Users/devcjkim/Workspace/Centell/Projects/Games/witchstella/witchstella/assets/levels/*.ldtk'):
    chars |= set(ch for ch in open(p, encoding='utf-8').read() if ord(ch) > 0x7F and ord(ch) <= 0xFFFF)

for base, face, width in FONTS:
    xml_path, png_path = LDTK + base + '.xml', LDTK + base + '.png'
    src = subprocess.run(['git', '-C', LDTK + '../..', 'show', 'HEAD:res/fonts/' + base + '.xml'], capture_output=True, text=True).stdout
    # always start from the committed originals
    subprocess.run(['git', '-C', LDTK + '../..', 'checkout', 'HEAD', '--', 'res/fonts/' + base + '.png'], check=True)
    atlas0 = Image.open(png_path).convert('RGBA')
    size = int(re.search(r'<Font size="(\d+)"', src).group(1))
    have = set()
    for m in re.finditer(r'code="([^"]*)"', src):
        v = m.group(1).replace('&quot;', '"').replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>').replace('&apos;', "'")
        have.add(chr(int(v[2:-1])) if v.startswith('&#') else v)
    # baseline of the Latin font from 'H'
    m = re.search(r'<Char width="\d+" offset="(-?\d+) (-?\d+)" rect="\d+ \d+ \d+ (\d+)" code="H"/>', src)
    baseline = int(m.group(2)) + int(m.group(3))
    font = ImageFont.truetype(KR, size, index=face)
    todo = sorted(c for c in chars if c not in have and font.getbbox(c, anchor='ls')[2] > 0 or (c not in have and c.isspace()))
    # shelf-pack below the original atlas
    used_h = max(int(y) + int(h) for y, h in re.findall(r'rect="\d+ (\d+) \d+ (\d+)"', src)) + 2
    x, y, row_h, pad = 1, used_h, 0, 1
    entries, placed = [], []
    for c in todo:
        x0, y0, x1, y1 = font.getbbox(c, anchor='ls')
        w, h = max(x1 - x0, 0), max(y1 - y0, 0)
        if x + w + pad > width:
            x, y, row_h = 1, y + row_h + pad, 0
        placed.append((c, x, y, x0, y0, w, h))
        adv = round(font.getlength(c))
        entries.append(' <Char width="%d" offset="%d %d" rect="%d %d %d %d" code="&#%d;"/>' % (adv, x0, baseline + y0, x, y, w, h, ord(c)))
        x += w + pad
        row_h = max(row_h, h)
    total_h = y + row_h + 1
    out_h = 1
    while out_h < total_h:
        out_h *= 2
    out_w = max(width, atlas0.width)
    atlas = Image.new('RGBA', (out_w, out_h), (255, 255, 255, 0))
    atlas.paste(atlas0, (0, 0))
    mask = Image.new('L', (out_w, out_h), 0)
    d = ImageDraw.Draw(mask)
    for c, gx, gy, x0, y0, w, h in placed:
        d.text((gx - x0, gy - y0), c, font=font, fill=255, anchor='ls')
    white = Image.new('RGBA', (out_w, out_h), (255, 255, 255, 255))
    atlas = Image.composite(white, atlas, mask)
    atlas.save(png_path, optimize=True)
    out = src.replace('</Font>', '\n'.join(entries) + '\n</Font>')
    open(xml_path, 'w', encoding='utf-8').write(out)
    print(base, 'added', len(entries), 'atlas', out_w, 'x', out_h, 'baseline', baseline)
