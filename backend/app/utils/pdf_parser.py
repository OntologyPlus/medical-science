import pdfplumber
from typing import Optional


def parse_pdf(file_path: str) -> dict:
    """
    解析PDF文件，返回文本内容和元数据

    Returns:
        {
            "text": "全文本内容",
            "pages": [{"page_number": 1, "text": "页面文本", "tables": [...]}],
            "page_count": 总页数
        }
    """
    result = {
        "text": "",
        "pages": [],
        "page_count": 0
    }

    with pdfplumber.open(file_path) as pdf:
        result["page_count"] = len(pdf.pages)

        for i, page in enumerate(pdf.pages):
            page_text = page.extract_text() or ""
            tables = page.extract_tables() or []

            result["text"] += page_text + "\n"
            result["pages"].append({
                "page_number": i + 1,
                "text": page_text,
                "tables": tables
            })

    return result
