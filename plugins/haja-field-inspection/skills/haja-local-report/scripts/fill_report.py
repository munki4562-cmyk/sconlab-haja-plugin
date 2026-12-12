#!/usr/bin/env python3
"""하자예방지원점검 보고서 로컬 렌더러 (초안).

AI는 report.json의 칸만 채운다. 좌표·글꼴·색·사진 배치는 이 스크립트가
서버 렌더러(capture-api/src/inspection-report-builder.mjs, ppt_design_contract_v1)와
같은 값으로 고정한다. 사진은 로컬에서만 읽고 어디로도 보내지 않는다.

사용:
  python3 fill_report.py report.json out.pptx --evidence evidence.json
  python3 fill_report.py report.json out.pptx [--template ...] [--contract ...]
  python3 fill_report.py --check out.pptx      # 9월 실패 항목 자동 점검

--evidence: 하자예방지원점검 MCP 검색·상세조회 응답(JSON)을 저장한 파일. 인용 원문 해시·
글자 그대로 여부·수치·단위를 서버 검증기와 같은 규칙으로 대조하고, 틀리면 만들지 않는다.
--contract: 양식 계약 파일. 기본은 assets/ppt_design_contract_v1.json이며 저장소의
shared/ppt_design_contract_v1.json과 같은 파일이어야 한다(CI가 대조).

필요 패키지: python-pptx, Pillow (네트워크 불필요)
"""
from __future__ import annotations

import argparse
import copy
import io
import json
import math
import re
import sys
import unicodedata
import zipfile
from pathlib import Path

from PIL import Image, ImageOps
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from evidence_check import check_report, collect_evidence  # noqa: E402  (같은 폴더, 표준 라이브러리만)

DEFAULT_TEMPLATE = HERE.parent / "assets" / "haja_report_template.pptx"
DEFAULT_CONTRACT = HERE.parent / "assets" / "ppt_design_contract_v1.json"

# ---- ppt_design_contract_v1: 서버 렌더러(inspection-report-builder.mjs)와 같은 파일·같은 대응 ----
PAGE_W, PAGE_H = 11.69, 8.27
MODES = ["direct_criteria", "partial_criteria", "no_direct_match", "search_unavailable", "record_only"]
PHOTO_MAX_WIDTH_PX = 1800
# 서버에도 계약 밖 고정값으로 있는 색(LEGACY_COLOR.positive/warning)
LEGACY_COLOR = {"positive": "2F7D4A", "warning": "C93C32"}
# 이 스크립트가 그리는 배치. criteria_compact_visual은 서버도 그림이 없으면 criteria_compact로 낮춘다.
DRAWN_LAYOUTS = {
    "criteria_rich_text", "criteria_compact", "criteria_two_landscape", "partial_criteria",
    "no_match_photo_focus", "record_single", "record_two_landscape", "record_two_portrait",
    "criteria_text_only", "record_text_only",
}
COLOR: dict = {}
FONT: dict = {}
ALLOWED_FONTS: set = set()
LAYOUTS: set = set()
MAX_PHOTOS = 4
MAX_ROWS = 6
CONTRACT_ID = ""


def _hex(value, fallback):
    candidate = str(value or "").strip().lstrip("#").upper()
    return candidate if re.fullmatch(r"[0-9A-F]{6}", candidate) else fallback


def _font(value, fallback):
    candidate = unicodedata.normalize("NFKC", str(value or "")).strip()
    return candidate or fallback


def load_contract(path: Path):
    """서버 builder의 COLOR·FONT 대응을 그대로 옮긴다."""
    global COLOR, FONT, ALLOWED_FONTS, LAYOUTS, MAX_PHOTOS, MAX_ROWS, CONTRACT_ID
    contract = json.loads(Path(path).read_text(encoding="utf-8"))
    if contract.get("contract_id") != "ppt_design_contract_v1" or contract.get("version") != "ppt_design_contract_v1":
        raise SystemExit(f"양식 계약 파일이 ppt_design_contract_v1이 아닙니다: {path}")
    c, f = contract.get("colors", {}), contract.get("fonts", {})
    COLOR = {
        "blue": _hex(c.get("accent"), "0066CC"), "ink": _hex(c.get("text"), "111315"),
        "muted": _hex(c.get("muted_text"), "68737D"), "quiet": _hex(c.get("muted_text"), "68737D"),
        "line": _hex(c.get("divider"), "C7CED4"), "topRule": _hex(c.get("accent"), "0066CC"),
        "panel": _hex(c.get("criteria_panel"), "F4F6F7"), "cover": _hex(c.get("page_background"), "F2F5F7"),
        "white": _hex(c.get("surface"), "FFFFFF"), **LEGACY_COLOR,
    }
    FONT = {
        "light": _font(f.get("body"), "Paperlogy 4 Regular"), "regular": _font(f.get("body"), "Paperlogy 4 Regular"),
        "medium": _font(f.get("label"), "Paperlogy 5 Medium"), "semibold": _font(f.get("heading"), "Paperlogy 6 SemiBold"),
        "bold": _font(f.get("display"), "Paperlogy 7 Bold"), "source": _font(f.get("source"), "Paperlogy 4 Regular"),
    }
    ALLOWED_FONTS = set(FONT.values())
    LAYOUTS = set(contract.get("allowed_layout_ids", [])) & DRAWN_LAYOUTS
    MAX_PHOTOS = int(contract.get("max_photos_per_item") or 4)
    MAX_ROWS = int(contract.get("density_limits", {}).get("criteria_rows_max") or 6)
    CONTRACT_ID = contract["contract_id"]
    return contract


load_contract(DEFAULT_CONTRACT)


# ---------------- 글자 정리 (서버 displayText와 동일) ----------------
def compact(value) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(value or "")).strip())


def display_text(value) -> str:
    out = compact(value)
    out = re.sub(r"^[-–—]\s*\d+\s*[-–—]\s*", "", out)
    out = re.sub(r"([가-힣])(\d+\s*(?:mm|㎜|cm|㎝|T|㎡|개소|회|년|층|종|호))", r"\1 \2", out)
    return re.sub(r"\s+", " ", out).strip()


def units(s: str) -> float:
    return sum(0.35 if ch.isspace() else 0.75 if 0x21 <= ord(ch) <= 0x7E else 1.05 for ch in s)


def detail_title_layout(title: str, width: float):
    title = compact(title)
    available = width * 72 * 0.94
    single = min(24, available / max(1, units(title)))
    if single >= 18:
        return title, single, 0.59, 0.48
    chars = list(title)
    splits = [i for i, c in enumerate(chars) if c.isspace()] or list(range(1, len(chars)))
    best = None
    for i in splits:
        lines = ["".join(chars[:i]).strip(), "".join(chars[i:]).strip()]
        widest = max(units(x) for x in lines)
        if all(lines) and (best is None or widest < best[1]):
            best = (lines, widest)
    if not best:
        return title, single, 0.59, 0.48
    return "\n".join(best[0]), min(20, available / best[1]), 0.34, 0.74


# ---------------- 그리기 도구 ----------------
def rgb(hex_):
    return RGBColor.from_string(hex_)


def add_text(slide, value, x, y, w, h, *, font="regular", size=11, color="ink",
             align="left", valign="top", bullets=False, para_after=0):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    for side in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, side, 0)
    tf.vertical_anchor = {"top": MSO_ANCHOR.TOP, "mid": MSO_ANCHOR.MIDDLE}[valign]
    # PowerPoint가 열 때 줄이도록 shrink 지시(서버 fit:'shrink'와 같음)
    body = tf._txBody.find(qn("a:bodyPr"))
    for child in list(body):
        body.remove(child)
    body.append(body.makeelement(qn("a:normAutofit"), {}))
    lines = value if isinstance(value, list) else str(value).split("\n")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = {"left": PP_ALIGN.LEFT, "right": PP_ALIGN.RIGHT, "center": PP_ALIGN.CENTER}[align]
        if para_after:
            p.space_after = Pt(para_after)
        if bullets:
            pPr = p._p.get_or_add_pPr()
            pPr.set("marL", str(int(Inches(0.17))))
            pPr.set("indent", str(-int(Inches(0.17))))
            bu = pPr.makeelement(qn("a:buChar"), {"char": "•"})
            pPr.append(bu)
        run = p.add_run()
        run.text = line
        f = run.font
        f.name = FONT[font]
        f.size = Pt(round(size, 1))
        f.bold = False
        f.color.rgb = rgb(COLOR[color])
        rPr = run._r.get_or_add_rPr()
        for tag in ("a:ea", "a:cs"):
            el = rPr.find(qn(tag))
            if el is None:
                el = rPr.makeelement(qn(tag), {})
                rPr.append(el)
            el.set("typeface", FONT[font])
        rPr.set("lang", "ko-KR")
    box.name = f"text:{str(lines[0])[:24]}"
    return box


def plain(shp):
    """테마 스타일(그림자·효과) 참조를 지워 서버 렌더와 같은 평면 도형으로 만든다."""
    style = shp._element.find(qn("p:style"))
    if style is not None:
        shp._element.remove(style)
    return shp


def add_rule(slide, x, y, w, color="line", h=0.01):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = rgb(COLOR[color])
    shp.line.fill.background()
    plain(shp)
    shp.name = "rule"
    return shp


def add_rect(slide, x, y, w, h, fill="panel", line="line", dash=False, name="frame"):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = rgb(COLOR[fill])
    shp.line.color.rgb = rgb(COLOR[line])
    shp.line.width = Pt(0.7)
    plain(shp)
    if dash:
        from pptx.enum.dml import MSO_LINE
        shp.line.dash_style = MSO_LINE.DASH
    shp.name = name
    return shp


def section_heading(slide, label, x, y, w, color="ink"):
    add_text(slide, label, x, y, w, 0.27, font="semibold", size=12.5, color=color, valign="mid")
    add_rule(slide, x, y + 0.35, w, "quiet" if color == "ink" else color, 0.015)


def set_background(slide, color):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = rgb(COLOR[color])


# ---------------- 사진 ----------------
def load_photo(path: Path):
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    if img.width > PHOTO_MAX_WIDTH_PX:
        img = img.resize((PHOTO_MAX_WIDTH_PX, round(img.height * PHOTO_MAX_WIDTH_PX / img.width)))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=82)
    buf.seek(0)
    return {"stream": buf, "w": img.width, "h": img.height, "ratio": img.width / max(1, img.height), "name": path.name}


def photo_frames(photos, area, requested="auto"):
    x, y, w, h = area
    n = min(MAX_PHOTOS, len(photos))
    gap = 0.11
    if n <= 1:
        return [area]
    if n == 2:
        mode = requested if requested in ("horizontal", "vertical") else ("horizontal" if w / max(h, 0.01) >= 1.45 else "vertical")
        if mode == "vertical":
            hh = (h - gap) / 2
            return [(x, y, w, hh), (x, y + hh + gap, w, hh)]
        ww = (w - gap) / 2
        return [(x, y, ww, h), (x + ww + gap, y, ww, h)]
    if n == 3:
        if sum(1 for p in photos[:3] if p["ratio"] >= 1.15) >= 2:
            mh = (h - gap) * 0.62
            sh = h - gap - mh
            sw = (w - gap) / 2
            return [(x, y, w, mh), (x, y + mh + gap, sw, sh), (x + sw + gap, y + mh + gap, sw, sh)]
        mw = (w - gap) * 0.6
        sw = w - gap - mw
        sh = (h - gap) / 2
        return [(x, y, mw, h), (x + mw + gap, y, sw, sh), (x + mw + gap, y + sh + gap, sw, sh)]
    ww, hh = (w - gap) / 2, (h - gap) / 2
    return [(x, y, ww, hh), (x + ww + gap, y, ww, hh), (x, y + hh + gap, ww, hh), (x + ww + gap, y + hh + gap, ww, hh)]


def add_photos(slide, photos, area, requested="auto"):
    if not photos:
        add_rect(slide, *area, dash=True, name="photo-empty")
        add_text(slide, "보고서 사진 없음", *area, font="medium", size=11, color="muted", align="center", valign="mid")
        return
    for i, (p, fr) in enumerate(zip(photos[:MAX_PHOTOS], photo_frames(photos, area, requested))):
        fx, fy, fw, fh = fr
        add_rect(slide, fx, fy, fw, fh, name=f"photo-frame-{i + 1}")
        inset = 0.025
        bx, by, bw, bh = fx + inset, fy + inset, fw - 2 * inset, fh - 2 * inset
        s = min(bw / p["w"], bh / p["h"])
        pw, ph = p["w"] * s, p["h"] * s
        pic = slide.shapes.add_picture(p["stream"], Inches(bx + (bw - pw) / 2), Inches(by + (bh - ph) / 2), Inches(pw), Inches(ph))
        pic.name = f"photo-{i + 1}:{p['name']}"


# ---------------- 본문 블록 ----------------
def row_layout(rows, x, y, w, h):
    if not rows:
        return []
    value_w = max(1.6, w - 1.22)
    cpl = max(24, round(value_w / 0.082))
    wanted = []
    for r in rows:
        v = display_text(r.get("value")) or "—"
        lines = sum(max(1, math.ceil(len(line) / cpl)) for line in v.split("\n"))
        wanted.append(min(1.12, max(0.38, 0.14 + lines * 0.22)))
    minimum, total, avail = 0.34, sum(wanted), max(0.01, h)
    if total <= avail:
        heights = wanted
    elif avail <= minimum * len(rows):
        heights = [avail / len(rows)] * len(rows)
    else:
        k = (avail - minimum * len(rows)) / max(0.001, total - minimum * len(rows))
        heights = [minimum + (hh - minimum) * k for hh in wanted]
    out, cy = [], y
    for r, hh in zip(rows, heights):
        n = len(display_text(r.get("value")) or "—")
        size = 8.2 if n > cpl * 4 else 8.6 if n > cpl * 3 else 9.2
        out.append((r, cy, hh, size))
        cy += hh
    return out


def add_rows(slide, rows, x, y, w, h):
    lay = row_layout(rows, x, y, w, h)
    for i, (r, ry, rh, size) in enumerate(lay):
        add_text(slide, display_text(r.get("label")) or f"기준 {i + 1}", x, ry, 1.08, rh, font="semibold", size=8.8, color="muted", valign="mid")
        add_text(slide, display_text(r.get("value")) or "—", x + 1.22, ry, w - 1.22, rh, size=size, valign="mid")
        if i < len(lay) - 1:
            add_rule(slide, x, ry + rh - 0.02, w, "line", 0.008)


def source_block(slide, sources, rx, rw, start=2.2):
    width = rw - 0.4
    add_text(slide, "근거문서", rx + 0.2, start, width, 0.2, font="semibold", size=8.8, color="blue")
    values = sources or ["PRUGIO ONTOLOGY 근거문서 연결 확인 필요"]
    cpl = max(34, round(width / 0.055))
    lines = sum(max(1, math.ceil(len(v) / cpl)) for v in values)
    height = min(1.22, max(0.34, lines * 0.24))
    add_text(slide, values[:3], rx + 0.2, start + 0.25, width, height, size=8.5, bullets=True, para_after=7)
    bottom = start + 0.25 + height
    add_rule(slide, rx + 0.2, bottom + 0.1, width, "line", 0.008)
    return bottom + 0.22


PROFILE = {
    "record_only": ("현황기록", "blue"),
    "search_unavailable": ("기준 조회 미완료", "warning"),
    "no_direct_match": ("직접 기준 미확인", "muted"),
    "partial_criteria": ("일부 기준 확인", "muted"),
    "direct_criteria": ("당사 기준 확인됨", "blue"),
}


def chrome(slide, report, item, page, total):
    mode = item["mode"]
    set_background(slide, "white")
    add_rule(slide, 0.54, 0.28, 10.61, "topRule", 0.035)
    badge = mode != "record_only"
    tw = 7.85 if badge else 9.15
    text, size, ty, th = detail_title_layout(item.get("title") or item.get("observation") or "점검사항", tw)
    add_text(slide, text, 0.54, ty, tw, th, font="bold", size=size, valign="mid")
    label, color = PROFILE[mode]
    if badge:
        add_text(slide, label, 8.25, 0.67, 2.9, 0.24, font="semibold", size=7.6, color=color, align="right", valign="mid")
    else:
        add_text(slide, label, 9.72, 0.65, 1.43, 0.28, font="semibold", size=10.5, color=color, align="right", valign="mid")
    add_text(slide, item.get("subtitle") or item.get("location") or "현장점검", 0.54, 1.12, 9.6, 0.22, font="light", size=9.5, color="muted")
    add_rule(slide, 0.54, 1.43, 10.61, "line", 0.012)
    add_rule(slide, 0.54, 7.79, 10.61, "line", 0.012)
    add_text(slide, f"하자예방지원점검 · {report.get('site_name') or '현장'}", 0.54, 7.88, 8.2, 0.17, font="light", size=7.5, color="quiet")
    add_text(slide, f"{page:02d} / {total:02d}", 9.91, 7.88, 1.24, 0.17, font="light", size=7.5, color="quiet", align="right")
    return color


def field_observation(slide, item, lx, lw, color):
    add_text(slide, "점검내용", lx, 6.56, 1.02, 0.3, font="semibold", size=13, color=color)
    add_text(slide, display_text(item["observation"]), lx + 1.14, 6.5, lw - 1.14, 0.76, size=13, valign="mid")


def notes(slide, item, photos, layout_id):
    lines = [f"[Item] {item['item_id']}", f"[Mode] {item['mode']}", f"[Layout] {layout_id}", "[Sources]"]
    for c in item.get("citations", []):
        lines.append(json.dumps(c, ensure_ascii=False))
    if not item.get("citations"):
        lines.append("none")
    if item.get("criteria", {}).get("summary"):
        lines.append(f"[Summary] {item['criteria']['summary']}")
    lines.append("[Photos]")
    lines += [f"{i + 1}: {p['name']}" for i, p in enumerate(photos)] or ["none"]
    slide.notes_slide.notes_text_frame.text = "\n".join(lines)


def pick_layout(item, n_photos):
    mode, req = item["mode"], item.get("layout_id")
    rows = len(item.get("criteria", {}).get("rows", []))
    if req == "criteria_compact_visual":
        req = "criteria_compact"  # 기준 그림은 서버 자산이라 로컬에서는 서버의 대체 규칙과 같이 낮춘다
    if req in LAYOUTS:
        return req
    if mode == "record_only":
        return "record_text_only" if n_photos == 0 else "record_single" if n_photos == 1 else "record_two_landscape"
    if n_photos == 0:
        return "criteria_text_only" if mode in ("direct_criteria", "partial_criteria") else "record_text_only"
    if mode == "direct_criteria":
        return "criteria_compact" if rows == 1 else "criteria_rich_text"
    if mode == "partial_criteria":
        return "partial_criteria"
    return "no_match_photo_focus"


def build_detail(prs, report, item, photos, page, total):
    slide = prs.slides.add_slide(prs.slide_layouts[6] if len(prs.slide_layouts) > 6 else prs.slide_layouts[-1])
    layout_id = pick_layout(item, len(photos))
    color = chrome(slide, report, item, page, total)
    mode = item["mode"]
    crit = item.get("criteria", {})
    sources = [display_text(s) for s in item.get("sources", [])][:3]
    if mode == "record_only":
        sec = {"record_two_portrait": "현장 사진 · 세로 2장", "record_two_landscape": "현장 사진 · 가로 2장"}.get(layout_id, "현장 사진 · 진행기록")
        section_heading(slide, sec, 0.73, 1.62, 10.22, color)
        add_photos(slide, photos[:2], (0.73, 2.03, 10.22, 4.62), "horizontal" if layout_id.startswith("record_two") else "auto")
        add_rule(slide, 0.73, 6.84, 0.02, color, 0.54)
        add_text(slide, "현황내용", 0.88, 6.87, 1.08, 0.32, font="semibold", size=13, color=color, valign="mid")
        add_text(slide, display_text(item["observation"]), 2.08, 6.79, 8.87, 0.56, size=15, valign="mid")
        notes(slide, item, photos, layout_id)
        return slide
    left = (0.73, 1.62, 4.58, 5.77)
    right = (6.04, 1.62, 4.91, 5.77)
    rx, rw = right[0], right[2]
    add_rule(slide, 5.81, 1.59, 0.012, "line", 5.77)
    section_heading(slide, "현장 사진 · 2장" if layout_id == "criteria_two_landscape" else "현장 사진", left[0], left[1], left[2])
    add_photos(slide, photos, (0.73, 2.03, 4.58, 4.38), "vertical" if layout_id == "criteria_two_landscape" else "auto")
    field_observation(slide, item, left[0], left[2], color)
    if mode == "direct_criteria":
        section_heading(slide, "당사 기준", rx, 1.62, rw)
        add_rect(slide, rx, 2.03, rw, 4.43, name="criteria-panel")
        y = source_block(slide, sources, rx, rw)
        add_text(slide, "준수 기준", rx + 0.2, y, rw - 0.4, 0.2, font="semibold", size=8.8, color="blue")
        y += 0.25
        rows = crit.get("rows", [])[: (1 if layout_id == "criteria_compact" else MAX_ROWS)]
        add_rows(slide, rows, rx + 0.2, y, rw - 0.4, max(0.5, 6.34 - y))
    elif mode == "partial_criteria":
        section_heading(slide, "당사 기준", rx, 1.62, rw)
        add_rect(slide, rx, 2.03, rw, 4.43, name="criteria-panel")
        y = source_block(slide, sources, rx, rw)
        add_text(slide, "확인된 기준 범위", rx + 0.2, y, rw - 0.4, 0.22, font="semibold", size=8.8, color="blue")
        y += 0.26
        recs = [{"label": r.get("label") or f"기준 {i + 1}", "value": r.get("text") or r.get("value")} for i, r in enumerate(crit.get("recommendation", []))][:3]
        recs = recs or [{"label": "확인 범위", "value": crit.get("summary") or "확인된 근거 범위 안에서만 적용 방향을 검토합니다."}]
        add_rows(slide, recs, rx + 0.2, y, rw - 0.4, max(0.72, 6.02 - y))
        add_text(slide, "문서가 점검 쟁점의 일부만 직접 다루므로, 위 범위만 참고합니다.", rx + 0.2, 6.12, rw - 0.4, 0.22, size=7.8, color="muted")
    else:  # no_direct_match / search_unavailable — 유사 출처를 기준처럼 쓰지 않는다
        unavailable = mode == "search_unavailable"
        section_heading(slide, "검색 상태" if unavailable else "검색 결과", rx, 1.62, rw)
        add_rect(slide, rx, 2.03, rw, 4.43, name="criteria-panel")
        add_text(slide, "기준 조회 미완료" if unavailable else "직접 일치 기준 미확인", rx + 0.2, 2.28, rw - 0.4, 0.5, font="bold", size=14, color="warning" if unavailable else "ink")
        add_text(slide, "검색 결과를 기준 없음으로 확정하지 않았습니다. 다시 조회가 필요합니다." if unavailable else
                 "검색은 완료했지만 점검 부위와 쟁점에 직접 적용할 기준을 확인하지 못했습니다. 유사자료는 당사 기준으로 표시하지 않았습니다.",
                 rx + 0.2, 3.02, rw - 0.4, 0.82, size=10.2, color="muted")
        # 서버와 같이 no-match/조회 미완료 패널에는 요약을 그리지 않는다(발표자 노트에만 남긴다)
    notes(slide, item, photos, layout_id)
    return slide


def build_cover(prs, report, n_items, total):
    slide = prs.slides.add_slide(prs.slide_layouts[6] if len(prs.slide_layouts) > 6 else prs.slide_layouts[-1])
    set_background(slide, "cover")
    add_rule(slide, 0.54, 0.36, 10.61, "topRule", 0.035)
    add_text(slide, "FIELD INSPECTION / RESULT REPORT", 1.01, 1.45, 4.3, 0.17, font="medium", size=7.5, color="blue")
    add_text(slide, report.get("site_name") or "현장명 미입력", 1.01, 2.25, 7.9, 0.3, font="medium", size=13, color="blue")
    add_rule(slide, 0.74, 2.88, 0.04, "blue", 1.28)
    add_text(slide, "하자예방지원점검\n결과보고서", 1.01, 2.78, 6.8, 1.34, font="bold", size=29, valign="mid")
    add_rule(slide, 1.01, 4.55, 7.18, "line", 0.012)
    add_text(slide, report.get("inspector") or "건축기술팀", 1.01, 4.84, 6.8, 0.34, font="medium", size=14, color="muted")
    add_text(slide, (report.get("inspection_date") or "").replace("-", "."), 1.01, 5.28, 6.8, 0.34, size=14, color="muted")
    if report.get("draft", True):
        add_text(slide, "직원 검토 전 초안", 1.01, 5.83, 8.6, 0.3, font="bold", size=13, color="blue")
        add_text(slide, "자동 작성 결과와 확인 필요사항을 검토·수정해 주세요.", 1.01, 6.22, 8.6, 0.42, font="medium", size=9.5, color="muted")
    add_text(slide, f"{n_items} INSPECTION ITEMS", 7.5, 6.75, 3.2, 0.28, font="semibold", size=10, color="blue", align="right")
    add_text(slide, "01", 10.25, 7.13, 0.45, 0.2, font="light", size=8, color="quiet", align="right")
    slide.notes_slide.notes_text_frame.text = f"[Sources]\n- Inspection date: {report.get('inspection_date', '')}\n- Report scope: {report.get('scope', '미입력')}\n- Total pages: {total}"


# ---------------- 입력 검증 (서버 계약 중 렌더에 필요한 부분) ----------------
def validate(report, base: Path):
    errors = []
    items = report.get("items") or []
    if not report.get("site_name"):
        errors.append("site_name 비어 있음")
    seen_ids, seen_photos = set(), {}
    for it in items:
        iid = str(it.get("item_id", ""))
        if not re.fullmatch(r"\d{3}", iid):
            errors.append(f"{iid}: item_id는 001 형식")
        if iid in seen_ids:
            errors.append(f"{iid}: item_id 중복")
        seen_ids.add(iid)
        if it.get("mode") not in MODES:
            errors.append(f"{iid}: mode 값 {it.get('mode')!r} 허용 안 됨")
        if not compact(it.get("observation")):
            errors.append(f"{iid}: observation 비어 있음")
        if len(it.get("photos", [])) > MAX_PHOTOS:
            errors.append(f"{iid}: 사진은 항목당 최대 {MAX_PHOTOS}장")
        if it.get("layout_id") and it["layout_id"] not in LAYOUTS | {"criteria_compact_visual"}:
            errors.append(f"{iid}: layout_id {it['layout_id']!r}는 양식 계약에 없음")
        if len(it.get("criteria", {}).get("rows", [])) > MAX_ROWS:
            errors.append(f"{iid}: 기준행은 최대 {MAX_ROWS}개")
        for ph in it.get("photos", []):
            p = (base / ph).resolve()
            if not p.is_file():
                errors.append(f"{iid}: 사진 없음 {ph}")
            if p in seen_photos:
                errors.append(f"{iid}: 사진 {ph}이(가) {seen_photos[p]}과 중복")
            seen_photos[p] = iid
        crit = it.get("criteria", {})
        if it.get("mode") == "direct_criteria":
            if not crit.get("rows"):
                errors.append(f"{iid}: direct_criteria에는 criteria.rows 1개 이상")
            if not it.get("citations"):
                errors.append(f"{iid}: direct_criteria에는 citations(evidence_id+quote) 필요")
        if it.get("mode") in ("record_only", "no_direct_match", "search_unavailable") and (crit.get("rows") or it.get("sources")):
            errors.append(f"{iid}: {it.get('mode')}에는 기준행·근거문서를 넣지 않는다(유사자료 오인 방지)")
        for c in it.get("citations", []):
            if not c.get("evidence_id") or not c.get("quote"):
                errors.append(f"{iid}: citation에 evidence_id와 quote(원문 그대로) 필요")
    return errors


def set_core(prs, report):
    cp = prs.core_properties
    cp.title = f"{report.get('site_name', '')} 하자예방지원점검 결과보고서"
    cp.author = report.get("inspector") or "건축기술팀"
    cp.subject = "하자예방지원점검 결과보고서"
    cp.language = "ko-KR"


def render(report_path: Path, out: Path, template: Path, evidence_path: Path | None = None):
    report = json.loads(report_path.read_text(encoding="utf-8"))
    base = report_path.parent
    errors = validate(report, base)
    if errors:
        print("입력 오류:\n- " + "\n- ".join(errors), file=sys.stderr)
        return 2
    if evidence_path is not None:
        evidence = collect_evidence(json.loads(Path(evidence_path).read_text(encoding="utf-8")))
        problems = check_report(report, evidence)
        if problems:
            print("근거 대조 오류(원문·해시·수치·단위):\n- " + "\n- ".join(problems), file=sys.stderr)
            return 3
        print(f"근거 대조 통과 (원문 {len(evidence)}건)")
    elif any(it.get("mode") in ("direct_criteria", "partial_criteria") for it in report.get("items", [])):
        print("주의: --evidence 없이 만들어 인용 원문·수치·단위를 대조하지 않았습니다.", file=sys.stderr)
    prs = Presentation(str(template))
    # 양식의 견본 슬라이드는 지우고 마스터·테마(글꼴)만 쓴다
    sld_ids = prs.slides._sldIdLst
    for sid in list(sld_ids):
        prs.part.drop_rel(sid.rId)
        sld_ids.remove(sid)
    prs.slide_width, prs.slide_height = Inches(PAGE_W), Inches(PAGE_H)
    items = report["items"]
    total = len(items) + 1
    build_cover(prs, report, len(items), total)
    for i, it in enumerate(items):
        photos = [load_photo((base / p).resolve()) for p in it.get("photos", [])[:4]]
        build_detail(prs, report, it, photos, i + 2, total)
    set_core(prs, report)
    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out))
    print(f"저장: {out} ({total}장)")
    return check(out, report)


# ---------------- 사후 점검 (9월 실패 항목) ----------------
def check(path: Path, report=None):
    prs = Presentation(str(path))
    problems = []
    W, H = prs.slide_width, prs.slide_height
    fonts = set()
    for n, slide in enumerate(prs.slides, 1):
        for shp in slide.shapes:
            if shp.left < 0 or shp.top < 0 or shp.left + shp.width > W + 10 or shp.top + shp.height > H + 10:
                problems.append(f"{n}장: '{shp.name}' 지면 밖")
            if shp.has_text_frame and shp.text_frame.text.strip():
                for p in shp.text_frame.paragraphs:
                    for r in p.runs:
                        if r.text.strip():
                            fonts.add(r.font.name)
                # 넘침 추정: 줄 수 × 줄높이 > 상자 높이 × 1.15
                tf = shp.text_frame
                h_in = shp.height / 914400
                w_in = shp.width / 914400
                lines = 0
                size = 11
                for p in tf.paragraphs:
                    t = "".join(r.text for r in p.runs)
                    if p.runs and p.runs[0].font.size:
                        size = p.runs[0].font.size.pt
                    lines += max(1, math.ceil(units(t) * size / 72 / max(0.1, w_in * 0.97)))
                need = lines * size * 1.2 / 72
                if need > h_in * 1.15 + 0.05:
                    problems.append(f"{n}장: '{shp.name}' 넘침 추정 {need:.2f}in > {h_in:.2f}in")
        if n > 1 and not slide.has_notes_slide:
            problems.append(f"{n}장: 발표자 노트(근거·사진 추적) 없음")
    bad_fonts = sorted(f for f in fonts if f not in ALLOWED_FONTS)
    if bad_fonts:
        problems.append(f"Paperlogy 외 글꼴: {bad_fonts}")
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        ct = z.read("[Content_Types].xml").decode()
        for part in re.findall(r'PartName="/([^"]+)"', ct):
            if part not in names:
                problems.append(f"Content_Types가 없는 파트를 가리킴: {part}")
    if report is not None and len(prs.slides) != len(report["items"]) + 1:
        problems.append("슬라이드 수가 표지+항목 수와 다름")
    print(f"점검: 슬라이드 {len(prs.slides)}장, 글꼴 {sorted(fonts)}")
    if problems:
        print("문제:\n- " + "\n- ".join(problems))
        return 1
    print("문제 없음")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("report", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--template", default=str(DEFAULT_TEMPLATE))
    ap.add_argument("--contract", default=str(DEFAULT_CONTRACT))
    ap.add_argument("--evidence")
    ap.add_argument("--check")
    a = ap.parse_args()
    load_contract(Path(a.contract))
    if a.check:
        sys.exit(check(Path(a.check)))
    if not (a.report and a.out):
        ap.error("report.json out.pptx 필요")
    sys.exit(render(Path(a.report), Path(a.out), Path(a.template), Path(a.evidence) if a.evidence else None))


if __name__ == "__main__":
    main()
