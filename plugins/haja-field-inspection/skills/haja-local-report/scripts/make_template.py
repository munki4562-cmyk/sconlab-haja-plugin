#!/usr/bin/env python3
"""양식 파일(haja_report_template.pptx)을 다시 만든다.

A4 가로(11.69x8.27in), 테마 글꼴 Paperlogy(라틴·한글 모두), 빈 레이아웃.
좌표·색은 fill_report.py가 고정하므로 양식에는 마스터와 글꼴만 둔다.
"""
import re
import sys
import zipfile
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches

out = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "assets" / "haja_report_template.pptx")
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(11.69), Inches(8.27)
tmp = out.with_suffix(".tmp.pptx")
out.parent.mkdir(parents=True, exist_ok=True)
prs.save(str(tmp))

# 테마 글꼴을 Paperlogy로 바꾼다(제목 7 Bold, 본문 4 Regular)
with zipfile.ZipFile(tmp) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
    for info in src.infolist():
        data = src.read(info.filename)
        if info.filename.startswith("ppt/theme/theme") and info.filename.endswith(".xml"):
            xml = data.decode("utf-8")
            def fix(block, face):
                block = re.sub(r'<a:latin typeface="[^"]*"', f'<a:latin typeface="{face}"', block)
                block = re.sub(r'<a:ea typeface="[^"]*"', f'<a:ea typeface="{face}"', block)
                block = re.sub(r'<a:font script="Hang" typeface="[^"]*"/>', f'<a:font script="Hang" typeface="{face}"/>', block)
                return block
            xml = re.sub(r"<a:majorFont>.*?</a:majorFont>", lambda m: fix(m.group(0), "Paperlogy 7 Bold"), xml, flags=re.S)
            xml = re.sub(r"<a:minorFont>.*?</a:minorFont>", lambda m: fix(m.group(0), "Paperlogy 4 Regular"), xml, flags=re.S)
            data = xml.encode("utf-8")
        dst.writestr(info, data)
tmp.unlink()
print(out)
