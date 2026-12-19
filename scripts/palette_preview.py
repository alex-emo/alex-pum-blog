"""输出调色板预览页：把由主体色推导出的全部色值、对比度与示例种子画成一张可看的色板。

用法：
  venv/bin/python -m scripts.palette_preview                 # 默认主体色，输出 palette-preview.html
  venv/bin/python -m scripts.palette_preview --seed '#e11d48' --out my.html
"""
from __future__ import annotations

import argparse
import html
from pathlib import Path

from app.palette import (
    DEFAULT_SEED,
    FEASIBLE_C_MIN,
    FEASIBLE_L_MAX,
    FEASIBLE_L_MIN,
    check_palette,
    classify_seed,
    contrast,
    derive_palette,
    hex_to_oklch,
)

SAMPLE_SEEDS = [
    "#2f6fed",  # 默认蓝
    "#0ea5e9",  # 天蓝
    "#16a34a",  # 绿
    "#e11d48",  # 玫红
    "#f59e0b",  # 琥珀
    "#9333ea",  # 紫
    "#0f766e",  # 青绿
    "#777777",  # 灰 -> 黑白版
    "#000000",  # 黑 -> 黑白版
    "#ffffff",  # 白 -> 黑白版
]

LIGHT_GROUPS = [
    ("中性色", ["page", "surface", "surface_muted", "fg", "fg_muted", "fg_faint", "border", "border_control", "code"]),
    ("主色族", ["accent", "accent_strong", "accent_deep", "accent_soft", "on_accent", "link", "link_hover"]),
]
DARK_GROUPS = LIGHT_GROUPS

DANGER = "#c0392b"
OK = "#1e7a4d"

FIXED = [
    ("danger", DANGER),
    ("ok", OK),
]

LABELS = {
    "page": "页面背景",
    "surface": "卡片/表面",
    "surface_muted": "次级表面",
    "fg": "正文",
    "fg_muted": "次要文字",
    "fg_faint": "弱化文字",
    "border": "装饰边框",
    "border_control": "控件边框",
    "code": "代码底",
    "accent": "主色",
    "accent_strong": "主色强",
    "accent_deep": "主色深",
    "accent_soft": "主色软底",
    "on_accent": "主色上文字",
    "link": "链接",
    "link_hover": "链接悬停",
}

CONTRAST_PAIRS = [
    ("正文 on 页面", "fg", "page", 4.5),
    ("正文 on 卡片", "fg", "surface", 4.5),
    ("次要 on 页面", "fg_muted", "page", 4.5),
    ("次要 on 卡片", "fg_muted", "surface", 4.5),
    ("弱化 on 页面", "fg_faint", "page", 4.5),
    ("弱化 on 卡片", "fg_faint", "surface", 4.5),
    ("弱化 on 级表面", "fg_faint", "surface_muted", 4.5),
    ("链接 on 页面", "link", "page", 4.5),
    ("链接 on 软底", "link", "accent_soft", 4.5),
    ("链接悬停 on 页面", "link_hover", "page", 4.5),
    ("主色上文字 on 主色", "on_accent", "accent", 4.5),
    ("主色 on 卡片(UI)", "accent", "surface", 3.0),
    ("控件边框 on 页面", "border_control", "page", 3.0),
    ("控件边框 on 卡片", "border_control", "surface", 3.0),
    ("控件边框 on 级表面", "border_control", "surface_muted", 3.0),
]


def _swatch(var: str, value: str, label: str) -> str:
    return (
        f'<div class="swatch">'
        f'<span class="chip" style="background:{value}"></span>'
        f'<span class="meta"><b>{html.escape(label)}</b>'
        f'<code>{var}</code><code>{value}</code></span></div>'
    )


def _section(mode: str, palette: dict[str, str]) -> str:
    parts = [f'<section class="theme theme-{mode}"><h2>{"浅色" if mode == "light" else "深色"}主题</h2>']
    groups = LIGHT_GROUPS if mode == "light" else DARK_GROUPS
    for group_name, keys in groups:
        parts.append(f'<h3>{group_name}</h3><div class="swatches">')
        for key in keys:
            full = f"{mode}_{key}"
            parts.append(_swatch(f"--c-{key}", palette[full], LABELS.get(key, key)))
        parts.append("</div>")
    parts.append('<h3>固定色</h3><div class="swatches">')
    for name, value in FIXED:
        parts.append(_swatch(f"--c-{name}", value, name))
    parts.append("</div></section>")
    return "".join(parts)


def _contrast_table(mode: str, palette: dict[str, str]) -> str:
    rows = []
    for label, fg_key, bg_key, need in CONTRAST_PAIRS:
        ratio = contrast(palette[f"{mode}_{fg_key}"], palette[f"{mode}_{bg_key}"])
        ok = ratio + 1e-6 >= need
        rows.append(
            f'<tr class="{"ok" if ok else "bad"}"><td>{html.escape(label)}</td>'
            f'<td><code>--c-{fg_key}</code> on <code>--c-{bg_key}</code></td>'
            f'<td class="num">{ratio:.2f}</td><td class="num">{need:g}</td>'
            f'<td>{"✓" if ok else "✗"}</td></tr>'
        )
    return (
        f'<h3>{"浅色" if mode == "light" else "深色"}对比度（WCAG 2.2，sRGB）</h3>'
        '<div class="table-wrap"><table>'
        '<thead><tr><th>用途</th><th>组合</th><th>实际</th><th>要求</th><th></th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )


def _seed_board(palette: dict[str, str]) -> str:
    cards = []
    for seed in SAMPLE_SEEDS:
        p = derive_palette(seed)
        L, C, H = hex_to_oklch(seed)
        cards.append(
            f'<div class="seed-card {"mono" if p["mode"] == "monochrome" else ""}">'
            f'<div class="seed-head"><span class="seed-dot" style="background:{seed}"></span>'
            f'<code>{seed}</code><span class="badge">{p["mode"]}</span></div>'
            f'<div class="seed-row">'
            f'<span class="mini" style="background:{p["light_page"]}"></span>'
            f'<span class="mini" style="background:{p["light_accent"]}"></span>'
            f'<span class="mini" style="background:{p["light_accent_strong"]}"></span>'
            f'<span class="mini" style="background:{p["light_accent_soft"]}"></span>'
            f'<span class="mini" style="background:{p["dark_page"]}"></span>'
            f'<span class="mini" style="background:{p["dark_accent"]}"></span>'
            f'<span class="mini" style="background:{p["dark_accent_soft"]}"></span>'
            f'</div>'
            f'<div class="seed-meta">L={L:.2f} C={C:.3f} H={H:.0f}° · light <code>{p["light_accent"]}</code> · dark <code>{p["dark_accent"]}</code></div>'
            f'</div>'
        )
    return '<div class="seeds">' + "".join(cards) + "</div>"


def build_html(seed: str) -> str:
    palette = derive_palette(seed)
    problems = check_palette(palette)
    head = (
        f'<div class="banner"><div>'
        f'<h1>配色方案预览</h1>'
        f'<p>主体色种子 <code>{html.escape(palette["seed"])}</code> · 模式 '
        f'<b class="mode">{html.escape(palette["mode"])}</b> · 对比度问题 '
        f'<b class="{"ok-text" if not problems else "bad-text"}">{len(problems)}</b></p>'
        f'<p class="hint">可行范围（OKLCH）：彩度 C ≥ {FEASIBLE_C_MIN}，明度 {FEASIBLE_L_MIN} ≤ L ≤ {FEASIBLE_L_MAX}；'
        f'灰/黑白或过暗过亮的主体色自动回退到「黑白版」。对比度按 WCAG 2.2 校验。</p>'
        f'</div></div>'
    )
    body = (
        '<div class="cols">'
        f'<div class="col">{_section("light", palette)}</div>'
        f'<div class="col">{_section("dark", palette)}</div>'
        "</div>"
        + _contrast_table("light", palette)
        + _contrast_table("dark", palette)
        + '<h2>可行范围示例（不同主体色种子的推导结果）</h2>'
        + _seed_board(palette)
    )
    css = """
    :root { color-scheme: light; }
    * { box-sizing: border-box; }
    body { margin: 0; padding: 28px; font-family: "Noto Sans CJK SC", "Noto Sans SC", system-ui, sans-serif;
           background: __PAGE__; color: __FG__; line-height: 1.55; }
    h1 { font-size: 1.7rem; margin: 0 0 .4rem; }
    h2 { font-size: 1.25rem; margin: 2rem 0 .6rem; }
    h3 { font-size: .95rem; margin: 1.1rem 0 .5rem; color: __MUTED__; font-weight: 600; }
    code { font-family: ui-monospace, "SFMono-Regular", Consolas, monospace; font-size: .82em;
           background: __CODE__; padding: .08em .35em; border-radius: 4px; }
    .banner { background: __SURFACE__; border-left: 4px solid __ACCENT__; padding: 16px 20px; border-radius: 8px; }
    .banner p { margin: .3rem 0 0; }
    .hint { color: __MUTED__; font-size: .86rem; }
    .ok-text { color: __OK__; } .bad-text { color: __DANGER__; }
    .mode { color: __ACCENT_STRONG__; }
    .cols { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-top: 20px; }
    .col { background: __SURFACE__; border: 1px solid __BORDER__; border-radius: 10px; padding: 16px 18px; }
    .theme-dark .swatches { background: __DARK_PAGE__; padding: 10px; border-radius: 8px; color: __DARK_FG__; }
    .theme-dark .swatches code { background: transparent; color: __DARK_MUTED__; }
    .theme-dark .swatches .meta b { color: __DARK_FG__; }
    .swatches { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
    .swatch { display: flex; gap: 8px; align-items: center; min-width: 0; }
    .chip { width: 34px; height: 34px; border-radius: 7px; flex: 0 0 auto; border: 1px solid rgba(127,127,127,.35); }
    .meta { display: flex; flex-direction: column; min-width: 0; font-size: .72rem; line-height: 1.35; }
    .meta b { font-size: .8rem; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .meta code { padding: 0; background: transparent; font-size: .7rem; overflow: hidden; text-overflow: ellipsis; }
    .table-wrap { overflow-x: auto; }
    table { border-collapse: collapse; width: 100%; background: __SURFACE__; border-radius: 8px; overflow: hidden; font-size: .84rem; }
    th, td { text-align: left; padding: 7px 10px; border-bottom: 1px solid __BORDER__; }
    th { color: __MUTED__; font-weight: 600; }
    td.num { text-align: right; font-variant-numeric: tabular-nums; }
    tr.bad td { background: color-mix(in srgb, __DANGER__ 10%, transparent); }
    tr.ok td:last-child { color: __OK__; font-weight: 700; }
    tr.bad td:last-child { color: __DANGER__; font-weight: 700; }
    .seeds { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
    .seed-card { background: __SURFACE__; border: 1px solid __BORDER__; border-radius: 9px; padding: 10px 12px; }
    .seed-card.mono { border-style: dashed; }
    .seed-head { display: flex; align-items: center; gap: 8px; }
    .seed-dot { width: 16px; height: 16px; border-radius: 4px; border: 1px solid rgba(127,127,127,.4); }
    .badge { margin-left: auto; font-size: .7rem; padding: .1em .5em; border-radius: 999px;
             background: __SOFT__; color: __ACCENT_STRONG__; }
    .seed-row { display: flex; gap: 4px; margin: 8px 0 6px; }
    .mini { flex: 1; height: 16px; border-radius: 3px; border: 1px solid rgba(127,127,127,.25); }
    .seed-meta { font-size: .72rem; color: __MUTED__; }
    @media (max-width: 1000px) { .cols { grid-template-columns: 1fr; } }
    """
    replacements = {
        "__PAGE__": palette["light_page"],
        "__SURFACE__": palette["light_surface"],
        "__FG__": palette["light_fg"],
        "__MUTED__": palette["light_fg_muted"],
        "__BORDER__": palette["light_border"],
        "__CODE__": palette["light_code"],
        "__ACCENT__": palette["light_accent"],
        "__ACCENT_STRONG__": palette["light_accent_strong"],
        "__SOFT__": palette["light_accent_soft"],
        "__DANGER__": DANGER,
        "__OK__": OK,
        "__DARK_PAGE__": palette["dark_page"],
        "__DARK_FG__": palette["dark_fg"],
        "__DARK_MUTED__": palette["dark_fg_muted"],
    }
    for key, value in replacements.items():
        css = css.replace(key, value)
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>配色方案预览 · {html.escape(palette["seed"])}</title>
<style>{css}</style></head>
<body>{head}{body}</body></html>
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", default=DEFAULT_SEED)
    parser.add_argument("--out", default="palette-preview.html")
    args = parser.parse_args()
    out = Path(args.out)
    out.write_text(build_html(args.seed), encoding="utf-8")
    palette = derive_palette(args.seed)
    print(f"已写入 {out}（seed={palette['seed']} mode={palette['mode']}）")
    print(f"light: page={palette['light_page']} accent={palette['light_accent']} link={palette['light_link']}")
    print(f"dark:  page={palette['dark_page']} accent={palette['dark_accent']} link={palette['dark_link']}")


if __name__ == "__main__":
    main()
