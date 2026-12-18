"""Draw the Instagram slides for a Coffee Drops roundup (needs Pillow, the rest of the bot doesn't).

  python scripts/drops_card.py _posts/YYYY-MM-DD-coffee-drops-YYYY-MM-DD.html

Reads the roundup post and saves 1080x1350 JPEGs in assets/img/drops/YYYY-MM-DD/: a cover, then a photo
slide for each coffee on it. Adds that folder to the post as `instagram_slides:` for social.py. Bluesky
and Facebook don't use it, they keep their link card.
"""
import html
import io
import os
import re
import sys
import urllib.request

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H, PAD = 1080, 1350, 80
BG, CREAM, AMBER, GREY, LINE = '#15171a', '#e9e4da', '#f2a93b', '#9aa0a6', '#33383f'   # colours from main.css
ROWS = 6   # roasters on the cover, one coffee each. Instagram's API allows 10 slides at most


def display(size):
    f = ImageFont.truetype(os.path.join(ROOT, 'assets/fonts/oswald-latin.woff2'), size)
    f.set_variation_by_axes([700])
    return f


def body(size):   # same face as the Facebook and Bluesky banners, and it has every accent roasters use
    return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', size)


def fit(text, font, width):
    if font.getlength(text) <= width:
        return text
    while font.getlength(text + '...') > width:
        text = text[:-1]
    return text.rstrip() + '...'


def read(post):
    """Roundup post -> (picks, number of coffees, number of roasters). Picks are (roaster, coffee, price,
    photo) for the busiest roasters, one each, avoiding a coffee another roaster already has."""
    picks, total = [], 0
    blocks = post.split('<h3 class="drop-roaster">')[1:]
    for block in blocks:
        coffees = [(html.unescape(n), '' if p == '£0.00' else p, html.unescape(i))   # £0.00 is a placeholder
                   for i, n, p in re.findall(r'<a class="drop".*?>(?:<img src="(.*?)".*?>|<span class="drop-noimg"></span>)'
                                             r'<span class="drop-name">(.*?)</span><span class="drop-price">(.*?)</span>', block)]
        total += len(coffees)
        taken = [p[1] for p in picks]
        if len(picks) < ROWS and coffees:
            picks.append((html.unescape(block.split(' <span>')[0]),
                          *next((c for c in coffees if c[0] not in taken), coffees[0])))
    return picks, total, len(blocks)


def cover(post):
    picks, total, shops = read(post)
    im = Image.new('RGB', (W, H), BG)
    lamp = Image.open(os.path.join(ROOT, 'brand/avatar.png')).convert('RGB').resize((420, 420), Image.LANCZOS)
    mask = Image.new('L', lamp.size, 0)
    ImageDraw.Draw(mask).ellipse((50, 50, 370, 370), fill=255)
    im.paste(lamp, (W - 420 - 5, 20), mask.filter(ImageFilter.GaussianBlur(20)))
    d = ImageDraw.Draw(im)

    d.text((PAD, 80), 'LAST SHIFT COFFEE', font=display(38), fill=GREY)
    d.text((PAD, 140), "THIS WEEK'S", font=display(96), fill=CREAM)
    d.text((PAD, 255), 'COFFEE DROPS', font=display(96), fill=CREAM)
    d.rectangle((PAD, 400, PAD + 130, 406), fill=AMBER)
    week = re.search(r'Week Ending (.+?)"', post).group(1)
    d.text((PAD, 430), f'Week ending {week}', font=body(32), fill=GREY)

    x = PAD
    for n, word in ((total, 'new coffee'), (shops, 'UK roaster')):
        d.text((x, 560), str(n), font=display(76), fill=AMBER, anchor='ls')
        x += display(76).getlength(str(n)) + 16
        label = word if n == 1 else word + 's'
        d.text((x, 560), label, font=body(34), fill=CREAM, anchor='ls')
        x += body(34).getlength(label) + 60

    y = 610
    for name, coffee, price, _ in picks:
        d.line((PAD, y, W - PAD, y), fill=LINE, width=2)
        d.text((PAD, y + 40), name, font=body(25), fill=GREY, anchor='ls')
        d.text((W - PAD, y + 79), price, font=body(32), fill=AMBER, anchor='rs')
        room = W - 2 * PAD - (body(32).getlength(price) + 30 if price else 0)
        d.text((PAD, y + 79), fit(coffee, body(32), room), font=body(32), fill=CREAM, anchor='ls')
        y += 100
    d.line((PAD, y, W - PAD, y), fill=LINE, width=2)

    more = total - len(picks)
    d.text((PAD, 1280), (f'Plus {more} more at ' if more else 'All at ') + 'lastshiftcoffee.co.uk', font=body(32), fill=CREAM, anchor='ls')
    return im


def slide(roaster, coffee, price, photo):
    """The roaster's own photo with their name, the coffee and the price underneath."""
    url = re.sub(r'([?&])width=\d+', r'\1width=1200', photo) + '&format=jpg'
    req = urllib.request.Request(url, headers={'User-Agent': 'last-shift-coffee/1.0'})
    with urllib.request.urlopen(req, timeout=60) as r:
        pic = Image.open(io.BytesIO(r.read())).convert('RGBA')
    flat = Image.new('RGBA', pic.size, 'white')   # see-through packshots go on white, like the shop page
    flat.alpha_composite(pic)
    im = Image.new('RGB', (W, H), BG)
    im.paste(ImageOps.fit(flat.convert('RGB'), (W, W), Image.LANCZOS), (0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((0, W, W, W + 6), fill=AMBER)
    d.text((PAD, 1150), fit(roaster, body(32), W - 2 * PAD), font=body(32), fill=GREY, anchor='ls')
    d.text((PAD, 1215), fit(coffee, body(42), W - 2 * PAD), font=body(42), fill=CREAM, anchor='ls')
    d.text((PAD, 1295), price, font=display(50), fill=AMBER, anchor='ls')
    d.text((W - PAD, 1295), 'LAST SHIFT COFFEE', font=display(30), fill=GREY, anchor='rs')
    return im


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    path = sys.argv[1]
    text = open(path, encoding='utf-8').read()
    folder = f'assets/img/drops/{os.path.basename(path)[:10]}'
    slides = [cover(text)]
    for pick in read(text)[0]:
        try:
            if pick[3]:
                slides.append(slide(*pick))
        except Exception as e:   # one missing photo shouldn't cost the whole post
            print(f'  no slide for {pick[0]}: {e}')
    os.makedirs(os.path.join(ROOT, folder), exist_ok=True)
    for i, im in enumerate(slides, 1):
        im.save(os.path.join(ROOT, folder, f'{i:02}.jpg'), quality=85, optimize=True)
    if not re.search(r'^instagram_slides:', text, re.M):
        open(path, 'w', encoding='utf-8').write(
            re.sub(r'^description:', f'instagram_slides: /{folder}\ndescription:', text, count=1, flags=re.M))
    print(f'wrote {len(slides)} slides to {folder}')
