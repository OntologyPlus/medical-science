from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph


def parse_docx(file_path: str) -> dict:
    """
    解析DOCX文件，返回文本内容和元数据

    Returns:
        {
            "text": "全文本内容",
            "sections": [{"title": "章节标题", "text": "章节内容"}],
            "page_count": -1 (DOCX无分页概念)
        }
    """
    doc = Document(file_path)

    full_text = []
    sections = []
    current_section = {"title": "", "text": ""}

    for element in doc.element.body:
        tag = element.tag.split('}')[-1] if '}' in element.tag else element.tag

        if tag == 'p':
            para_text = ""
            for child in element.iter():
                if child.text:
                    para_text += child.text

            if para_text:
                full_text.append(para_text)

                # 检测是否为标题 (基于样式)
                for run in element.iter():
                    if run.text and run.text.strip():
                        break

                if current_section["text"]:
                    if para_text.strip() and len(para_text) < 100:
                        # 可能是新章节标题
                        sections.append(current_section)
                        current_section = {"title": para_text.strip(), "text": ""}
                    else:
                        current_section["text"] += para_text + "\n"
                else:
                    current_section["text"] += para_text + "\n"

    if current_section["text"]:
        sections.append(current_section)

    return {
        "text": "\n".join(full_text),
        "sections": sections,
        "page_count": -1
    }
