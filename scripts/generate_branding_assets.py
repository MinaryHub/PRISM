#!/usr/bin/env python3
"""Generate PRISM v1.1.0 app icon suite and app-store registration screenshots.

Outputs:
  assets/icons/:
    - prism-icon.svg (source master vector)
    - icon-{1024,512,256,192,128,64,48,32,16}.png (RGBA)
    - prism.ico (multi-size Windows icon: 16..256)
    - store-icon-1024-opaque.png (1024x1024 RGB, zero alpha for App Store / Play Store)
    - store-icon-512-opaque.png (512x512 RGB, zero alpha for Play Store / web stores)
    - apple-touch-icon.png (180x180 RGB)
  assets/screenshots/:
    - feature-graphic-1024x500.png (1024x500 RGB, Google Play Feature Graphic)
    - social-preview-1280x640.png (1280x640 RGB, GitHub Social Preview / OpenGraph)
    - 01-overview-1920x1080.png (1920x1080 RGB, Desktop/Web Store Screenshot 1)
    - 02-live-decomposition-1920x1080.png (1920x1080 RGB, Desktop/Web Store Screenshot 2)
    - 03-benchmarks-1920x1080.png (1920x1080 RGB, Desktop/Web Store Screenshot 3)
    - 04-sdk-and-cli-1920x1080.png (1920x1080 RGB, Desktop/Web Store Screenshot 4)
    - mobile-01-lab-1080x1920.png (1080x1920 RGB, Mobile Store Screenshot 1)
    - mobile-02-benchmarks-1080x1920.png (1080x1920 RGB, Mobile Store Screenshot 2)
"""

from __future__ import annotations

import base64
import html
import io
import os
import re
import subprocess
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
ICONS_DIR = ROOT / "assets" / "icons"
SHOTS_DIR = ROOT / "assets" / "screenshots"
MASTER_SVG = ICONS_DIR / "prism-icon.svg"
LAB_HTML = ROOT / "demo" / "prism_interactive_lab.html"
PRISM_DEMO_BIN = ROOT / "target" / "release" / "prism-demo"
CHROME_PATH = "/usr/bin/google-chrome"

FONT_SANS = '"Noto Sans CJK KR", "Noto Sans KR", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif'
FONT_MONO = '"Noto Sans Mono CJK KR", ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace'


def to_data_uri(img_bytes: bytes, mime: str = "image/png") -> str:
    return f"data:{mime};base64,{base64.b64encode(img_bytes).decode('ascii')}"


def save_rgb_png(png_bytes: bytes, dest: Path, target_size: tuple[int, int]) -> None:
    img = Image.open(io.BytesIO(png_bytes))
    if img.size != target_size:
        img = img.resize(target_size, Image.Resampling.LANCZOS)
    if img.mode != "RGB":
        bg = Image.new("RGB", img.size, (8, 13, 30))
        if img.mode == "RGBA":
            bg.paste(img, mask=img.split()[3])
        else:
            bg = img.convert("RGB")
        img = bg
    img.save(dest, format="PNG", optimize=True)


def make_fullbleed_svg(svg_text: str) -> str:
    """Convert squircle master SVG into a full-bleed square icon for opaque store icons."""
    full = svg_text.replace(
        '<rect x="32" y="32" width="960" height="960" rx="220" />',
        '<rect x="0" y="0" width="1024" height="1024" rx="0" />',
    )
    full = full.replace(
        '<rect x="32" y="32" width="960" height="960" rx="220" fill="url(#bgGrad)" />',
        '<rect x="0" y="0" width="1024" height="1024" rx="0" fill="url(#bgGrad)" />',
    )
    full = full.replace(
        '<rect x="36" y="36" width="952" height="952" rx="216" fill="none" stroke="url(#borderGrad)" stroke-width="8" />',
        "",
    )
    return full


def render_icons(browser) -> bytes:
    """Render master SVG into multi-resolution PNGs, ICO, and opaque store icons."""
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    svg_text = MASTER_SVG.read_text(encoding="utf-8")

    # 1. Transparent squircle master 1024x1024 RGBA
    ctx = browser.new_context(viewport={"width": 1024, "height": 1024}, device_scale_factor=1)
    page = ctx.new_page()
    page.set_content(
        f"""<!DOCTYPE html><html><body style="margin:0;padding:0;background:transparent;overflow:hidden;">
        {svg_text}
        </body></html>"""
    )
    rgba_1024_bytes = page.screenshot(omit_background=True)
    ctx.close()

    master_rgba = Image.open(io.BytesIO(rgba_1024_bytes)).convert("RGBA")
    assert master_rgba.size == (1024, 1024)
    master_rgba.save(ICONS_DIR / "icon-1024.png", format="PNG", optimize=True)

    for sz in (512, 256, 192, 128, 64, 48, 32, 16):
        resized = master_rgba.resize((sz, sz), Image.Resampling.LANCZOS)
        resized.save(ICONS_DIR / f"icon-{sz}.png", format="PNG", optimize=True)

    # Multi-size Windows .ico
    master_rgba.save(
        ICONS_DIR / "prism.ico",
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )

    # 2. Full-bleed opaque RGB store icons (Apple App Store / Google Play / Apple Touch Icon)
    fullbleed_svg = make_fullbleed_svg(svg_text)
    ctx = browser.new_context(viewport={"width": 1024, "height": 1024}, device_scale_factor=1)
    page = ctx.new_page()
    page.set_content(
        f"""<!DOCTYPE html><html><body style="margin:0;padding:0;background:#080D1E;overflow:hidden;">
        {fullbleed_svg}
        </body></html>"""
    )
    opaque_1024_bytes = page.screenshot(omit_background=False)
    ctx.close()

    save_rgb_png(opaque_1024_bytes, ICONS_DIR / "store-icon-1024-opaque.png", (1024, 1024))
    save_rgb_png(opaque_1024_bytes, ICONS_DIR / "store-icon-512-opaque.png", (512, 512))
    save_rgb_png(opaque_1024_bytes, ICONS_DIR / "apple-touch-icon.png", (180, 180))

    return (ICONS_DIR / "icon-512.png").read_bytes()


def capture_lab_view(
    browser,
    tab: str,
    viewport: dict[str, int],
    scale: int = 2,
    preset_id: str | None = None,
    extra_css: str = "",
) -> bytes:
    """Capture a live dark-mode screenshot of demo/prism_interactive_lab.html."""
    ctx = browser.new_context(
        viewport=viewport,
        device_scale_factor=scale,
        color_scheme="dark",
    )
    page = ctx.new_page()
    page.goto(LAB_HTML.as_uri(), wait_until="networkidle")
    page.add_style_tag(
        content=f"""
        ::-webkit-scrollbar {{ display: none !important; }}
        html, body {{ overflow: hidden !important; }}
        {extra_css}
        """
    )
    if tab != "guide":
        page.click(f'button.tab[data-tab="{tab}"]')
    if preset_id:
        page.click(f"#{preset_id}")
    page.wait_for_timeout(150)
    buf = page.screenshot(full_page=False)
    ctx.close()
    return buf


def render_html_to_rgb_png(
    browser,
    html_content: str,
    width: int,
    height: int,
    dest: Path,
    scale: int = 2,
) -> None:
    ctx = browser.new_context(
        viewport={"width": width, "height": height},
        device_scale_factor=scale,
        color_scheme="dark",
    )
    page = ctx.new_page()
    page.set_content(html_content, wait_until="load")
    page.wait_for_timeout(120)
    buf = page.screenshot(full_page=False)
    ctx.close()
    save_rgb_png(buf, dest, (width, height))


def build_desktop_store_shot_html(
    icon_uri: str,
    app_uri: str,
    step_badge: str,
    headline: str,
    subline: str,
    window_title: str,
    pills: list[str],
) -> str:
    pills_html = "".join(f'<span class="pill">{html.escape(p)}</span>' for p in pills)
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1920px; height: 1080px; overflow: hidden;
    font-family: {FONT_SANS}; color: #EEF2FF;
    background:
      radial-gradient(circle at 14% 12%, rgba(56, 189, 248, 0.24), transparent 38%),
      radial-gradient(circle at 86% 10%, rgba(52, 211, 153, 0.20), transparent 36%),
      radial-gradient(circle at 50% 95%, rgba(91, 140, 255, 0.22), transparent 46%),
      linear-gradient(155deg, #070C1B 0%, #0C1530 52%, #091126 100%);
    display: flex; flex-direction: column; align-items: center;
    padding: 36px 72px 34px;
  }}
  .top-header {{
    width: 100%; max-width: 1620px;
    display: flex; align-items: center; justify-content: space-between;
    margin-bottom: 24px; gap: 28px;
  }}
  .brand-left {{ display: flex; align-items: center; gap: 22px; }}
  .app-icon {{
    width: 82px; height: 82px; border-radius: 20px;
    box-shadow: 0 12px 34px rgba(56, 189, 248, 0.28);
    flex-shrink: 0;
  }}
  .eyebrow {{
    display: inline-block;
    font-size: 15px; font-weight: 700; letter-spacing: 0.04em;
    color: #38BDF8; background: rgba(56, 189, 248, 0.14);
    border: 1px solid rgba(56, 189, 248, 0.32);
    padding: 4px 13px; border-radius: 999px; margin-bottom: 8px;
  }}
  h1 {{
    font-size: 38px; font-weight: 800; letter-spacing: -0.025em;
    color: #F8FAFC; line-height: 1.18;
  }}
  .subline {{
    margin-top: 6px; font-size: 18px; color: #A5B4D4; font-weight: 500;
  }}
  .pills {{
    display: flex; flex-wrap: wrap; gap: 10px; justify-content: flex-end; max-width: 480px;
  }}
  .pill {{
    font-size: 15px; font-weight: 700; color: #E0F2FE;
    background: rgba(19, 26, 46, 0.85);
    border: 1px solid rgba(91, 140, 255, 0.36);
    padding: 8px 16px; border-radius: 999px;
    white-space: nowrap;
  }}
  .window {{
    width: 100%; max-width: 1520px; flex: 1;
    background: #0B1020;
    border-radius: 18px;
    border: 1.5px solid rgba(148, 163, 184, 0.26);
    box-shadow: 0 32px 80px rgba(2, 6, 23, 0.72), 0 0 0 1px rgba(56, 189, 248, 0.12);
    overflow: hidden;
    display: flex; flex-direction: column;
  }}
  .win-bar {{
    height: 40px; flex-shrink: 0;
    background: linear-gradient(180deg, #16203B 0%, #11192E 100%);
    border-bottom: 1px solid rgba(148, 163, 184, 0.18);
    display: flex; align-items: center; padding: 0 18px; position: relative;
  }}
  .dots {{ display: flex; gap: 9px; }}
  .dot {{ width: 12px; height: 12px; border-radius: 50%; }}
  .dot.r {{ background: #FB7185; }}
  .dot.y {{ background: #FBBF24; }}
  .dot.g {{ background: #34D399; }}
  .win-title {{
    position: absolute; left: 50%; transform: translateX(-50%);
    font-family: {FONT_MONO}; font-size: 13px; color: #94A3B8; font-weight: 600;
  }}
  .win-body {{
    flex: 1; background: #0B1020;
    display: flex; align-items: center; justify-content: center;
    overflow: hidden;
  }}
  .win-body img {{
    width: 100%; height: 100%; object-fit: contain; display: block;
  }}
</style>
</head>
<body>
  <div class="top-header">
    <div class="brand-left">
      <img class="app-icon" src="{icon_uri}" alt="PRISM" />
      <div>
        <div class="eyebrow">{html.escape(step_badge)}</div>
        <h1>{html.escape(headline)}</h1>
        <p class="subline">{html.escape(subline)}</p>
      </div>
    </div>
    <div class="pills">{pills_html}</div>
  </div>
  <div class="window">
    <div class="win-bar">
      <div class="dots"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span></div>
      <div class="win-title">{html.escape(window_title)}</div>
    </div>
    <div class="win-body">
      <img src="{app_uri}" alt="App UI" />
    </div>
  </div>
</body>
</html>"""


def capture_prism_demo_output() -> str:
    """Run compiled prism-demo binary to capture real live CLI output."""
    if PRISM_DEMO_BIN.exists():
        res = subprocess.run(
            [str(PRISM_DEMO_BIN)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )
        return res.stdout
    return "PRISM v1.1.0 native CLI demo output unavailable"


def format_terminal_html(raw_output: str) -> str:
    """Pick clean key sections of prism-demo output and colorize for crisp terminal display."""
    lines = raw_output.splitlines()
    # Keep header, first 4 datasets (CSV, JSON, Log, Float32+ELF), and tamper check
    selected: list[str] = []
    skip_section = False
    for ln in lines:
        if "한글 + 영문 혼합" in ln or "암호화 수준의 난수" in ln:
            skip_section = True
            continue
        if ln.startswith("▶ ") or ln.startswith("===") or "1비트 변조" in ln:
            skip_section = False
        if skip_section:
            continue
        if ln.strip() == "" and selected and selected[-1].strip() == "":
            continue
        selected.append(ln)
    # Cap to clean fitting length
    selected = selected[:31]

    out_spans: list[str] = []
    for ln in selected:
        esc = html.escape(ln)
        if ln.startswith("===") or "PRISM v" in ln:
            out_spans.append(f'<span class="t-cyan">{esc}</span>')
        elif ln.startswith("▶"):
            out_spans.append(f'<span class="t-head">{esc}</span>')
        elif "PRISM -9" in ln:
            out_spans.append(f'<span class="t-green">{esc}</span>')
        elif "PRISM -3" in ln:
            out_spans.append(f'<span class="t-blue">{esc}</span>')
        elif "PASS" in ln or "차단" in ln or "100%" in ln:
            out_spans.append(f'<span class="t-emerald">{esc}</span>')
        else:
            out_spans.append(f'<span class="t-dim">{esc}</span>')
    return "\n".join(out_spans)


def build_sdk_cli_shot_html(icon_uri: str, demo_out: str) -> str:
    term_html = format_terminal_html(demo_out)
    sdks = [
        (
            "Python",
            "#38BDF8",
            "prism_codec-1.1.0-py3-none-any.whl",
            "pip install prism_codec-1.1.0-py3-none-any.whl",
            "c = prism.compress(raw, level=3)",
        ),
        (
            "Java / Kotlin",
            "#FB923C",
            "prism-codec-1.1.0.jar",
            "Fat-Native JAR (Java 8+ · Win/Mac/Linux JNI 내장)",
            "byte[] c = Prism.compress(raw, 3);",
        ),
        (
            "C# / .NET 8+",
            "#A78BFA",
            "MinaryHub.Prism.1.1.0.nupkg",
            "dotnet add package MinaryHub.Prism --version 1.1.0",
            "var c = PrismCodec.Compress(raw, Balanced);",
        ),
        (
            "C++17 / C",
            "#60A5FA",
            "prism-cpp-1.1.0-{linux,win,macos}",
            "include/prism.hpp + CMake Prism::PrismCodec",
            "auto c = prism::compress(raw, Level::Balanced);",
        ),
        (
            "Rust",
            "#34D399",
            "prism-codec-1.1.0.crate",
            'prism-codec = { git = ".../PRISM", tag = "v1.1.0" }',
            "let c = prism_codec::compress(raw, &opts);",
        ),
    ]
    sdk_cards = []
    for lang, color, artifact, install, snippet in sdks:
        sdk_cards.append(
            f"""<div class="sdk-card">
              <div class="sdk-top">
                <span class="sdk-lang" style="color:{color}">{html.escape(lang)}</span>
                <span class="sdk-file">{html.escape(artifact)}</span>
              </div>
              <div class="sdk-install">{html.escape(install)}</div>
              <div class="sdk-code">{html.escape(snippet)}</div>
            </div>"""
        )

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1920px; height: 1080px; overflow: hidden;
    font-family: {FONT_SANS}; color: #EEF2FF;
    background:
      radial-gradient(circle at 12% 14%, rgba(56, 189, 248, 0.22), transparent 36%),
      radial-gradient(circle at 88% 12%, rgba(167, 139, 250, 0.20), transparent 36%),
      radial-gradient(circle at 50% 95%, rgba(52, 211, 153, 0.18), transparent 45%),
      linear-gradient(155deg, #070C1B 0%, #0C1530 52%, #091126 100%);
    display: flex; flex-direction: column; align-items: center;
    padding: 36px 68px 34px;
  }}
  .top-header {{
    width: 100%; max-width: 1784px;
    display: flex; align-items: center; justify-content: space-between;
    margin-bottom: 24px; gap: 24px;
  }}
  .brand-left {{ display: flex; align-items: center; gap: 22px; }}
  .app-icon {{ width: 82px; height: 82px; border-radius: 20px; box-shadow: 0 12px 34px rgba(56,189,248,0.28); }}
  .eyebrow {{
    display: inline-block; font-size: 15px; font-weight: 700; color: #34D399;
    background: rgba(52, 211, 153, 0.14); border: 1px solid rgba(52, 211, 153, 0.34);
    padding: 4px 13px; border-radius: 999px; margin-bottom: 8px;
  }}
  h1 {{ font-size: 38px; font-weight: 800; letter-spacing: -0.025em; color: #F8FAFC; line-height: 1.18; }}
  .subline {{ margin-top: 6px; font-size: 18px; color: #A5B4D4; font-weight: 500; }}
  .pills {{ display: flex; gap: 10px; }}
  .pill {{
    font-size: 15px; font-weight: 700; color: #E0F2FE;
    background: rgba(19, 26, 46, 0.85); border: 1px solid rgba(91, 140, 255, 0.36);
    padding: 8px 16px; border-radius: 999px;
  }}
  .split {{
    width: 100%; max-width: 1784px; flex: 1;
    display: grid; grid-template-columns: 1.28fr 0.72fr; gap: 24px;
    min-height: 0;
  }}
  .term {{
    background: #080D1C;
    border: 1.5px solid rgba(148, 163, 184, 0.25);
    border-radius: 18px;
    box-shadow: 0 28px 70px rgba(2, 6, 23, 0.65);
    display: flex; flex-direction: column; overflow: hidden;
  }}
  .win-bar {{
    height: 40px; flex-shrink: 0;
    background: linear-gradient(180deg, #16203B 0%, #11192E 100%);
    border-bottom: 1px solid rgba(148, 163, 184, 0.18);
    display: flex; align-items: center; padding: 0 18px; position: relative;
  }}
  .dots {{ display: flex; gap: 9px; }}
  .dot {{ width: 12px; height: 12px; border-radius: 50%; }}
  .dot.r {{ background: #FB7185; }} .dot.y {{ background: #FBBF24; }} .dot.g {{ background: #34D399; }}
  .win-title {{
    position: absolute; left: 50%; transform: translateX(-50%);
    font-family: {FONT_MONO}; font-size: 13px; color: #94A3B8; font-weight: 600;
  }}
  .term-body {{
    flex: 1; padding: 16px 20px; overflow: hidden;
    font-family: {FONT_MONO}; font-size: 12.6px; line-height: 1.56;
    white-space: pre;
  }}
  .prompt {{ color: #38BDF8; font-weight: 700; margin-bottom: 8px; display: block; }}
  .t-cyan {{ color: #38BDF8; font-weight: 700; }}
  .t-head {{ color: #F8FAFC; font-weight: 700; }}
  .t-green {{ color: #34D399; font-weight: 700; }}
  .t-blue {{ color: #93C5FD; }}
  .t-emerald {{ color: #6EE7B7; font-weight: 700; }}
  .t-dim {{ color: #94A3B8; }}

  .sdk-col {{
    display: flex; flex-direction: column; justify-content: space-between; gap: 14px;
  }}
  .sdk-card {{
    background: rgba(19, 26, 46, 0.92);
    border: 1.5px solid rgba(91, 140, 255, 0.25);
    border-radius: 14px; padding: 15px 18px;
    box-shadow: 0 12px 30px rgba(2, 6, 23, 0.45);
  }}
  .sdk-top {{
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    margin-bottom: 7px;
  }}
  .sdk-lang {{ font-size: 19px; font-weight: 800; }}
  .sdk-file {{
    font-family: {FONT_MONO}; font-size: 12.5px; color: #CBD5E1;
    background: rgba(11, 16, 32, 0.9); border: 1px solid rgba(148, 163, 184, 0.24);
    padding: 3px 9px; border-radius: 7px;
  }}
  .sdk-install {{ font-size: 13px; color: #94A3B8; margin-bottom: 8px; font-family: {FONT_MONO}; }}
  .sdk-code {{
    font-family: {FONT_MONO}; font-size: 13.5px; color: #E2E8F0;
    background: #080D1C; border: 1px solid rgba(56, 189, 248, 0.22);
    padding: 8px 11px; border-radius: 8px;
  }}
</style>
</head>
<body>
  <div class="top-header">
    <div class="brand-left">
      <img class="app-icon" src="{icon_uri}" alt="PRISM" />
      <div>
        <div class="eyebrow">04 · DEVELOPER SDK &amp; NATIVE CLI</div>
        <h1>5개 언어 단일 파일 SDK &amp; 네이티브 CLI 분석기</h1>
        <p class="subline">별도 컴파일 없이 .whl · .jar · .nupkg · C++17 · .crate 파일만 가져다 즉시 개발에 연동</p>
      </div>
    </div>
    <div class="pills">
      <span class="pill">Zero Dependencies</span>
      <span class="pill">Win · Mac · Linux</span>
    </div>
  </div>
  <div class="split">
    <div class="term">
      <div class="win-bar">
        <div class="dots"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span></div>
        <div class="win-title">zsh — ./prism-demo (Live Native Showcase)</div>
      </div>
      <div class="term-body"><span class="prompt">$ prism-demo</span>{term_html}</div>
    </div>
    <div class="sdk-col">
      {"".join(sdk_cards)}
    </div>
  </div>
</body>
</html>"""


def build_mobile_store_shot_html(
    icon_uri: str,
    app_uri: str,
    eyebrow: str,
    headline: str,
    subline: str,
    chips: list[str],
) -> str:
    chips_html = "".join(f'<span class="chip">{html.escape(c)}</span>' for c in chips)
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1080px; height: 1920px; overflow: hidden;
    font-family: {FONT_SANS}; color: #EEF2FF;
    background:
      radial-gradient(circle at 20% 10%, rgba(56, 189, 248, 0.28), transparent 40%),
      radial-gradient(circle at 82% 14%, rgba(52, 211, 153, 0.22), transparent 36%),
      radial-gradient(circle at 50% 92%, rgba(91, 140, 255, 0.24), transparent 44%),
      linear-gradient(168deg, #070C1B 0%, #0D1733 50%, #091125 100%);
    display: flex; flex-direction: column; align-items: center;
    padding: 58px 56px 44px;
  }}
  .header {{
    width: 100%; text-align: center; margin-bottom: 34px;
  }}
  .brand-pill {{
    display: inline-flex; align-items: center; gap: 12px;
    background: rgba(19, 26, 46, 0.86);
    border: 1px solid rgba(56, 189, 248, 0.34);
    padding: 8px 20px 8px 10px; border-radius: 999px;
    margin-bottom: 20px;
  }}
  .brand-pill img {{ width: 38px; height: 38px; border-radius: 9px; }}
  .brand-pill span {{ font-size: 18px; font-weight: 700; color: #38BDF8; letter-spacing: 0.03em; }}
  h1 {{
    font-size: 52px; font-weight: 800; letter-spacing: -0.03em;
    line-height: 1.22; color: #F8FAFC;
  }}
  .subline {{
    margin-top: 14px; font-size: 24px; color: #A5B4D4; font-weight: 500;
  }}
  .chips {{
    display: flex; justify-content: center; gap: 12px; margin-top: 20px; flex-wrap: wrap;
  }}
  .chip {{
    font-size: 18px; font-weight: 700; color: #D1FAE5;
    background: rgba(16, 185, 129, 0.16);
    border: 1px solid rgba(52, 211, 153, 0.38);
    padding: 7px 18px; border-radius: 999px;
  }}
  .phone {{
    width: 780px; flex: 1;
    background: #090E1C;
    border-radius: 56px;
    border: 8px solid #243354;
    box-shadow:
      0 40px 96px rgba(2, 6, 23, 0.82),
      0 0 0 2px rgba(148, 163, 184, 0.25),
      inset 0 0 0 2px rgba(255, 255, 255, 0.05);
    display: flex; flex-direction: column; overflow: hidden;
  }}
  .status-bar {{
    height: 48px; flex-shrink: 0;
    background: #0B1020;
    display: flex; align-items: center; justify-content: space-between;
    padding: 0 36px; font-size: 17px; font-weight: 700; color: #E2E8F0;
    position: relative;
  }}
  .notch {{
    position: absolute; left: 50%; top: 12px; transform: translateX(-50%);
    width: 148px; height: 26px; background: #020617; border-radius: 999px;
  }}
  .screen {{
    flex: 1; background: #0B1020; overflow: hidden;
    display: flex; align-items: flex-start; justify-content: center;
  }}
  .screen img {{ width: 100%; height: 100%; object-fit: cover; object-position: top center; display: block; }}
  .home-bar-wrap {{
    height: 28px; flex-shrink: 0; background: #0B1020;
    display: flex; align-items: center; justify-content: center;
  }}
  .home-bar {{
    width: 180px; height: 6px; border-radius: 999px; background: rgba(148, 163, 184, 0.45);
  }}
</style>
</head>
<body>
  <div class="header">
    <div class="brand-pill">
      <img src="{icon_uri}" alt="PRISM" />
      <span>{html.escape(eyebrow)}</span>
    </div>
    <h1>{headline}</h1>
    <p class="subline">{html.escape(subline)}</p>
    <div class="chips">{chips_html}</div>
  </div>
  <div class="phone">
    <div class="status-bar">
      <span>9:41</span>
      <div class="notch"></div>
      <span>5G · 100%</span>
    </div>
    <div class="screen">
      <img src="{app_uri}" alt="Mobile Screen" />
    </div>
    <div class="home-bar-wrap"><div class="home-bar"></div></div>
  </div>
</body>
</html>"""


def build_feature_graphic_html(icon_uri: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1024px; height: 500px; overflow: hidden;
    font-family: {FONT_SANS}; color: #EEF2FF;
    background:
      radial-gradient(circle at 18% 50%, rgba(56, 189, 248, 0.30), transparent 44%),
      radial-gradient(circle at 86% 24%, rgba(52, 211, 153, 0.24), transparent 40%),
      radial-gradient(circle at 82% 88%, rgba(167, 139, 250, 0.22), transparent 42%),
      linear-gradient(135deg, #070C1B 0%, #0E1938 56%, #0B1530 100%);
    display: flex; align-items: center; justify-content: space-between;
    padding: 52px 62px; gap: 46px; position: relative;
  }}
  .grid-overlay {{
    position: absolute; inset: 0;
    background-image:
      linear-gradient(rgba(148, 163, 184, 0.05) 1px, transparent 1px),
      linear-gradient(90deg, rgba(148, 163, 184, 0.05) 1px, transparent 1px);
    background-size: 48px 48px;
    pointer-events: none;
  }}
  .icon-wrap {{
    position: relative; z-index: 1; flex-shrink: 0;
  }}
  .icon-wrap img {{
    width: 248px; height: 248px; border-radius: 56px;
    box-shadow: 0 24px 64px rgba(56, 189, 248, 0.34), 0 0 0 2px rgba(148, 163, 184, 0.20);
  }}
  .copy {{
    position: relative; z-index: 1; flex: 1;
  }}
  .badge {{
    display: inline-block;
    font-size: 14px; font-weight: 800; letter-spacing: 0.05em;
    color: #34D399; background: rgba(52, 211, 153, 0.14);
    border: 1px solid rgba(52, 211, 153, 0.38);
    padding: 5px 14px; border-radius: 999px; margin-bottom: 14px;
  }}
  h1 {{
    font-size: 44px; font-weight: 900; letter-spacing: -0.03em;
    line-height: 1.15; color: #FFFFFF; margin-bottom: 12px;
  }}
  h1 span {{ color: #38BDF8; }}
  .desc {{
    font-size: 19px; color: #B6C5E6; line-height: 1.48; margin-bottom: 22px; font-weight: 500;
  }}
  .metrics {{
    display: flex; gap: 12px; margin-bottom: 18px;
  }}
  .metric {{
    background: rgba(15, 23, 48, 0.86);
    border: 1px solid rgba(91, 140, 255, 0.32);
    border-radius: 12px; padding: 10px 16px;
  }}
  .metric strong {{ display: block; font-size: 22px; color: #34D399; font-weight: 800; }}
  .metric span {{ font-size: 12px; color: #94A3B8; font-weight: 600; }}
  .langs {{ display: flex; flex-wrap: wrap; gap: 8px; }}
  .lang {{
    font-size: 13px; font-weight: 700; color: #E0F2FE;
    background: rgba(56, 189, 248, 0.15);
    border: 1px solid rgba(56, 189, 248, 0.34);
    padding: 5px 12px; border-radius: 999px;
  }}
</style>
</head>
<body>
  <div class="grid-overlay"></div>
  <div class="icon-wrap">
    <img src="{icon_uri}" alt="PRISM Icon" />
  </div>
  <div class="copy">
    <div class="badge">PRISM v1.1.0 · 100% LOSSLESS CODEC</div>
    <h1>차세대 <span>무손실 고압축</span> 엔진</h1>
    <p class="desc">원본 100% 비트 일치 복원 · SHA-256 무결성 검증 · 외부 의존성 0개</p>
    <div class="metrics">
      <div class="metric"><strong>8.11x</strong><span>평균 압축률 (0.986 bpb)</span></div>
      <div class="metric"><strong>40.9x</strong><span>IoT 센서 CSV 최대</span></div>
      <div class="metric"><strong>35.0x</strong><span>API JSON 텔레메트리</span></div>
    </div>
    <div class="langs">
      <span class="lang">C++17</span>
      <span class="lang">Rust</span>
      <span class="lang">Java / Kotlin</span>
      <span class="lang">C# / .NET</span>
      <span class="lang">Python</span>
    </div>
  </div>
</body>
</html>"""


def build_social_preview_html(icon_uri: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1280px; height: 640px; overflow: hidden;
    font-family: {FONT_SANS}; color: #EEF2FF;
    background:
      radial-gradient(circle at 14% 22%, rgba(56, 189, 248, 0.28), transparent 40%),
      radial-gradient(circle at 86% 18%, rgba(52, 211, 153, 0.22), transparent 38%),
      radial-gradient(circle at 72% 92%, rgba(167, 139, 250, 0.20), transparent 42%),
      linear-gradient(140deg, #070C1B 0%, #0E1938 55%, #0A132C 100%);
    padding: 68px 82px;
    display: flex; flex-direction: column; justify-content: space-between;
    position: relative;
  }}
  .grid-overlay {{
    position: absolute; inset: 0;
    background-image:
      linear-gradient(rgba(148, 163, 184, 0.045) 1px, transparent 1px),
      linear-gradient(90deg, rgba(148, 163, 184, 0.045) 1px, transparent 1px);
    background-size: 56px 56px;
    pointer-events: none;
  }}
  .top {{
    position: relative; z-index: 1;
    display: flex; align-items: center; gap: 36px;
  }}
  .logo {{
    width: 168px; height: 168px; border-radius: 38px;
    box-shadow: 0 22px 58px rgba(56, 189, 248, 0.34);
    flex-shrink: 0;
  }}
  .repo-tag {{
    font-family: {FONT_MONO}; font-size: 18px; font-weight: 700;
    color: #38BDF8; margin-bottom: 10px;
  }}
  h1 {{
    font-size: 54px; font-weight: 900; letter-spacing: -0.03em;
    line-height: 1.12; color: #FFFFFF; margin-bottom: 12px;
  }}
  .sub {{
    font-size: 22px; color: #B4C4E4; font-weight: 500;
  }}
  .cards {{
    position: relative; z-index: 1;
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 18px;
  }}
  .card {{
    background: rgba(15, 23, 48, 0.88);
    border: 1.5px solid rgba(91, 140, 255, 0.32);
    border-radius: 16px; padding: 18px 20px;
  }}
  .card .val {{
    font-size: 34px; font-weight: 900; color: #34D399; letter-spacing: -0.02em;
  }}
  .card .lbl {{ font-size: 15px; font-weight: 700; color: #F1F5F9; margin-top: 4px; }}
  .card .sublbl {{ font-size: 13px; color: #94A3B8; margin-top: 3px; font-family: {FONT_MONO}; }}
  .footer {{
    position: relative; z-index: 1;
    display: flex; align-items: center; justify-content: space-between;
  }}
  .langs {{ display: flex; gap: 10px; }}
  .lang {{
    font-size: 15px; font-weight: 700; color: #E0F2FE;
    background: rgba(56, 189, 248, 0.14);
    border: 1px solid rgba(56, 189, 248, 0.34);
    padding: 7px 16px; border-radius: 999px;
  }}
  .license {{
    font-family: {FONT_MONO}; font-size: 15px; color: #94A3B8; font-weight: 600;
  }}
</style>
</head>
<body>
  <div class="grid-overlay"></div>
  <div class="top">
    <img class="logo" src="{icon_uri}" alt="PRISM" />
    <div>
      <div class="repo-tag">github.com/MinaryHub/PRISM · v1.1.0</div>
      <h1>PRISM Lossless Compression Engine</h1>
      <p class="sub">ASTD 구조 분해 + 64-bit LZ-rANS + 10-모델 CM-ARC · 5개 언어 단일 배포 라이브러리</p>
    </div>
  </div>
  <div class="cards">
    <div class="card"><div class="val">40.9x</div><div class="lbl">IoT 센서 CSV</div><div class="sublbl">0.196 bpb · SHA-256 OK</div></div>
    <div class="card"><div class="val">35.0x</div><div class="lbl">API NDJSON</div><div class="sublbl">0.229 bpb · Skeleton Col</div></div>
    <div class="card"><div class="val">28.4x</div><div class="lbl">한글·영문 문서</div><div class="sublbl">0.281 bpb · Neural CM</div></div>
    <div class="card"><div class="val">8.11x</div><div class="lbl">6종 코퍼스 통합</div><div class="sublbl">0.986 bpb · Beats xz -9</div></div>
  </div>
  <div class="footer">
    <div class="langs">
      <span class="lang">C++17</span>
      <span class="lang">Rust</span>
      <span class="lang">Java / Kotlin (.jar)</span>
      <span class="lang">C# / .NET (.nupkg)</span>
      <span class="lang">Python (.whl)</span>
    </div>
    <div class="license">MIT / Apache-2.0 · Zero Dependencies</div>
  </div>
</body>
</html>"""


def verify_outputs() -> None:
    expected_rgba = {
        ICONS_DIR / f"icon-{sz}.png": (sz, sz)
        for sz in (1024, 512, 256, 192, 128, 64, 48, 32, 16)
    }
    expected_rgb = {
        ICONS_DIR / "store-icon-1024-opaque.png": (1024, 1024),
        ICONS_DIR / "store-icon-512-opaque.png": (512, 512),
        ICONS_DIR / "apple-touch-icon.png": (180, 180),
        SHOTS_DIR / "feature-graphic-1024x500.png": (1024, 500),
        SHOTS_DIR / "social-preview-1280x640.png": (1280, 640),
        SHOTS_DIR / "01-overview-1920x1080.png": (1920, 1080),
        SHOTS_DIR / "02-live-decomposition-1920x1080.png": (1920, 1080),
        SHOTS_DIR / "03-benchmarks-1920x1080.png": (1920, 1080),
        SHOTS_DIR / "04-sdk-and-cli-1920x1080.png": (1920, 1080),
        SHOTS_DIR / "mobile-01-lab-1080x1920.png": (1080, 1920),
        SHOTS_DIR / "mobile-02-benchmarks-1080x1920.png": (1080, 1920),
    }

    for path, size in expected_rgba.items():
        assert path.exists() and path.stat().st_size > 300, f"Missing/tiny: {path}"
        with Image.open(path) as im:
            assert im.size == size, f"{path}: expected {size}, got {im.size}"
            assert im.mode == "RGBA", f"{path}: expected RGBA, got {im.mode}"

    ico_path = ICONS_DIR / "prism.ico"
    assert ico_path.exists() and ico_path.stat().st_size > 2000, "Invalid prism.ico"

    for path, size in expected_rgb.items():
        assert path.exists() and path.stat().st_size > 4000, f"Missing/tiny: {path}"
        with Image.open(path) as im:
            assert im.size == size, f"{path}: expected {size}, got {im.size}"
            assert im.mode == "RGB", f"{path}: expected opaque RGB (no alpha), got {im.mode}"

    print(
        f"Verified {len(expected_rgba)} RGBA icons, prism.ico, "
        f"3 opaque store icons, and {len(expected_rgb) - 3} store screenshots/banners!"
    )


def main() -> None:
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    demo_out = capture_prism_demo_output()

    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME_PATH,
            args=["--no-sandbox", "--disable-gpu"],
        )
        try:
            icon_512_bytes = render_icons(browser)
            icon_uri = to_data_uri(icon_512_bytes)

            # Desktop live UI captures of demo/prism_interactive_lab.html
            desk_css = """
            .wrap { max-width: 1200px !important; padding: 18px 24px 16px !important; }
            header { padding-bottom: 12px !important; margin-bottom: 14px !important; }
            .card { padding: 14px 18px !important; margin-bottom: 12px !important; }
            textarea { min-height: 220px !important; }
            """
            lab_desk_css = desk_css + """
            .stream-box { padding: 6px 10px !important; margin-bottom: 5px !important; font-size: 11.5px !important; line-height: 1.38 !important; }
            .stream-title { margin-bottom: 2px !important; font-size: 11.5px !important; }
            textarea { min-height: 315px !important; font-size: 12px !important; }
            """
            shot1_app = capture_lab_view(browser, "guide", {"width": 1240, "height": 685}, scale=2, extra_css=desk_css)
            shot2_app = capture_lab_view(
                browser, "lab", {"width": 1240, "height": 685}, scale=2, preset_id="preset-csv", extra_css=lab_desk_css
            )
            shot3_app = capture_lab_view(browser, "bench", {"width": 1240, "height": 685}, scale=2, extra_css=desk_css)

            # Render 4 Desktop/Web Store 1920x1080 screenshots
            render_html_to_rgb_png(
                browser,
                build_desktop_store_shot_html(
                    icon_uri,
                    to_data_uri(shot1_app),
                    "01 · OVERVIEW & 5-LANGUAGE SDK",
                    "원본 100% 비트 일치 · 평균 8.11배 차세대 무손실 압축",
                    "기존 gzip 대비 절반 이하, 최고급 xz보다 37% 더 작게 — 3단계 구조 분해 + 예측 압축",
                    "PRISM v1.1.0 — 인터랙티브 무손실 압축 체험실 (개요)",
                    ["평균 8.11배 압축", "SHA-256 무손실", "5개 언어 SDK"],
                ),
                1920,
                1080,
                SHOTS_DIR / "01-overview-1920x1080.png",
                scale=1,
            )

            render_html_to_rgb_png(
                browser,
                build_desktop_store_shot_html(
                    icon_uri,
                    to_data_uri(shot2_app),
                    "02 · LIVE ASTD STRUCTURAL DECOMPOSITION",
                    "CSV · JSON · 로그 자동 구조 분해 (실시간 시뮬레이터)",
                    "데이터 타입을 자동 감지해 헤더·수치 변화량(Δ)·범주 스트림으로 나누어 엔트로피를 급감시킵니다",
                    "PRISM v1.1.0 — 실시간 ASTD 구조 분해 시뮬레이터",
                    ["IoT CSV 40.9x", "NDJSON 35.0x", "오프라인 즉시 체험"],
                ),
                1920,
                1080,
                SHOTS_DIR / "02-live-decomposition-1920x1080.png",
                scale=1,
            )

            render_html_to_rgb_png(
                browser,
                build_desktop_store_shot_html(
                    icon_uri,
                    to_data_uri(shot3_app),
                    "03 · 7-CORPUS VERIFIED BENCHMARKS",
                    "gzip · zstd · brotli · xz 대비 전 영역 압도적 압축률",
                    "IoT CSV · 웹 JSON · 서버 로그 · Float32 텐서 · 소스코드 · 한글 문서 6종 모두 1위 달성",
                    "PRISM v1.1.0 — 7종 코퍼스 실측 벤치마크 탐색기",
                    ["0.986 bpb 통합 1위", "난수 비팽창 보장", "100% SHA-256 검증"],
                ),
                1920,
                1080,
                SHOTS_DIR / "03-benchmarks-1920x1080.png",
                scale=1,
            )

            render_html_to_rgb_png(
                browser,
                build_sdk_cli_shot_html(icon_uri, demo_out),
                1920,
                1080,
                SHOTS_DIR / "04-sdk-and-cli-1920x1080.png",
                scale=1,
            )

            # Mobile live UI captures of demo/prism_interactive_lab.html
            mob_css = """
            .wrap { padding: 10px 11px 12px !important; }
            header { gap: 8px !important; padding-bottom: 10px !important; margin-bottom: 10px !important; }
            .badges { gap: 5px !important; margin-bottom: 6px !important; }
            .badge { font-size: 10.5px !important; padding: 2px 8px !important; }
            h1 { font-size: 17px !important; }
            .sub { font-size: 11px !important; margin-top: 3px !important; }
            .brand-icon { width: 36px !important; height: 36px !important; }
            .tabs { width: 100%; justify-content: space-between; padding: 3px !important; }
            .tab { flex: 1; text-align: center; padding: 5px 4px !important; font-size: 11px !important; }
            .card { padding: 11px !important; margin-bottom: 8px !important; }
            h2 { font-size: 14.5px !important; margin-bottom: 5px !important; }
            h3 { font-size: 12.5px !important; margin-bottom: 5px !important; }
            p { font-size: 11.5px !important; margin-bottom: 6px !important; }
            .controls { gap: 6px !important; margin-bottom: 8px !important; }
            .btn { padding: 5px 9px !important; font-size: 11px !important; }
            .grid-2 { grid-template-columns: 1fr !important; gap: 8px !important; }
            textarea { min-height: 108px !important; height: 112px !important; font-size: 10px !important; line-height: 1.38 !important; padding: 7px !important; }
            .stream-box { font-size: 10px !important; padding: 7px 8px !important; margin-bottom: 6px !important; line-height: 1.38 !important; }
            .stream-title { font-size: 10.5px !important; margin-bottom: 2px !important; }
            .pill { font-size: 9.5px !important; padding: 1px 6px !important; }
            .bar-row { grid-template-columns: 68px 1fr 106px !important; gap: 6px !important; font-size: 10.5px !important; margin-bottom: 5px !important; }
            .bar-track { height: 14px !important; }
            table { font-size: 8.6px !important; width: 100% !important; }
            th, td { padding: 4.5px 2px !important; white-space: nowrap !important; }
            """
            mob1_app = capture_lab_view(
                browser, "lab", {"width": 412, "height": 745}, scale=2, preset_id="preset-json", extra_css=mob_css
            )
            mob2_app = capture_lab_view(
                browser, "bench", {"width": 438, "height": 790}, scale=2, extra_css=mob_css
            )

            render_html_to_rgb_png(
                browser,
                build_mobile_store_shot_html(
                    icon_uri,
                    to_data_uri(mob1_app),
                    "PRISM v1.1.0 · LIVE SIMULATOR",
                    "JSON · CSV 구조를<br>실시간으로 자동 분해",
                    "공통 스켈레톤 분리 + 수치 변화량(Δ) 인코딩 즉시 확인",
                    ["NDJSON 35.0x", "IoT CSV 40.9x", "100% 무손실"],
                ),
                1080,
                1920,
                SHOTS_DIR / "mobile-01-lab-1080x1920.png",
                scale=1,
            )

            render_html_to_rgb_png(
                browser,
                build_mobile_store_shot_html(
                    icon_uri,
                    to_data_uri(mob2_app),
                    "PRISM v1.1.0 · BENCHMARKS",
                    "전 영역 1위 달성<br>평균 8.11배 압축",
                    "gzip · zstd · brotli · xz 실측 비교 및 SHA-256 무결성 검증",
                    ["0.986 bpb", "6종 전체 1위", "5개 언어 SDK"],
                ),
                1080,
                1920,
                SHOTS_DIR / "mobile-02-benchmarks-1080x1920.png",
                scale=1,
            )

            # Banners: Google Play Feature Graphic (1024x500) & GitHub Social Preview (1280x640)
            render_html_to_rgb_png(
                browser,
                build_feature_graphic_html(icon_uri),
                1024,
                500,
                SHOTS_DIR / "feature-graphic-1024x500.png",
                scale=2,
            )
            render_html_to_rgb_png(
                browser,
                build_social_preview_html(icon_uri),
                1280,
                640,
                SHOTS_DIR / "social-preview-1280x640.png",
                scale=2,
            )
        finally:
            browser.close()

    verify_outputs()


if __name__ == "__main__":
    main()
