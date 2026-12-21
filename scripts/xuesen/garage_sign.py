"""Typeset the garage lightbox artwork on macOS. The GLB build uses the saved PNG."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


def render():
    # 400 x 70 cm. Supersample the fine strokes before baking the night glow.
    art = Image.new("RGBA", (3200, 560))
    pen = ImageDraw.Draw(art)
    white = "#fff9e9"
    fonts = Path("/System/Library/Fonts/Supplemental")
    pingfang = next(Path("/System/Library/AssetsV2").glob("com_apple_MobileAsset_Font*/**/AssetData/PingFang.ttc"))
    chinese = ImageFont.truetype(pingfang, 154, index=6)  # PingFang TC Medium
    english = ImageFont.truetype(fonts / "Arial.ttf", 56)
    parking = ImageFont.truetype(fonts / "Arial.ttf", 220)

    def label(x, y, text, font):
        left, top, right, bottom = pen.textbbox((0, 0), text, font)
        pen.text((x - (left + right) / 2, y - (top + bottom) / 2), text, white, font)

    pen.ellipse((88, 144, 360, 416), "#ec2b2d", white, 12)
    pen.rectangle((125, 258, 323, 302), white)
    label(866, 229, "請開大燈減速", chinese)
    label(866, 370, "Turn on Headlights And Slow down", english)
    pen.rounded_rectangle((1470, 233, 1730, 327), 14, "#b8ed60")
    label(2270, 279, "限高 2.5 米", chinese)
    pen.rounded_rectangle((2818, 143, 3100, 417), 29, "#386bbb", white, 11)
    label(2959, 278, "P", parking)

    panel = Image.new("RGB", art.size)
    background = ImageDraw.Draw(panel)
    for y in range(art.height):
        v = 32 + round(10 * (1 - (2 * y / art.height - 1) ** 2))
        background.line((0, y, art.width, y), (v, v - 1, v - 2))
    halo = art.getchannel("A").filter(ImageFilter.GaussianBlur(19))
    panel.paste(white, (0, 0, *panel.size), halo.point(lambda v: v * 0.19))
    panel.paste(art, mask=art.getchannel("A"))
    return panel.resize((1600, 280), Image.Resampling.LANCZOS)


if __name__ == "__main__":
    render().save(Path(__file__).with_name("garage-sign.png"), optimize=True)
