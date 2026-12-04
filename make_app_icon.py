# -*- coding: utf-8 -*-
"""生成 Apple macOS / iOS 26 Liquid Glass 风格 ZSA Space 应用图标（融合官方 ZSA 徽标 + 三品牌极光）"""
import math
import os
from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT_ICO = os.path.join(ROOT, "assets", "zsa_space.ico")
OUT_PNG = os.path.join(ROOT, "assets", "zsa_space_1024.png")
OUT_FAV = os.path.join(ROOT, "static", "assets", "app_icon.png")
HD_LOGO = os.path.join(ROOT, "assets", "zsa_logo_hd.png")
FALLBACK_LOGO = os.path.join(ROOT, "static", "assets", "logos", "zsa.png")


def _squircle_mask(size: int, margin: int, power: float = 4.6) -> Image.Image:
    """真·苹果连续超椭圆蒙版（Superellipse），消除普通圆角矩形生硬拐角"""
    w = size - 2 * margin
    half = w / 2.0
    cx = cy = size / 2.0
    mask = Image.new("L", (size, size), 0)
    px = mask.load()
    for y in range(margin, size - margin):
        dy = abs((y + 0.5 - cy) / half)
        dyp = dy ** power
        for x in range(margin, size - margin):
            dx = abs((x + 0.5 - cx) / half)
            v = (dx ** power) + dyp
            if v <= 0.985:
                px[x, y] = 255
            elif v < 1.015:
                px[x, y] = int(255 * (1.015 - v) / 0.030)
    return mask


def _load_zsa_monogram(target_w: int) -> Image.Image:
    src = HD_LOGO if os.path.isfile(HD_LOGO) else FALLBACK_LOGO
    im = Image.open(src).convert("RGBA")
    w, h = im.size
    # 精准裁取左侧「ZSA」字母主标（官方比例约占宽度的 53.2%）
    crop = im.crop((0, 0, int(w * 0.533), h))
    bbox = crop.getbbox()
    if bbox:
        crop = crop.crop(bbox)
    tw = target_w
    th = max(1, int(round(tw * crop.height / crop.width)))
    mono = crop.resize((tw, th), Image.Resampling.LANCZOS)
    # 赋予苹果拉丝铂金银白渐变质感
    grad = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for y in range(th):
        t = y / max(1, th - 1)
        r = int(255 - 24 * t)
        g = int(255 - 16 * t)
        b = int(255 - 4 * t)
        gd.line([(0, y), (tw, y)], fill=(r, g, b, 255))
    grad.putalpha(mono.getchannel("A"))
    return grad


def build_apple_icon(size: int = 1024) -> Image.Image:
    margin = int(size * 0.075)
    mask = _squircle_mask(size, margin, power=4.6)
    inner_mask = _squircle_mask(size, margin + max(3, int(size * 0.008)), power=4.6)

    # 1. 底部柔光投影（桌面悬浮感）
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    sh = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    sh.paste((4, 8, 20, 125), (0, int(size * 0.022)), mask)
    sh = sh.filter(ImageFilter.GaussianBlur(radius=size * 0.028))
    canvas.alpha_composite(sh)

    # 2. 深空蓝曜石液态玻璃基底 + 垂直光泽渐变
    base = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    bd = ImageDraw.Draw(base)
    for y in range(margin, size - margin):
        t = (y - margin) / max(1, size - 2 * margin)
        r = int(24 * (1 - t) + 7 * t)
        g = int(34 * (1 - t) + 11 * t)
        b = int(58 * (1 - t) + 23 * t)
        bd.line([(margin, y), (size - margin, y)], fill=(r, g, b, 255))

    # 3. 三品牌液态玻璃内部极光折射（中盛青蓝 · 维创紫玫 · 海芯翡翠）
    aurora = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ad = ImageDraw.Draw(aurora)
    ad.ellipse([int(size * -0.05), int(size * -0.08), int(size * 0.72), int(size * 0.65)], fill=(38, 155, 255, 165))
    ad.ellipse([int(size * 0.42), int(size * 0.16), int(size * 1.06), int(size * 0.82)], fill=(154, 78, 255, 130))
    ad.ellipse([int(size * 0.18), int(size * 0.56), int(size * 0.88), int(size * 1.08)], fill=(34, 211, 180, 118))
    aurora = aurora.filter(ImageFilter.GaussianBlur(radius=size * 0.14))
    base = Image.alpha_composite(base, aurora)

    # 4. 苹果 Liquid Glass 顶部曲面反光穹顶 + 精致建筑几何细环
    dome = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dome)
    dd.ellipse([int(size * -0.10), int(size * -0.34), int(size * 1.10), int(size * 0.48)], fill=(255, 255, 255, 42))
    dome = dome.filter(ImageFilter.GaussianBlur(radius=size * 0.032))
    base = Image.alpha_composite(base, dome)

    ring = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    cx, cy = size * 0.5, size * 0.5
    for frac, alp in ((0.355, 34), (0.285, 22)):
        rr = size * frac
        rd.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(210, 236, 255, alp), width=max(2, size // 320))
    base = Image.alpha_composite(base, ring)

    # 5. 内嵌棱镜高光描边（顶部冷白高光 → 底部柔蓝反光）
    rim_mask = ImageChops.subtract(mask, inner_mask)
    rim_grad = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    rg = ImageDraw.Draw(rim_grad)
    for y in range(margin, size - margin):
        t = (y - margin) / max(1, size - 2 * margin)
        alp = int(178 * ((1 - t) ** 1.5) + 52 * (t ** 1.6))
        rg.line([(0, y), (size, y)], fill=(215, 240, 255, min(255, alp)))
    rim_grad.putalpha(ImageChops.multiply(rim_mask, rim_grad.getchannel("A")))
    base = Image.alpha_composite(base, rim_grad)

    # 裁剪到超椭圆并合成到底板
    base.putalpha(mask)
    canvas.alpha_composite(base)

    # 6. 核心视觉主角：官方高精 ZSA 建筑字母徽标（悬浮阴影 + 柔光 + 银白主体）
    mono = _load_zsa_monogram(int(size * 0.62))
    mx = (size - mono.width) // 2
    my = int(size * 0.505 - mono.height * 0.5)

    m_glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    m_glow.paste((80, 200, 255, 130), (mx, my), mono.getchannel("A"))
    m_glow = m_glow.filter(ImageFilter.GaussianBlur(radius=size * 0.032))
    canvas.alpha_composite(m_glow)

    m_sh = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    m_sh.paste((2, 6, 18, 175), (mx, my + int(size * 0.018)), mono.getchannel("A"))
    m_sh = m_sh.filter(ImageFilter.GaussianBlur(radius=size * 0.016))
    canvas.alpha_composite(m_sh)
    canvas.alpha_composite(mono, (mx, my))

    # 7. ZSA 标志性右上角「+」建筑星标（冰青液态发光点睛）
    plus_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    pd = ImageDraw.Draw(plus_layer)
    px0, py0 = int(size * 0.775), int(size * 0.270)
    arm, thick = int(size * 0.056), max(4, int(size * 0.018))
    pd.rounded_rectangle([px0 - arm, py0 - thick // 2, px0 + arm, py0 + thick // 2], radius=thick // 2, fill=(115, 224, 255, 255))
    pd.rounded_rectangle([px0 - thick // 2, py0 - arm, px0 + thick // 2, py0 + arm], radius=thick // 2, fill=(115, 224, 255, 255))
    p_glow = plus_layer.filter(ImageFilter.GaussianBlur(radius=size * 0.022))
    canvas.alpha_composite(p_glow)
    canvas.alpha_composite(plus_layer)

    # 8. 底部极简三品牌光胶囊（中盛青 · 维创紫 · 海芯绿）
    dots = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    dd2 = ImageDraw.Draw(dots)
    by = int(size * 0.768)
    bw, bh, gap = int(size * 0.088), max(4, int(size * 0.014)), int(size * 0.026)
    colors = [(100, 210, 255, 235), (216, 132, 255, 235), (72, 230, 195, 235)]
    start_x = int(cx - (3 * bw + 2 * gap) / 2)
    for idx, col in enumerate(colors):
        x0 = start_x + idx * (bw + gap)
        dd2.rounded_rectangle([x0, by - bh // 2, x0 + bw, by + bh // 2], radius=bh // 2, fill=col)
    canvas.alpha_composite(dots.filter(ImageFilter.GaussianBlur(radius=size * 0.012)))
    canvas.alpha_composite(dots)
    return canvas


def main():
    os.makedirs(os.path.dirname(OUT_ICO), exist_ok=True)
    os.makedirs(os.path.dirname(OUT_FAV), exist_ok=True)
    master = build_apple_icon(1024)
    master.save(OUT_PNG, format="PNG")
    master.resize((128, 128), Image.Resampling.LANCZOS).save(OUT_FAV, format="PNG")
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    master.save(OUT_ICO, format="ICO", sizes=sizes)
    print(f"APPLE_ICON_READY: {OUT_ICO} ({os.path.getsize(OUT_ICO)} bytes)")


if __name__ == "__main__":
    main()
