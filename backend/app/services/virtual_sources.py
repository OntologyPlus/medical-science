"""无商业源/厂商确认前的虚拟适配层。所有输出必须带 virtual 标记，不得当作正式数据。"""
from __future__ import annotations

import os

VIRTUAL_EDC_NOTICE = (
    "【虚拟】Rave/InForm/Viedoc 全量导出格式尚未由厂商确认。"
    "当前仅按公开列名做字段映射演示，导入结果不能替代正式 EDC 接口认证。"
)

VIRTUAL_OCR_NOTICE = (
    "【虚拟】未配置视觉 OCR，且无统一病历模板。"
    "本路径不识别上传影像中的真实文字；结论来自已导入 Listing 规则，页码为样本占位。"
)

VIRTUAL_TEMPLATE_NOTICE = (
    "【虚拟】公司 CSR/方案/M2.5 Word 模板尚未数字化。"
    "导出使用 ICH 通用骨架 + 占位域，页眉已标明非正式模板，不能用于申报提交。"
)

VIRTUAL_COMMERCIAL_NOTICE = (
    "【虚拟】药智网/医药魔方/IQVIA 商业接口未开通。"
    "下列条目仅为字段结构演示，禁止当作真实竞品或销售数据。"
)


def virtual_ocr_document(file_path: str) -> dict:
    name = os.path.basename(file_path) or "upload"
    text = (
        f"{VIRTUAL_OCR_NOTICE}\n"
        f"关联上传文件名（未解析内容）: {name}\n"
        "样本页 1：虚拟病历封面\n"
        "样本页 2：虚拟检验单（不代表本文件像素）\n"
    )
    return {
        "file_path": file_path,
        "text": text,
        "virtual": True,
        "pages": [
            {"page_num": 1, "text": text, "virtual": True},
        ],
    }


def commercial_catalog(source: str) -> list[dict]:
    src = (source or "yaozhi").lower()
    label = "药智网" if src == "yaozhi" else ("医药魔方" if src in ("mofang", "insight") else source)
    prefix = f"【虚拟·{label}】"
    return [
        {
            "name": f"{prefix}虚拟对照药-银屑病-IL17",
            "name_en": "Virtual IL-17 Comparator",
            "target": "IL-17A",
            "manufacturer": "虚拟厂商A",
            "phase": "approved",
            "indications": ["斑块状银屑病（虚拟适应症）"],
            "approval_dates": {"cn": "2022-01-01", "us": "2021-06-01"},
            "description": f"{VIRTUAL_COMMERCIAL_NOTICE} 全球销售额（IQVIA 虚拟）：未订阅，填 —。",
        },
        {
            "name": f"{prefix}虚拟在研药-银屑病-IL23",
            "name_en": "Virtual IL-23 Candidate",
            "target": "IL-23",
            "manufacturer": "虚拟厂商B",
            "phase": "III",
            "indications": ["中重度斑块状银屑病（虚拟）"],
            "approval_dates": {},
            "description": f"{VIRTUAL_COMMERCIAL_NOTICE} 阶段为演示值。",
        },
        {
            "name": f"{prefix}虚拟早期分子-TYK2",
            "name_en": "Virtual TYK2 Molecule",
            "target": "TYK2",
            "manufacturer": "虚拟厂商C",
            "phase": "II",
            "indications": ["银屑病（虚拟）"],
            "approval_dates": {},
            "description": f"{VIRTUAL_COMMERCIAL_NOTICE}",
        },
    ]


def ensure_virtual_word_template(kind: str) -> str:
    """生成带页眉标注的虚拟公司模板，返回本地路径。"""
    try:
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH
    except ImportError as exc:
        raise RuntimeError("python-docx 未安装，无法生成虚拟公司模板") from exc

    kind = (kind or "csr").lower()
    titles = {
        "csr": "虚拟公司 CSR 模板（ICH E3 骨架）",
        "protocol": "虚拟公司方案模板（ICH M11 骨架）",
        "m25": "虚拟公司 M2.5 模板",
        "m273": "虚拟公司 M2.7.3 模板",
        "m274": "虚拟公司 M2.7.4 模板",
    }
    out_dir = os.path.join(os.path.dirname(__file__), "..", "..", "uploads", "virtual_templates")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.abspath(os.path.join(out_dir, f"virtual_company_{kind}.docx"))

    doc = Document()
    section = doc.sections[0]
    header = section.header.paragraphs[0]
    header.text = VIRTUAL_TEMPLATE_NOTICE
    title = doc.add_heading(titles.get(kind, titles["csr"]), level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph("占位域（未与公司正式域映射）：")
    if kind == "csr":
        for code, name in (
            ("{{CSR.4.4_benefit_risk}}", "4.4 受益与风险评估"),
            ("{{CSR.header_protocol_id}}", "页眉方案号"),
            ("{{CSR.footer_confidential}}", "页脚保密声明"),
        ):
            doc.add_paragraph(f"{name}：{code}")
    elif kind == "protocol":
        doc.add_paragraph("{{PROTOCOL.synopsis}} 方案摘要")
        doc.add_paragraph("{{PROTOCOL.ich_m11_toc}} 目录")
    else:
        doc.add_paragraph("{{ECTD.iss_table}} ISS 汇总表（虚拟占位）")
        doc.add_paragraph("{{ECTD.company_style}} 公司版式（未接入）")
    doc.add_paragraph("")
    doc.add_paragraph("正文将由系统按 ICH 结构追加。正式申报请替换为已数字化的公司模板。")
    doc.save(path)
    return path


def virtual_rave_xlsx_bytes() -> bytes:
    from io import BytesIO
    import openpyxl

    headers = [
        "Study", "Subject", "Site", "RecordType", "ARM", "Age", "Sex",
        "Visit", "VisitNum", "PlanDate", "VisitDate",
        "TestName", "Value", "Unit", "LBNRIND",
        "AETERM", "AEDECOD", "AEBODSYS", "AETOXGR", "AESER", "AEREL",
        "EndpointName",
    ]
    rows = [
        ["PAS-VIRTUAL", "001-099", "01", "SUBJECT", "产品A 300mg Q4W", 42, "F"] + [""] * 15,
        ["PAS-VIRTUAL", "001-099", "01", "VISIT", "", "", "", "第4周", 3, "2025-07-01", "2025-07-12"] + [""] * 11,
        ["PAS-VIRTUAL", "001-099", "01", "LAB", "", "", "", "第4周", "", "2025-07-01", "2025-07-12", "ALT", 55, "U/L", "NCS"] + [""] * 7,
        ["PAS-VIRTUAL", "001-099", "01", "AE", "", "", "", "", "", "", "2025-07-10", "", "", "", "", "头痛", "头痛", "神经系统疾病", 2, "false", "possible", ""],
        ["PAS-VIRTUAL", "001-099", "01", "EFFICACY", "", "", "", "第4周", "", "", "2025-07-12", "PASI评分", 12, "分", "", "", "", "", "", "", "", "PASI评分"],
    ]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "VIRTUAL_RAVE"
    ws.append(headers)
    for row in rows:
        padded = list(row) + [""] * max(0, len(headers) - len(row))
        ws.append(padded[: len(headers)])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
