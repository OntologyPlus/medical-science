import os
import logging
from typing import Optional
from datetime import datetime
from collections import defaultdict
from sqlalchemy.orm import Session

from app.models.monitoring import (
    Subject, Visit, LabTest, AdverseEvent, EfficacyEndpoint, AEGrade,
)
from app.services.monitoring_service import monitoring_service

logger = logging.getLogger(__name__)


class PatientProfileService:
    """患者档案服务：聚合单个受试者的所有数据"""

    def generate_profile(self, db: Session, subject_id: int) -> dict:
        """
        生成受试者综合档案

        Returns:
            {
                "subject_info": {...},
                "timeline": [...],
                "drug_exposure": {...},
                "efficacy": {...},
                "aes": [...],
                "lab_abnormalities": [...],
            }
        """
        subject = db.query(Subject).filter(Subject.id == subject_id).first()
        if not subject:
            return {}

        # 1. 受试者基本信息
        subject_info = {
            "subject_number": subject.subject_number,
            "age": subject.age,
            "gender": subject.gender,
            "enrollment_date": subject.enrollment_date,
            "arm_group": subject.arm_group,
            "first_visit_date": subject.first_visit_date,
            "last_visit_date": subject.last_visit_date,
            "status": subject.status.value if subject.status else None,
        }

        # 2. 时间轴数据（按日期排序）
        timeline = []

        # 访视
        visits = db.query(Visit).filter(
            Visit.subject_id == subject_id
        ).order_by(Visit.planned_date).all()
        for visit in visits:
            timeline.append({
                "date": visit.actual_date or visit.planned_date,
                "type": "visit",
                "name": f"{visit.visit_name}",
                "details": {
                    "visit_name": visit.visit_name,
                    "visit_number": visit.visit_number,
                    "status": visit.status.value if visit.status else None,
                    "days_from_planned": visit.days_from_planned,
                },
            })

        # 不良事件
        aes = db.query(AdverseEvent).filter(
            AdverseEvent.subject_id == subject_id
        ).order_by(AdverseEvent.onset_date).all()
        for ae in aes:
            timeline.append({
                "date": ae.onset_date,
                "type": "ae",
                "name": f"{ae.ae_name} Grade {ae.severity_grade.value if ae.severity_grade else 'N/A'}",
                "details": {
                    "ae_name": ae.ae_name,
                    "severity_grade": ae.severity_grade.value if ae.severity_grade else None,
                    "is_sae": ae.is_sae,
                    "onset_date": ae.onset_date,
                    "end_date": ae.end_date,
                    "relationship": ae.relationship.value if ae.relationship else None,
                    "outcome": ae.outcome,
                },
            })

        # 实验室异常
        lab_tests = db.query(LabTest).filter(
            LabTest.subject_id == subject_id,
            LabTest.abnormal_flag.isnot(None),
        ).all()
        for lab in lab_tests:
            timeline.append({
                "date": None,  # 从 visit 关联
                "type": "lab",
                "name": f"{lab.test_name}异常",
                "details": {
                    "test_name": lab.test_name,
                    "value": lab.value,
                    "unit": lab.unit,
                    "grade": lab.grade.value if lab.grade else None,
                    "cs_flag": lab.cs_flag.value if lab.cs_flag else None,
                    "abnormal_flag": lab.abnormal_flag,
                },
            })

        # 按日期排序
        timeline.sort(key=lambda x: x["date"] or datetime.min)

        # 3. 药物暴露
        drug_exposure = self._calculate_drug_exposure(db, subject_id, visits)

        # 4. 疗效数据（按 endpoint 分组）
        efficacy_data = db.query(EfficacyEndpoint, Visit).join(
            Visit, EfficacyEndpoint.visit_id == Visit.id, isouter=True
        ).filter(
            EfficacyEndpoint.subject_id == subject_id,
            EfficacyEndpoint.value.isnot(None),
        ).order_by(Visit.visit_number).all()

        efficacy = defaultdict(list)
        for endpoint, visit in efficacy_data:
            efficacy[endpoint.endpoint_name].append({
                "visit_name": visit.visit_name if visit else None,
                "visit_order": visit.visit_number if visit else None,
                "value": endpoint.value,
                "unit": endpoint.unit,
            })

        # 5. 不良事件列表
        ae_list = []
        for ae in aes:
            ae_list.append({
                "name": ae.ae_name,
                "meddra_pt": ae.meddra_pt,
                "meddra_soc": ae.meddra_soc,
                "grade": ae.severity_grade.value if ae.severity_grade else None,
                "sae": ae.is_sae,
                "onset_date": ae.onset_date,
                "end_date": ae.end_date,
                "relationship": ae.relationship.value if ae.relationship else None,
                "action_taken": ae.action_taken,
                "outcome": ae.outcome,
            })

        # 6. 实验室异常列表
        lab_abnormalities = []
        for lab in lab_tests:
            lab_abnormalities.append({
                "test_name": lab.test_name,
                "value": lab.value,
                "unit": lab.unit,
                "grade": lab.grade.value if lab.grade else None,
                "cs_flag": lab.cs_flag.value if lab.cs_flag else None,
                "abnormal_flag": lab.abnormal_flag,
            })

        return {
            "subject_info": subject_info,
            "timeline": timeline,
            "drug_exposure": drug_exposure,
            "efficacy": dict(efficacy),
            "aes": ae_list,
            "lab_abnormalities": lab_abnormalities,
        }

    def generate_pdf(self, db: Session, subject_id: int, output_path: str) -> str:
        """
        生成受试者档案 PDF

        Returns:
            输出文件路径
        """
        profile = self.generate_profile(db, subject_id)
        if not profile:
            raise ValueError(f"Subject not found: id={subject_id}")

        try:
            html = self._render_html(profile)
            self._write_pdf(html, output_path)
            logger.info(f"Patient profile PDF generated: {output_path}")
            return output_path
        except Exception as e:
            logger.error(f"PDF generation failed: {e}")
            raise

    def batch_export(self, db: Session, study_id: int, output_dir: str) -> dict:
        """
        批量生成所有受试者档案

        Returns:
            {"success": int, "failed": int, "results": dict}
        """
        os.makedirs(output_dir, exist_ok=True)

        subjects = db.query(Subject).filter(Subject.study_id == study_id).all()

        success_count = 0
        failed_count = 0
        results = {}

        for subject in subjects:
            output_path = os.path.join(
                output_dir,
                f"subject_{subject.subject_number}_profile.pdf",
            )
            try:
                self.generate_pdf(db, subject.id, output_path)
                success_count += 1
                results[subject.subject_number] = {"status": "success", "path": output_path}
            except Exception as e:
                failed_count += 1
                results[subject.subject_number] = {"status": "failed", "error": str(e)}

        return {
            "success": success_count,
            "failed": failed_count,
            "results": results,
        }

    def _calculate_drug_exposure(
        self,
        db: Session,
        subject_id: int,
        visits: list[Visit],
    ) -> dict:
        """计算药物暴露信息"""
        if not visits:
            return {
                "start_date": None,
                "end_date": None,
                "duration_days": None,
                "dose_adjustments": [],
            }

        start_date = min(v.actual_date or v.planned_date for v in visits if v.actual_date or v.planned_date)
        end_date = max(v.actual_date or v.planned_date for v in visits if v.actual_date or v.planned_date)

        duration_days = None
        if start_date and end_date:
            duration_days = (end_date - start_date).days

        return {
            "start_date": start_date,
            "end_date": end_date,
            "duration_days": duration_days,
            "dose_adjustments": [],  # 需要从 EDC 中额外提取
        }

    def _render_html(self, profile: dict) -> str:
        """将档案数据渲染为 HTML（用于 PDF 生成）"""
        subject_info = profile.get("subject_info", {})
        timeline = profile.get("timeline", [])
        efficacy = profile.get("efficacy", {})
        aes = profile.get("aes", [])
        lab_abnormalities = profile.get("lab_abnormalities", [])

        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <style>
                body {{ font-family: Arial, sans-serif; margin: 40px; }}
                h1 {{ color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px; }}
                h2 {{ color: #34495e; margin-top: 30px; }}
                table {{ border-collapse: collapse; width: 100%; margin: 15px 0; }}
                th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; font-size: 12px; }}
                th {{ background-color: #3498db; color: white; }}
                .info {{ background: #f8f9fa; padding: 15px; border-radius: 5px; }}
                .timeline-item {{ margin: 5px 0; padding: 5px; border-left: 3px solid #3498db; padding-left: 10px; }}
                .ae-item {{ color: #e74c3c; }}
                .lab-item {{ color: #f39c12; }}
            </style>
        </head>
        <body>
            <h1>受试者档案: {subject_info.get('subject_number', 'N/A')}</h1>

            <h2>基本信息</h2>
            <div class="info">
                <p>年龄: {subject_info.get('age', 'N/A')} | 性别: {subject_info.get('gender', 'N/A')}</p>
                <p>组别: {subject_info.get('arm_group', 'N/A')}</p>
                <p>入组日期: {subject_info.get('enrollment_date', 'N/A')}</p>
                <p>状态: {subject_info.get('status', 'N/A')}</p>
            </div>

            <h2>时间轴</h2>
            <div>
        """

        for item in timeline:
            date_str = item["date"].strftime("%Y-%m-%d") if item["date"] else "N/A"
            css_class = "ae-item" if item["type"] == "ae" else ("lab-item" if item["type"] == "lab" else "")
            html += f'<div class="timeline-item {css_class}"><strong>{date_str}</strong> - {item["name"]}</div>\n'

        html += "</div>\n"

        if efficacy:
            html += "<h2>疗效数据</h2>\n<table><tr><th>Endpoint</th><th>访视</th><th>值</th><th>单位</th></tr>\n"
            for endpoint_name, values in efficacy.items():
                for v in values:
                    html += f"<tr><td>{endpoint_name}</td><td>{v.get('visit_name', 'N/A')}</td><td>{v.get('value', 'N/A')}</td><td>{v.get('unit', '')}</td></tr>\n"
            html += "</table>\n"

        if aes:
            html += "<h2>不良事件</h2>\n<table><tr><th>名称</th><th>等级</th><th>SAE</th><th>开始日期</th><th>结束日期</th><th>结局</th></tr>\n"
            for ae in aes:
                onset = ae.get("onset_date")
                onset_str = onset.strftime("%Y-%m-%d") if onset else "N/A"
                end = ae.get("end_date")
                end_str = end.strftime("%Y-%m-%d") if end else "N/A"
                html += f"<tr><td>{ae.get('name', '')}</td><td>{ae.get('grade', 'N/A')}</td><td>{'是' if ae.get('sae') else '否'}</td><td>{onset_str}</td><td>{end_str}</td><td>{ae.get('outcome', '')}</td></tr>\n"
            html += "</table>\n"

        if lab_abnormalities:
            html += "<h2>实验室异常</h2>\n<table><tr><th>检查项</th><th>值</th><th>单位</th><th>等级</th><th>CS</th><th>标记</th></tr>\n"
            for lab in lab_abnormalities:
                html += f"<tr><td>{lab.get('test_name', '')}</td><td>{lab.get('value', '')}</td><td>{lab.get('unit', '')}</td><td>{lab.get('grade', 'N/A')}</td><td>{lab.get('cs_flag', '')}</td><td>{lab.get('abnormal_flag', '')}</td></tr>\n"
            html += "</table>\n"

        html += "</body></html>"
        return html

    def _write_pdf(self, html: str, output_path: str) -> None:
        """将 HTML 写入 PDF 文件"""
        # 优先使用 weasyprint
        try:
            from weasyprint import HTML
            HTML(string=html).write_pdf(output_path)
            return
        except ImportError:
            pass

        # 降级使用 reportlab
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.lib.units import mm

            doc = SimpleDocTemplate(output_path, pagesize=A4)
            styles = getSampleStyleSheet()
            story = [Paragraph("受试者档案", styles["Title"]), Spacer(10, 10)]
            story.append(Paragraph(html, styles["Normal"]))
            doc.build(story)
            return
        except ImportError:
            pass

        # 最终降级：保存为 HTML 文件
        logger.warning("weasyprint and reportlab not available, saving as HTML")
        html_path = output_path.replace(".pdf", ".html")
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html)


patient_profile_service = PatientProfileService()
