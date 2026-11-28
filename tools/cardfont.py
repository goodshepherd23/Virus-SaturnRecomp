"""Render card-style text: white letters with a 1-px dark outline on transparency (RGBA)."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter


def render(text, font_path, cap_px, weight_px=0):
    """Return an RGBA image of `text` whose capital height is about cap_px."""
    size = cap_px
    for _ in range(40):
        f = ImageFont.truetype(font_path, size)
        bb = f.getbbox('H')
        if bb[3] - bb[1] >= cap_px:
            break
        size += 1
    f = ImageFont.truetype(font_path, size)
    l, t, r, b = f.getbbox(text)
    pad = 3
    W, H = r - l + 2 * pad, b - t + 2 * pad
    mask = Image.new('L', (W, H), 0)
    ImageDraw.Draw(mask).text((pad - l, pad - t), text, font=f, fill=255,
                              stroke_width=weight_px, stroke_fill=255)
    outline = mask.filter(ImageFilter.MaxFilter(3))
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    img.paste((16, 16, 16, 255), (0, 0), outline)
    img.paste((248, 248, 248, 255), (0, 0), mask)
    return img
