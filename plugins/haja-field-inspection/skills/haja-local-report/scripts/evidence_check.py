#!/usr/bin/env python3
"""근거 원문·수치·단위 대조 (서버 presentation-plan-validator.mjs의 같은 규칙을 옮김).

표준 라이브러리만 쓴다. 휴대폰 앱 코드 실행 칸에서도 그대로 돌 수 있다.

검사
- 인용한 evidence_id가 검색·상세조회 응답에 있는가
- 원문 해시: 원문 text가 있으면 그 sha256이 응답의 source_content_sha256과 같은가, 응답끼리·인용과 해시가 같은가
- direct 근거는 완전한 원문인가(source_complete, text_truncated, summary/label 금지)
- quote가 원문에 글자 그대로 있는가(공백만 정규화)
- 문서명·쪽을 적었으면 응답과 같은가
- 기준행·권장문의 수치·단위가 인용 원문에 있는가, 원문에 단위가 있는데 문안에서 단위를 뺐는가

사용:
  python3 evidence_check.py report.json evidence.json
  python3 evidence_check.py --tokens < strings.json   # 서버와 수치 추출 일치 시험용
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

# ---- presentation-plan-validator.mjs 의 정규식 (JS u·i·g 플래그 → re.I) ----
_UNITS = r"kgf\s*\/\s*cm(?:\^?2|²)|N\s*\/\s*mm(?:\^?2|²)?|kN\s*\/\s*m(?:\^?2|²)?|MPa|kPa|Pa|mm2|m2|m²|㎡|mm|㎜|cm|kg|g|EA|ea|개소|개|차|형|급|T|t|%|m"
NUMBER_WITH_UNIT = re.compile(
    r"(?<![A-Za-z0-9])(?:[Øø⌀]\s*\d+(?:[.,]\d+)?|(?:T|D|L|H|W)\s*\d+(?:[.,]\d+)?|@\s*\d+(?:[.,]\d+)?|\d+(?:[.,]\d+)?\s*(?:"
    + _UNITS + r")(?![A-Za-z0-9]))", re.I)
NUMBER_RANGE_WITH_UNIT = re.compile(
    r"(?<![A-Za-z0-9])(\d+(?:[.,]\d+)?)(?:\s*[~〜\-–—]\s*(\d+(?:[.,]\d+)?))\s*(" + _UNITS + r")(?![A-Za-z0-9])", re.I)
NUMBER_SEQUENCE_WITH_UNIT = re.compile(r"(?<![A-Za-z0-9])(\d+(?:\s*[·/]\s*\d+)+)\s*(차|개소|개|EA|ea|mm|㎜|cm|m|%)", re.I)
DIMENSION_SEQUENCE = re.compile(
    r"(?<![A-Za-z0-9])(?:(?:WD|W|H|D|L)\s*)?(?:\d{1,3}(?:,\d{3})+|\d+(?:[.,]\d+)?)(?:\s*[×x]\s*(?:\d{1,3}(?:,\d{3})+|\d+(?:[.,]\d+)?))+(?:\s*(?:mm|㎜|cm|m|T|t|형))?",
    re.I)
# JS: (?![\p{L}\p{N}]) — 글자·숫자가 뒤따르지 않음
FRACTION = re.compile(r"(?<![A-Za-z0-9])\d+\s*\/\s*\d+(?![^\W_])")
REPEATED_UNIT_GROUP = re.compile(
    r"(?<![A-Za-z0-9])(\d+(?:\.\d+)?(?:[ \t,:+()·/%-]+\d+(?:\.\d+)?)+[ \t,:+()·/%-]*)(mm|cm|m)(?:[ \t]+\2)+(?![A-Za-z0-9])", re.I)
UNIT_LABEL = re.compile(r"\((kgf\s*\/\s*cm2|N\s*\/\s*mm2|MPa|kPa|mm|cm)\)\s*[:：]\s*(\d+(?:\.\d+)?)", re.I)
THRESHOLD = re.compile(r"(?<![A-Za-z0-9.])(\d+(?:\.\d+)?)\s*(?=(?:이상|이하|초과|미만|이내)(?![A-Za-z0-9]|적))")
CIRCLED = re.compile("[①-⑳㉑-㉟㊱-㊿]")


def compact(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def quantity_unit(value) -> str:
    out = unicodedata.normalize("NFKC", compact(value))
    out = re.sub(r"\d{1,3}(?:,\d{3})+(?=(?:[^\d]|$))", lambda m: m.group(0).replace(",", ""), out)
    out = re.sub(r"\s+", "", out).replace("^2", "2").replace("²", "2").replace("㎜", "mm").replace("㎡", "m2")
    out = re.sub(r"[×x]", "x", out)
    return out.lower()


def canonical_quantity(token: str) -> str:
    value = quantity_unit(token)
    value = re.sub(r"^(?:t)(\d+(?:[.,]\d+)?)$", r"\1t", value)
    value = re.sub(r"(\d+(?:[.,]\d+)?)(?:ea|개)$", r"\1ea", value)
    value = re.sub(r"(\d+(?:[.,]\d+)?)개소$", r"\1place", value)
    return value


def quantity_tokens(value) -> set[str]:
    source = CIRCLED.sub(" ", str(value or ""))
    source = re.sub(r"kgf\s*\/\s*cm", "kgf/cm²", source)
    source = unicodedata.normalize("NFKC", source)
    tokens: list[str] = []
    tokens += [canonical_quantity(m.group(0)) for m in DIMENSION_SEQUENCE.finditer(source)]
    for m in NUMBER_RANGE_WITH_UNIT.finditer(source):
        first, second, unit = m.group(1), m.group(2), m.group(3)
        tokens += [canonical_quantity(first + unit), canonical_quantity(second + unit)]
    for m in NUMBER_SEQUENCE_WITH_UNIT.finditer(source):
        numbers, unit = m.group(1), m.group(2)
        tokens += [canonical_quantity(n + unit) for n in re.split(r"\s*[·/]\s*", numbers)]
    tokens += [canonical_quantity(m.group(0)) for m in NUMBER_WITH_UNIT.finditer(source)]
    tokens += [canonical_quantity(m.group(0)) for m in FRACTION.finditer(source)]
    for m in REPEATED_UNIT_GROUP.finditer(source):
        numbers = re.findall(r"\d+(?:\.\d+)?", re.sub(r"\d+(?:\.\d+)?\s*%", "", m.group(1)))
        tokens += [canonical_quantity(n + m.group(2)) for n in numbers]
    for m in UNIT_LABEL.finditer(source):
        tokens.append(canonical_quantity(m.group(2) + m.group(1)))
    return {t for t in tokens if t}


def quantity_diff(value, source) -> list[str]:
    source_tokens = quantity_tokens(source)
    claim_tokens = quantity_tokens(value)
    unsupported = [t for t in claim_tokens if t not in source_tokens]
    claim = unicodedata.normalize("NFKC", str(value or ""))
    for m in THRESHOLD.finditer(claim):
        number = m.group(1)
        expected = []
        for token in source_tokens:
            measured = re.match(r"^(\d+(?:\.\d+)?)([a-z%].*)$", token)
            if measured and measured.group(1) == number:
                expected.append(token)
        prefix = quantity_unit(claim[max(0, m.start() - 50):m.start()])

        def labelled(token):
            unit = token[len(number):]
            labels = ["ea", "개"] if unit == "ea" else ["개소"] if unit == "place" else [unit]
            return token in claim_tokens or any(f"({label})" in prefix for label in labels)

        if expected and not any(labelled(t) for t in expected):
            unsupported.append(f"unit_missing:{number} (source: {', '.join(sorted(expected))})")
    seen, out = set(), []
    for entry in unsupported:
        if entry not in seen:
            seen.add(entry)
            out.append(entry)
    return out


# ---- 검색·상세조회 응답 읽기 ----
# 서버의 source_content_sha256은 원문 text의 sha256이다. 화면용 source_span은 연락처 가림·줄바꿈 정리가
# 들어갈 수 있어 해시를 직접 비교하지 않고, 원문 text가 있을 때만 해시를 다시 계산해 대조한다.
FULL_FIELDS = ("text", "full_text", "source_span")
PREVIEW_FIELDS = ("preview", "excerpt")


def _source_text(entry: dict):
    for key in FULL_FIELDS:
        if isinstance(entry.get(key), str) and entry[key].strip():
            return entry[key], key
    spans = entry.get("source_spans")
    if isinstance(spans, list):
        joined = "\n".join(t for t in (s.get("text", "") for s in spans if isinstance(s, dict)) if t)
        if joined:
            return joined, "source_spans"
    # PRUGIO 검색 원본 응답의 미리보기. direct 근거로는 상세조회가 필요하다.
    for key in PREVIEW_FIELDS:
        if isinstance(entry.get(key), str) and entry[key].strip():
            return entry[key], key
    return "", None


def collect_evidence(data) -> dict[str, dict]:
    """MCP 응답(검색·상세조회)이나 단순 목록에서 evidence_id별 원문을 모은다.
    같은 ID가 여러 번 나오면 완전한 원문을 우선하고, 응답끼리 원문 해시가 다르면 기록한다."""
    found: dict[str, dict] = {}
    hashes: dict[str, set] = {}

    def visit(node):
        if isinstance(node, list):
            for x in node:
                visit(x)
            return
        if not isinstance(node, dict):
            return
        eid = node.get("evidence_id") or (node.get("id") if str(node.get("id", "")).startswith("evidence:") else None)
        text, field = _source_text(node)
        if eid and node.get("source_content_sha256"):
            hashes.setdefault(eid, set()).add(node["source_content_sha256"])
        if eid and text:
            preview = field in PREVIEW_FIELDS
            entry = {
                "evidence_id": eid, "text": text, "field": field, "preview": preview,
                "source_title": node.get("source_title") or node.get("document"),
                "source_page": node.get("source_page", node.get("page")),
                "sha256": node.get("source_content_sha256"),
                "complete": node.get("source_complete"),
                "truncated": node.get("text_truncated", node.get("source_spans_truncated", True if preview else None)),
                "kind": node.get("source_text_kind"),
            }
            prev = found.get(eid)
            # 완전한 원문 > 잘리지 않은 원문 > 미리보기 아님 > 긴 원문. 검색 미리보기(잘림)와 상세조회·이어읽기(완전)가 함께 있으면 상세조회를 쓴다.
            rank = lambda e: (e["complete"] is True, e["truncated"] is not True, not e["preview"], len(e["text"]))  # noqa: E731
            if prev is None or rank(entry) > rank(prev):
                found[eid] = entry
        for value in node.values():
            if isinstance(value, (list, dict)):
                visit(value)

    visit(data)
    for eid, values in hashes.items():
        if eid in found:
            found[eid]["all_sha256"] = values
    return found


def _norm(value) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(value or ""))).strip()


def check_report(report: dict, evidence: dict[str, dict]) -> list[str]:
    errors: list[str] = []
    for item in report.get("items", []):
        iid, mode = item.get("item_id"), item.get("mode")
        if mode not in ("direct_criteria", "partial_criteria"):
            continue
        sources = []
        for c in item.get("citations", []):
            eid = c.get("evidence_id")
            ev = evidence.get(eid)
            if ev is None:
                errors.append(f"{iid}: 인용 {eid}이(가) 검색·상세조회 응답에 없음")
                continue
            text = ev["text"]
            if len(ev.get("all_sha256", ())) > 1:
                errors.append(f"{iid}: {eid} 응답마다 원문 해시가 다름 — 검색 뒤 원문이 바뀌었으니 다시 상세조회")
            if ev["field"] == "text" and ev["sha256"]:
                actual = hashlib.sha256(text.encode("utf-8")).hexdigest()
                if ev["sha256"] != actual:
                    errors.append(f"{iid}: {eid} 원문 해시 불일치(응답 {ev['sha256'][:12]}… ≠ 원문 {actual[:12]}…)")
            if c.get("source_content_sha256") and ev["sha256"] and c["source_content_sha256"] != ev["sha256"]:
                errors.append(f"{iid}: {eid} 인용에 적은 원문 해시가 응답과 다름")
            if mode == "direct_criteria":
                if ev["preview"]:
                    errors.append(f"{iid}: {eid}는 검색 미리보기뿐 — get_field_inspection_evidence로 전체 원문을 확인")
                elif ev["complete"] is False or ev["truncated"] is True:
                    errors.append(f"{iid}: {eid} 원문이 잘려 있음 — get_field_inspection_evidence로 전체 원문을 확인")
                if ev["kind"] in ("summary", "label"):
                    errors.append(f"{iid}: {eid}는 {ev['kind']}이라 Direct 근거로 쓸 수 없음")
            quote = _norm(c.get("quote"))
            if not quote or quote not in _norm(text):
                errors.append(f"{iid}: {eid} quote가 원문에 글자 그대로 없음")
            if c.get("page") not in (None, "") and ev["source_page"] not in (None, "") and str(c["page"]) != str(ev["source_page"]):
                errors.append(f"{iid}: {eid} 쪽 번호 {c['page']} ≠ 응답 {ev['source_page']}")
            if c.get("document") and ev["source_title"] and _norm(c["document"]) != _norm(ev["source_title"]):
                errors.append(f"{iid}: {eid} 문서명이 응답과 다름")
            sources.append(text)
        joined = "\n".join(sources)
        crit = item.get("criteria", {})
        claims = [r.get("value") for r in crit.get("rows", [])] if mode == "direct_criteria" else \
            [r.get("text") or r.get("value") for r in crit.get("recommendation", [])]
        for claim in claims:
            for problem in quantity_diff(claim, joined):
                if problem.startswith("unit_missing:"):
                    errors.append(f"{iid}: 원문에 있는 단위를 뺌 — {problem[13:]}")
                else:
                    errors.append(f"{iid}: 원문에 없는 수치·단위 '{problem}'")
    return list(dict.fromkeys(errors))


def main(argv):
    if argv[1:2] == ["--tokens"]:
        values = json.load(sys.stdin)
        json.dump([sorted(quantity_tokens(v)) for v in values], sys.stdout, ensure_ascii=False)
        return 0
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    report = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    evidence = collect_evidence(json.loads(Path(argv[2]).read_text(encoding="utf-8")))
    errors = check_report(report, evidence)
    if errors:
        print("근거 대조 오류:\n- " + "\n- ".join(errors))
        return 1
    print(f"근거 대조 통과 (원문 {len(evidence)}건)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
