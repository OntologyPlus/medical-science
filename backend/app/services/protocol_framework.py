import logging
from typing import Optional

from app.services.llm_service import llm_service

logger = logging.getLogger(__name__)

ICH_M11_STRUCTURE: dict = {
    "1": {
        "title": "总体介绍",
        "sections": {
            "1.1": "试验标题",
            "1.2": "方案编号与版本",
            "1.3": "研究背景",
            "1.4": "试验目的",
            "1.5": "试验终点",
        },
    },
    "2": {
        "title": "试验设计",
        "sections": {
            "2.1": "试验设计类型",
            "2.2": "随机化方法",
            "2.3": "盲法设计",
            "2.4": "对照选择",
            "2.5": "试验周期",
        },
    },
    "3": {
        "title": "受试者（入排标准）",
        "sections": {
            "3.1": "入选标准",
            "3.2": "排除标准",
            "3.3": "退出标准",
            "3.4": "受试者筛选流程",
            "3.5": "受试者入组流程",
        },
    },
    "4": {
        "title": "治疗方案",
        "sections": {
            "4.1": "试验药物信息",
            "4.2": "给药方案",
            "4.3": "合并用药规定",
            "4.4": "药物管理",
            "4.5": "治疗依从性评估",
        },
    },
    "5": {
        "title": "疗效评估",
        "sections": {
            "5.1": "主要终点",
            "5.2": "次要终点",
            "5.3": "疗效评价方法",
            "5.4": "评估时间点",
            "5.5": "探索性终点",
        },
    },
    "6": {
        "title": "安全性评估",
        "sections": {
            "6.1": "安全性指标",
            "6.2": "不良事件定义与分级",
            "6.3": "严重不良事件报告",
            "6.4": "实验室检查",
            "6.5": "生命体征",
            "6.6": "心电图",
        },
    },
    "7": {
        "title": "统计分析",
        "sections": {
            "7.1": "样本量计算",
            "7.2": "统计分析集",
            "7.3": "主要终点统计方法",
            "7.4": "次要终点统计方法",
            "7.5": "亚组分析",
            "7.6": "中期分析",
        },
    },
    "8": {
        "title": "伦理与监管",
        "sections": {
            "8.1": "伦理委员会审批",
            "8.2": "知情同意",
            "8.3": "数据保护",
            "8.4": "质量控制与保证",
            "8.5": "数据管理",
        },
    },
}

DISEASE_TEMPLATES: dict = {
    "oncology": {
        "inclusion_criteria": [
            "经组织学或细胞学确诊的恶性肿瘤患者",
            "年龄 >= 18 岁",
            "ECOG 体能状态评分 0-2",
            "预期寿命 >= 3 个月",
            "足够的器官功能",
        ],
        "exclusion_criteria": [
            "既往接受过相同机制的靶向治疗",
            "活动性中枢神经系统转移",
            "妊娠或哺乳期女性",
            "未控制的高血压或心脏病",
        ],
        "efficacy_endpoints": {
            "primary": "客观缓解率（ORR）",
            "secondary": ["无进展生存期（PFS）", "总生存期（OS）", "疾病控制率（DCR）"],
        },
        "safety_endpoints": ["不良事件发生率（AE/SAE）", "剂量限制性毒性（DLT）"],
    },
    "cardiovascular": {
        "inclusion_criteria": [
            "确诊为心血管疾病患者",
            "年龄 >= 18 岁",
            "NYHA 心功能分级 II-IV 级",
            "左室射血分数（LVEF） <= 40%",
        ],
        "exclusion_criteria": [
            "近期心肌梗死（< 3 个月）",
            "严重肝肾功能不全",
            "妊娠或哺乳期女性",
            "对研究药物过敏",
        ],
        "efficacy_endpoints": {
            "primary": "主要不良心血管事件（MACE）发生率",
            "secondary": ["心血管死亡", "心力衰竭住院率", "生活质量评分"],
        },
        "safety_endpoints": ["低血压发生率", "肾功能恶化", "电解质紊乱"],
    },
    "infectious_disease": {
        "inclusion_criteria": [
            "经实验室确诊的感染性疾病患者",
            "年龄 >= 18 岁",
            "症状出现时间 <= 72 小时",
            "签署知情同意书",
        ],
        "exclusion_criteria": [
            "合并其他活动性感染",
            "免疫缺陷患者",
            "妊娠或哺乳期女性",
            "严重肝肾功能不全",
        ],
        "efficacy_endpoints": {
            "primary": "临床治愈率",
            "secondary": ["病毒载量下降", "症状缓解时间", "住院时间"],
        },
        "safety_endpoints": ["不良事件发生率", "肝功能异常", "过敏反应"],
    },
    "neurological": {
        "inclusion_criteria": [
            "经临床诊断的神经系统疾病患者",
            "年龄 >= 18 岁",
            "疾病严重程度符合纳入标准",
            "稳定的基础药物治疗",
        ],
        "exclusion_criteria": [
            "合并其他神经系统疾病",
            "精神疾病史",
            "妊娠或哺乳期女性",
            "对研究药物过敏",
        ],
        "efficacy_endpoints": {
            "primary": "疾病特异性量表评分改善",
            "secondary": ["生活质量评分", "功能状态评估", "认知功能评估"],
        },
        "safety_endpoints": ["不良事件发生率", "神经系统不良反应", "实验室检查异常"],
    },
    "immunology": {
        "inclusion_criteria": [
            "经临床确诊的免疫相关疾病患者",
            "年龄 >= 18 岁",
            "疾病活动度符合纳入标准",
            "既往治疗失败或不耐受",
        ],
        "exclusion_criteria": [
            "活动性感染",
            "免疫缺陷状态",
            "妊娠或哺乳期女性",
            "近期接受过活疫苗接种",
        ],
        "efficacy_endpoints": {
            "primary": "疾病缓解率",
            "secondary": ["生物标志物改善", "症状评分改善", "生活质量评分"],
        },
        "safety_endpoints": ["感染发生率", "免疫相关不良事件", "实验室检查异常"],
    },
}


class ProtocolFramework:
    """ICH M11 Protocol 框架生成器"""

    def generate_protocol_framework(self, synopsis_text: str) -> dict:
        """基于 synopsis 分析生成结构化框架

        Args:
            synopsis_text: 研究概要文本

        Returns:
            包含章节结构和疾病领域分析的结构化框架
        """
        system_prompt = (
            "你是资深临床注册事务专家。请分析以下研究概要，"
            "识别疾病领域、试验设计类型和关键信息。"
            "返回 JSON 格式：\n"
            '{\n  "disease_area": str,\n  "trial_design": str,\n  "phase": str,\n  "key_sections": [str]\n}'
        )

        prompt = f"研究概要：\n{synopsis_text}"

        result = llm_service.extract_json(prompt, system_prompt=system_prompt)
        if not result:
            result = {
                "disease_area": "general",
                "trial_design": "randomized controlled",
                "phase": "Phase III",
                "key_sections": [],
            }

        return {
            "disease_area": result.get("disease_area", "general"),
            "trial_design": result.get("trial_design", ""),
            "phase": result.get("phase", ""),
            "structure": ICH_M11_STRUCTURE,
            "key_sections": result.get("key_sections", []),
        }

    def fill_chapter_content(
        self,
        chapter_key: str,
        disease_area: str,
        protocol_draft: Optional[dict] = None,
    ) -> dict:
        """填充章节内容（疾病特定模板）

        Args:
            chapter_key: 章节编号，如 "3.1"
            disease_area: 疾病领域，如 "oncology", "cardiovascular"
            protocol_draft: 现有方案草稿（可选）

        Returns:
            填充后的章节内容
        """
        chapter_info = self._resolve_chapter(chapter_key)
        if not chapter_info:
            return {"error": f"Invalid chapter key: {chapter_key}"}

        template = self._get_disease_template(disease_area)
        content = self._apply_template(chapter_key, chapter_info, template, protocol_draft)

        return {
            "chapter_key": chapter_key,
            "title": chapter_info["title"],
            "section_title": chapter_info["section_title"],
            "content": content,
            "disease_area": disease_area,
        }

    def check_ib_consistency(
        self,
        protocol_draft: dict,
        ib_data: Optional[dict] = None,
    ) -> list[dict]:
        protocol_text = str(protocol_draft or "")
        ib_text = ""
        if isinstance(ib_data, dict):
            ib_text = str(ib_data.get("text") or ib_data.get("ib_text") or ib_data)
        elif ib_data:
            ib_text = str(ib_data)

        if not ib_text.strip() or ib_text.strip() in ("None", "{}"):
            return [{
                "type": "constraint",
                "location": "IB",
                "protocol_value": "",
                "ib_value": "",
                "description": "未提供研究者手册文本，无法核对术语与剂量。请粘贴 IB 关键段落后再检查。",
            }]

        issues = self._deterministic_ib_issues(protocol_text, ib_text)
        return issues

    def _deterministic_ib_issues(self, protocol_text: str, ib_text: str) -> list[dict]:
        import re
        issues = []
        p_doses = set(re.findall(r"(\d+(?:\.\d+)?)\s*mg", protocol_text, re.I))
        i_doses = set(re.findall(r"(\d+(?:\.\d+)?)\s*mg", ib_text, re.I))
        only_p = p_doses - i_doses
        only_i = i_doses - p_doses
        if only_p or only_i:
            issues.append({
                "type": "dose",
                "location": "剂量",
                "protocol_value": "、".join(sorted(p_doses)) or "（方案中未检出 mg）",
                "ib_value": "、".join(sorted(i_doses)) or "（IB 中未检出 mg）",
                "description": "方案与 IB 中的 mg 剂量集合不一致，请人工确认是否为漏写或单位差异。",
            })
        p_q = set(re.findall(r"Q\d+W", protocol_text, re.I))
        i_q = set(re.findall(r"Q\d+W", ib_text, re.I))
        if (p_q or i_q) and p_q != i_q:
            issues.append({
                "type": "dose",
                "location": "给药频次",
                "protocol_value": "、".join(sorted(p_q)) or "—",
                "ib_value": "、".join(sorted(i_q)) or "—",
                "description": "给药间隔（如 Q4W）与 IB 不一致。",
            })
        return issues

    def detect_missing_sections(self, protocol_draft: dict) -> list[dict]:
        """检测缺失的必填章节

        Args:
            protocol_draft: 方案草稿，格式如 {"chapters": {"1": {...}, "3": {...}}}

        Returns:
            缺失章节列表
        """
        missing = []
        chapters = protocol_draft.get("chapters", {})

        for chapter_num, chapter_data in ICH_M11_STRUCTURE.items():
            if chapter_num not in chapters:
                missing.append({
                    "chapter": chapter_num,
                    "title": chapter_data["title"],
                    "severity": "required",
                    "description": f"缺失第 {chapter_num} 章「{chapter_data['title']}」",
                })
                continue

            chapter_content = chapters[chapter_num]
            for section_key, section_title in chapter_data["sections"].items():
                if not self._section_exists(chapter_content, section_key):
                    missing.append({
                        "chapter": chapter_num,
                        "section": section_key,
                        "title": section_title,
                        "severity": "required",
                        "description": f"缺失第 {section_key} 节「{section_title}」",
                    })

        return missing

    def _resolve_chapter(self, chapter_key: str) -> Optional[dict]:
        parts = chapter_key.split(".")
        if len(parts) != 2:
            return None

        chapter_num, section_num = parts
        chapter_data = ICH_M11_STRUCTURE.get(chapter_num)
        if not chapter_data:
            return None

        section_title = chapter_data["sections"].get(section_num, "")
        return {
            "chapter_num": chapter_num,
            "section_num": section_num,
            "title": chapter_data["title"],
            "section_title": section_title,
        }

    def _get_disease_template(self, disease_area: str) -> dict:
        area = disease_area.lower().strip()
        for key in DISEASE_TEMPLATES:
            if key in area or area in key:
                return DISEASE_TEMPLATES[key]
        return {}

    def _apply_template(
        self,
        chapter_key: str,
        chapter_info: dict,
        template: dict,
        protocol_draft: Optional[dict],
    ) -> str:
        if chapter_key == "3.1":
            return self._format_list("入选标准", template.get("inclusion_criteria", []))
        if chapter_key == "3.2":
            return self._format_list("排除标准", template.get("exclusion_criteria", []))
        if chapter_key == "5.1":
            return template.get("efficacy_endpoints", {}).get("primary", "")
        if chapter_key == "5.2":
            return self._format_list("次要终点", template.get("efficacy_endpoints", {}).get("secondary", []))
        if chapter_key == "6.1":
            return self._format_list("安全性指标", template.get("safety_endpoints", []))
        return ""

    @staticmethod
    def _format_list(title: str, items: list[str]) -> str:
        if not items:
            return ""
        lines = [f"## {title}\n"]
        for i, item in enumerate(items, 1):
            lines.append(f"{i}. {item}")
        return "\n".join(lines)

    @staticmethod
    def _section_exists(chapter_content: dict, section_key: str) -> bool:
        if isinstance(chapter_content, dict):
            return section_key in chapter_content or "content" in chapter_content
        return bool(chapter_content)


protocol_framework = ProtocolFramework()
