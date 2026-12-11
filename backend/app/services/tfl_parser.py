import csv
import logging
import re
from typing import Callable, Optional

import openpyxl
from openpyxl.worksheet.worksheet import Worksheet

logger = logging.getLogger(__name__)


class TFLParser:
    """TFL (Table-Figure-Listing) 文件解析器

    支持解析统计团队提供的 Excel TFL 文件，内置 table/figure/listing 解析器，
    同时支持通过 register_parser 注册自定义解析插件。
    """

    def __init__(self):
        self._parsers: dict[str, Callable] = {
            "table": self._parse_table_default,
            "figure": self._parse_figure_default,
            "listing": self._parse_listing_default,
        }

    def register_parser(self, format_name: str, parser_func: Callable):
        """注册自定义 TFL 解析插件

        Args:
            format_name: 解析器名称，如 "safety_table", "efficacy_listing"
            parser_func: 解析函数，接收 (ws: Worksheet) -> dict
        """
        self._parsers[format_name] = parser_func
        logger.info(f"Registered custom TFL parser: {format_name}")

    def parse_file(self, file_path: str, tfl_type: str = "table") -> dict:
        """解析 TFL Excel 文件并返回标准化 JSON

        Args:
            file_path: Excel 文件路径
            tfl_type: TFL 类型，可选 "table", "figure", "listing" 或已注册的自定义类型

        Returns:
            标准化的 TFL 数据结构
        """
        wb = openpyxl.load_workbook(file_path, data_only=True)
        ws = wb.active

        if tfl_type in self._parsers:
            raw_data = self._parsers[tfl_type](ws)
        else:
            logger.warning(f"Unknown TFL type '{tfl_type}', falling back to table parser")
            raw_data = self._parsers["table"](ws)

        wb.close()

        return {
            "tfl_number": raw_data.get("tfl_number", ""),
            "tfl_type": tfl_type,
            "title": raw_data.get("title", ""),
            "headers": raw_data.get("headers", []),
            "data": raw_data.get("data", []),
            "footnotes": raw_data.get("footnotes", ""),
            "raw_json": raw_data,
        }

    # ------------------------------------------------------------------ #
    #  Default parsers                                                    #
    # ------------------------------------------------------------------ #

    def parse_table_excel(self, file_path: str) -> dict:
        """解析宽表/长表 Excel（含合并单元格）"""
        return self.parse_file(file_path, tfl_type="table")

    def parse_listing_excel(self, file_path: str) -> dict:
        """解析数据 listing"""
        return self.parse_file(file_path, tfl_type="listing")

    def parse_figure_excel(self, file_path: str) -> dict:
        """解析图表数据"""
        return self.parse_file(file_path, tfl_type="figure")

    @staticmethod
    def _parse_table_default(ws: Worksheet) -> dict:
        """默认 Table 解析器：处理带标题行和合并单元格的宽表/长表"""
        result: dict = {
            "tfl_number": "",
            "title": "",
            "headers": [],
            "data": [],
            "footnotes": "",
        }

        rows_data = list(ws.iter_rows(values_only=False))
        if not rows_data:
            return result

        # 前几行可能是 TFL 编号和标题（合并单元格或第一列）
        header_row_idx = 0
        for idx, row in enumerate(rows_data):
            first_cell = row[0].value if row else None
            # 检测标题行：包含多个非空单元格或包含常见表头关键词
            non_empty = sum(1 for c in row if c.value is not None)
            if non_empty >= 3 or (first_cell and any(
                kw in str(first_cell) for kw in ["组别", "Arm", "组", "N=", "治疗", "剂量"]
            )):
                header_row_idx = idx
                break

        # 提取 TFL 编号和标题（标题行之前的行）
        title_lines = []
        for idx in range(header_row_idx):
            row = rows_data[idx]
            vals = [str(c.value).strip() for c in row if c.value is not None]
            line = " ".join(vals)
            if line:
                title_lines.append(line)

        # 第一行通常是 TFL number，其余是 title
        if title_lines:
            result["tfl_number"] = title_lines[0]
            result["title"] = " ".join(title_lines[1:]) if len(title_lines) > 1 else title_lines[0]

        # 解析表头（合并单元格取最左侧值）
        header_row = rows_data[header_row_idx]
        headers = []
        for cell in header_row:
            val = cell.value
            if val is not None:
                headers.append(str(val).strip())
            else:
                headers.append("")
        result["headers"] = headers

        # 解析数据行
        footnotes_start = None
        data_rows = []
        for idx in range(header_row_idx + 1, len(rows_data)):
            row = rows_data[idx]
            # 检查是否为脚注行（通常以 *、†、‡、# 或 "注"、"Note" 开头）
            first_val = row[0].value
            if first_val and str(first_val).strip().startswith(("*", "†", "‡", "#", "注", "Note", "Footnote")):
                footnotes_start = idx
                break
            vals = []
            for cell in row:
                v = cell.value
                if v is None:
                    vals.append(None)
                else:
                    # 尝试转换为数字
                    try:
                        vals.append(float(v) if "." in str(v) else int(v))
                    except (ValueError, TypeError):
                        vals.append(str(v).strip())
            if any(v is not None for v in vals):
                data_rows.append(vals)

        # 提取脚注
        if footnotes_start is not None:
            footnote_lines = []
            for idx in range(footnotes_start, len(rows_data)):
                row = rows_data[idx]
                vals = [str(c.value).strip() for c in row if c.value is not None]
                line = " ".join(vals)
                if line:
                    footnote_lines.append(line)
            result["footnotes"] = "\n".join(footnote_lines)

        # 将数据行转换为字典列表
        for row_vals in data_rows:
            row_dict = {}
            for col_idx, val in enumerate(row_vals):
                if col_idx < len(headers) and headers[col_idx]:
                    row_dict[headers[col_idx]] = val
                elif col_idx < len(headers):
                    row_dict[f"col_{col_idx}"] = val
            result["data"].append(row_dict)

        return result

    @staticmethod
    def _parse_listing_default(ws: Worksheet) -> dict:
        """默认 Listing 解析器：第一行为表头，其余为数据行"""
        result: dict = {
            "tfl_number": "",
            "title": "",
            "headers": [],
            "data": [],
            "footnotes": "",
        }

        rows_data = list(ws.iter_rows(values_only=False))
        if not rows_data:
            return result

        # 第一非空行为表头
        header_idx = 0
        for idx, row in enumerate(rows_data):
            if any(c.value is not None for c in row):
                header_idx = idx
                break

        # 检查标题行
        title_lines = []
        for idx in range(header_idx):
            row = rows_data[idx]
            vals = [str(c.value).strip() for c in row if c.value is not None]
            if vals:
                title_lines.append(" ".join(vals))

        if title_lines:
            result["tfl_number"] = title_lines[0]
            result["title"] = " ".join(title_lines[1:]) if len(title_lines) > 1 else title_lines[0]

        headers = [str(c.value).strip() if c.value else f"col_{i}" for i, c in enumerate(rows_data[header_idx])]
        result["headers"] = headers

        for row in rows_data[header_idx + 1:]:
            vals = [c.value for c in row]
            if any(v is not None for v in vals):
                row_dict = {}
                for col_idx, val in enumerate(vals):
                    hdr = headers[col_idx] if col_idx < len(headers) else f"col_{col_idx}"
                    row_dict[hdr] = val
                result["data"].append(row_dict)

        return result

    @staticmethod
    def _parse_figure_default(ws: Worksheet) -> dict:
        """默认 Figure 解析器：提取图表相关数据点"""
        result: dict = {
            "tfl_number": "",
            "title": "",
            "headers": [],
            "data": [],
            "footnotes": "",
        }

        rows_data = list(ws.iter_rows(values_only=False))
        if not rows_data:
            return result

        # 寻找表头行
        header_idx = 0
        for idx, row in enumerate(rows_data):
            non_empty = sum(1 for c in row if c.value is not None)
            if non_empty >= 2:
                header_idx = idx
                break

        title_lines = []
        for idx in range(header_idx):
            row = rows_data[idx]
            vals = [str(c.value).strip() for c in row if c.value is not None]
            if vals:
                title_lines.append(" ".join(vals))

        if title_lines:
            result["tfl_number"] = title_lines[0]
            result["title"] = " ".join(title_lines[1:]) if len(title_lines) > 1 else title_lines[0]

        headers = [str(c.value).strip() if c.value else f"col_{i}" for i, c in enumerate(rows_data[header_idx])]
        result["headers"] = headers

        for row in rows_data[header_idx + 1:]:
            vals = [c.value for c in row]
            if any(v is not None for v in vals):
                row_dict = {}
                for col_idx, val in enumerate(vals):
                    hdr = headers[col_idx] if col_idx < len(headers) else f"col_{col_idx}"
                    row_dict[hdr] = val
                result["data"].append(row_dict)

        return result


# Singleton
tfl_parser = TFLParser()


# ------------------------------------------------------------------ #
#  Standalone functions                                               #
# ------------------------------------------------------------------ #


def parse_tfl_excel(file_path: str) -> dict:
    """解析 Excel TFL 文件（宽表/长表格式）

    Args:
        file_path: Excel 文件路径

    Returns:
        标准化的 TFL 数据结构
    """
    return tfl_parser.parse_file(file_path, tfl_type="table")


def parse_tfl_csv(file_path: str) -> dict:
    """解析 CSV TFL 文件

    Args:
        file_path: CSV 文件路径

    Returns:
        标准化的 TFL 数据结构
    """
    result: dict = {
        "tfl_number": "",
        "tfl_type": "table",
        "title": "",
        "headers": [],
        "data": [],
        "footnotes": "",
    }

    with open(file_path, "r", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        rows = list(reader)

    if not rows:
        return result

    # 检测标题行
    header_idx = 0
    for idx, row in enumerate(rows):
        if len(row) >= 3 or any(kw in str(row[0]) for kw in ["组别", "Arm", "组", "N=", "治疗", "剂量"]):
            header_idx = idx
            break

    # 提取标题
    title_lines = []
    for idx in range(header_idx):
        row = rows[idx]
        line = " ".join(v.strip() for v in row if v.strip())
        if line:
            title_lines.append(line)

    if title_lines:
        result["tfl_number"] = title_lines[0]
        result["title"] = " ".join(title_lines[1:]) if len(title_lines) > 1 else title_lines[0]

    # 解析表头和数据
    headers = [v.strip() if v.strip() else f"col_{i}" for i, v in enumerate(rows[header_idx])]
    result["headers"] = headers

    footnotes_start = None
    data_rows = []
    for idx in range(header_idx + 1, len(rows)):
        row = rows[idx]
        first_val = row[0].strip() if row else ""
        if first_val.startswith(("*", "†", "‡", "#", "注", "Note", "Footnote")):
            footnotes_start = idx
            break
        if any(v.strip() for v in row):
            data_rows.append(row)

    # 脚注
    if footnotes_start is not None:
        footnote_lines = []
        for idx in range(footnotes_start, len(rows)):
            line = " ".join(v.strip() for v in rows[idx] if v.strip())
            if line:
                footnote_lines.append(line)
        result["footnotes"] = "\n".join(footnote_lines)

    # 数据行转字典
    for row_vals in data_rows:
        row_dict = {}
        for col_idx, val in enumerate(row_vals):
            hdr = headers[col_idx] if col_idx < len(headers) else f"col_{col_idx}"
            v = val.strip()
            if not v:
                row_dict[hdr] = None
            else:
                try:
                    row_dict[hdr] = float(v) if "." in v else int(v)
                except (ValueError, TypeError):
                    row_dict[hdr] = v
        result["data"].append(row_dict)

    return result


TFL_TO_CSR_MAPPING: dict = {
    "14": {"chapter": "14", "title": "ICH E3 第14章 临床试验报告正文后表格"},
    "15": {"chapter": "15", "title": "ICH E3 第15章 图"},
    "16": {"chapter": "16", "title": "ICH E3 第16章 列表"},
    "11": {"chapter": "11", "title": "疗效评价"},
    "12": {"chapter": "12", "title": "安全性评价"},
    "10": {"chapter": "10", "title": "研究受试者"},
}


def _extract_tfl_ref(tfl_number: str) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """从 'Table 14.1.1' / '表 14.1' / '14.1' 解析 (kind, dotted, main)."""
    s = (tfl_number or "").strip()
    if not s:
        return None, None, None
    kind_map = {
        "table": "table", "tab": "table", "tab.": "table", "表": "table",
        "figure": "figure", "fig": "figure", "fig.": "figure", "图": "figure",
        "listing": "listing", "lst": "listing", "lst.": "listing", "列表": "listing",
    }
    m = re.search(
        r"(table|figure|listing|tab\.?|fig\.?|lst\.?|表|图|列表)\s*[:#]?\s*(\d+(?:\.\d+)*)",
        s,
        re.IGNORECASE,
    )
    if m:
        kind_raw = m.group(1).lower().rstrip(".")
        dotted = m.group(2)
        kind = kind_map.get(kind_raw, kind_map.get(m.group(1), "table"))
        main = dotted.split(".")[0]
        return kind, dotted, main
    m2 = re.search(r"(\d+(?:\.\d+)*)", s)
    if m2:
        dotted = m2.group(1)
        return "table", dotted, dotted.split(".")[0]
    return None, None, None


def map_tfl_to_csr(tfl_data: dict) -> dict:
    """将 TFL 编号映射到 CSR 章节（ICH E3：表14 / 图15 / 列表16）"""
    tfl_number = tfl_data.get("tfl_number") or tfl_data.get("title") or ""
    kind, dotted, main = _extract_tfl_ref(str(tfl_number))

    if kind == "figure":
        mapping = TFL_TO_CSR_MAPPING.get("15")
    elif kind == "listing":
        mapping = TFL_TO_CSR_MAPPING.get("16")
    elif main:
        mapping = TFL_TO_CSR_MAPPING.get(main)
    else:
        mapping = None

    if mapping:
        return {
            "tfl_number": tfl_number,
            "tfl_item": dotted,
            "tfl_kind": kind,
            "csr_chapter": mapping["chapter"],
            "csr_title": mapping["title"],
            "mapped": True,
        }

    return {
        "tfl_number": tfl_number,
        "tfl_item": dotted,
        "tfl_kind": kind,
        "csr_chapter": "11",
        "csr_title": "临床试验报告正文（未识别编号，默认第11章）",
        "mapped": False,
    }


def validate_csr_data(csr_text: str, tfl_data: dict) -> list[dict]:
    """验证 CSR 文本中的数字与 TFL 数据是否一致（附单元格定位）。"""
    report = annotate_csr_with_tfl([tfl_data] if isinstance(tfl_data, dict) else tfl_data, csr_text)
    return report["mismatches"]


def annotate_csr_with_tfl(tfl_list: list[dict], csr_text: str) -> dict:
    """核对正文数字并返回可追溯到 TFL 表号/行/列的引用。"""
    if not (csr_text or "").strip():
        empty = [{
            "type": "empty_csr",
            "location": "CSR",
            "csr_value": "",
            "tfl_value": "",
            "description": "未提供 CSR 正文，无法与 TFL 核对。",
        }]
        return {"is_consistent": False, "mismatches": empty, "citations": [], "checked_numbers": 0}
    tfl_numbers = []
    for tfl in tfl_list or []:
        tfl_numbers.extend(_extract_tfl_numbers(tfl if isinstance(tfl, dict) else {}))
    if not tfl_numbers:
        empty = [{
            "type": "empty_tfl",
            "location": "TFL",
            "csr_value": "",
            "tfl_value": "",
            "description": "TFL 中未解析到数值，请确认已上传含数字的表格。",
        }]
        return {"is_consistent": False, "mismatches": empty, "citations": [], "checked_numbers": 0}

    extracted = extract_numbers_from_text(csr_text)
    mismatches = []
    citations = []
    checked = 0
    for num_info in extracted:
        value = num_info["value"]
        if isinstance(value, int) and value < 20:
            continue
        if isinstance(value, int) and 1900 <= value <= 2100:
            continue
        checked += 1
        context = num_info["context"]
        matched = _find_closest_tfl_number(value, tfl_numbers)
        cell_ref = None
        if matched:
            cell_ref = {
                "tfl_number": matched.get("tfl_number"),
                "row_index": matched.get("row_index"),
                "column": matched.get("column"),
                "cell_value": matched.get("value"),
                "match_type": "exact" if _numbers_match(value, matched["value"]) else "tolerance",
            }
        if matched is None:
            mismatches.append({
                "type": "not_in_tfl",
                "location": context,
                "csr_value": value,
                "tfl_value": "",
                "tfl_source": "",
                "tfl_cell": None,
                "description": f"CSR 中的数值 {value} 在 TFL 中找不到对应项",
            })
        elif not _numbers_match(value, matched["value"]):
            mismatches.append({
                "type": "number_mismatch",
                "location": context,
                "csr_value": value,
                "tfl_value": matched["value"],
                "tfl_source": matched.get("tfl_number") or "",
                "tfl_cell": cell_ref,
                "description": (
                    f"CSR 中的数值 {value} 与 TFL {matched.get('tfl_number')} "
                    f"第 {matched.get('row_index')} 行「{matched.get('column')}」列的 {matched['value']} 不一致"
                ),
            })
        else:
            citations.append({
                "csr_value": value,
                "raw_value": num_info.get("raw_value"),
                "unit": num_info.get("unit"),
                "position": num_info.get("position"),
                "location": context,
                "tfl_cell": cell_ref,
                "status": "matched",
            })
    return {
        "is_consistent": len(mismatches) == 0,
        "mismatches": mismatches,
        "citations": citations,
        "checked_numbers": checked,
    }


def extract_numbers_from_text(text: str) -> list[dict]:
    """从 CSR 文本中提取数字

    Args:
        text: 文本内容

    Returns:
        数字列表，每个包含 value 和 context
    """
    results = []

    matches = re.finditer(r"(\d+(?:\.\d+)?)\s*(%|mg|kg|mL|cm|mmHg|年|岁|月|周|天|例|个)?", text)

    for match in matches:
        value = match.group(1)
        unit = match.group(2) or ""

        # 提取上下文（前后各 50 字符）
        start = max(0, match.start() - 50)
        end = min(len(text), match.end() + 50)
        context = text[start:end].strip()

        results.append({
            "value": float(value) if "." in value else int(value),
            "raw_value": match.group(0),
            "unit": unit,
            "position": match.start(),
            "context": context,
        })

    return results


def _extract_tfl_numbers(tfl_data: dict) -> list[dict]:
    """从 TFL 数据中提取所有数字，并保留表号/行/列定位。"""
    numbers = []
    tfl_number = tfl_data.get("tfl_number") or tfl_data.get("title") or ""
    data_rows = tfl_data.get("data", [])

    for row_index, row in enumerate(data_rows, start=1):
        if isinstance(row, dict):
            for key, val in row.items():
                if isinstance(val, (int, float)):
                    numbers.append({
                        "value": val,
                        "source": key,
                        "tfl_number": tfl_number,
                        "row_index": row_index,
                        "column": key,
                        "cell_ref": f"{tfl_number or 'TFL'}!R{row_index}:{key}",
                    })
        elif isinstance(row, (list, tuple)):
            for col_index, val in enumerate(row, start=1):
                if isinstance(val, (int, float)):
                    numbers.append({
                        "value": val,
                        "source": f"col_{col_index}",
                        "tfl_number": tfl_number,
                        "row_index": row_index,
                        "column": f"C{col_index}",
                        "cell_ref": f"{tfl_number or 'TFL'}!R{row_index}C{col_index}",
                    })

    return numbers


def _find_closest_tfl_number(value, tfl_numbers: list[dict]) -> Optional[dict]:
    """在 TFL 数字中找到最接近的匹配"""
    if not tfl_numbers:
        return None

    # 精确匹配
    for tfl_num in tfl_numbers:
        if _numbers_match(value, tfl_num["value"]):
            return tfl_num

    # 容差匹配（±5%）
    for tfl_num in tfl_numbers:
        if isinstance(value, (int, float)) and isinstance(tfl_num["value"], (int, float)):
            if tfl_num["value"] != 0:
                diff = abs(value - tfl_num["value"]) / abs(tfl_num["value"])
                if diff <= 0.05:
                    return tfl_num

    return None


def _numbers_match(a, b) -> bool:
    """判断两个数字是否匹配（考虑浮点精度）"""
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) < 1e-6
    return str(a) == str(b)
