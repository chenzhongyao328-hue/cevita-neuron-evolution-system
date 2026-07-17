from __future__ import annotations

import json
import shutil
import tempfile
import zipfile
from pathlib import Path

from cevita.config import CevitaPaths
from cevita.quality_gate import audit_deliverables


W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def p(text: str) -> str:
    return (
        '<w:p><w:pPr><w:spacing w:before="0" w:after="0" '
        'w:line="520" w:lineRule="exact" /></w:pPr>'
        f'<w:r><w:t>{text}</w:t></w:r></w:p>'
    )


def table(*cells: str) -> str:
    rendered = "".join(f"<w:tc>{p(cell)}</w:tc>" for cell in cells)
    return f"<w:tbl><w:tr>{rendered}</w:tr></w:tbl>"


def write_docx(path: Path, body_xml: str) -> None:
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W_NS}"><w:body>{body_xml}<w:sectPr /></w:body></w:document>'
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", document_xml)


def failed_check_names(payload: dict) -> set[str]:
    return {item["name"] for item in payload["checks"] if not item["ok"]}


def main() -> int:
    tmp_root = Path(tempfile.mkdtemp(prefix="cevita_party_table_gate_"))
    try:
        paths = CevitaPaths.from_home(tmp_root / "runtime")
        bad_docx = tmp_root / "bad_opening_party_table.docx"
        good_docx = tmp_root / "good_opening_party_paragraphs.docx"
        signature_docx = tmp_root / "signature_table_late.docx"

        write_docx(
            bad_docx,
            p("合作协议")
            + table("甲方名称", "甲方地址", "乙方名称", "乙方地址")
            + p("第一条 合作内容"),
        )
        write_docx(
            good_docx,
            p("合作协议")
            + p("甲方：某公司。地址：某地。")
            + p("乙方：某协会。地址：某地。")
            + p("第一条 合作内容"),
        )
        write_docx(
            signature_docx,
            p("合作协议")
            + p("第一条 合作内容")
            + table("甲方签字盖章日期", "乙方签字盖章日期"),
        )

        bad_payload = audit_deliverables(paths, [str(bad_docx)], project="cevita-test", strict=True, write_report=False)
        assert bad_payload["ok"] is False
        assert any(name.endswith(": docx_party_opening_no_tables") for name in failed_check_names(bad_payload))

        good_payload = audit_deliverables(paths, [str(good_docx)], project="cevita-test", strict=True, write_report=False)
        assert good_payload["ok"] is True, json.dumps(good_payload, ensure_ascii=False, indent=2)

        signature_payload = audit_deliverables(paths, [str(signature_docx)], project="cevita-test", strict=True, write_report=False)
        assert signature_payload["ok"] is True, json.dumps(signature_payload, ensure_ascii=False, indent=2)

        print(json.dumps({"ok": True, "home": str(tmp_root)}, ensure_ascii=False, indent=2))
        return 0
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
