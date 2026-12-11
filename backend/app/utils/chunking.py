import re
from typing import Optional


_TABLE_BLOCK_RE = re.compile(
    r'(\|[^\n]+\|\n\|[-:| ]+\|\n(?:\|[^\n]+\|\n)*)',
    re.MULTILINE
)


def chunk_document(
    content: str,
    metadata: dict,
    max_tokens: int = 1000,
    chunk_overlap: int = 100
) -> list[dict]:
    """
    按章节层级分块，优先保持语义完整性：
    1. 按章节标题分割 (一级标题 → 二级标题)
    2. 单块不超过 max_tokens tokens
    3. 表格单独成块
    4. 保留页码/章节元数据用于引用溯源

    Args:
        content: 文档全文
        metadata: {"filename": str, "doc_id": int, "notebook_id": int, ...}
        max_tokens: 单块最大 token 数
        chunk_overlap: 块之间重叠的字符数

    Returns:
        list[dict]: 每个 chunk 包含 content 和元数据
    """
    # 估算 tokens 到字符的比例 (中文 ~1.5 chars/token)
    max_chars = max_tokens * 3

    chunks = []

    # 尝试按标题分割
    sections = split_by_headings(content)

    if len(sections) > 1:
        for section in sections:
            section_chunks = chunk_text(
                section["text"],
                max_chars=max_chars,
                overlap=chunk_overlap,
                section_title=section.get("heading"),
                page_number=section.get("page_number"),
                metadata=metadata
            )
            chunks.extend(section_chunks)
    else:
        # 无标题结构，直接按长度分割
        chunks = chunk_text(
            content,
            max_chars=max_chars,
            overlap=chunk_overlap,
            metadata=metadata
        )

    return chunks


def chunk_text_hybrid(
    text: str,
    metadata: Optional[dict] = None,
    max_tokens: int = 1000,
    overlap_tokens: int = 100,
) -> list[dict]:
    """
    表格感知的混合分块：表格作为独立chunk保留，散文走 chunk_document 分块，
    按原文顺序交错排列。
    """
    max_chars = max_tokens * 3
    overlap_chars = overlap_tokens * 3

    # 1. 找到所有表格块的位置
    table_matches = list(_TABLE_BLOCK_RE.finditer(text))

    if not table_matches:
        # 无表格，直接走 chunk_document
        return chunk_document(
            content=text,
            metadata=metadata or {},
            max_tokens=max_tokens,
            chunk_overlap=overlap_tokens,
        )

    # 2. 将文档分为"表格块"和"散文块"，按原文顺序排列
    segments: list[dict] = []
    prev_end = 0

    for match in table_matches:
        # 表格前的散文
        prose_before = text[prev_end:match.start()].strip()
        if prose_before:
            segments.append({"type": "prose", "text": prose_before})

        # 表格块
        table_text = match.group(0).strip()
        segments.append({"type": "table", "text": table_text})

        prev_end = match.end()

    # 最后一段散文
    prose_after = text[prev_end:].strip()
    if prose_after:
        segments.append({"type": "prose", "text": prose_after})

    # 3. 分别处理各段
    chunks: list[dict] = []

    for segment in segments:
        if segment["type"] == "prose":
            prose_chunks = chunk_document(
                content=segment["text"],
                metadata=metadata or {},
                max_tokens=max_tokens,
                chunk_overlap=overlap_tokens,
            )
            chunks.extend(prose_chunks)

        elif segment["type"] == "table":
            table_text = segment["text"]
            table_lines = table_text.split("\n")

            if len(table_text) <= max_chars:
                # 表格不超长，整体作为一个chunk
                chunks.append({
                    "content": table_text,
                    "section_title": None,
                    "page_number": None,
                    **(metadata or {}),
                })
            else:
                # 表格超长：保留完整表头 + 前20行
                if len(table_lines) >= 2:
                    header_lines = table_lines[:2]  # 表头 + 分隔行
                else:
                    header_lines = table_lines

                data_lines = table_lines[2:]
                kept_lines = data_lines[:20]
                truncated_text = "\n".join(header_lines + kept_lines)
                chunks.append({
                    "content": truncated_text,
                    "section_title": None,
                    "page_number": None,
                    **(metadata or {}),
                })

    return chunks


def split_by_headings(text: str) -> list[dict]:
    """按 Markdown 或文档标题分割文本"""
    # 匹配常见标题模式: ## 标题, 第一章, 一、, 1. 等
    heading_pattern = re.compile(
        r'(?:^|\n)((?:#{1,6}\s+.+)|(?:(?:第[一二三四五六七八九十\d]+[章节部分])|(?:[一二三四五六七八九十\d]+[、.．]\s*.+))(?:\n|$))',
        re.MULTILINE
    )

    matches = list(heading_pattern.finditer(text))

    if not matches:
        return [{"text": text, "heading": None, "page_number": None}]

    sections = []
    for i, match in enumerate(matches):
        heading = match.group(1).strip()
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)

        section_text = text[start:end].strip()
        if section_text:
            sections.append({
                "text": section_text,
                "heading": heading,
                "page_number": extract_page_number(heading)
            })

    # 标题前的文本
    if matches[0].start() > 0:
        sections.insert(0, {
            "text": text[:matches[0].start()].strip(),
            "heading": None,
            "page_number": None
        })

    return sections


def extract_page_number(heading: Optional[str]) -> Optional[int]:
    """从标题中提取页码引用 (如 "p.23" 或 "第23页")"""
    if not heading:
        return None
    match = re.search(r'p\.(\d+)|第(\d+)页', heading)
    if match:
        return int(match.group(1) or match.group(2))
    return None


def chunk_text(
    text: str,
    max_chars: int = 3000,
    overlap: int = 100,
    section_title: Optional[str] = None,
    page_number: Optional[int] = None,
    metadata: Optional[dict] = None
) -> list[dict]:
    """按字符数分割文本，带重叠"""
    if not text or len(text) <= max_chars:
        return [{
            "content": text.strip(),
            "section_title": section_title,
            "page_number": page_number,
            **{k: v for k, v in (metadata or {}).items() if k not in ("content",)}
        }]

    chunks = []
    start = 0

    while start < len(text):
        end = start + max_chars

        # 尝试在句子边界分割
        if end < len(text):
            sentence_boundary = max(
                text.rfind("。", start, end),
                text.rfind("\n", start, end),
                text.rfind("；", start, end),
            )
            if sentence_boundary > start + max_chars // 2:
                end = sentence_boundary + 1

        chunk_text = text[start:end].strip()
        if chunk_text:
            chunks.append({
                "content": chunk_text,
                "section_title": section_title,
                "page_number": page_number,
                **(metadata or {})
            })

        start = end - overlap if end < len(text) else end

    return chunks
