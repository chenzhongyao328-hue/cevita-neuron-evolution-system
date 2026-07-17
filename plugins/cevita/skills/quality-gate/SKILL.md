---
name: quality-gate
description: Use before final delivery of Word/WPS, Excel/WPS, PowerPoint, PDF, website, email, public article, client material, quotation, service list, code, or desktop automation result. Routes the task through Cevita permission preflight, quality checks, evidence capture, and learning audit.
---

# Quality Gate

Final output is not complete until the relevant gate passes or a limitation is clearly reported.

After a gate passes or fails, update Cevita Life Kernel with `cevita_life_tick` or `cevita.cli life-tick`. Failures must increase repair pressure and produce a next action before the next similar delivery.

## Required Checks

<!-- CEVITA_FORMAL_DOCX_SMALL_FOUR_RULE_START -->
### Formal Word / MOU Hard Gate

- For contracts, MOU, LOI, cooperation agreements and framework agreements, audit the actual DOCX with:

```powershell
python D:\Cevita\scripts\check_chairman_docx_standard.py "<formal DOCX path>"
```

- The gate must reject any visible document-body run that is not effectively 小四号 / 12 pt, any visible body paragraph that is not fixed/exact 26 pt, all italic text, and any opening party-information table. 五号 / 10.5 pt is not permitted unless 主席 explicitly overrides the rule in the current task.
<!-- CEVITA_FORMAL_DOCX_SMALL_FOUR_RULE_END -->

<!-- CEVITA_FORMAL_DOCX_FIRST_PAGE_RULE_START -->
### Formal Agreement First-Page And Source-Fact Gate

- Render and inspect page one. It should contain the approved VI, title, date/place and concise party information with clear hierarchy and breathing room. Recitals/background/purpose should begin on the following page unless 主席 explicitly chooses otherwise.
- Reject unsupported or asymmetric legal identity fields, including `Trade Name / 商号`, `Authorized Representative` and nominated-affiliate wording, unless an authoritative source and the current task require them.
- The mechanical checker rejects these fields by default. Use its explicit allow flags only when the current task contains evidence and approval; never enable them as a convenience.
<!-- CEVITA_FORMAL_DOCX_FIRST_PAGE_RULE_END -->

<!-- CEVITA_FORMAL_DOCX_FLOW_RULE_START -->
### DOCX Pagination-Flow Gate

- Inspect paragraph properties as well as rendered pages. Ordinary body/note paragraphs must not use `keep_together=True` or `keep_with_next=True`; only headings may stay with the next paragraph.
- Fail when universal paragraph locks create large unused page regions that the following ordinary text could have occupied.
- Run `D:\Cevita\scripts\check_chairman_docx_standard.py "<formal DOCX path>"` and perform full-page render inspection before delivery.
<!-- CEVITA_FORMAL_DOCX_FLOW_RULE_END -->

<!-- CEVITA_CHAIRMAN_FACT_FIDELITY_RULE_START -->
### Chairman-Supplied Fact-Fidelity Gate

- Compare the final document against the Chairman's original brief and approved source materials. Fail when a supplied annual/historical figure has been replaced by partial-period research or when supplied strong claims have been silently weakened.
- For the E-GO / Sharif MOU, run `D:\Cevita\scripts\check_ego_sharif_mou_facts.py "<DOCX path>"` and require zero missing baseline facts and zero forbidden substitutions. The gate must require NIO CHEN as Association Chairman, E-GO as chairman organization, and E-GO leadership of standard formulation; it must reject `participated` / `参与`.
<!-- CEVITA_CHAIRMAN_FACT_FIDELITY_RULE_END -->

<!-- CEVITA_CONCISE_MOU_LENGTH_RULE_START -->
### Bilingual MOU Length Gate

- Export the final DOCX through WPS and require 5-8 pages, with 8 pages as the hard maximum unless the Chairman approved more.
- Run `D:\Cevita\scripts\check_ego_sharif_mou_length.py "<DOCX path>" --pdf "<WPS PDF path>" --min-pages 5 --max-pages 8`.
- Fail on research-source notes, definitive-agreement bloat, more than 100 visible paragraphs or more than 9 MOU/signature headings.
<!-- CEVITA_CONCISE_MOU_LENGTH_RULE_END -->

<!-- CEVITA_CHAIRMAN_LAYOUT_MASTER_RULE_START -->
- A formal Word/WPS file manually corrected and saved by 主席 is the immutable layout master for every subsequent revision. Copy that file and edit content only; never reconstruct its page setup or pagination from defaults.
- Before editing, fingerprint page width and height, all four margins, gutter, header/footer distances, section start, different-first-page and odd/even-page settings, exact header/footer XML and PAGE/NUMPAGES field configuration.
- Before delivery, run `D:\Cevita\scripts\check_chairman_docx_layout_master.py "<Chairman master DOCX>" "<candidate DOCX>"`. Any difference is a hard failure and the file is unfinished.
- The approved E-GO / Sharif geometry fingerprint is stored at `E:\Chairman_Business_Knowledge_Base\profile\references\EGO_Sharif_MOU_layout_geometry_master_20260710.json`.
<!-- CEVITA_CHAIRMAN_LAYOUT_MASTER_RULE_END -->

- Word/PDF: format, fonts, paragraph spacing, numbering, tables.
- Word contract/MOU/LOI/agreement files: opening 甲方/乙方/丙方 or Party A/Party B/Party C information must be normal paragraphs. If a DOCX table contains the opening party names plus address/contact/email/phone fields, the gate must fail.
- PPT: readable full-size preview, no overlap, no tiny text.
- Excel: row height, column width, formulas, source sheets, filters.
- All file tables: never use lazy equal-width columns. Allocate width by content density, longest short field and expected wrapped-line balance. If one column wraps to 15-20 lines while others are 2-3 lines, redistribute width, split/rewrite/split table or page.
- Page layout: if upper content is crowded/overlapping and lower space is empty, move blocks down, enlarge text boxes/tables, increase spacing or re-layout before delivery.
- Website: desktop/mobile render, form behavior, login exposure, screenshots.
- Email/message: recipient, CC/BCC, attachment, sensitive content, stop-contact wording.
- Desktop automation: screen verification, active app, safe target, stop on mismatch.

## Permission Preflight

Prefer MCP before local actions:

```text
cevita_permission_preflight
```

If MCP is not available, run:

```powershell
cevita permission-preflight --actions file.read file.write --paths "<target path>"
```

For high-risk actions, report the exact needed Chairman confirmation rather than saying "contact administrator".

