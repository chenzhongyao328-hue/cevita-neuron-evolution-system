from __future__ import annotations

import json
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from .config import CevitaPaths
from .store import CevitaStore


MOJIBAKE_MARKERS = [
    chr(0x6D93),
    chr(0x9473),
    chr(0x9356),
    chr(0x7039),
    chr(0x95BC),
    chr(0x940E),
    chr(0x5A11),
    chr(0xFFFD),
    "?" * 4,
]

FORBIDDEN_PUBLIC_TERMS = [
    "Smart" + "Brain",
    "smart" + "brain",
    "Capability " + "Evolution " + "Body",
]
PRIVATE_ZIP_PARTS = [
    ".git/",
    "node_modules/",
    "__pycache__/",
    ".pytest_cache/",
    "cevita_runtime/",
    "cevita_runtime_test/",
    "Cevita_local/runtime",
    "E_Cevita_local",
    "issuer_private_key",
    "private_key.json",
    "license_private",
    ".pem",
]

BAD_FONTS = {"Courier", "Courier New", "MS Mincho", "Segoe Print", "Calibri", "Arial"}
LATIN_FONT = "Times New Roman"
EAST_ASIA_FONT = "SimSun"
FORMAL_AGREEMENT_MARKERS = {
    "memorandum of understanding",
    "letter of intent",
    "cooperation agreement",
    "framework agreement",
    "谅解备忘录",
    "合作协议",
    "框架协议",
    "合作备忘录",
}
WORD_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
SPREADSHEET_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
FALSE_VALUES = {"0", "false", "off", "none"}
SHORT_COLUMN_HEADERS = {
    "序号",
    "编号",
    "代码",
    "级别",
    "状态",
    "日期",
    "国家",
    "地区",
    "币种",
    "单位",
    "id",
    "no",
    "code",
    "status",
    "date",
    "level",
    "type",
}
LONG_COLUMN_MARKERS = {
    "内容",
    "说明",
    "描述",
    "详情",
    "备注",
    "服务",
    "客户",
    "对象",
    "方法",
    "地址",
    "网址",
    "链接",
    "content",
    "description",
    "detail",
    "note",
    "service",
    "customer",
    "method",
    "address",
    "url",
    "link",
}
PARTY_INFO_MARKERS = [
    "名称",
    "地址",
    "联系人",
    "联系电话",
    "电话",
    "手机",
    "邮箱",
    "电子邮件",
    "法定代表",
    "授权代表",
    "Name",
    "Address",
    "Contact",
    "Phone",
    "Tel",
    "Email",
    "Representative",
]
CONTRACT_SECTION_RE = re.compile(
    r"^\s*(第[一二三四五六七八九十百千万0-9]+条|Article\s+\d+|Clause\s+\d+|[一二三四五六七八九十]+、|\d+[.、])",
    re.IGNORECASE,
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _check(name: str, ok: bool, detail: str, evidence: Any = None, severity: str = "error") -> dict[str, Any]:
    return {
        "name": name,
        "ok": bool(ok),
        "severity": severity,
        "detail": detail,
        "evidence": evidence,
    }


def _read_zip_texts(path: Path, prefixes: tuple[str, ...]) -> list[tuple[str, str]]:
    texts: list[tuple[str, str]] = []
    with zipfile.ZipFile(path) as zf:
        for name in zf.namelist():
            if not name.lower().endswith(".xml"):
                continue
            if not name.startswith(prefixes):
                continue
            try:
                texts.append((name, zf.read(name).decode("utf-8", errors="replace")))
            except Exception:
                continue
    return texts


def _strip_xml_text(xml_text: str) -> str:
    try:
        root = ET.fromstring(xml_text.encode("utf-8", errors="replace"))
    except ET.ParseError:
        return re.sub(r"<[^>]+>", " ", xml_text)
    parts: list[str] = []
    for element in root.iter():
        if element.text:
            parts.append(element.text)
    return "\n".join(parts)


def _element_text(element: ET.Element) -> str:
    parts: list[str] = []
    for child in element.iter():
        if child.tag.endswith("}t") and child.text:
            parts.append(child.text)
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def _local_attr(element: ET.Element, name: str) -> str | None:
    for key, value in element.attrib.items():
        if key.split("}")[-1] == name:
            return value
    return None


def _int_attr(element: ET.Element, name: str, default: int = 0) -> int:
    value = _local_attr(element, name)
    if value is None:
        return default
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _text_units(text: str) -> float:
    units = 0.0
    for char in text:
        code = ord(char)
        if char.isspace():
            units += 0.25
        elif 0x4E00 <= code <= 0x9FFF:
            units += 2.0
        elif char.isalnum():
            units += 1.0
        else:
            units += 0.5
    return max(units, 1.0)


def _normalized_header(text: str) -> str:
    return re.sub(r"\s+", "", text.strip().lower())


def _is_false_value(value: str | None) -> bool:
    return value is not None and value.strip().lower() in FALSE_VALUES


def _party_label_hits(text: str) -> list[str]:
    hits: list[str] = []
    for label in ("甲方", "乙方", "丙方", "丁方"):
        if label in text:
            hits.append(label)
    for label in ("Party A", "Party B", "Party C", "Party D"):
        pattern = r"\b" + re.escape(label).replace(r"\ ", r"\s+") + r"\b"
        if re.search(pattern, text, re.IGNORECASE):
            hits.append(label)
    return hits


def _party_info_hits(text: str) -> list[str]:
    lowered = text.lower()
    hits: list[str] = []
    for marker in PARTY_INFO_MARKERS:
        if marker.lower() in lowered:
            hits.append(marker)
    return hits


def _has_party_pair(label_hits: list[str]) -> bool:
    labels = set(label_hits)
    return {"甲方", "乙方"} <= labels or {"Party A", "Party B"} <= labels


def _docx_party_opening_table_audit(path: Path) -> dict[str, Any]:
    if path.suffix.lower() != ".docx":
        return {"applicable": False, "ok": True}

    entries = _read_zip_texts(path, ("word/document.xml",))
    document_xml = next((text for name, text in entries if name == "word/document.xml"), "")
    if not document_xml:
        return {"applicable": True, "ok": True, "tables_checked": 0, "violations": []}

    try:
        root = ET.fromstring(document_xml.encode("utf-8", errors="replace"))
    except ET.ParseError as exc:
        return {
            "applicable": True,
            "ok": False,
            "tables_checked": 0,
            "violations": [{"reason": "document_xml_parse_error", "detail": str(exc)}],
        }

    body = root.find(f"{WORD_NS}body")
    if body is None:
        return {"applicable": True, "ok": True, "tables_checked": 0, "violations": []}

    block_index = 0
    table_index = 0
    section_seen = False
    party_tables = 0
    violations: list[dict[str, Any]] = []

    for child in list(body):
        if child.tag == f"{WORD_NS}sectPr":
            continue

        if child.tag == f"{WORD_NS}p":
            text = _element_text(child)
            if text and CONTRACT_SECTION_RE.search(text):
                section_seen = True
            if text:
                block_index += 1
            continue

        if child.tag != f"{WORD_NS}tbl":
            block_index += 1
            continue

        table_index += 1
        block_index += 1
        text = _element_text(child)
        label_hits = _party_label_hits(text)
        info_hits = _party_info_hits(text)
        if _has_party_pair(label_hits):
            party_tables += 1

        is_opening_area = (not section_seen) and block_index <= 12
        if is_opening_area and _has_party_pair(label_hits) and info_hits:
            violations.append(
                {
                    "table_index": table_index,
                    "block_index": block_index,
                    "party_labels": label_hits,
                    "party_info_markers": info_hits[:12],
                    "snippet": text[:300],
                    "rule": "Contract/MOU opening party information must be normal paragraphs, not a Word table.",
                }
            )

    return {
        "applicable": True,
        "ok": not violations,
        "tables_checked": table_index,
        "party_tables": party_tables,
        "violations": violations,
    }


def _extract_office_text(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        entries = _read_zip_texts(path, ("word/",))
    elif path.suffix.lower() == ".pptx":
        entries = _read_zip_texts(path, ("ppt/slides/",))
    else:
        return path.read_text(encoding="utf-8-sig", errors="replace")
    return "\n".join(_strip_xml_text(text) for _, text in entries)


def _find_markers(text: str) -> list[str]:
    return [marker for marker in MOJIBAKE_MARKERS if marker in text]


def _docx_font_audit(path: Path) -> dict[str, Any]:
    if path.suffix.lower() != ".docx":
        return {"applicable": False, "ok": True}
    bad: list[dict[str, str]] = []
    total_fonts = 0
    for name, xml_text in _read_zip_texts(path, ("word/document.xml", "word/styles.xml")):
        try:
            root = ET.fromstring(xml_text.encode("utf-8", errors="replace"))
        except ET.ParseError:
            continue
        for element in root.iter():
            if not element.tag.endswith("rFonts"):
                continue
            total_fonts += 1
            attrs = {key.split("}")[-1]: value for key, value in element.attrib.items()}
            fonts = {value for value in attrs.values() if value}
            if fonts & BAD_FONTS:
                bad.append({"entry": name, "fonts": ", ".join(sorted(fonts))})
    return {"applicable": True, "ok": not bad, "font_tags": total_fonts, "bad_fonts": bad[:30]}


def _docx_italic_audit(path: Path) -> dict[str, Any]:
    if path.suffix.lower() != ".docx":
        return {"applicable": False, "ok": True}
    hits: list[dict[str, Any]] = []
    inspected = 0
    # Audit visible document runs. WPS keeps many built-in, unused italic style
    # definitions in styles.xml; treating that style catalogue as visible text
    # produces false failures on otherwise non-italic documents.
    for name, xml_text in _read_zip_texts(path, ("word/document.xml",)):
        try:
            root = ET.fromstring(xml_text.encode("utf-8", errors="replace"))
        except ET.ParseError:
            continue
        for run in root.iter(f"{WORD_NS}r"):
            visible_text = "".join(node.text or "" for node in run.iter(f"{WORD_NS}t")).strip()
            if not visible_text:
                continue
            rpr = run.find(f"{WORD_NS}rPr")
            if rpr is None:
                continue
            for tag in ("i", "iCs"):
                element = rpr.find(f"{WORD_NS}{tag}")
                if element is None:
                    continue
                inspected += 1
                if _is_false_value(_local_attr(element, "val")):
                    continue
                hits.append({"entry": name, "tag": tag, "text": visible_text[:100]})
    return {"applicable": True, "ok": not hits, "italic_tags": inspected, "violations": hits[:30]}


def _is_formal_agreement(path: Path, text: str) -> bool:
    if path.suffix.lower() != ".docx":
        return False
    sample = f"{path.stem}\n{text[:6000]}".lower()
    return any(marker in sample for marker in FORMAL_AGREEMENT_MARKERS)


def _is_neia_bilingual_textbook(path: Path) -> bool:
    return path.suffix.lower() == ".docx" and "中英双语标准教材" in path.name


def _docx_formal_spacing_audit(
    path: Path,
    *,
    ignore_textbox_paragraphs: bool = False,
) -> dict[str, Any]:
    entries = dict(_read_zip_texts(path, ("word/document.xml", "word/styles.xml")))
    document_xml = entries.get("word/document.xml", "")
    if not document_xml:
        return {
            "applicable": True,
            "ok": False,
            "mode": "formal_exact_26pt",
            "visible_paragraphs": 0,
            "violations": [{"reason": "word/document.xml is missing"}],
        }

    document_root = ET.fromstring(document_xml.encode("utf-8", errors="replace"))
    style_spacing: dict[str, tuple[int, str]] = {}
    style_parent: dict[str, str] = {}
    styles_xml = entries.get("word/styles.xml", "")
    if styles_xml:
        try:
            styles_root = ET.fromstring(styles_xml.encode("utf-8", errors="replace"))
            for style in styles_root.iter(f"{WORD_NS}style"):
                style_id = _local_attr(style, "styleId") or ""
                if not style_id:
                    continue
                based_on = style.find(f"{WORD_NS}basedOn")
                if based_on is not None:
                    style_parent[style_id] = _local_attr(based_on, "val") or ""
                spacing = style.find(f"{WORD_NS}pPr/{WORD_NS}spacing")
                if spacing is not None:
                    style_spacing[style_id] = (
                        _int_attr(spacing, "line"),
                        (_local_attr(spacing, "lineRule") or "auto").lower(),
                    )
        except ET.ParseError:
            pass

    def inherited_spacing(style_id: str) -> tuple[int, str]:
        seen: set[str] = set()
        current = style_id
        while current and current not in seen:
            seen.add(current)
            if current in style_spacing:
                return style_spacing[current]
            current = style_parent.get(current, "")
        return (0, "")

    textbox_paragraph_ids: set[int] = set()
    if ignore_textbox_paragraphs:
        for container in document_root.iter(f"{WORD_NS}txbxContent"):
            textbox_paragraph_ids.update(id(paragraph) for paragraph in container.iter(f"{WORD_NS}p"))

    violations: list[dict[str, Any]] = []
    visible_paragraphs = 0
    for paragraph_index, paragraph in enumerate(document_root.iter(f"{WORD_NS}p")):
        if id(paragraph) in textbox_paragraph_ids:
            continue
        if ignore_textbox_paragraphs and any(
            True for _ in paragraph.iter(f"{WORD_NS}txbxContent")
        ):
            # The page-one anchor paragraph recursively contains the editable
            # cover text boxes. Its own line spacing is irrelevant because the
            # box paragraphs carry their independently audited cover spacing.
            continue
        visible_text = "".join(node.text or "" for node in paragraph.iter(f"{WORD_NS}t")).strip()
        if not visible_text:
            continue
        visible_paragraphs += 1
        ppr = paragraph.find(f"{WORD_NS}pPr")
        line = 0
        line_rule = ""
        style_id = ""
        if ppr is not None:
            pstyle = ppr.find(f"{WORD_NS}pStyle")
            if pstyle is not None:
                style_id = _local_attr(pstyle, "val") or ""
            spacing = ppr.find(f"{WORD_NS}spacing")
            if spacing is not None:
                line = _int_attr(spacing, "line")
                line_rule = (_local_attr(spacing, "lineRule") or "auto").lower()
        if not line:
            line, line_rule = inherited_spacing(style_id or "Normal")
        if line != 520 or line_rule != "exact":
            violations.append(
                {
                    "paragraph": paragraph_index,
                    "text": visible_text[:100],
                    "line": line,
                    "lineRule": line_rule,
                    "reason": "formal agreement visible text must use exact 26 pt line spacing",
                }
            )

    return {
        "applicable": True,
        "ok": visible_paragraphs > 0 and not violations,
        "mode": "formal_exact_26pt",
        "visible_paragraphs": visible_paragraphs,
        "violations": violations[:30],
    }


def _docx_spacing_audit(
    path: Path,
    *,
    formal_agreement: bool = False,
    bilingual_textbook: bool = False,
) -> dict[str, Any]:
    if path.suffix.lower() != ".docx":
        return {"applicable": False, "ok": True}
    if formal_agreement or bilingual_textbook:
        result = _docx_formal_spacing_audit(
            path,
            ignore_textbox_paragraphs=bilingual_textbook and not formal_agreement,
        )
        if bilingual_textbook and not formal_agreement:
            result["mode"] = "textbook_exact_26pt"
            for violation in result.get("violations", []):
                if "reason" in violation:
                    violation["reason"] = "NEIA bilingual textbook visible text must use exact 26 pt line spacing"
        return result
    violations: list[dict[str, Any]] = []
    inspected = 0
    for name, xml_text in _read_zip_texts(path, ("word/document.xml", "word/styles.xml")):
        try:
            root = ET.fromstring(xml_text.encode("utf-8", errors="replace"))
        except ET.ParseError:
            continue
        for element in root.iter():
            if not element.tag.endswith("}spacing"):
                continue
            inspected += 1
            before = _int_attr(element, "before")
            after = _int_attr(element, "after")
            line = _int_attr(element, "line")
            line_rule = (_local_attr(element, "lineRule") or "auto").lower()
            reasons: list[str] = []
            if before:
                reasons.append("paragraph spacing before must default to 0 pt")
            if after:
                reasons.append("paragraph spacing after must default to 0 pt")
            if line and (line != 240 or line_rule not in {"auto", "none"}):
                reasons.append("line spacing must default to single 1.0")
            if reasons:
                violations.append(
                    {
                        "entry": name,
                        "before": before,
                        "after": after,
                        "line": line,
                        "lineRule": line_rule,
                        "reasons": reasons,
                    }
                )
    return {
        "applicable": True,
        "ok": not violations,
        "mode": "general_single_1_0",
        "spacing_tags": inspected,
        "violations": violations[:30],
    }


def _table_rows(table: ET.Element) -> list[list[str]]:
    rows: list[list[str]] = []
    for tr in table.findall(f"{WORD_NS}tr"):
        row: list[str] = []
        for tc in tr.findall(f"{WORD_NS}tc"):
            span = 1
            grid_span = tc.find(f".//{WORD_NS}gridSpan")
            if grid_span is not None:
                span = max(1, _int_attr(grid_span, "val", 1))
            row.append(_element_text(tc))
            for _ in range(span - 1):
                row.append("")
        if row:
            rows.append(row)
    return rows


def _docx_table_widths(table: ET.Element, col_count: int) -> list[int]:
    widths = [_int_attr(col, "w") for col in table.findall(f"{WORD_NS}tblGrid/{WORD_NS}gridCol")]
    widths = [width for width in widths if width > 0]
    if len(widths) >= col_count:
        return widths[:col_count]

    first_row = table.find(f"{WORD_NS}tr")
    if first_row is not None:
        widths = []
        for tc in first_row.findall(f"{WORD_NS}tc"):
            tc_width = tc.find(f".//{WORD_NS}tcW")
            if tc_width is not None:
                widths.append(_int_attr(tc_width, "w"))
        widths = [width for width in widths if width > 0]
        if len(widths) >= col_count:
            return widths[:col_count]
    return []


def _is_structural_column(header: str, max_units: float, avg_units: float) -> bool:
    normalized = _normalized_header(header)
    if normalized in SHORT_COLUMN_HEADERS:
        return True
    return max_units <= 8 and avg_units <= 6


def _is_narrative_column(header: str, max_units: float, avg_units: float) -> bool:
    normalized = _normalized_header(header)
    if any(marker in normalized for marker in LONG_COLUMN_MARKERS):
        return True
    return max_units >= 28 or avg_units >= 16


def _audit_width_balance(rows: list[list[str]], widths: list[int], table_index: int) -> list[dict[str, Any]]:
    col_count = min(len(widths), max((len(row) for row in rows), default=0))
    if col_count < 3:
        return []
    widths = widths[:col_count]
    width_total = sum(widths)
    if width_total <= 0:
        return []

    columns = [[row[col].strip() if col < len(row) else "" for row in rows] for col in range(col_count)]
    headers = [next((value for value in column if value), "") for column in columns]
    max_units = [max((_text_units(value) for value in column if value), default=1.0) for column in columns]
    avg_units = [
        sum(_text_units(value) for value in column if value) / max(1, sum(1 for value in column if value))
        for column in columns
    ]
    shares = [width / width_total for width in widths]
    violations: list[dict[str, Any]] = []

    avg_width = width_total / col_count
    equal_width = max(widths) - min(widths) <= max(80, avg_width * 0.06)
    density_spread = max(max_units) / max(1.0, min(max_units))
    if equal_width and max(max_units) >= 18 and density_spread >= 2.2:
        violations.append(
            {
                "table_index": table_index,
                "reason": "lazy_equal_width_table",
                "widths": widths,
                "headers": headers,
                "max_text_units": [round(value, 1) for value in max_units],
                "rule": "Tables must allocate width by content density, not equal-width defaults.",
            }
        )

    unit_total = sum(max_units)
    for col, header in enumerate(headers):
        structural = _is_structural_column(header, max_units[col], avg_units[col])
        narrative = _is_narrative_column(header, max_units[col], avg_units[col])
        if structural and shares[col] >= 0.18:
            violations.append(
                {
                    "table_index": table_index,
                    "column": col + 1,
                    "header": header,
                    "reason": "short_column_overwide",
                    "width_share": round(shares[col], 3),
                    "max_text_units": round(max_units[col], 1),
                    "rule": "Short ID/status/code/date columns should use only needed width plus minimal padding.",
                }
            )
        if narrative and unit_total > 0:
            expected_share = max_units[col] / unit_total
            if expected_share >= 0.28 and shares[col] < expected_share * 0.58:
                violations.append(
                    {
                        "table_index": table_index,
                        "column": col + 1,
                        "header": header,
                        "reason": "dense_column_underwidth",
                        "width_share": round(shares[col], 3),
                        "expected_density_share": round(expected_share, 3),
                        "max_text_units": round(max_units[col], 1),
                        "rule": "Dense narrative columns need enough width before text is allowed to wrap into many lines.",
                    }
                )
    return violations


def _docx_table_width_audit(path: Path) -> dict[str, Any]:
    if path.suffix.lower() != ".docx":
        return {"applicable": False, "ok": True}
    entries = _read_zip_texts(path, ("word/document.xml",))
    document_xml = next((text for name, text in entries if name == "word/document.xml"), "")
    if not document_xml:
        return {"applicable": True, "ok": True, "tables_checked": 0, "violations": []}
    try:
        root = ET.fromstring(document_xml.encode("utf-8", errors="replace"))
    except ET.ParseError as exc:
        return {"applicable": True, "ok": False, "tables_checked": 0, "violations": [{"reason": "document_xml_parse_error", "detail": str(exc)}]}

    violations: list[dict[str, Any]] = []
    tables_checked = 0
    for table_index, table in enumerate(root.iter(f"{WORD_NS}tbl"), start=1):
        rows = _table_rows(table)
        col_count = max((len(row) for row in rows), default=0)
        widths = _docx_table_widths(table, col_count)
        if not rows or not widths:
            continue
        tables_checked += 1
        violations.extend(_audit_width_balance(rows, widths, table_index))
    return {"applicable": True, "ok": not violations, "tables_checked": tables_checked, "violations": violations[:40]}


def _xlsx_shared_strings(path: Path) -> list[str]:
    try:
        with zipfile.ZipFile(path) as zf:
            if "xl/sharedStrings.xml" not in zf.namelist():
                return []
            xml_text = zf.read("xl/sharedStrings.xml").decode("utf-8", errors="replace")
    except Exception:
        return []
    try:
        root = ET.fromstring(xml_text.encode("utf-8", errors="replace"))
    except ET.ParseError:
        return []
    return [_element_text(item) for item in root.findall(f"{SPREADSHEET_NS}si")]


def _xlsx_cell_text(cell: ET.Element, shared: list[str]) -> str:
    cell_type = _local_attr(cell, "t") or ""
    if cell_type == "inlineStr":
        item = cell.find(f"{SPREADSHEET_NS}is")
        return _element_text(item) if item is not None else ""
    value = cell.find(f"{SPREADSHEET_NS}v")
    if value is None or value.text is None:
        return ""
    if cell_type == "s":
        try:
            return shared[int(value.text)]
        except (IndexError, ValueError):
            return ""
    return value.text


def _xlsx_column_index(cell_ref: str) -> int:
    letters = re.sub(r"[^A-Za-z]", "", cell_ref).upper()
    index = 0
    for char in letters:
        index = index * 26 + (ord(char) - ord("A") + 1)
    return max(0, index - 1)


def _xlsx_sheet_rows(root: ET.Element, shared: list[str]) -> list[list[str]]:
    rows: list[list[str]] = []
    for row in root.findall(f".//{SPREADSHEET_NS}row"):
        values: dict[int, str] = {}
        for cell in row.findall(f"{SPREADSHEET_NS}c"):
            ref = _local_attr(cell, "r") or ""
            col = _xlsx_column_index(ref) if ref else len(values)
            values[col] = _xlsx_cell_text(cell, shared)
        if values:
            max_col = max(values)
            rows.append([values.get(col, "") for col in range(max_col + 1)])
    return rows


def _xlsx_column_widths(root: ET.Element, col_count: int) -> list[int]:
    widths = [0 for _ in range(col_count)]
    for col in root.findall(f".//{SPREADSHEET_NS}cols/{SPREADSHEET_NS}col"):
        start = max(1, _int_attr(col, "min", 1)) - 1
        end = min(col_count, max(start + 1, _int_attr(col, "max", start + 1)))
        try:
            width = int(float(_local_attr(col, "width") or "0") * 256)
        except ValueError:
            width = 0
        for index in range(start, end):
            widths[index] = width
    return [width if width > 0 else 8 * 256 for width in widths]


def _xlsx_table_width_audit(path: Path) -> dict[str, Any]:
    if path.suffix.lower() != ".xlsx":
        return {"applicable": False, "ok": True}
    shared = _xlsx_shared_strings(path)
    violations: list[dict[str, Any]] = []
    sheets_checked = 0
    try:
        with zipfile.ZipFile(path) as zf:
            sheet_names = [name for name in zf.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", name)]
            for sheet_index, name in enumerate(sheet_names, start=1):
                xml_text = zf.read(name).decode("utf-8", errors="replace")
                try:
                    root = ET.fromstring(xml_text.encode("utf-8", errors="replace"))
                except ET.ParseError:
                    continue
                rows = _xlsx_sheet_rows(root, shared)
                col_count = max((len(row) for row in rows), default=0)
                if col_count < 3:
                    continue
                sheets_checked += 1
                widths = _xlsx_column_widths(root, col_count)
                for violation in _audit_width_balance(rows, widths, sheet_index):
                    violation["sheet"] = name
                    violations.append(violation)
    except Exception as exc:
        return {"applicable": True, "ok": False, "sheets_checked": sheets_checked, "violations": [{"reason": "xlsx_parse_error", "detail": str(exc)}]}
    return {"applicable": True, "ok": not violations, "sheets_checked": sheets_checked, "violations": violations[:40]}


def _pptx_layout_audit(path: Path) -> dict[str, Any]:
    if path.suffix.lower() != ".pptx":
        return {"applicable": False, "ok": True}
    tiny_text: list[dict[str, Any]] = []
    autofit: list[str] = []
    slides = 0
    for name, xml_text in _read_zip_texts(path, ("ppt/slides/",)):
        if not re.search(r"ppt/slides/slide\d+\.xml$", name):
            continue
        slides += 1
        if "normAutofit" in xml_text or "spAutoFit" in xml_text:
            autofit.append(name)
        for match in re.finditer(r'\ssz="(\d+)"', xml_text):
            value = int(match.group(1))
            if value < 1000:
                tiny_text.append({"slide": name, "hundredth_points": value})
    return {
        "applicable": True,
        "ok": not tiny_text and not autofit,
        "slides": slides,
        "tiny_text": tiny_text[:30],
        "autofit": autofit[:30],
    }


def _pptx_italic_audit(path: Path) -> dict[str, Any]:
    if path.suffix.lower() != ".pptx":
        return {"applicable": False, "ok": True}
    hits: list[dict[str, Any]] = []
    inspected = 0
    for name, xml_text in _read_zip_texts(path, ("ppt/slides/", "ppt/slideMasters/", "ppt/slideLayouts/")):
        try:
            root = ET.fromstring(xml_text.encode("utf-8", errors="replace"))
        except ET.ParseError:
            continue
        for element in root.iter():
            italic = _local_attr(element, "i")
            if italic is None:
                continue
            inspected += 1
            if _is_false_value(italic):
                continue
            hits.append({"entry": name, "tag": element.tag.split("}")[-1], "value": italic})
    return {"applicable": True, "ok": not hits, "italic_attrs": inspected, "violations": hits[:30]}


def _zip_hygiene(path: Path) -> dict[str, Any]:
    if path.suffix.lower() != ".zip":
        return {"applicable": False, "ok": True}
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
    private_hits = [name for name in names if any(part.lower() in name.lower() for part in PRIVATE_ZIP_PARTS)]
    return {"applicable": True, "ok": not private_hits, "entries": len(names), "private_hits": private_hits[:40]}


def audit_deliverables(
    paths: CevitaPaths,
    file_paths: list[str],
    *,
    project: str = "global",
    required_terms: list[str] | None = None,
    strict: bool = False,
    write_report: bool = True,
) -> dict[str, Any]:
    store = CevitaStore(paths)
    store.init()
    required_terms = required_terms or []
    checks: list[dict[str, Any]] = []
    inspected: list[str] = []

    for raw in file_paths:
        path = Path(raw).expanduser()
        inspected.append(str(path))
        exists = path.exists() and path.is_file()
        checks.append(_check(f"{path.name}: exists", exists, str(path)))
        if not exists:
            continue
        checks.append(_check(f"{path.name}: non_empty", path.stat().st_size > 0, "File has content.", {"size": path.stat().st_size}))
        text = ""
        if path.suffix.lower() in {".txt", ".md", ".json", ".csv", ".docx", ".pptx"}:
            text = _extract_office_text(path)
            markers = _find_markers(text)
            checks.append(_check(f"{path.name}: no_mojibake", not markers, "No common mojibake markers in visible text.", markers))
            if required_terms:
                missing = [term for term in required_terms if term not in text]
                checks.append(_check(f"{path.name}: required_terms", not missing, "Required terms are present.", {"missing": missing, "required": required_terms}))
            forbidden = [term for term in FORBIDDEN_PUBLIC_TERMS if term in text]
            checks.append(_check(f"{path.name}: no_forbidden_public_terms", not forbidden, "No old public brand leakage.", forbidden))
        font_audit = _docx_font_audit(path)
        if font_audit["applicable"]:
            checks.append(_check(f"{path.name}: docx_fonts", font_audit["ok"], "DOCX should not contain known bad fallback fonts.", font_audit))
        italic_audit = _docx_italic_audit(path)
        if italic_audit["applicable"]:
            checks.append(_check(f"{path.name}: docx_no_italic", italic_audit["ok"], "Chairman-facing DOCX files must not use italic text.", italic_audit))
        formal_agreement = _is_formal_agreement(path, text)
        bilingual_textbook = _is_neia_bilingual_textbook(path)
        spacing_audit = _docx_spacing_audit(
            path,
            formal_agreement=formal_agreement,
            bilingual_textbook=bilingual_textbook,
        )
        if spacing_audit["applicable"]:
            spacing_detail = (
                "Formal agreement paragraphs must use 0 pt before/after and exact 26 pt line spacing."
                if formal_agreement
                else (
                    "NEIA bilingual textbook paragraphs must use 0 pt before/after and exact 26 pt line spacing."
                    if bilingual_textbook
                    else "DOCX paragraphs should default to 0 pt before/after and single 1.0 line spacing."
                )
            )
            checks.append(_check(f"{path.name}: docx_compact_spacing", spacing_audit["ok"], spacing_detail, spacing_audit))
        party_table_audit = _docx_party_opening_table_audit(path)
        if party_table_audit["applicable"]:
            checks.append(
                _check(
                    f"{path.name}: docx_party_opening_no_tables",
                    party_table_audit["ok"],
                    "Contract/MOU opening party information must use normal paragraphs, not a DOCX table.",
                    party_table_audit,
                )
            )
        docx_table_width_audit = _docx_table_width_audit(path)
        if docx_table_width_audit["applicable"]:
            checks.append(_check(f"{path.name}: docx_table_widths", docx_table_width_audit["ok"], "DOCX tables must allocate column width by content density, not equal-width defaults.", docx_table_width_audit))
        pptx_audit = _pptx_layout_audit(path)
        if pptx_audit["applicable"]:
            checks.append(_check(f"{path.name}: pptx_layout", pptx_audit["ok"], "PPTX should not use tiny text or autofit as a hidden overflow patch.", pptx_audit))
        pptx_italic_audit = _pptx_italic_audit(path)
        if pptx_italic_audit["applicable"]:
            checks.append(_check(f"{path.name}: pptx_no_italic", pptx_italic_audit["ok"], "Chairman-facing PPTX files must not use italic text.", pptx_italic_audit))
        xlsx_table_width_audit = _xlsx_table_width_audit(path)
        if xlsx_table_width_audit["applicable"]:
            checks.append(_check(f"{path.name}: xlsx_table_widths", xlsx_table_width_audit["ok"], "XLSX sheets must allocate column width by content density, not equal-width defaults.", xlsx_table_width_audit))
        zip_audit = _zip_hygiene(path)
        if zip_audit["applicable"]:
            checks.append(_check(f"{path.name}: zip_hygiene", zip_audit["ok"], "Zip should not include private runtime, git, cache or node_modules data.", zip_audit))

    def _check_ok(item: dict[str, Any]) -> bool:
        return bool(item["ok"]) or (not strict and item.get("severity") == "warning")

    ok = all(_check_ok(item) for item in checks)
    result = {
        "ok": ok,
        "checked_at": utc_now(),
        "project": project,
        "files": inspected,
        "strict": strict,
        "checks": checks,
    }
    failed_checks = [item for item in checks if not item["ok"]]
    if strict:
        result["blocked"] = bool(failed_checks)
        result["blocking_reasons"] = [item["name"] for item in failed_checks[:40]]

    report_path: Path | None = None
    if write_report:
        paths.quality_reports.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        report_path = paths.quality_reports / f"quality_gate_{stamp}.json"
        latest = paths.quality_reports / "quality_gate_latest.json"
        text = json.dumps(result, ensure_ascii=False, indent=2)
        report_path.write_text(text + "\n", encoding="utf-8-sig", newline="\n")
        latest.write_text(text + "\n", encoding="utf-8-sig", newline="\n")
        result["report_path"] = str(report_path)
        result["latest_report_path"] = str(latest)

    audit_id = store.write_audit(
        event="quality_gate.audit",
        action="quality_gate",
        target=";".join(inspected),
        risk_level="L1",
        result="ok" if ok else "failed",
        reason="Cevita deliverable quality gate completed",
        evidence=[str(report_path)] if report_path else inspected,
    )
    result["audit_id"] = audit_id
    return result

