from __future__ import annotations

import html
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

from cevita.config import CevitaPaths
from cevita.quality_gate import audit_deliverables


W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
S_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


def p(text: str, ppr: str = "", rpr: str = "") -> str:
    return f"<w:p>{ppr}<w:r>{rpr}<w:t>{html.escape(text)}</w:t></w:r></w:p>"


def table(widths: list[int], rows: list[list[str]]) -> str:
    grid = "".join(f'<w:gridCol w:w="{width}" />' for width in widths)
    rendered_rows = []
    for row in rows:
        cells = "".join(f"<w:tc>{p(cell)}</w:tc>" for cell in row)
        rendered_rows.append(f"<w:tr>{cells}</w:tr>")
    return f"<w:tbl><w:tblGrid>{grid}</w:tblGrid>{''.join(rendered_rows)}</w:tbl>"


def write_docx(path: Path, body_xml: str) -> None:
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W_NS}"><w:body>{body_xml}<w:sectPr /></w:body></w:document>'
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", document_xml)


def inline_cell(ref: str, text: str) -> str:
    return f'<c r="{ref}" t="inlineStr"><is><t>{html.escape(text)}</t></is></c>'


def write_xlsx(path: Path, widths: list[int], rows: list[list[str]]) -> None:
    cols = "".join(
        f'<col min="{index}" max="{index}" width="{width}" customWidth="1" />'
        for index, width in enumerate(widths, start=1)
    )
    rendered_rows = []
    for row_index, row in enumerate(rows, start=1):
        cells = []
        for col_index, value in enumerate(row):
            col_name = chr(ord("A") + col_index)
            cells.append(inline_cell(f"{col_name}{row_index}", value))
        rendered_rows.append(f'<row r="{row_index}">{"".join(cells)}</row>')
    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<worksheet xmlns="{S_NS}"><cols>{cols}</cols><sheetData>{"".join(rendered_rows)}</sheetData></worksheet>'
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)


def failed_check_names(payload: dict) -> set[str]:
    return {item["name"] for item in payload["checks"] if not item["ok"]}


def main() -> int:
    tmp_root = Path(tempfile.mkdtemp(prefix="cevita_chairman_file_style_gate_"))
    try:
        paths = CevitaPaths.from_home(tmp_root / "runtime")
        bad_table_docx = tmp_root / "bad_equal_width_table.docx"
        good_table_docx = tmp_root / "good_density_width_table.docx"
        bad_style_docx = tmp_root / "bad_italic_spacing.docx"
        good_formal_docx = tmp_root / "good_formal_mou.docx"
        bad_formal_spacing_docx = tmp_root / "bad_formal_mou_spacing.docx"
        good_textbook_docx = tmp_root / "大学一年级上学期_新能源技术与应用_中英双语标准教材_四号26磅修正版.docx"
        bad_textbook_spacing_docx = tmp_root / "大学一年级下学期_新能源革命_中英双语标准教材_错误单倍行距.docx"
        bad_table_xlsx = tmp_root / "bad_equal_width_table.xlsx"

        long_service = "负责客户开发、方案说明、售后协调、资料归档、跟进付款和跨部门沟通，需要足够宽度避免被强行换成很多行。"
        table_rows = [["编号", "服务内容", "适合客户"], ["C1", long_service, "经销商和项目客户"]]
        write_docx(bad_table_docx, p("服务清单") + table([3200, 3200, 3200], table_rows))
        write_docx(good_table_docx, p("服务清单") + table([700, 6400, 3300], table_rows))
        write_docx(
            bad_style_docx,
            p(
                "这段文字不应使用斜体，也不应使用额外行距。",
                '<w:pPr><w:spacing w:after="120" w:line="360" w:lineRule="auto" /></w:pPr>',
                "<w:rPr><w:i /></w:rPr>",
            ),
        )
        write_docx(
            good_formal_docx,
            p(
                "MEMORANDUM OF UNDERSTANDING",
                '<w:pPr><w:spacing w:before="0" w:after="0" w:line="520" w:lineRule="exact" /></w:pPr>',
            ),
        )
        write_docx(
            bad_formal_spacing_docx,
            p(
                "MEMORANDUM OF UNDERSTANDING",
                '<w:pPr><w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto" /></w:pPr>',
            ),
        )
        write_docx(
            good_textbook_docx,
            p(
                "Chapter 1: Overview of New Energy / 第一章：新能源概述",
                '<w:pPr><w:spacing w:before="0" w:after="0" w:line="520" w:lineRule="exact" /></w:pPr>',
            ),
        )
        write_docx(
            bad_textbook_spacing_docx,
            p(
                "Chapter 1: Energy Revolution / 第一章：能源革命",
                '<w:pPr><w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto" /></w:pPr>',
            ),
        )
        write_xlsx(bad_table_xlsx, [18, 18, 18], table_rows)

        bad_table_payload = audit_deliverables(paths, [str(bad_table_docx)], project="cevita-test", strict=True, write_report=False)
        assert bad_table_payload["ok"] is False
        assert any(name.endswith(": docx_table_widths") for name in failed_check_names(bad_table_payload))

        good_table_payload = audit_deliverables(paths, [str(good_table_docx)], project="cevita-test", strict=True, write_report=False)
        assert good_table_payload["ok"] is True, json.dumps(good_table_payload, ensure_ascii=False, indent=2)

        bad_style_payload = audit_deliverables(paths, [str(bad_style_docx)], project="cevita-test", strict=True, write_report=False)
        assert bad_style_payload["ok"] is False
        failed = failed_check_names(bad_style_payload)
        assert any(name.endswith(": docx_no_italic") for name in failed)
        assert any(name.endswith(": docx_compact_spacing") for name in failed)

        good_formal_payload = audit_deliverables(paths, [str(good_formal_docx)], project="cevita-test", strict=True, write_report=False)
        assert good_formal_payload["ok"] is True, json.dumps(good_formal_payload, ensure_ascii=False, indent=2)
        formal_spacing = next(item for item in good_formal_payload["checks"] if item["name"].endswith(": docx_compact_spacing"))
        assert formal_spacing["evidence"]["mode"] == "formal_exact_26pt"

        bad_formal_payload = audit_deliverables(paths, [str(bad_formal_spacing_docx)], project="cevita-test", strict=True, write_report=False)
        assert bad_formal_payload["ok"] is False
        assert any(name.endswith(": docx_compact_spacing") for name in failed_check_names(bad_formal_payload))

        good_textbook_payload = audit_deliverables(paths, [str(good_textbook_docx)], project="cevita-test", strict=True, write_report=False)
        assert good_textbook_payload["ok"] is True, json.dumps(good_textbook_payload, ensure_ascii=False, indent=2)
        textbook_spacing = next(item for item in good_textbook_payload["checks"] if item["name"].endswith(": docx_compact_spacing"))
        assert textbook_spacing["evidence"]["mode"] == "textbook_exact_26pt"

        bad_textbook_payload = audit_deliverables(paths, [str(bad_textbook_spacing_docx)], project="cevita-test", strict=True, write_report=False)
        assert bad_textbook_payload["ok"] is False
        assert any(name.endswith(": docx_compact_spacing") for name in failed_check_names(bad_textbook_payload))

        bad_xlsx_payload = audit_deliverables(paths, [str(bad_table_xlsx)], project="cevita-test", strict=True, write_report=False)
        assert bad_xlsx_payload["ok"] is False
        assert any(name.endswith(": xlsx_table_widths") for name in failed_check_names(bad_xlsx_payload))

        print(json.dumps({"ok": True, "home": str(tmp_root)}, ensure_ascii=False, indent=2))
        return 0
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
