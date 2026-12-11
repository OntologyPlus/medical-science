import logging
import math
from typing import Optional
from datetime import datetime
from collections import defaultdict

from sqlalchemy.orm import Session
from sqlalchemy import func as sa_func, or_

from app.models.pharmacovigilance import (
    ICSRCase, ICSRStatus, ICSRSeriousness, ICSROutcome,
    CausalityAssessment, Expectedness,
    ICSREvent,
    MedDRATerm,
    WHODrugTerm,
    SafetySignal, SignalStatus,
    SignalAssessment,
    PeriodicSafetyReport, ReportType,
    SafetySubmission, SubmissionStatus,
    DrugExposure,
)
from app.models.monitoring import AdverseEvent, Subject
from app.services.reporting_clock import compute_reporting_clock
from app.services.e2b_service import generate_e2b_r2, validate_e2b_r2

logger = logging.getLogger(__name__)


class PharmacovigilanceService:
    """药物警戒服务"""

    # ── ICSR 个例安全性报告 ──────────────────────────────────────────

    def list_icsr(
        self,
        db: Session,
        study_id: Optional[int] = None,
        status: Optional[str] = None,
        seriousness: Optional[str] = None,
        is_susar: Optional[bool] = None,
        page: int = 1,
        page_size: int = 20,
        search: Optional[str] = None,
    ) -> tuple[list[dict], int]:
        """列出 ICSR 病例（分页）"""
        query = db.query(ICSRCase)

        if study_id is not None:
            query = query.filter(ICSRCase.study_id == study_id)
        if status:
            query = query.filter(ICSRCase.status == ICSRStatus(status))
        if seriousness:
            query = query.filter(ICSRCase.seriousness == ICSRSeriousness(seriousness))
        if is_susar is not None:
            query = query.filter(ICSRCase.is_susar == is_susar)

        if search:
            match = f"%{search}%"
            query = query.filter(or_(ICSRCase.case_number.ilike(match), ICSRCase.drug_name.ilike(match)))

        total = query.count()
        cases = (
            query
            .order_by(ICSRCase.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        result = []
        for case in cases:
            result.append(self._icsr_to_dict(case))

        return result, total

    def get_icsr(self, db: Session, case_id: int) -> Optional[dict]:
        """获取 ICSR 病例详情（含事件列表）"""
        case = db.query(ICSRCase).filter(ICSRCase.id == case_id).first()
        if not case:
            return None

        result = self._icsr_to_dict(case)
        result["events"] = []
        for event in case.events:
            result["events"].append(self._icsr_event_to_dict(event))

        return result

    def create_icsr(self, db: Session, data: dict, user_id: Optional[int] = None) -> dict:
        """创建 ICSR 病例"""
        case = ICSRCase(
            study_id=data.get("study_id"),
            safety_report_id=data.get("safety_report_id"),
            case_number=data["case_number"],
            seriousness=ICSRSeriousness(data["seriousness"]) if data.get("seriousness") else ICSRSeriousness.non_serious,
            is_susar=data.get("is_susar", False),
            seriousness_criteria=data.get("seriousness_criteria"),
            patient_initials=data.get("patient_initials"),
            patient_age=data.get("patient_age"),
            patient_age_unit=data.get("patient_age_unit"),
            patient_gender=data.get("patient_gender"),
            patient_weight=data.get("patient_weight"),
            event_onset_date=data.get("event_onset_date"),
            event_end_date=data.get("event_end_date"),
            report_received_date=data.get("report_received_date"),
            reporter_type=data.get("reporter_type"),
            reporter_name=data.get("reporter_name"),
            reporter_country=data.get("reporter_country"),
            drug_name=data.get("drug_name"),
            drug_indication=data.get("drug_indication"),
            dosage=data.get("dosage"),
            route=data.get("route"),
            causality=CausalityAssessment(data["causality"]) if data.get("causality") else None,
            expectedness=Expectedness(data["expectedness"]) if data.get("expectedness") else None,
            outcome=ICSROutcome(data["outcome"]) if data.get("outcome") else None,
            status=ICSRStatus(data.get("status", "new")),
            narrative=data.get("narrative"),
            source_document_path=data.get("source_document_path"),
            reviewed_by=data.get("reviewed_by"),
            reviewed_at=data.get("reviewed_at"),
            approved_by=data.get("approved_by"),
            approved_at=data.get("approved_at"),
            submission_date=data.get("submission_date"),
            submission_id=data.get("submission_id"),
            notes=data.get("notes"),
            created_by=user_id,
        )
        db.add(case)
        db.commit()
        db.refresh(case)

        # 处理关联事件
        events_data = data.get("events", [])
        for evt_data in events_data:
            event = ICSREvent(
                case_id=case.id,
                meddra_llt=evt_data.get("meddra_llt"),
                meddra_llt_code=evt_data.get("meddra_llt_code"),
                meddra_pt=evt_data.get("meddra_pt"),
                meddra_pt_code=evt_data.get("meddra_pt_code"),
                meddra_hlt=evt_data.get("meddra_hlt"),
                meddra_hlt_code=evt_data.get("meddra_hlt_code"),
                meddra_hlgt=evt_data.get("meddra_hlgt"),
                meddra_hlgt_code=evt_data.get("meddra_hlgt_code"),
                meddra_soc=evt_data.get("meddra_soc"),
                meddra_soc_code=evt_data.get("meddra_soc_code"),
                event_term=evt_data["event_term"],
                event_onset_date=evt_data.get("event_onset_date"),
                event_end_date=evt_data.get("event_end_date"),
                duration=evt_data.get("duration"),
                severity=evt_data.get("severity"),
                seriousness_criteria=evt_data.get("seriousness_criteria"),
                causality=CausalityAssessment(evt_data["causality"]) if evt_data.get("causality") else None,
                expectedness=Expectedness(evt_data["expectedness"]) if evt_data.get("expectedness") else None,
                action_taken=evt_data.get("action_taken"),
                outcome=ICSROutcome(evt_data["outcome"]) if evt_data.get("outcome") else None,
            )
            db.add(event)
        if events_data:
            db.commit()
            db.refresh(case)

        self._apply_reporting_clock(db, case, user_id=user_id)
        db.commit()
        db.refresh(case)

        logger.info(f"ICSR case created: id={case.id}, case_number={case.case_number}")
        return self._icsr_to_dict(case)

    def update_icsr(self, db: Session, case_id: int, data: dict, user_id: Optional[int] = None) -> Optional[dict]:
        """更新 ICSR 病例"""
        case = db.query(ICSRCase).filter(ICSRCase.id == case_id).first()
        if not case:
            return None

        # 记录旧状态
        old_status = case.status

        # 更新字段
        updatable_fields = [
            "study_id", "safety_report_id", "case_number",
            "seriousness_criteria", "patient_initials", "patient_age",
            "patient_age_unit", "patient_gender", "patient_weight",
            "event_onset_date", "event_end_date", "report_received_date",
            "reporter_type", "reporter_name", "reporter_country",
            "drug_name", "drug_indication", "dosage", "route",
            "narrative", "source_document_path",
            "reviewed_by", "reviewed_at", "approved_by", "approved_at",
            "submission_date", "submission_id", "notes",
        ]
        for field in updatable_fields:
            if field in data:
                setattr(case, field, data[field])

        if "seriousness" in data:
            case.seriousness = ICSRSeriousness(data["seriousness"])
        if "is_susar" in data:
            case.is_susar = data["is_susar"]
        if "causality" in data:
            case.causality = CausalityAssessment(data["causality"]) if data["causality"] else None
        if "expectedness" in data:
            case.expectedness = Expectedness(data["expectedness"]) if data["expectedness"] else None
        if "outcome" in data:
            case.outcome = ICSROutcome(data["outcome"]) if data["outcome"] else None
        if "status" in data:
            case.status = ICSRStatus(data["status"])

        # 当状态变更为 approved 时，自动生成 safety_report_id
        if case.status == ICSRStatus.approved and not case.safety_report_id:
            case.safety_report_id = self._generate_safety_report_id(db, case)
            case.approved_at = datetime.now()
            if user_id:
                case.approved_by = user_id

        self._apply_reporting_clock(db, case, user_id=user_id)
        db.commit()
        db.refresh(case)

        if "status" in data and case.status != old_status:
            from app.services.governance_hooks import safe_record_decision
            safe_record_decision(
                db,
                category="medical_review",
                scenario=f"ICSR {case.case_number} 状态 {old_status.value} → {case.status.value}",
                reasoning=case.notes or case.narrative,
                outcome=case.status.value,
                study_id=case.study_id,
                target_type="icsr",
                target_id=case.id,
                target_ref=case.case_number,
                agent_id=user_id,
            )

        logger.info(f"ICSR case updated: id={case.id}, status: {old_status.value} -> {case.status.value}")
        return self._icsr_to_dict(case)

    # ── MedDRA 字典搜索 ──────────────────────────────────────────

    def search_meddra(self, db: Session, query: str, limit: int = 20, version: Optional[str] = None) -> list[dict]:
        """搜索 MedDRA 术语：精确匹配优先于前缀，前缀优先于模糊包含。"""
        q = query.strip()
        if not q:
            return []
        base = db.query(MedDRATerm)
        if version:
            base = base.filter(MedDRATerm.meddra_version == version)

        exact = base.filter(or_(MedDRATerm.llt_name == q, MedDRATerm.pt_name == q, MedDRATerm.llt_code == q, MedDRATerm.pt_code == q)).limit(limit).all()
        seen = {t.id for t in exact}
        remaining = limit - len(exact)
        prefix_hits = []
        if remaining > 0:
            prefix = f"{q}%"
            prefix_hits = (
                base.filter(or_(MedDRATerm.llt_name.ilike(prefix), MedDRATerm.pt_name.ilike(prefix)))
                .limit(remaining + 10)
                .all()
            )
            prefix_hits = [t for t in prefix_hits if t.id not in seen][:remaining]
            seen.update(t.id for t in prefix_hits)
            remaining = limit - len(exact) - len(prefix_hits)
        contains_hits = []
        if remaining > 0:
            pattern = f"%{q}%"
            contains_hits = (
                base.filter(or_(
                    MedDRATerm.llt_name.ilike(pattern),
                    MedDRATerm.pt_name.ilike(pattern),
                    MedDRATerm.soc_name.ilike(pattern),
                ))
                .limit(remaining + 10)
                .all()
            )
            contains_hits = [t for t in contains_hits if t.id not in seen][:remaining]

        results = exact + prefix_hits + contains_hits
        return [{
            "id": t.id,
            "meddra_version": t.meddra_version,
            "llt_code": t.llt_code,
            "llt_name": t.llt_name,
            "pt_code": t.pt_code,
            "pt_name": t.pt_name,
            "hlt_code": t.hlt_code,
            "hlt_name": t.hlt_name,
            "hlgt_code": t.hlgt_code,
            "hlgt_name": t.hlgt_name,
            "soc_code": t.soc_code,
            "soc_name": t.soc_name,
            "primary_soc": t.primary_soc,
        } for t in results]

    def encode_event_from_dictionary(self, db: Session, event_id: int, *, code: str, user_id: Optional[int] = None) -> Optional[dict]:
        """用字典中的 LLT/PT 代码回填完整层级；编码结果进入 coded，需二次复核才 verified。"""
        event = db.query(ICSREvent).filter(ICSREvent.id == event_id).first()
        if not event:
            return None
        term = (
            db.query(MedDRATerm)
            .filter(or_(MedDRATerm.llt_code == code, MedDRATerm.pt_code == code))
            .order_by(MedDRATerm.primary_soc.desc())
            .first()
        )
        if not term:
            return None
        event.meddra_version = term.meddra_version
        event.meddra_llt = term.llt_name
        event.meddra_llt_code = term.llt_code
        event.meddra_pt = term.pt_name
        event.meddra_pt_code = term.pt_code
        event.meddra_hlt = term.hlt_name
        event.meddra_hlt_code = term.hlt_code
        event.meddra_hlgt = term.hlgt_name
        event.meddra_hlgt_code = term.hlgt_code
        event.meddra_soc = term.soc_name
        event.meddra_soc_code = term.soc_code
        event.coding_status = "coded"
        event.coded_by = user_id
        db.commit()
        db.refresh(event)
        return self._icsr_event_to_dict(event)

    def verify_event_coding(self, db: Session, event_id: int, user_id: int) -> Optional[dict]:
        event = db.query(ICSREvent).filter(ICSREvent.id == event_id).first()
        if not event:
            return None
        if event.coded_by and event.coded_by == user_id:
            raise ValueError("编码人不能复核自己的编码")
        if event.coding_status != "coded":
            raise ValueError("仅已编码的事件可以复核")
        event.coding_status = "verified"
        event.coding_reviewed_by = user_id
        event.coding_reviewed_at = datetime.now()
        db.commit()
        db.refresh(event)
        return self._icsr_event_to_dict(event)

    # ── 安全信号 ──────────────────────────────────────────

    def list_signals(
        self,
        db: Session,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """列出安全信号（分页）"""
        query = db.query(SafetySignal)

        if status:
            query = query.filter(SafetySignal.status == SignalStatus(status))
        if priority == "risk":
            query = query.filter(
                SafetySignal.priority.in_(["high", "critical"]),
                SafetySignal.status.in_([SignalStatus.detected, SignalStatus.under_review, SignalStatus.validated]),
            )
        elif priority:
            query = query.filter(SafetySignal.priority == priority)

        total = query.count()
        signals = (
            query
            .order_by(SafetySignal.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        result = []
        for signal in signals:
            result.append(self._signal_to_dict(signal))

        return result, total

    def get_signal(self, db: Session, signal_id: int) -> Optional[dict]:
        """获取安全信号详情（含评估记录）"""
        signal = db.query(SafetySignal).filter(SafetySignal.id == signal_id).first()
        if not signal:
            return None

        result = self._signal_to_dict(signal)
        result["assessments"] = []
        for assessment in signal.assessments:
            result["assessments"].append(self._assessment_to_dict(assessment))

        return result

    def create_signal(self, db: Session, data: dict, user_id: Optional[int] = None) -> dict:
        """创建安全信号"""
        signal = SafetySignal(
            signal_number=data["signal_number"],
            signal_name=data["signal_name"],
            meddra_pt=data.get("meddra_pt"),
            meddra_soc=data.get("meddra_soc"),
            drug_name=data.get("drug_name"),
            source=data.get("source"),
            source_detail=data.get("source_detail"),
            prr=data.get("prr"),
            prr_ci_lower=data.get("prr_ci_lower"),
            prr_ci_upper=data.get("prr_ci_upper"),
            ror=data.get("ror"),
            ror_ci_lower=data.get("ror_ci_lower"),
            ror_ci_upper=data.get("ror_ci_upper"),
            bcpnn_ic=data.get("bcpnn_ic"),
            bcpnn_ic_lower=data.get("bcpnn_ic_lower"),
            status=SignalStatus(data.get("status", "detected")),
            priority=data.get("priority", "medium"),
            study_id=data.get("study_id"),
            validated_by=data.get("validated_by"),
            validated_at=data.get("validated_at"),
            description=data.get("description"),
            notes=data.get("notes"),
            created_by=user_id,
        )
        db.add(signal)
        db.commit()
        db.refresh(signal)

        logger.info(f"Safety signal created: id={signal.id}, signal_number={signal.signal_number}")
        return self._signal_to_dict(signal)

    def update_signal(self, db: Session, signal_id: int, data: dict) -> Optional[dict]:
        """更新安全信号"""
        signal = db.query(SafetySignal).filter(SafetySignal.id == signal_id).first()
        if not signal:
            return None

        updatable_fields = [
            "signal_name", "meddra_pt", "meddra_soc", "drug_name",
            "source", "source_detail",
            "prr", "prr_ci_lower", "prr_ci_upper",
            "ror", "ror_ci_lower", "ror_ci_upper",
            "bcpnn_ic", "bcpnn_ic_lower",
            "priority", "study_id",
            "validated_by", "validated_at",
            "description", "notes",
        ]
        for field in updatable_fields:
            if field in data:
                setattr(signal, field, data[field])

        if "status" in data:
            signal.status = SignalStatus(data["status"])

        db.commit()
        db.refresh(signal)

        if "status" in data:
            from app.services.governance_hooks import safe_record_decision
            safe_record_decision(
                db,
                category="signal_confirmation",
                scenario=f"信号 {signal.signal_number}：{signal.signal_name}",
                reasoning=data.get("notes") or signal.notes,
                outcome=signal.status.value,
                study_id=signal.study_id,
                target_type="safety_signal",
                target_id=signal.id,
                target_ref=signal.signal_number,
                extra={"priority": signal.priority, "meddra_pt": signal.meddra_pt},
            )

        logger.info(f"Safety signal updated: id={signal.id}")
        return self._signal_to_dict(signal)

    def add_assessment(self, db: Session, signal_id: int, data: dict, user_id: Optional[int] = None) -> Optional[dict]:
        """添加信号评估记录"""
        signal = db.query(SafetySignal).filter(SafetySignal.id == signal_id).first()
        if not signal:
            return None

        assessment = SignalAssessment(
            signal_id=signal_id,
            assessment_type=data["assessment_type"],
            conclusion=data.get("conclusion"),
            recommendation=data.get("recommendation"),
            action_taken=data.get("action_taken"),
            assessed_by=user_id,
            assessed_at=datetime.now(),
            notes=data.get("notes"),
        )
        db.add(assessment)
        db.commit()
        db.refresh(assessment)

        from app.services.governance_hooks import safe_record_decision
        safe_record_decision(
            db,
            category="signal_confirmation",
            scenario=f"信号评估 {signal.signal_number} / {assessment.assessment_type}",
            reasoning=assessment.conclusion,
            outcome=assessment.recommendation or assessment.assessment_type,
            study_id=signal.study_id,
            target_type="safety_signal",
            target_id=signal.id,
            target_ref=signal.signal_number,
            agent_id=user_id,
        )

        logger.info(f"Signal assessment added: signal_id={signal_id}, type={assessment.assessment_type}")
        return self._assessment_to_dict(assessment)

    # ── 信号检测 ──────────────────────────────────────────

    def detect_signals(self, db: Session, study_id: Optional[int] = None, persist: bool = True) -> dict:
        """PRR/ROR/BCPNN 信号检测。

        观察单位是「药物暴露 + 事件 PT」，绝不使用盲态 arm_group。
        优先用 ICSR 的 drug_name；若无 ICSR 则用 DrugExposure 关联 AE。
        两者都没有时返回空结果并说明原因，而不是用分组代号冒充药物。
        """
        observations, source = self._signal_observations(db, study_id)
        if not observations:
            return {
                "detected_signals": 0,
                "signals": [],
                "exposure_source": source,
                "reason": "没有可用的药物暴露数据。请录入 ICSR 药品名称，或为受试者登记 DrugExposure，不要用试验分组代替药物。",
            }

        drug_pt_pairs: dict[tuple[str, str], int] = defaultdict(int)
        drug_totals: dict[str, int] = defaultdict(int)
        pt_totals: dict[str, int] = defaultdict(int)
        soc_for_pt: dict[str, Optional[str]] = {}
        for drug, pt, soc in observations:
            drug_pt_pairs[(drug, pt)] += 1
            drug_totals[drug] += 1
            pt_totals[pt] += 1
            if soc and pt not in soc_for_pt:
                soc_for_pt[pt] = soc
        total_n = len(observations)

        detected = []
        for (drug, pt), a in drug_pt_pairs.items():
            b = drug_totals[drug] - a
            c = pt_totals[pt] - a
            d = max(total_n - a - b - c, 0)
            stats = self._disproportionality(a, b, c, d, total_n)
            evans = a >= 3 and stats["prr"] is not None and stats["prr"] >= 2 and stats["chi_square"] is not None and stats["chi_square"] >= 4
            ic_signal = stats["bcpnn_ic_lower"] is not None and stats["bcpnn_ic_lower"] > 0
            if not (evans or ic_signal):
                continue
            detected.append({
                "drug_name": drug,
                "meddra_pt": pt,
                "meddra_soc": soc_for_pt.get(pt),
                "a": a, "b": b, "c": c, "d": d,
                **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in stats.items()},
                "criteria": "evans" if evans else "bcpnn",
            })

        detected.sort(key=lambda x: x.get("prr") or 0, reverse=True)

        persisted = []
        if persist:
            persisted = self._persist_detected_signals(db, detected, study_id)

        logger.info(
            "Signal detection study=%s source=%s n=%s detected=%s",
            study_id, source, total_n, len(detected),
        )
        return {
            "detected_signals": len(detected),
            "signals": detected,
            "persisted": len(persisted),
            "exposure_source": source,
        }

    def _signal_observations(self, db: Session, study_id: Optional[int]) -> tuple[list[tuple[str, str, Optional[str]]], str]:
        icsr_query = db.query(ICSRCase)
        if study_id is not None:
            icsr_query = icsr_query.filter(ICSRCase.study_id == study_id)
        cases = icsr_query.all()
        icsr_obs: list[tuple[str, str, Optional[str]]] = []
        for case in cases:
            drug = (case.drug_name or "").strip()
            if not drug:
                continue
            events = case.events or []
            if not events:
                icsr_obs.append((drug, "未编码事件", None))
                continue
            for event in events:
                pt = (event.meddra_pt or event.event_term or "").strip()
                if not pt:
                    continue
                icsr_obs.append((drug, pt, event.meddra_soc))
        if icsr_obs:
            return icsr_obs, "icsr"

        ae_query = (
            db.query(AdverseEvent, Subject, DrugExposure)
            .join(Subject, AdverseEvent.subject_id == Subject.id)
            .join(DrugExposure, DrugExposure.subject_id == Subject.id)
        )
        if study_id is not None:
            ae_query = ae_query.filter(Subject.study_id == study_id)
        rows = ae_query.all()
        exposure_obs = []
        for ae, _subject, exposure in rows:
            drug = (exposure.drug_name or "").strip()
            pt = (ae.meddra_pt or ae.ae_name or "").strip()
            if not drug or not pt:
                continue
            if exposure.drug_role == "concomitant":
                continue
            exposure_obs.append((drug, pt, ae.meddra_soc))
        if exposure_obs:
            return exposure_obs, "drug_exposure"
        return [], "none"

    def _disproportionality(self, a: int, b: int, c: int, d: int, total_n: int) -> dict:
        prr = prr_lo = prr_hi = None
        if (a + b) > 0 and (c + d) > 0 and (c / (c + d)) > 0:
            prr = (a / (a + b)) / (c / (c + d))
            if prr > 0 and a > 0 and c > 0:
                se = math.sqrt(max(1 / a - 1 / (a + b) + 1 / c - 1 / (c + d), 0))
                prr_lo = math.exp(math.log(prr) - 1.96 * se)
                prr_hi = math.exp(math.log(prr) + 1.96 * se)

        ror = ror_lo = ror_hi = None
        if a > 0 and b > 0 and c > 0 and d > 0:
            ror = (a / c) / (b / d)
            se = math.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
            ror_lo = math.exp(math.log(ror) - 1.96 * se)
            ror_hi = math.exp(math.log(ror) + 1.96 * se)

        chi = None
        denom = (a + b) * (c + d) * (a + c) * (b + d)
        if denom > 0:
            chi = (total_n * (a * d - b * c) ** 2) / denom

        bcpnn_ic = bcpnn_lo = None
        if total_n > 0:
            p_obs = (a + 0.5) / (total_n + 0.5)
            p_exp = ((a + 0.5) / (a + b + 0.5)) * ((a + c + 0.5) / (total_n + 0.5))
            if p_exp > 0 and p_obs > 0:
                bcpnn_ic = math.log2(p_obs / p_exp)
                var_ic = self._bcpnn_ic_variance(a, b, c, d, total_n)
                if var_ic:
                    bcpnn_lo = bcpnn_ic - 2 * math.sqrt(var_ic)

        return {
            "prr": prr, "prr_ci_lower": prr_lo, "prr_ci_upper": prr_hi,
            "ror": ror, "ror_ci_lower": ror_lo, "ror_ci_upper": ror_hi,
            "chi_square": chi,
            "bcpnn_ic": bcpnn_ic, "bcpnn_ic_lower": bcpnn_lo,
        }

    def _persist_detected_signals(self, db: Session, detected: list[dict], study_id: Optional[int]) -> list[int]:
        created_ids = []
        for item in detected:
            existing = (
                db.query(SafetySignal)
                .filter(
                    SafetySignal.drug_name == item["drug_name"],
                    SafetySignal.meddra_pt == item["meddra_pt"],
                    SafetySignal.status.in_([SignalStatus.detected, SignalStatus.under_review, SignalStatus.validated]),
                )
            )
            if study_id is not None:
                existing = existing.filter(SafetySignal.study_id == study_id)
            if existing.first():
                continue
            seq = (db.query(sa_func.count(SafetySignal.id)).scalar() or 0) + 1
            signal = SafetySignal(
                signal_number=f"SIG-{datetime.now().strftime('%Y%m%d')}-{seq:04d}",
                signal_name=f"{item['drug_name']} — {item['meddra_pt']}",
                meddra_pt=item["meddra_pt"],
                meddra_soc=item.get("meddra_soc"),
                drug_name=item["drug_name"],
                source="disproportionality",
                source_detail=item.get("criteria"),
                prr=item.get("prr"),
                prr_ci_lower=item.get("prr_ci_lower"),
                prr_ci_upper=item.get("prr_ci_upper"),
                ror=item.get("ror"),
                ror_ci_lower=item.get("ror_ci_lower"),
                ror_ci_upper=item.get("ror_ci_upper"),
                bcpnn_ic=item.get("bcpnn_ic"),
                bcpnn_ic_lower=item.get("bcpnn_ic_lower"),
                status=SignalStatus.detected,
                priority="high" if (item.get("prr") or 0) >= 4 else "medium",
                study_id=study_id,
                description=f"2x2 a={item['a']} b={item['b']} c={item['c']} d={item['d']}",
            )
            db.add(signal)
            db.flush()
            created_ids.append(signal.id)
        if created_ids:
            db.commit()
        return created_ids

    # ── 定期安全性报告 ──────────────────────────────────────────

    def list_reports(
        self,
        db: Session,
        study_id: Optional[int] = None,
        report_type: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """列出定期安全性报告（分页）"""
        query = db.query(PeriodicSafetyReport)

        if study_id is not None:
            query = query.filter(PeriodicSafetyReport.study_id == study_id)
        if report_type:
            query = query.filter(PeriodicSafetyReport.report_type == ReportType(report_type))

        total = query.count()
        reports = (
            query
            .order_by(PeriodicSafetyReport.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        result = []
        for report in reports:
            result.append(self._report_to_dict(report))

        return result, total

    def create_report(self, db: Session, data: dict, user_id: Optional[int] = None) -> dict:
        """创建定期安全性报告"""
        report = PeriodicSafetyReport(
            study_id=data.get("study_id"),
            report_type=ReportType(data.get("report_type", "psur")),
            report_number=data["report_number"],
            title=data["title"],
            data_lock_start=data.get("data_lock_start"),
            data_lock_end=data.get("data_lock_end"),
            content=data.get("content"),
            case_narratives_summary=data.get("case_narratives_summary"),
            sosi_analysis=data.get("sosi_analysis"),
            signal_summary=data.get("signal_summary"),
            rsi_update=data.get("rsi_update"),
            report_file_path=data.get("report_file_path"),
            status=data.get("status", "draft"),
            reviewed_by=data.get("reviewed_by"),
            reviewed_at=data.get("reviewed_at"),
            approved_by=data.get("approved_by"),
            approved_at=data.get("approved_at"),
            due_date=data.get("due_date"),
            submission_date=data.get("submission_date"),
            notes=data.get("notes"),
            created_by=user_id,
        )
        db.add(report)
        db.commit()
        db.refresh(report)

        logger.info(f"Periodic safety report created: id={report.id}, report_number={report.report_number}")
        return self._report_to_dict(report)

    def get_report(self, db: Session, report_id: int) -> Optional[dict]:
        """获取定期安全性报告详情"""
        report = db.query(PeriodicSafetyReport).filter(PeriodicSafetyReport.id == report_id).first()
        if not report:
            return None
        return self._report_to_dict(report)

    def update_report(self, db: Session, report_id: int, data: dict, user_id: Optional[int] = None) -> Optional[dict]:
        """更新定期安全性报告"""
        report = db.query(PeriodicSafetyReport).filter(PeriodicSafetyReport.id == report_id).first()
        if not report:
            return None

        updatable_fields = [
            "study_id", "report_number", "title",
            "data_lock_start", "data_lock_end",
            "content", "case_narratives_summary",
            "sosi_analysis", "signal_summary", "rsi_update",
            "report_file_path", "status",
            "reviewed_by", "reviewed_at", "approved_by", "approved_at",
            "due_date", "submission_date", "notes",
        ]
        for field in updatable_fields:
            if field in data:
                setattr(report, field, data[field])

        if "report_type" in data:
            report.report_type = ReportType(data["report_type"])

        db.commit()
        db.refresh(report)

        logger.info(f"Periodic safety report updated: id={report.id}")
        return self._report_to_dict(report)

    # ── 监管提交 ──────────────────────────────────────────

    def list_submissions(
        self,
        db: Session,
        case_id: Optional[int] = None,
        authority: Optional[str] = None,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """列出监管提交记录（分页）"""
        query = db.query(SafetySubmission)

        if case_id is not None:
            query = query.filter(SafetySubmission.case_id == case_id)
        if authority:
            query = query.filter(SafetySubmission.authority == authority)
        if status:
            query = query.filter(SafetySubmission.status == SubmissionStatus(status))

        total = query.count()
        submissions = (
            query
            .order_by(SafetySubmission.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        result = []
        for sub in submissions:
            result.append(self._submission_to_dict(sub))

        return result, total

    def create_submission(self, db: Session, data: dict, user_id: Optional[int] = None) -> dict:
        """创建监管提交记录"""
        submission = SafetySubmission(
            case_id=data.get("case_id"),
            report_id=data.get("report_id"),
            submission_type=data["submission_type"],
            authority=data["authority"],
            authority_country=data.get("authority_country"),
            format=data.get("format"),
            e2b_xml=data.get("e2b_xml"),
            status=SubmissionStatus(data.get("status", "draft")),
            submission_date=data.get("submission_date"),
            acknowledgement_date=data.get("acknowledgement_date"),
            authority_reference=data.get("authority_reference"),
            regulatory_deadline=data.get("regulatory_deadline"),
            notes=data.get("notes"),
            created_by=user_id,
        )
        db.add(submission)
        db.commit()
        db.refresh(submission)

        logger.info(f"Safety submission created: id={submission.id}, type={submission.submission_type}")
        return self._submission_to_dict(submission)

    def get_submission(self, db: Session, submission_id: int) -> Optional[dict]:
        """获取监管提交详情"""
        submission = db.query(SafetySubmission).filter(SafetySubmission.id == submission_id).first()
        if not submission:
            return None
        return self._submission_to_dict(submission)

    def generate_e2b_xml(self, db: Session, case_id: int) -> Optional[str]:
        case = db.query(ICSRCase).filter(ICSRCase.id == case_id).first()
        if not case:
            return None
        xml = generate_e2b_r2(case, list(case.events or []))
        logger.info("E2B(R2) XML generated for case id=%s", case_id)
        return xml

    def validate_e2b_xml(self, db: Session, case_id: int) -> Optional[dict]:
        xml = self.generate_e2b_xml(db, case_id)
        if xml is None:
            return None
        result = validate_e2b_r2(xml)
        result["xml"] = xml
        return result

    def _apply_reporting_clock(self, db: Session, case: ICSRCase, user_id: Optional[int] = None) -> None:
        clock = compute_reporting_clock(
            seriousness=case.seriousness.value if case.seriousness else None,
            is_susar=bool(case.is_susar),
            seriousness_criteria=case.seriousness_criteria,
            expectedness=case.expectedness.value if case.expectedness else None,
            causality=case.causality.value if case.causality else None,
            outcome=case.outcome.value if case.outcome else None,
            report_received_date=case.report_received_date,
            created_at=case.created_at,
        )
        case.clock_type = clock["clock_type"]
        case.clock_day0 = clock["day0"]
        case.regulatory_deadline = clock["regulatory_deadline"]
        case.clock_status = clock["clock_status"]

        if clock["expedited"] and clock["regulatory_deadline"]:
            existing = (
                db.query(SafetySubmission)
                .filter(
                    SafetySubmission.case_id == case.id,
                    SafetySubmission.status.in_([SubmissionStatus.draft, SubmissionStatus.pending]),
                )
                .first()
            )
            if existing:
                existing.regulatory_deadline = clock["regulatory_deadline"]
                existing.submission_type = clock["submission_type"]
            else:
                db.add(SafetySubmission(
                    case_id=case.id,
                    submission_type=clock["submission_type"],
                    authority="CDE",
                    authority_country="CN",
                    format="e2b_r2",
                    status=SubmissionStatus.pending,
                    regulatory_deadline=clock["regulatory_deadline"],
                    created_by=user_id,
                ))

    def list_reporting_clocks(self, db: Session, study_id: Optional[int] = None) -> dict:
        now = datetime.now()
        query = db.query(ICSRCase).filter(ICSRCase.clock_type.in_(["7day", "15day"]))
        if study_id is not None:
            query = query.filter(ICSRCase.study_id == study_id)
        cases = query.all()
        overdue, due_soon, on_track = [], [], []
        for case in cases:
            clock = compute_reporting_clock(
                seriousness=case.seriousness.value if case.seriousness else None,
                is_susar=bool(case.is_susar),
                seriousness_criteria=case.seriousness_criteria,
                expectedness=case.expectedness.value if case.expectedness else None,
                causality=case.causality.value if case.causality else None,
                outcome=case.outcome.value if case.outcome else None,
                report_received_date=case.report_received_date,
                created_at=case.created_at,
                now=now,
            )
            case.clock_status = clock["clock_status"]
            row = {
                "id": case.id,
                "case_number": case.case_number,
                "is_susar": case.is_susar,
                "clock_type": clock["clock_type"],
                "regulatory_deadline": clock["regulatory_deadline"],
                "remaining_days": clock["remaining_days"],
                "clock_status": clock["clock_status"],
            }
            if clock["clock_status"] == "overdue":
                overdue.append(row)
            elif clock["clock_status"] == "due_soon":
                due_soon.append(row)
            else:
                on_track.append(row)
        db.commit()
        return {
            "overdue": overdue,
            "due_soon": due_soon,
            "on_track": on_track,
            "overdue_count": len(overdue),
            "due_soon_count": len(due_soon),
        }

    def create_exposure(self, db: Session, data: dict, user_id: Optional[int] = None) -> dict:
        exp = DrugExposure(
            study_id=data.get("study_id"),
            subject_id=data["subject_id"],
            drug_name=data["drug_name"],
            drug_role=data.get("drug_role", "investigational"),
            dose=data.get("dose"),
            route=data.get("route"),
            start_date=data.get("start_date"),
            end_date=data.get("end_date"),
            created_by=user_id,
        )
        db.add(exp)
        db.commit()
        db.refresh(exp)
        return self._exposure_to_dict(exp)

    def list_exposures(self, db: Session, study_id: Optional[int] = None, subject_id: Optional[int] = None) -> list[dict]:
        query = db.query(DrugExposure)
        if study_id is not None:
            query = query.filter(DrugExposure.study_id == study_id)
        if subject_id is not None:
            query = query.filter(DrugExposure.subject_id == subject_id)
        return [self._exposure_to_dict(e) for e in query.order_by(DrugExposure.created_at.desc()).all()]

    def _exposure_to_dict(self, exp: DrugExposure) -> dict:
        return {
            "id": exp.id,
            "study_id": exp.study_id,
            "subject_id": exp.subject_id,
            "drug_name": exp.drug_name,
            "drug_role": exp.drug_role,
            "dose": exp.dose,
            "route": exp.route,
            "start_date": exp.start_date,
            "end_date": exp.end_date,
        }

    # ── Dashboard ──────────────────────────────────────────

    def get_dashboard(self, db: Session, study_id: Optional[int] = None) -> dict:
        """药物警戒仪表盘统计"""
        # 基础查询条件
        icsr_query = db.query(ICSRCase)
        if study_id is not None:
            icsr_query = icsr_query.filter(ICSRCase.study_id == study_id)

        # 总 ICSR 数
        total_icsr = icsr_query.count()

        # 未关闭 ICSR 数
        open_icsr = icsr_query.filter(
            ICSRCase.status.notin_([ICSRStatus.closed, ICSRStatus.submitted])
        ).count()

        # SUSAR 数
        susar_count = icsr_query.filter(ICSRCase.is_susar == True).count()

        # 待提交数
        pending_submissions = (
            db.query(SafetySubmission)
            .filter(SafetySubmission.status.in_([SubmissionStatus.draft, SubmissionStatus.pending]))
        )
        if study_id is not None:
            pending_submissions = pending_submissions.join(
                ICSRCase, SafetySubmission.case_id == ICSRCase.id
            ).filter(ICSRCase.study_id == study_id)
        pending_submissions = pending_submissions.count()

        # 逾期提交数
        now = datetime.now()
        overdue_submissions = (
            db.query(SafetySubmission)
            .filter(
                SafetySubmission.status.in_([SubmissionStatus.draft, SubmissionStatus.pending]),
                SafetySubmission.regulatory_deadline < now,
            )
        )
        if study_id is not None:
            overdue_submissions = overdue_submissions.join(
                ICSRCase, SafetySubmission.case_id == ICSRCase.id
            ).filter(ICSRCase.study_id == study_id)
        overdue_submissions = overdue_submissions.count()

        # 活跃信号数
        signal_query = db.query(SafetySignal).filter(
            SafetySignal.status.in_([SignalStatus.detected, SignalStatus.under_review, SignalStatus.validated])
        )
        if study_id is not None:
            signal_query = signal_query.filter(SafetySignal.study_id == study_id)
        active_signals = signal_query.count()

        # ICSR 按状态分布
        icsr_by_status_raw = (
            icsr_query
            .group_by(ICSRCase.status)
            .with_entities(ICSRCase.status, sa_func.count(ICSRCase.id))
            .all()
        )
        icsr_by_status = {status.value: count for status, count in icsr_by_status_raw}

        # ICSR 按严重性分布
        icsr_by_seriousness_raw = (
            icsr_query
            .group_by(ICSRCase.seriousness)
            .with_entities(ICSRCase.seriousness, sa_func.count(ICSRCase.id))
            .all()
        )
        icsr_by_seriousness = {s.value: count for s, count in icsr_by_seriousness_raw}

        # ICSR 趋势（按月）
        icsr_trend_raw = (
            icsr_query
            .filter(ICSRCase.created_at.isnot(None))
            .with_entities(
                sa_func.DATE_FORMAT(ICSRCase.created_at, "%Y-%m").label("month"),
                sa_func.count(ICSRCase.id),
            )
            .group_by("month")
            .order_by("month")
            .all()
        )
        icsr_trend = [{"month": month, "count": count} for month, count in icsr_trend_raw]

        # 信号按 SOC 分布
        signal_by_soc_raw = (
            db.query(SafetySignal.meddra_soc, sa_func.count(SafetySignal.id))
            .filter(SafetySignal.meddra_soc.isnot(None))
        )
        if study_id is not None:
            signal_by_soc_raw = signal_by_soc_raw.filter(SafetySignal.study_id == study_id)
        signal_by_soc_raw = (
            signal_by_soc_raw
            .group_by(SafetySignal.meddra_soc)
            .order_by(sa_func.count(SafetySignal.id).desc())
            .all()
        )
        signal_by_soc = [{"soc": soc, "count": count} for soc, count in signal_by_soc_raw]

        return {
            "total_icsr": total_icsr,
            "open_icsr": open_icsr,
            "susar_count": susar_count,
            "pending_submissions": pending_submissions,
            "overdue_submissions": overdue_submissions,
            "active_signals": active_signals,
            "icsr_by_status": icsr_by_status,
            "icsr_by_seriousness": icsr_by_seriousness,
            "icsr_trend": icsr_trend,
            "signal_by_soc": signal_by_soc,
        }

    # ── 内部工具方法 ──────────────────────────────────────────

    def _generate_safety_report_id(self, db: Session, case: ICSRCase) -> str:
        """生成 safety_report_id"""
        prefix = "SR"
        if case.study_id:
            prefix = f"SR-{case.study_id}"
        today_str = datetime.now().strftime("%Y%m%d")
        count_today = (
            db.query(sa_func.count(ICSRCase.id))
            .filter(
                ICSRCase.safety_report_id.like(f"{prefix}-{today_str}%")
            )
            .scalar()
        ) or 0
        seq = count_today + 1
        return f"{prefix}-{today_str}-{seq:04d}"

    def _bcpnn_ic_variance(self, a: int, b: int, c: int, d: int, n: int) -> Optional[float]:
        """计算 BCPNN IC 方差"""
        try:
            a05 = a + 0.5
            ab05 = a + b + 0.5
            ac05 = a + c + 0.5
            n05 = n + 0.5
            var = (1.0 / a05 - 1.0 / ab05) + (1.0 / ac05 - 1.0 / n05)
            return var if var > 0 else None
        except (ZeroDivisionError, ValueError):
            return None

    def _icsr_to_dict(self, case: ICSRCase) -> dict:
        """ICSRCase 转 dict"""
        clock = compute_reporting_clock(
            seriousness=case.seriousness.value if case.seriousness else None,
            is_susar=bool(case.is_susar),
            seriousness_criteria=case.seriousness_criteria,
            expectedness=case.expectedness.value if case.expectedness else None,
            causality=case.causality.value if case.causality else None,
            outcome=case.outcome.value if case.outcome else None,
            report_received_date=case.report_received_date,
            created_at=case.created_at,
        )
        return {
            "id": case.id,
            "study_id": case.study_id,
            "safety_report_id": case.safety_report_id,
            "case_number": case.case_number,
            "seriousness": case.seriousness.value if case.seriousness else None,
            "is_susar": case.is_susar,
            "seriousness_criteria": case.seriousness_criteria,
            "patient_initials": case.patient_initials,
            "patient_age": case.patient_age,
            "patient_age_unit": case.patient_age_unit,
            "patient_gender": case.patient_gender,
            "patient_weight": case.patient_weight,
            "event_onset_date": case.event_onset_date,
            "event_end_date": case.event_end_date,
            "report_received_date": case.report_received_date,
            "reporter_type": case.reporter_type,
            "reporter_name": case.reporter_name,
            "reporter_country": case.reporter_country,
            "drug_name": case.drug_name,
            "drug_indication": case.drug_indication,
            "dosage": case.dosage,
            "route": case.route,
            "causality": case.causality.value if case.causality else None,
            "expectedness": case.expectedness.value if case.expectedness else None,
            "outcome": case.outcome.value if case.outcome else None,
            "status": case.status.value if case.status else None,
            "narrative": case.narrative,
            "source_document_path": case.source_document_path,
            "reviewed_by": case.reviewed_by,
            "reviewed_at": case.reviewed_at,
            "approved_by": case.approved_by,
            "approved_at": case.approved_at,
            "submission_date": case.submission_date,
            "submission_id": case.submission_id,
            "clock_type": case.clock_type or clock["clock_type"],
            "clock_day0": case.clock_day0 or clock["day0"],
            "regulatory_deadline": case.regulatory_deadline or clock["regulatory_deadline"],
            "clock_status": clock["clock_status"],
            "notes": case.notes,
            "created_by": case.created_by,
            "created_at": case.created_at,
            "updated_at": case.updated_at,
        }

    def _icsr_event_to_dict(self, event: ICSREvent) -> dict:
        """ICSREvent 转 dict"""
        return {
            "id": event.id,
            "case_id": event.case_id,
            "meddra_llt": event.meddra_llt,
            "meddra_llt_code": event.meddra_llt_code,
            "meddra_pt": event.meddra_pt,
            "meddra_pt_code": event.meddra_pt_code,
            "meddra_hlt": event.meddra_hlt,
            "meddra_hlt_code": event.meddra_hlt_code,
            "meddra_hlgt": event.meddra_hlgt,
            "meddra_hlgt_code": event.meddra_hlgt_code,
            "meddra_soc": event.meddra_soc,
            "meddra_soc_code": event.meddra_soc_code,
            "event_term": event.event_term,
            "event_onset_date": event.event_onset_date,
            "event_end_date": event.event_end_date,
            "duration": event.duration,
            "severity": event.severity,
            "seriousness_criteria": event.seriousness_criteria,
            "causality": event.causality.value if event.causality else None,
            "expectedness": event.expectedness.value if event.expectedness else None,
            "action_taken": event.action_taken,
            "outcome": event.outcome.value if event.outcome else None,
            "meddra_version": event.meddra_version,
            "coding_status": event.coding_status,
            "coded_by": event.coded_by,
            "coding_reviewed_by": event.coding_reviewed_by,
            "created_at": event.created_at,
        }

    def _signal_to_dict(self, signal: SafetySignal) -> dict:
        """SafetySignal 转 dict"""
        return {
            "id": signal.id,
            "signal_number": signal.signal_number,
            "signal_name": signal.signal_name,
            "meddra_pt": signal.meddra_pt,
            "meddra_soc": signal.meddra_soc,
            "drug_name": signal.drug_name,
            "source": signal.source,
            "source_detail": signal.source_detail,
            "prr": signal.prr,
            "prr_ci_lower": signal.prr_ci_lower,
            "prr_ci_upper": signal.prr_ci_upper,
            "ror": signal.ror,
            "ror_ci_lower": signal.ror_ci_lower,
            "ror_ci_upper": signal.ror_ci_upper,
            "bcpnn_ic": signal.bcpnn_ic,
            "bcpnn_ic_lower": signal.bcpnn_ic_lower,
            "status": signal.status.value if signal.status else None,
            "priority": signal.priority,
            "study_id": signal.study_id,
            "validated_by": signal.validated_by,
            "validated_at": signal.validated_at,
            "description": signal.description,
            "notes": signal.notes,
            "created_by": signal.created_by,
            "created_at": signal.created_at,
            "updated_at": signal.updated_at,
        }

    def _assessment_to_dict(self, assessment: SignalAssessment) -> dict:
        """SignalAssessment 转 dict"""
        return {
            "id": assessment.id,
            "signal_id": assessment.signal_id,
            "assessment_type": assessment.assessment_type,
            "conclusion": assessment.conclusion,
            "recommendation": assessment.recommendation,
            "action_taken": assessment.action_taken,
            "assessed_by": assessment.assessed_by,
            "assessed_at": assessment.assessed_at,
            "notes": assessment.notes,
            "created_at": assessment.created_at,
        }

    def _report_to_dict(self, report: PeriodicSafetyReport) -> dict:
        """PeriodicSafetyReport 转 dict"""
        return {
            "id": report.id,
            "study_id": report.study_id,
            "report_type": report.report_type.value if report.report_type else None,
            "report_number": report.report_number,
            "title": report.title,
            "data_lock_start": report.data_lock_start,
            "data_lock_end": report.data_lock_end,
            "content": report.content,
            "case_narratives_summary": report.case_narratives_summary,
            "sosi_analysis": report.sosi_analysis,
            "signal_summary": report.signal_summary,
            "rsi_update": report.rsi_update,
            "report_file_path": report.report_file_path,
            "status": report.status,
            "reviewed_by": report.reviewed_by,
            "reviewed_at": report.reviewed_at,
            "approved_by": report.approved_by,
            "approved_at": report.approved_at,
            "due_date": report.due_date,
            "submission_date": report.submission_date,
            "notes": report.notes,
            "created_by": report.created_by,
            "created_at": report.created_at,
            "updated_at": report.updated_at,
        }

    def _submission_to_dict(self, sub: SafetySubmission) -> dict:
        """SafetySubmission 转 dict"""
        return {
            "id": sub.id,
            "case_id": sub.case_id,
            "report_id": sub.report_id,
            "submission_type": sub.submission_type,
            "authority": sub.authority,
            "authority_country": sub.authority_country,
            "format": sub.format,
            "e2b_xml": sub.e2b_xml,
            "status": sub.status.value if sub.status else None,
            "submission_date": sub.submission_date,
            "acknowledgement_date": sub.acknowledgement_date,
            "authority_reference": sub.authority_reference,
            "regulatory_deadline": sub.regulatory_deadline,
            "notes": sub.notes,
            "created_by": sub.created_by,
            "created_at": sub.created_at,
            "updated_at": sub.updated_at,
        }


pv_service = PharmacovigilanceService()
