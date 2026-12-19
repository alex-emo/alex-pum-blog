"""把配色方案渲染成一张紧凑的 PNG 色板（浅/深两列 + 固定色 + 对比度摘要）。

用法：
    venv/bin/python -m scripts.palette_board --seed '#C15A36' --out palette-C15A36.png
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.palette import (
    DEFAULT_SEED,
    FEASIBLE_C_MIN,
    FEASIBLE_L_MAX,
    FEASIBLE_L_MIN,
    check_palette,
    contrast,
    derive_palette,
    hex_to_oklch,
)

DANGER = "#c0392b"
OK = "#1e7a4d"

REG_FONT = "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc"
BOLD_FONT = "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc"

KEYS = [
    "page", "surface", "surface_muted",
    "fg", "fg_muted", "fg_faint",
    "border", "border_control", "code",
    "accent", "accent_strong", "accent_deep", "accent_soft",
    "on_accent", "link", "link_hover",
]
LABELS = {
    "page": "页面背景", "surface": "卡片/表面", "surface_muted": "次级表面",
    "fg": "正文", "fg_muted": "次要文字", "fg_faint": "弱化文字",
    "border": "装饰边框", "border_control": "控件边框", "code": "代码底",
    "accent": "主色", "accent_strong": "主色强", "accent_deep": "主色深",
    "accent_soft": "主色软底", "on_accent": "主色上文字",
    "link": "链接", "link_hover": "链接悬停",
}


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def render_board(
    seed: str,
    out: Path,
    light_bg: str | None = None,
    dark_bg: str | None = None,
) -> Path:
    palette = derive_palette(seed, light_bg=light_bg, dark_bg=dark_bg)
    L, C, H = hex_to_oklch(seed)
    issues = check_palette(palette)

    f_title = _font(BOLD_FONT, 34)
    f_sub = _font(REG_FONT, 20)
    f_small = _font(REG_FONT, 15)
    f_head = _font(BOLD_FONT, 22)
    f_name = _font(BOLD_FONT, 17)
    f_mono = _font(REG_FONT, 14)

    W, PAD, ROW, CHIP = 1400, 36, 44, 28
    BG, FG, MUTED, LINE = "#ffffff", "#1b1e23", "#5b6470", "#e3e6ea"
    col_w = (W - PAD * 3) // 2
    header_h, col_title_h, fixed_h = 150, 46, 120
    col_h = col_title_h + len(KEYS) * ROW + fixed_h
    Hh = header_h + col_h + 70

    img = Image.new("RGB", (W, Hh), BG)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 8), fill=palette["light_accent"])
    d.text((PAD, 34), "配色方案色板", font=f_title, fill=FG)
    d.text(
        (PAD, 84),
        f"主体色种子 {seed.upper()}  ·  模式 {palette['mode']}  ·  对比度问题 {len(issues)}",
        font=f_sub, fill=FG,
    )
    bg_note = ""
    if light_bg or dark_bg:
        bg_note = f"   页面底色覆盖：浅 {palette['light_page']} · 深 {palette['dark_page']}"
    d.text(
        (PAD, 116),
        f"OKLCH: L={L:.2f} C={C:.3f} H={H:.0f}°   "
        f"可行范围: C ≥ {FEASIBLE_C_MIN}, {FEASIBLE_L_MIN} ≤ L ≤ {FEASIBLE_L_MAX}{bg_note}",
        font=f_small, fill=MUTED,
    )

    def draw_column(mode: str, x0: int, y0: int) -> None:
        d.text((x0, y0), "浅色主题" if mode == "light" else "深色主题", font=f_head, fill=FG)
        y = y0 + col_title_h
        for k in KEYS:
            val = palette[f"{mode}_{k}"]
            d.rounded_rectangle((x0, y + 4, x0 + CHIP, y + 4 + CHIP), radius=6, fill=val, outline="#b8bcc4")
            d.text((x0 + CHIP + 14, y - 2), LABELS[k], font=f_name, fill=FG)
            d.text((x0 + CHIP + 14, y + 22), f"--c-{k}  {val}", font=f_mono, fill=MUTED)
            y += ROW
        d.line((x0, y + 6, x0 + col_w, y + 6), fill=LINE)
        y += 18
        d.text((x0, y), "固定色（不随主体色变）", font=f_name, fill=FG)
        y += 30
        for name, val in (("danger", DANGER), ("ok", OK)):
            d.rounded_rectangle((x0, y, x0 + CHIP, y + CHIP), radius=6, fill=val, outline="#b8bcc4")
            d.text((x0 + CHIP + 14, y - 2), name, font=f_name, fill=FG)
            d.text((x0 + CHIP + 14, y + 20), f"--c-{name}  {val}", font=f_mono, fill=MUTED)
            y += ROW

    draw_column("light", PAD, header_h)
    draw_column("dark", PAD * 2 + col_w, header_h)

    fy = header_h + col_h + 22
    d.text(
        (PAD, fy),
        f"示例对比度：正文/卡片 {contrast(palette['light_fg'], palette['light_surface']):.2f}:1  ·  "
        f"次要/页面 {contrast(palette['light_fg_muted'], palette['light_page']):.2f}:1  ·  "
        f"链接/页面 {contrast(palette['light_link'], palette['light_page']):.2f}:1  ·  "
        f"主色上文字/主色 {contrast(palette['light_on_accent'], palette['light_accent']):.2f}:1",
        font=f_small, fill=MUTED,
    )

    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG", optimize=True)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="渲染配色方案色板 PNG")
    parser.add_argument("--seed", default=DEFAULT_SEED, help="主体色种子，如 #C15A36")
    parser.add_argument("--out", default="palette-board.png", help="输出 PNG 路径")
    parser.add_argument("--light-bg", help="可选：覆盖浅色页面底色，如 #F7F5EF")
    parser.add_argument("--dark-bg", help="可选：覆盖深色页面底色，如 #1A1614")
    args = parser.parse_args(argv)
    try:
        path = render_board(args.seed, Path(args.out), args.light_bg, args.dark_bg)
    except Exception as exc:  # noqa: BLE001 - CLI 失败信息
        print(f"生成失败：{exc}", file=sys.stderr)
        return 1
    print(f"已生成 {path}（seed={args.seed}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
