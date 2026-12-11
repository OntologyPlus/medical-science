"""
演示数据种子脚本 - 为所有数据库表创建演示数据

使用方式:
  python seed_data.py          # 增量插入(已存在的数据跳过)
  python seed_data.py --reset  # 清空后重新播种

公司名使用"公司A/B/C", 产品名使用"产品A/B/C", 人名使用"张**/李**"等脱敏风格。
"""
import sys
import os
import hashlib
import logging
from datetime import datetime, timedelta

# Suppress bcrypt version warning from passlib
logging.getLogger("passlib.handlers.bcrypt").setLevel(logging.ERROR)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy.orm import Session
from passlib.context import CryptContext

from app.database import SessionLocal, engine, Base
from app.models.user import User, RoleEnum
from app.models.notebook import Notebook, NotebookMember, MemberRole
from app.models.competitor import (
    Drug, ClinicalTrial, Milestone, RegulatoryInfo,
    DrugPhase, TrialStatus, MilestoneEventType, Region, Agency, RegulatoryActionType,
)
from app.models.monitoring import (
    Study, Subject, Visit, LabTest, AdverseEvent, EfficacyEndpoint,
    MedicalHistory, ConcomitantMedication, StudyAesiTerm, MonitorQuery,
    StudyPhase, StudyDesign, BlindStatus, StudyStatus,
    SubjectStatus, VisitStatus, AEGrade, AECSFlag, AERelationship, EndpointType,
)
from app.models.ctms import Site, SiteStatus
from app.models.literature import Literature, LiteratureAnnotation
from app.models.document import Document, SourceType
from app.models.annotation import Annotation
from app.models.wiki import WikiPage
from app.models.handover import HandoverPackage, HandoverStatus
from app.models.writing import (
    Protocol, CSR, TFLDocument, DocumentVersion,
    DocumentStatus, TFLType, DocumentType, ReviewStatus,
)
from app.models.chat import ChatSession, ChatMessage, MessageRole
from app.models.audit import AuditLog
from app.models.memory import WorkingMemory, WorkspaceMemory, LongTermMemory, MemoryExtraction
from app.models.pharmacovigilance import (
    ICSRCase, ICSREvent, DrugExposure, SafetySignal, SignalAssessment,
    PeriodicSafetyReport, SafetySubmission, MedDRATerm,
    ICSRStatus, ICSRSeriousness, ICSROutcome, CausalityAssessment, Expectedness,
    SignalStatus, ReportType,
    SubmissionStatus as SafetySubStatus,
)
from app.models.regulatory import (
    RegulatorySubmission, RegulatoryQuestion, eCTDModule, SubmissionTimeline,
    SubmissionType as RegSubmissionType,
    SubmissionStatus as RegSubmissionStatus,
    AuthorityType, QuestionStatus as RegQuestionStatus,
)
from app.services.reporting_clock import compute_reporting_clock
from app.models.plm import Product
from app.models.rdms import RDProject
from app.models.regulatory_files import RegCoreFile
from app.models.triage import (
    TriageRun, TriageIssue, TriageMeetingRecord,
    TriageScopeItem, TriageEvidence, TriageTask, TriageHistory,
    TriageGateCheck, TriageMeetingIssue, TriageMeetingAction,
    TriageMeetingReviseTodo, TriageReport, TriageIssueFile,
)
from app.models.ai_check import AiCheckRecord
from app.elasticsearch_client import es_client

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

BASE_DATE = datetime(2025, 6, 15, 10, 0, 0)


def _date(days_offset: int = 0) -> datetime:
    return BASE_DATE + timedelta(days=days_offset)


def _content_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _unique_hash(identifier: str) -> str:
    return hashlib.sha256(identifier.encode()).hexdigest()


# ===================== 1. 基础数据 =====================

def seed_users(db: Session) -> dict:
    users = {}
    user_defs = [
        ("admin", "admin@example.com", "系统管理员", RoleEnum.admin, "admin123"),
        ("monitor01", "monitor@example.com", "医学监查员", RoleEnum.medical_monitor, "password123"),
        ("writer01", "writer@example.com", "医学写作者", RoleEnum.writer, "password123"),
        ("reviewer01", "reviewer@example.com", "审评员", RoleEnum.reviewer, "password123"),
    ]
    for username, email, display_name, role, password in user_defs:
        existing = db.query(User).filter(User.username == username).first()
        if existing:
            users[username] = existing
            continue
        u = User(
            username=username, email=email, password_hash=pwd_context.hash(password),
            role=role, display_name=display_name, is_active=True,
            is_blind_authorized=role in (RoleEnum.admin, RoleEnum.medical_monitor),
        )
        db.add(u)
        db.flush()
        users[username] = u
    print(f"  [Users] 创建/跳过 {len(users)} 个用户")
    return users


def seed_notebooks(db: Session) -> dict:
    notebooks = {}
    nb_defs = [
        {
            "name": "研究A-PAS-003",
            "description": "产品A治疗中重度斑块状银屑病的III期、随机、双盲、安慰剂对照研究",
            "disease_area": "银屑病",
        },
        {
            "name": "研究B-NSC-002",
            "description": "产品B联合化疗治疗晚期非小细胞肺癌的II期、多中心、开放标签研究",
            "disease_area": "非小细胞肺癌",
        },
        {
            "name": "研究C-DIA-001",
            "description": "产品C治疗2型糖尿病的I期首次人体研究、随机、双盲、安慰剂对照、剂量递增",
            "disease_area": "糖尿病",
        },
    ]
    for defn in nb_defs:
        existing = db.query(Notebook).filter(Notebook.name == defn["name"]).first()
        if existing:
            notebooks[defn["name"]] = existing
            continue
        nb = Notebook(name=defn["name"], description=defn["description"],
                      disease_area=defn["disease_area"], created_by=1)
        db.add(nb)
        db.flush()
        notebooks[defn["name"]] = nb

    for nb in notebooks.values():
        for uid in [1, 2, 3, 4]:
            existing = db.query(NotebookMember).filter(
                NotebookMember.notebook_id == nb.id, NotebookMember.user_id == uid).first()
            if existing:
                continue
            role = MemberRole.owner if uid == 1 else MemberRole.member
            db.add(NotebookMember(notebook_id=nb.id, user_id=uid, role=role))

    print(f"  [Notebooks] 创建/跳过 {len(notebooks)} 个笔记本")
    return notebooks


# ===================== 2. 竞品模块 =====================

def seed_competitor_data(db: Session) -> dict:
    result = {"drugs": {}, "trials": [], "milestones": [], "regulatory": []}

    drug_defs = [
        {
            "name": "产品A", "name_en": "DrugA-X", "target": "IL-23",
            "manufacturer": "公司A", "phase": DrugPhase.III,
            "indications": ["银屑病", "克罗恩病"],
            "approval_dates": {"cn": None, "us": None, "eu": None, "jp": None},
            "description": "公司A开发的IL-23抑制剂, 用于治疗中重度斑块状银屑病和克罗恩病",
        },
        {
            "name": "产品B", "name_en": "DrugB-Y", "target": "PD-L1",
            "manufacturer": "公司B", "phase": DrugPhase.II,
            "indications": ["非小细胞肺癌", "黑色素瘤"],
            "approval_dates": {"cn": None, "us": None, "eu": None, "jp": None},
            "description": "公司B开发的PD-L1免疫检查点抑制剂, 用于多种实体瘤治疗",
        },
        {
            "name": "产品C", "name_en": "DrugC-Z", "target": "GLP-1R",
            "manufacturer": "公司C", "phase": DrugPhase.I,
            "indications": ["2型糖尿病", "肥胖症"],
            "approval_dates": {"cn": None, "us": None, "eu": None, "jp": None},
            "description": "公司C开发的长效GLP-1受体激动剂, 每周一次皮下注射",
        },
    ]

    for dd in drug_defs:
        existing = db.query(Drug).filter(Drug.name == dd["name"]).first()
        if existing:
            result["drugs"][dd["name"]] = existing
            continue
        drug = Drug(
            name=dd["name"], name_en=dd["name_en"], target=dd["target"],
            manufacturer=dd["manufacturer"], phase=dd["phase"],
            indications=dd["indications"], approval_dates=dd["approval_dates"],
            description=dd["description"],
        )
        db.add(drug)
        db.flush()
        result["drugs"][dd["name"]] = drug

    # 临床试验
    trial_defs = [
        {"drug": "产品A", "nct": "NCT05001001", "title": "产品A治疗中重度斑块状银屑病的III期研究",
         "phase": DrugPhase.III, "enrollment": 540, "status": TrialStatus.active,
         "design": {"randomized": True, "blinded": True, "placebo_controlled": True},
         "start": _date(-180), "end": _date(365)},
        {"drug": "产品A", "nct": "NCT05001002", "title": "产品A维持治疗银屑病复发预防的开放标签延伸研究",
         "phase": DrugPhase.III, "enrollment": 300, "status": TrialStatus.recruiting,
         "design": {"randomized": False, "blinded": False, "placebo_controlled": False},
         "start": _date(-30), "end": _date(500)},
        {"drug": "产品B", "nct": "NCT05002001", "title": "产品B联合卡铂/培美曲塞治疗晚期NSCLC的II期研究",
         "phase": DrugPhase.II, "enrollment": 180, "status": TrialStatus.active,
         "design": {"randomized": True, "blinded": False, "placebo_controlled": False},
         "start": _date(-200), "end": _date(300)},
        {"drug": "产品B", "nct": "NCT05002002", "title": "产品B单药治疗PD-L1高表达NSCLC的II期研究",
         "phase": DrugPhase.II, "enrollment": 120, "status": TrialStatus.recruiting,
         "design": {"randomized": True, "blinded": False, "placebo_controlled": True},
         "start": _date(-60), "end": _date(400)},
        {"drug": "产品C", "nct": "NCT05003001", "title": "产品C在2型糖尿病患者中的I期剂量递增研究",
         "phase": DrugPhase.I, "enrollment": 48, "status": TrialStatus.active,
         "design": {"randomized": True, "blinded": True, "placebo_controlled": True},
         "start": _date(-90), "end": _date(180)},
    ]
    for td in trial_defs:
        drug = result["drugs"][td["drug"]]
        existing = db.query(ClinicalTrial).filter(ClinicalTrial.nct_number == td["nct"]).first()
        if existing:
            result["trials"].append(existing)
            continue
        trial = ClinicalTrial(
            drug_id=drug.id, nct_number=td["nct"], title=td["title"],
            phase=td["phase"], design=td["design"],
            enrollment_count=td["enrollment"], status=td["status"],
            start_date=td["start"], completion_date=td["end"],
            results_available=False,
        )
        db.add(trial)
        db.flush()
        result["trials"].append(trial)

    # 里程碑
    milestone_defs = [
        {"drug": "产品A", "event": MilestoneEventType.ind, "date": _date(-400), "region": Region.cn, "desc": "产品A在中国获得IND批准"},
        {"drug": "产品A", "event": MilestoneEventType.phase_start, "date": _date(-200), "region": Region.cn, "desc": "III期临床启动"},
        {"drug": "产品A", "event": MilestoneEventType.phase_start, "date": _date(-180), "region": Region.us, "desc": "美国III期临床启动"},
        {"drug": "产品A", "event": MilestoneEventType.completion, "date": _date(100), "region": Region.cn, "desc": "预计III期主要终点达成"},
        {"drug": "产品B", "event": MilestoneEventType.ind, "date": _date(-500), "region": Region.us, "desc": "产品B在美国获得IND批准"},
        {"drug": "产品B", "event": MilestoneEventType.phase_start, "date": _date(-200), "region": Region.cn, "desc": "II期临床启动"},
        {"drug": "产品B", "event": MilestoneEventType.completion, "date": _date(200), "region": Region.cn, "desc": "预计II期顶线数据读出"},
        {"drug": "产品C", "event": MilestoneEventType.ind, "date": _date(-120), "region": Region.cn, "desc": "产品C获得IND批准"},
        {"drug": "产品C", "event": MilestoneEventType.phase_start, "date": _date(-90), "region": Region.cn, "desc": "I期首次人体研究启动"},
    ]
    for md in milestone_defs:
        drug = result["drugs"][md["drug"]]
        existing = db.query(Milestone).filter(
            Milestone.drug_id == drug.id, Milestone.event_type == md["event"],
            Milestone.event_date == md["date"]).first()
        if existing:
            result["milestones"].append(existing)
            continue
        ms = Milestone(drug_id=drug.id, event_type=md["event"], event_date=md["date"],
                       description=md["desc"], region=md["region"])
        db.add(ms)
        db.flush()
        result["milestones"].append(ms)

    # 监管信息
    reg_defs = [
        {"drug": "产品A", "agency": Agency.cde, "action": RegulatoryActionType.acceptance, "date": _date(-380), "desc": "CDE受理产品A IND申请"},
        {"drug": "产品A", "agency": Agency.fda, "action": RegulatoryActionType.acceptance, "date": _date(-350), "desc": "FDA授予产品A快速通道资格"},
        {"drug": "产品B", "agency": Agency.fda, "action": RegulatoryActionType.acceptance, "date": _date(-480), "desc": "FDA受理产品B IND申请"},
        {"drug": "产品B", "agency": Agency.cde, "action": RegulatoryActionType.acceptance, "date": _date(-250), "desc": "CDE批准产品B临床方案"},
        {"drug": "产品C", "agency": Agency.cde, "action": RegulatoryActionType.acceptance, "date": _date(-130), "desc": "CDE受理产品C IND申请"},
        {"drug": "产品C", "agency": Agency.cde, "action": RegulatoryActionType.approval, "date": _date(-120), "desc": "CDE批准产品C临床试验"},
    ]
    for rd in reg_defs:
        drug = result["drugs"][rd["drug"]]
        existing = db.query(RegulatoryInfo).filter(
            RegulatoryInfo.drug_id == drug.id, RegulatoryInfo.agency == rd["agency"],
            RegulatoryInfo.action_date == rd["date"]).first()
        if existing:
            result["regulatory"].append(existing)
            continue
        ri = RegulatoryInfo(drug_id=drug.id, agency=rd["agency"], action_type=rd["action"],
                            action_date=rd["date"], description=rd["desc"])
        db.add(ri)
        db.flush()
        result["regulatory"].append(ri)

    print(f"  [Competitor] 药物 {len(result['drugs'])}, 试验 {len(result['trials'])}, 里程碑 {len(result['milestones'])}, 监管 {len(result['regulatory'])}")
    return result


# ===================== 3. 研究模块 =====================

def seed_monitoring_data(db: Session) -> dict:
    result = {"studies": {}, "subjects": [], "visits": [], "lab_tests": [], "aes": [], "endpoints": []}

    study_defs = [
        {"name": "研究A-PAS-003", "disease_area": "银屑病", "protocol_id": "PAS-003-2025",
         "phase": StudyPhase.III, "design": StudyDesign.randomized,
         "blind_status": BlindStatus.blinded, "status": StudyStatus.active},
        {"name": "研究B-NSC-002", "disease_area": "非小细胞肺癌", "protocol_id": "NSC-002-2025",
         "phase": StudyPhase.II, "design": StudyDesign.open_label,
         "blind_status": BlindStatus.unblinded, "status": StudyStatus.active},
        {"name": "研究C-DIA-001", "disease_area": "糖尿病", "protocol_id": "DIA-001-2025",
         "phase": StudyPhase.I, "design": StudyDesign.blinded,
         "blind_status": BlindStatus.blinded, "status": StudyStatus.active},
    ]
    for sd in study_defs:
        existing = db.query(Study).filter(Study.protocol_id == sd["protocol_id"]).first()
        if existing:
            result["studies"][sd["name"]] = existing
            continue
        study = Study(
            name=sd["name"], disease_area=sd["disease_area"], protocol_id=sd["protocol_id"],
            phase=sd["phase"], design=sd["design"], blind_status=sd["blind_status"],
            status=sd["status"], edc_source="EDC系统A", created_by=1,
        )
        db.add(study)
        db.flush()
        result["studies"][sd["name"]] = study

    # 受试者
    subject_defs = [
        {"study": "研究A-PAS-003", "number": "001-001", "arm": "产品A 300mg Q4W", "age": 42, "gender": "M", "status": SubjectStatus.completed, "enroll_days": -150},
        {"study": "研究A-PAS-003", "number": "001-002", "arm": "产品A 300mg Q4W", "age": 35, "gender": "F", "status": SubjectStatus.completed, "enroll_days": -148},
        {"study": "研究A-PAS-003", "number": "001-003", "arm": "安慰剂", "age": 51, "gender": "M", "status": SubjectStatus.completed, "enroll_days": -145},
        {"study": "研究A-PAS-003", "number": "001-004", "arm": "产品A 300mg Q4W", "age": 29, "gender": "F", "status": SubjectStatus.enrolled, "enroll_days": -60},
        {"study": "研究A-PAS-003", "number": "001-005", "arm": "安慰剂", "age": 47, "gender": "M", "status": SubjectStatus.enrolled, "enroll_days": -55},
        {"study": "研究A-PAS-003", "number": "001-006", "arm": "产品A 300mg Q4W", "age": 38, "gender": "F", "status": SubjectStatus.withdrawn, "enroll_days": -120},
        {"study": "研究A-PAS-003", "number": "001-007", "arm": "产品A 300mg Q4W", "age": 55, "gender": "M", "status": SubjectStatus.enrolled, "enroll_days": -30},
        {"study": "研究A-PAS-003", "number": "001-008", "arm": "安慰剂", "age": 44, "gender": "F", "status": SubjectStatus.enrolled, "enroll_days": -25},
        {"study": "研究A-PAS-003", "number": "001-009", "arm": "产品A 300mg Q4W", "age": 41, "gender": "M", "status": SubjectStatus.enrolled, "enroll_days": -90},
        {"study": "研究A-PAS-003", "number": "001-010", "arm": "产品A 300mg Q4W", "age": 33, "gender": "F", "status": SubjectStatus.enrolled, "enroll_days": -88},
        {"study": "研究A-PAS-003", "number": "001-011", "arm": "产品A 300mg Q4W", "age": 46, "gender": "M", "status": SubjectStatus.enrolled, "enroll_days": -70},
        {"study": "研究A-PAS-003", "number": "001-012", "arm": "安慰剂", "age": 39, "gender": "F", "status": SubjectStatus.enrolled, "enroll_days": -68},
        {"study": "研究A-PAS-003", "number": "001-013", "arm": "产品A 300mg Q4W", "age": 58, "gender": "M", "status": SubjectStatus.enrolled, "enroll_days": -50},
        {"study": "研究A-PAS-003", "number": "001-014", "arm": "产品A 300mg Q4W", "age": 27, "gender": "F", "status": SubjectStatus.enrolled, "enroll_days": -48},
        {"study": "研究A-PAS-003", "number": "001-015", "arm": "安慰剂", "age": 50, "gender": "M", "status": SubjectStatus.enrolled, "enroll_days": -22},
        {"study": "研究A-PAS-003", "number": "001-016", "arm": "产品A 300mg Q4W", "age": 36, "gender": "F", "status": SubjectStatus.enrolled, "enroll_days": -18},
        {"study": "研究B-NSC-002", "number": "002-001", "arm": "产品B+化疗", "age": 62, "gender": "M", "status": SubjectStatus.completed, "enroll_days": -180},
        {"study": "研究B-NSC-002", "number": "002-002", "arm": "产品B+化疗", "age": 58, "gender": "F", "status": SubjectStatus.enrolled, "enroll_days": -120},
        {"study": "研究B-NSC-002", "number": "002-003", "arm": "产品B+化疗", "age": 71, "gender": "M", "status": SubjectStatus.withdrawn, "enroll_days": -100},
        {"study": "研究B-NSC-002", "number": "002-004", "arm": "产品B+化疗", "age": 53, "gender": "F", "status": SubjectStatus.enrolled, "enroll_days": -80},
        {"study": "研究B-NSC-002", "number": "002-005", "arm": "产品B+化疗", "age": 65, "gender": "M", "status": SubjectStatus.enrolled, "enroll_days": -40},
        {"study": "研究B-NSC-002", "number": "002-006", "arm": "产品B+化疗", "age": 49, "gender": "F", "status": SubjectStatus.enrolled, "enroll_days": -20},
        {"study": "研究C-DIA-001", "number": "003-001", "arm": "产品C 1mg", "age": 45, "gender": "M", "status": SubjectStatus.completed, "enroll_days": -80},
        {"study": "研究C-DIA-001", "number": "003-002", "arm": "产品C 3mg", "age": 52, "gender": "F", "status": SubjectStatus.completed, "enroll_days": -75},
        {"study": "研究C-DIA-001", "number": "003-003", "arm": "产品C 5mg", "age": 38, "gender": "M", "status": SubjectStatus.enrolled, "enroll_days": -40},
        {"study": "研究C-DIA-001", "number": "003-004", "arm": "安慰剂", "age": 60, "gender": "F", "status": SubjectStatus.enrolled, "enroll_days": -35},
        {"study": "研究C-DIA-001", "number": "003-005", "arm": "产品C 10mg", "age": 47, "gender": "M", "status": SubjectStatus.enrolled, "enroll_days": -10},
    ]
    for sdef in subject_defs:
        study = result["studies"][sdef["study"]]
        existing = db.query(Subject).filter(
            Subject.study_id == study.id, Subject.subject_number == sdef["number"]).first()
        if existing:
            result["subjects"].append(existing)
            continue
        enroll = _date(sdef["enroll_days"])
        subj = Subject(
            study_id=study.id, subject_number=sdef["number"], arm_group=sdef["arm"],
            age=sdef["age"], gender=sdef["gender"], status=sdef["status"],
            enrollment_date=enroll, first_visit_date=enroll + timedelta(days=7),
            last_visit_date=_date(sdef["enroll_days"] + 90) if sdef["status"] == SubjectStatus.completed else None,
        )
        db.add(subj)
        db.flush()
        result["subjects"].append(subj)

    # 访视
    visit_names = [("筛选期", 1), ("基线", 2), ("第4周", 3), ("第8周", 4), ("第12周", 5), ("第16周", 6), ("第24周", 7), ("随访", 8)]
    for subj in result["subjects"]:
        visit_count = 5 if subj.status == SubjectStatus.completed else (3 if subj.status == SubjectStatus.withdrawn else 4)
        for i in range(min(visit_count, len(visit_names))):
            vname, vnum = visit_names[i]
            existing = db.query(Visit).filter(
                Visit.subject_id == subj.id, Visit.visit_number == vnum).first()
            if existing:
                result["visits"].append(existing)
                continue
            days_off = (subj.enrollment_date - BASE_DATE).days if subj.enrollment_date else -180
            planned = _date(days_off + 7 * i)
            actual = planned + timedelta(days=(1 if i < 3 else 0))
            status = VisitStatus.completed if i < visit_count - 1 else VisitStatus.planned
            visit = Visit(
                subject_id=subj.id, visit_name=vname, visit_number=vnum,
                planned_date=planned, actual_date=actual if status == VisitStatus.completed else None,
                status=status, days_from_planned=1 if status == VisitStatus.completed else None,
            )
            db.add(visit)
            db.flush()
            result["visits"].append(visit)

    for visit in result["visits"]:
        subj = db.query(Subject).filter(Subject.id == visit.subject_id).first()
        if (
            subj
            and str(subj.subject_number).endswith("-001")
            and visit.visit_name == "第4周"
            and visit.planned_date
        ):
            visit.days_from_planned = 12
            visit.actual_date = visit.planned_date + timedelta(days=12)
            visit.status = VisitStatus.window_violation

    # 化验
    lab_test_defs = [
        ("ALT", "ALT", "U/L", 0, 40), ("AST", "AST", "U/L", 0, 40),
        ("白细胞", "WBC", "10^9/L", 4.0, 10.0), ("血红蛋白", "HGB", "g/L", 120, 175),
        ("血小板", "PLT", "10^9/L", 100, 300), ("肌酐", "Cr", "umol/L", 44, 133),
    ]
    for subj in result["subjects"]:
        subj_visits = [v for v in result["visits"] if v.subject_id == subj.id]
        for v in subj_visits[:3]:
            for tname, tcode, tunit, tlow, thigh in lab_test_defs:
                existing = db.query(LabTest).filter(
                    LabTest.subject_id == subj.id, LabTest.visit_id == v.id,
                    LabTest.test_code == tcode).first()
                if existing:
                    continue
                import random
                random.seed(hash(subj.subject_number + tcode) % 10000)
                mid = (tlow + thigh) / 2
                spread = (thigh - tlow) * 0.6
                val = round(mid + random.uniform(-spread, spread), 1)
                abnormal = "H" if val > thigh else ("L" if val < tlow else "N")
                grade = AEGrade.grade_1 if (val > thigh * 1.5 or val < tlow * 0.7) else None
                cs = AECSFlag.cs if abnormal != "N" else AECSFlag.ncs
                if subj.subject_number == "001-007" and tcode == "ALT":
                    val = 180.0
                    abnormal = "H"
                    grade = AEGrade.grade_2
                    cs = AECSFlag.cs
                lab = LabTest(
                    subject_id=subj.id, visit_id=v.id, test_name=tname, test_code=tcode,
                    value=val, unit=tunit, reference_low=tlow, reference_high=thigh,
                    grade=grade, abnormal_flag=abnormal, cs_flag=cs,
                )
                db.add(lab)
                db.flush()
                result["lab_tests"].append(lab)

    # 不良事件
    ae_defs = [
        ("研究A-PAS-003", "001-001", "头痛", "神经系统疾病", "头痛", AEGrade.grade_1, False, False, AERelationship.possible, "继续用药", "恢复", -140),
        ("研究A-PAS-003", "001-002", "上呼吸道感染", "感染及侵染类疾病", "上呼吸道感染", AEGrade.grade_2, False, False, AERelationship.unlikely, "对症治疗", "恢复", -130),
        ("研究A-PAS-003", "001-004", "ALT升高", "肝胆系统疾病", "ALT升高", AEGrade.grade_2, False, False, AERelationship.possible, "暂停用药后恢复", "恢复中", -45),
        ("研究A-PAS-003", "001-005", "注射部位红斑", "各类皮肤及皮下组织疾病", "注射部位红斑", AEGrade.grade_1, False, False, AERelationship.probable, "无需处理", "恢复", -40),
        ("研究A-PAS-003", "001-009", "头痛", "神经系统疾病", "头痛", AEGrade.grade_1, False, False, AERelationship.possible, "继续用药", "恢复", -80),
        ("研究A-PAS-003", "001-010", "头痛", "神经系统疾病", "头痛", AEGrade.grade_2, False, False, AERelationship.possible, "对症治疗", "恢复", -75),
        ("研究A-PAS-003", "001-011", "头痛", "神经系统疾病", "头痛", AEGrade.grade_1, False, False, AERelationship.probable, "继续用药", "恢复中", -55),
        ("研究A-PAS-003", "001-013", "ALT升高", "肝胆系统疾病", "ALT升高", AEGrade.grade_2, False, False, AERelationship.possible, "密切监测", "未恢复", -55),
        ("研究A-PAS-003", "001-013", "ALT升高加重", "肝胆系统疾病", "ALT升高", AEGrade.grade_3, True, False, AERelationship.possible, "暂停用药", "恢复中", -40),
        ("研究A-PAS-003", "001-014", "ALT升高", "肝胆系统疾病", "ALT升高", AEGrade.grade_2, False, False, AERelationship.possible, "密切监测", "恢复中", -35),
        ("研究B-NSC-002", "002-001", "中性粒细胞减少症", "各类血细胞及血小板疾病", "中性粒细胞减少症", AEGrade.grade_3, True, False, AERelationship.probable, "剂量调整后恢复", "恢复中", -160),
        ("研究B-NSC-002", "002-002", "皮疹", "各类皮肤及皮下组织疾病", "免疫相关性皮疹", AEGrade.grade_2, False, True, AERelationship.possible, "糖皮质激素治疗", "恢复中", -100),
        ("研究B-NSC-002", "002-004", "乏力", "全身性疾病及给药部位各种反应", "乏力", AEGrade.grade_2, False, False, AERelationship.possible, "支持治疗", "未恢复", -60),
        ("研究B-NSC-002", "002-005", "腹泻", "胃肠道疾病", "腹泻", AEGrade.grade_1, False, False, AERelationship.unlikely, "对症治疗", "恢复", -25),
        ("研究C-DIA-001", "003-001", "恶心", "胃肠道疾病", "恶心", AEGrade.grade_1, False, False, AERelationship.probable, "无需处理", "恢复", -70),
        ("研究C-DIA-001", "003-002", "食欲下降", "各类代谢及营养类疾病", "食欲减退", AEGrade.grade_1, False, False, AERelationship.probable, "无需处理", "恢复", -60),
    ]
    subj_map = {(s.study_id, s.subject_number): s for s in result["subjects"]}
    for ad in ae_defs:
        study = result["studies"][ad[0]]
        key = (study.id, ad[1])
        subj = subj_map.get(key)
        if not subj:
            continue
        existing = db.query(AdverseEvent).filter(
            AdverseEvent.subject_id == subj.id, AdverseEvent.ae_name == ad[2]).first()
        if existing:
            result["aes"].append(existing)
            continue
        onset = _date(ad[-1])
        ae = AdverseEvent(
            subject_id=subj.id, ae_name=ad[2], meddra_soc=ad[3], meddra_pt=ad[4],
            onset_date=onset, end_date=onset + timedelta(days=5),
            severity_grade=ad[5], is_sae=ad[6], is_aesi=ad[7],
            relationship=ad[8], action_taken=ad[9], outcome=ad[10],
        )
        db.add(ae)
        db.flush()
        result["aes"].append(ae)

    # 疗效终点：按访视写入，供个例/群体趋势图使用
    pasi_subjects = [s for s in result["subjects"] if s.subject_number.startswith("001-")]
    for subj in pasi_subjects:
        visits = sorted(
            [v for v in result["visits"] if v.subject_id == subj.id and v.status == VisitStatus.completed],
            key=lambda v: v.visit_number or 0,
        )
        placebo = "安慰剂" in (subj.arm_group or "")
        base_pasi = 18.0 if placebo else 22.0
        base_dlqi = 12.0 if placebo else 14.0
        for v in visits:
            step = max(0, (v.visit_number or 2) - 2)
            if placebo:
                pasi = round(base_pasi - 0.4 * step + (0.3 if v.visit_number == 4 else 0), 1)
                dlqi = round(base_dlqi - 0.2 * step, 1)
            else:
                pasi = round(base_pasi * (0.82 ** step), 1)
                dlqi = round(base_dlqi * (0.85 ** step), 1)
            if subj.subject_number == "001-008":
                pasi = round(base_pasi + 1.5 * step, 1)
            for name, etype, unit, val in (
                ("PASI评分", EndpointType.primary, "分", pasi),
                ("DLQI评分", EndpointType.secondary, "分", dlqi),
            ):
                existing = db.query(EfficacyEndpoint).filter(
                    EfficacyEndpoint.subject_id == subj.id,
                    EfficacyEndpoint.endpoint_name == name,
                    EfficacyEndpoint.visit_id == v.id,
                ).first()
                if existing:
                    if subj.subject_number == "001-008" and name == "PASI评分":
                        existing.value = val
                    continue
                db.add(EfficacyEndpoint(
                    subject_id=subj.id, visit_id=v.id,
                    endpoint_name=name, endpoint_type=etype,
                    value=val, unit=unit,
                ))
                result["endpoints"].append(True)

    ep_defs = [
        ("研究B-NSC-002", "002-001", "ORR", EndpointType.primary, "%", 45.0),
        ("研究B-NSC-002", "002-001", "PFS", EndpointType.primary, "月", 8.5),
        ("研究B-NSC-002", "002-002", "ORR", EndpointType.primary, "%", 52.0),
        ("研究B-NSC-002", "002-002", "PFS", EndpointType.primary, "月", 9.2),
        ("研究C-DIA-001", "003-001", "HbA1c变化", EndpointType.primary, "%", -1.2),
        ("研究C-DIA-001", "003-001", "空腹血糖变化", EndpointType.secondary, "mmol/L", -2.5),
        ("研究C-DIA-001", "003-002", "HbA1c变化", EndpointType.primary, "%", -1.8),
    ]
    for ed in ep_defs:
        study = result["studies"][ed[0]]
        key = (study.id, ed[1])
        subj = subj_map.get(key)
        if not subj:
            continue
        visits = [v for v in result["visits"] if v.subject_id == subj.id and v.status == VisitStatus.completed]
        visit = visits[-1] if visits else None
        existing = db.query(EfficacyEndpoint).filter(
            EfficacyEndpoint.subject_id == subj.id,
            EfficacyEndpoint.endpoint_name == ed[2],
        ).first()
        if existing:
            continue
        ep = EfficacyEndpoint(
            subject_id=subj.id, visit_id=visit.id if visit else None,
            endpoint_name=ed[2], endpoint_type=ed[3],
            value=ed[5], unit=ed[4],
        )
        db.add(ep)
        db.flush()
        result["endpoints"].append(ep)

    for lab in db.query(LabTest).join(Subject).filter(Subject.subject_number == "001-007", LabTest.test_code == "ALT").all():
        lab.value = 180.0
        lab.abnormal_flag = "H"
        lab.grade = AEGrade.grade_2
        lab.cs_flag = AECSFlag.cs

    # 将无访视的旧疗效点挂到基线访视，避免趋势图落在「未关联访视」
    for ep in db.query(EfficacyEndpoint).filter(EfficacyEndpoint.visit_id.is_(None)).all():
        baseline = db.query(Visit).filter(
            Visit.subject_id == ep.subject_id, Visit.visit_name.contains("基线")
        ).first()
        if baseline:
            ep.visit_id = baseline.id

    site_catalog = {
        "研究A-PAS-003": [
            ("01", "中心01-华东医院", "上海"),
            ("02", "中心02-华北医院", "北京"),
        ],
        "研究B-NSC-002": [
            ("01", "中心01-华南肿瘤中心", "广州"),
            ("02", "中心02-华西医院", "成都"),
        ],
        "研究C-DIA-001": [
            ("01", "中心01-内分泌专科", "杭州"),
            ("02", "中心02-代谢病医院", "南京"),
        ],
    }
    sites_by_study: dict[int, dict[str, Site]] = {}
    for study_name, defs in site_catalog.items():
        study = result["studies"].get(study_name)
        if not study:
            continue
        sites_by_study[study.id] = {}
        for number, name, city in defs:
            site = db.query(Site).filter(Site.study_id == study.id, Site.site_number == number).first()
            if not site:
                site = Site(
                    study_id=study.id,
                    site_number=number,
                    site_name=name,
                    institution=name,
                    city=city,
                    country="中国",
                    status=SiteStatus.active,
                    enrollment_target=20,
                    created_by=1,
                )
                db.add(site)
                db.flush()
            sites_by_study[study.id][number] = site

    def _assign_site_number(subject_number: str) -> str:
        try:
            seq = int(str(subject_number).split("-")[-1])
        except ValueError:
            return "01"
        if str(subject_number).startswith("001-"):
            return "01" if seq <= 8 else "02"
        if str(subject_number).startswith("002-"):
            return "01" if seq <= 3 else "02"
        return "01" if seq <= 2 else "02"

    mh_by_tail = {
        1: ("condition", "高血压"),
        2: ("condition", "2型糖尿病"),
        3: ("allergy", "青霉素过敏"),
        4: ("condition", "高脂血症"),
        5: ("surgery", "阑尾切除术"),
        6: ("condition", "银屑病病史"),
        7: ("condition", "脂肪肝"),
    }
    for subj in result["subjects"]:
        site_map = sites_by_study.get(subj.study_id) or {}
        wanted = _assign_site_number(subj.subject_number)
        site = site_map.get(wanted)
        if site and subj.site_id != site.id:
            subj.site_id = site.id

        try:
            seq = int(str(subj.subject_number).split("-")[-1])
        except ValueError:
            seq = 0
        cat, cond = mh_by_tail.get(seq, ("condition", "慢性病史"))
        if not db.query(MedicalHistory).filter(
            MedicalHistory.subject_id == subj.id, MedicalHistory.condition_name == cond
        ).first():
            db.add(MedicalHistory(
                subject_id=subj.id, category=cat, condition_name=cond, ongoing=True,
            ))

        cm_name = "Methotrexate" if subj.subject_number == "001-006" else "叶酸"
        cm_dose = "15mg qw" if cm_name == "Methotrexate" else "5mg"
        cm_ind = "银屑病" if cm_name == "Methotrexate" else "补充"
        if not db.query(ConcomitantMedication).filter(
            ConcomitantMedication.subject_id == subj.id,
            ConcomitantMedication.drug_name == cm_name,
        ).first():
            db.add(ConcomitantMedication(
                subject_id=subj.id,
                drug_name=cm_name,
                dose=cm_dose,
                frequency="qw" if cm_name == "Methotrexate" else "qd",
                indication=cm_ind,
                start_date=subj.enrollment_date,
            ))

    study_a = result["studies"].get("研究A-PAS-003")
    study_b = result["studies"].get("研究B-NSC-002")
    if study_a:
        for t in db.query(StudyAesiTerm).filter(StudyAesiTerm.study_id == study_a.id).all():
            if t.name == "肝酶升高" and "肝," in (t.keywords or ""):
                t.keywords = "ALT升高,AST升高,转氨酶"
        if not db.query(StudyAesiTerm).filter(StudyAesiTerm.study_id == study_a.id).first():
            db.add(StudyAesiTerm(study_id=study_a.id, name="肝酶升高", keywords="ALT升高,AST升高,转氨酶", meddra_soc="肝胆系统疾病"))
            db.add(StudyAesiTerm(study_id=study_a.id, name="头痛", keywords="头痛,Headache", meddra_soc="神经系统疾病"))
    if study_b and not db.query(StudyAesiTerm).filter(StudyAesiTerm.study_id == study_b.id).first():
        db.add(StudyAesiTerm(study_id=study_b.id, name="免疫相关性皮疹", keywords="皮疹,免疫相关", meddra_soc="各类皮肤及皮下组织疾病"))

    subj_013 = next((s for s in result["subjects"] if s.subject_number == "001-013"), None)
    if subj_013:
        parent = db.query(AdverseEvent).filter(
            AdverseEvent.subject_id == subj_013.id, AdverseEvent.ae_name == "ALT升高", AdverseEvent.is_sae == False
        ).first()
        child = db.query(AdverseEvent).filter(
            AdverseEvent.subject_id == subj_013.id, AdverseEvent.is_sae == True
        ).first()
        if child and not parent:
            onset = (child.onset_date or datetime.now()) - timedelta(days=15)
            parent = AdverseEvent(
                subject_id=subj_013.id, ae_name="ALT升高", meddra_soc="肝胆系统疾病", meddra_pt="ALT升高",
                onset_date=onset, end_date=None, severity_grade=AEGrade.grade_2, is_sae=False, is_aesi=True,
                relationship=AERelationship.possible, action_taken="密切监测", outcome="未恢复",
            )
            db.add(parent)
            db.flush()
            result["aes"].append(parent)
        if parent and child and not child.parent_ae_id:
            child.parent_ae_id = parent.id
            child.meddra_pt = child.meddra_pt or "ALT升高"

    from app.services.aesi_service import rematch_study
    for st in result["studies"].values():
        rematch_study(db, st.id)

    print(f"  [Monitoring] 研究 {len(result['studies'])}, 受试者 {len(result['subjects'])}, 访视 {len(result['visits'])}, 化验 {len(result['lab_tests'])}, AE {len(result['aes'])}, 疗效 {len(result['endpoints'])}")
    return result


def seed_monitor_queries(db: Session, studies: dict, users: dict):
    """演示：禁用 CM 已开 Query；一条实验室漏报已驳回。"""
    from app.services.monitor_queue import build_monitor_queue
    from app.services.query_service import create_from_signal

    study = studies.get("研究A-PAS-003")
    admin = users.get("admin")
    if not study or not admin:
        return
    queue = build_monitor_queue(db, study.id)
    cm = next((i for i in queue.get("items") or [] if i.get("rule_code") == "prohibited_cm"), None)
    if cm:
        try:
            create_from_signal(db, study.id, {**cm, "signal_ref": cm["id"]}, admin.id, dismiss=False, reason=None)
        except ValueError:
            pass
    lab = next((i for i in queue.get("items") or [] if i.get("rule_code") == "lab_cs_no_ae"), None)
    if lab:
        try:
            create_from_signal(
                db, study.id, {**lab, "signal_ref": lab["id"]}, admin.id,
                dismiss=True, reason="复查化验单为溶血干扰，研究者已标 NCS，不补 AE",
            )
        except ValueError:
            pass
    print("  [Query] 待办已开 Query / 驳回演示")


# ===================== 4. 文献、文档、Wiki、交接、写作、聊天、审计 =====================

def seed_literature(db: Session, notebooks: dict):
    lit_defs = {
        "研究A-PAS-003": [
            {"title": "产品A治疗中重度斑块状银屑病的疗效和安全性: 一项III期随机对照试验", "authors": ["张**", "李**", "王**"], "journal": "中华皮肤科杂志", "year": 2025, "disease_area": "银屑病", "abstract": "目的: 评价产品A治疗中重度斑块状银屑病的疗效和安全性。方法: 采用随机、双盲、安慰剂对照设计..."},
            {"title": "IL-23抑制剂在银屑病治疗中的研究进展", "authors": ["刘**", "陈**"], "journal": "中国皮肤性病学杂志", "year": 2024, "disease_area": "银屑病", "abstract": "IL-23/Th17轴在银屑病发病机制中起关键作用。本文综述了IL-23抑制剂的最新临床进展..."},
            {"title": "银屑病生物治疗的目标导向管理共识", "authors": ["赵**", "孙**", "周**"], "journal": "中华皮肤科杂志", "year": 2024, "disease_area": "银屑病", "abstract": "本共识就银屑病生物治疗的目标导向管理提出建议..."},
        ],
        "研究B-NSC-002": [
            {"title": "产品B联合化疗在PD-L1阳性NSCLC中的初步疗效分析", "authors": ["吴**", "郑**"], "journal": "中华肿瘤杂志", "year": 2025, "disease_area": "非小细胞肺癌", "abstract": "目的: 探讨产品B联合标准化疗方案在晚期NSCLC患者中的疗效..."},
            {"title": "PD-L1抑制剂在非小细胞肺癌中的应用进展", "authors": ["钱**", "孙**"], "journal": "中国肺癌杂志", "year": 2024, "disease_area": "非小细胞肺癌", "abstract": "免疫检查点抑制剂改变了NSCLC的治疗格局..."},
        ],
        "研究C-DIA-001": [
            {"title": "GLP-1受体激动剂治疗2型糖尿病的剂量-效应关系研究", "authors": ["王**", "赵**"], "journal": "中华内分泌代谢杂志", "year": 2025, "disease_area": "糖尿病", "abstract": "目的: 评价不同剂量GLP-1受体激动剂在2型糖尿病患者中的降糖效果..."},
            {"title": "产品C首次人体研究方案设计和剂量递增策略", "authors": ["李**", "张**"], "journal": "中国新药杂志", "year": 2025, "disease_area": "糖尿病", "abstract": "本文介绍了产品C的I期临床试验设计方案..."},
            {"title": "GLP-1类药物的心血管安全性分析", "authors": ["陈**", "刘**"], "journal": "中华心血管病杂志", "year": 2024, "disease_area": "糖尿病", "abstract": "GLP-1类药物的心血管安全性是临床关注的重点..."},
        ],
    }
    count = 0
    for nb_name, lits in lit_defs.items():
        nb = notebooks.get(nb_name)
        if not nb:
            continue
        for ld in lits:
            existing = db.query(Literature).filter(Literature.notebook_id == nb.id, Literature.title == ld["title"]).first()
            if existing:
                count += 1
                continue
            lit = Literature(
                notebook_id=nb.id, title=ld["title"], authors=ld["authors"],
                journal=ld["journal"], publication_year=ld["year"],
                disease_area=ld["disease_area"], abstract=ld["abstract"],
                doi=f"10.xxxx/{hash(ld['title']) % 10000:04d}",
                pico={"population": ld["disease_area"], "intervention": "研究药物", "comparison": "对照", "outcome": "疗效终点"},
            )
            db.add(lit)
            db.flush()
            count += 1
            # 添加标注
            for note_text in ["关键数据点", "需要关注的不良反应", "样本量计算方法"]:
                db.add(LiteratureAnnotation(
                    literature_id=lit.id, user_id=1, page_number=1,
                    highlighted_text=ld["abstract"][:30], note=note_text, color="yellow",
                ))
    print(f"  [Literature] 创建/跳过 {count} 篇文献")


def seed_documents(db: Session, notebooks: dict):
    doc_defs = {
        "研究A-PAS-003": [
            {"filename": "PAS-003-临床方案V2.0.pdf", "category": "方案", "type": "pdf"},
            {"filename": "产品A研究者手册IB_V5.pdf", "category": "IB", "type": "pdf"},
            {"filename": "产品A竞品分析报告.docx", "category": "竞品", "type": "docx"},
        ],
        "研究B-NSC-002": [
            {"filename": "NSC-002-临床方案V1.0.pdf", "category": "方案", "type": "pdf"},
            {"filename": "产品B研究者手册IB_V3.pdf", "category": "IB", "type": "pdf"},
        ],
        "研究C-DIA-001": [
            {"filename": "DIA-001-临床方案V1.0.pdf", "category": "方案", "type": "pdf"},
            {"filename": "产品C研究者手册IB_V1.pdf", "category": "IB", "type": "pdf"},
            {"filename": "产品C药学研究概述.docx", "category": "内部", "type": "docx"},
        ],
    }
    count = 0
    for nb_name, docs in doc_defs.items():
        nb = notebooks.get(nb_name)
        if not nb:
            continue
        for dd in docs:
            existing = db.query(Document).filter(Document.notebook_id == nb.id, Document.filename == dd["filename"]).first()
            if existing:
                count += 1
                continue
            content = f"文档内容: {dd['filename']}"
            doc = Document(
                notebook_id=nb.id, filename=dd["filename"], file_type=dd["type"],
                source_type=SourceType.internal, doc_category=dd["category"],
                page_count=20, file_path=f"/uploads/{dd['filename']}",
                summary=f"{dd['filename']} 的摘要信息",
                content_hash=_content_hash(content),
                unique_identifier_hash=_unique_hash(f"{dd['category']}:{dd['filename']}:{nb.id}"),
            )
            db.add(doc)
            db.flush()
            count += 1
            for note_text in ["此段落需要更新", "与方案一致性待确认", "注意数据准确性"]:
                db.add(Annotation(document_id=doc.id, user_id=1, page_number=1,
                                  highlighted_text=content[:20], note=note_text))
    print(f"  [Documents] 创建/跳过 {count} 个文档")


def seed_wiki(db: Session, notebooks: dict):
    wiki_defs = {
        "研究A-PAS-003": [
            {"title": "IL-23/Th17轴在银屑病中的机制", "slug": "il23-th17-psoriasis", "type": "entity", "tags": ["银屑病", "IL-23", "机制"], "content": "# IL-23/Th17轴\n\nIL-23是银屑病发病机制中的关键细胞因子..."},
            {"title": "PASI评分标准概述", "slug": "pasi-scoring", "type": "topic", "tags": ["银屑病", "PASI", "评估"], "content": "# PASI评分\n\n银屑病面积和严重程度指数(PASI)是评估银屑病严重程度的标准工具..."},
            {"title": "产品A vs 竞品疗效对比", "slug": "drugA-comparison", "type": "comparison", "tags": ["产品A", "竞品", "疗效"], "content": "# 产品A与竞品对比\n\n在III期研究中, 产品A的PASI75应答率为78.5%..."},
        ],
        "研究B-NSC-002": [
            {"title": "PD-L1抑制剂在NSCLC中的作用机制", "slug": "pdl1-nsclc", "type": "entity", "tags": ["NSCLC", "PD-L1", "机制"], "content": "# PD-L1在NSCLC中的作用\n\nPD-L1通过与T细胞上的PD-1结合抑制免疫应答..."},
            {"title": "产品B联合化疗方案概述", "slug": "drugB-chemo", "type": "topic", "tags": ["产品B", "化疗", "联合方案"], "content": "# 产品B联合化疗\n\n产品B联合卡铂/培美曲塞是治疗非鳞NSCLC的标准方案..."},
        ],
        "研究C-DIA-001": [
            {"title": "GLP-1受体激动剂作用机制", "slug": "glp1-mechanism", "type": "entity", "tags": ["GLP-1", "机制", "糖尿病"], "content": "# GLP-1受体激动剂\n\nGLP-1通过多种机制降低血糖..."},
        ],
    }
    count = 0
    for nb_name, wikis in wiki_defs.items():
        nb = notebooks.get(nb_name)
        if not nb:
            continue
        for wd in wikis:
            existing = db.query(WikiPage).filter(WikiPage.notebook_id == nb.id, WikiPage.slug == wd["slug"]).first()
            if existing:
                count += 1
                continue
            wp = WikiPage(
                notebook_id=nb.id, title=wd["title"], slug=wd["slug"],
                content=wd["content"], page_type=wd["type"], tags=wd["tags"],
                source_document_ids=[],
            )
            db.add(wp)
            db.flush()
            count += 1
    print(f"  [Wiki] 创建/跳过 {count} 个页面")


def seed_handover(db: Session, notebooks: dict):
    count = 0
    for nb_name, nb in notebooks.items():
        existing = db.query(HandoverPackage).filter(HandoverPackage.notebook_id == nb.id).first()
        if existing:
            count += 1
            continue
        hp = HandoverPackage(
            notebook_id=nb.id, title=f"{nb_name} 项目交接包",
            status=HandoverStatus.exported,
            summary=f"{nb_name}的关键信息摘要: 研究设计、入组进度、主要数据趋势等",
            risk_level="medium",
            risk_assessment={"level": "medium", "factors": ["入组速度低于预期", "部分中心数据质量需关注"]},
            onboarding_path={"sections": ["项目背景", "方案设计", "当前进展", "注意事项"]},
            created_by=1,
        )
        db.add(hp)
        db.flush()
        count += 1
    print(f"  [Handover] 创建/跳过 {count} 个交接包")


def seed_writing(db: Session, notebooks: dict):
    count = 0
    for nb_name, nb in notebooks.items():
        # Protocol
        for v in [1, 2]:
            existing = db.query(Protocol).filter(Protocol.notebook_id == nb.id, Protocol.version == v).first()
            if existing:
                count += 1
                continue
            proto = Protocol(
                notebook_id=nb.id, title=f"{nb_name} 临床方案 V{v}",
                synopsis=f"这是一项关于{nb_name}的研究方案",
                status=DocumentStatus.review if v == 2 else DocumentStatus.final,
                version=v,
            )
            db.add(proto)
            db.flush()
            count += 1

        # CSR
        existing_csr = db.query(CSR).filter(CSR.notebook_id == nb.id).first()
        if existing_csr:
            count += 1
        else:
            csr = CSR(
                notebook_id=nb.id, title=f"{nb_name} 临床研究报告",
                status=DocumentStatus.draft, version=1,
            )
            db.add(csr)
            db.flush()
            count += 1

        # TFL Documents
        tfl_defs = [
            ("Table 14.1", TFLType.table), ("Table 14.2", TFLType.table),
            ("Figure 14.1", TFLType.figure), ("Listing 16.1", TFLType.listing),
        ]
        for tfl_num, tfl_type in tfl_defs:
            existing = db.query(TFLDocument).filter(TFLDocument.notebook_id == nb.id, TFLDocument.tfl_number == tfl_num).first()
            if existing:
                count += 1
                continue
            tfl = TFLDocument(
                notebook_id=nb.id, tfl_number=tfl_num, tfl_type=tfl_type,
                file_path=f"/uploads/tfl/{tfl_num}.xlsx",
                parsed_json={"headers": [], "data": []},
            )
            db.add(tfl)
            db.flush()
            count += 1

        # Document Versions
        for dtype in [DocumentType.protocol, DocumentType.m25, DocumentType.m273, DocumentType.m274]:
            for ver in [1]:
                existing = db.query(DocumentVersion).filter(
                    DocumentVersion.document_type == dtype, DocumentVersion.document_id == nb.id,
                    DocumentVersion.version_number == ver).first()
                if existing:
                    count += 1
                    continue
                dv = DocumentVersion(
                    document_type=dtype, document_id=nb.id, version_number=ver,
                    content=f"{dtype.value} V{ver} 的内容",
                    review_status=ReviewStatus.pending if ver == 1 else ReviewStatus.approved,
                )
                db.add(dv)
                db.flush()
                count += 1
    print(f"  [Writing] 创建/跳过 {count} 条记录")


def seed_chat(db: Session, notebooks: dict):
    chat_defs = {
        "研究A-PAS-003": [
            {"title": "关于PAS-003研究方案讨论", "messages": [
                {"role": MessageRole.user, "content": "PAS-003研究的主要终点是什么?"},
                {"role": MessageRole.assistant, "content": "PAS-003研究的主要终点是第16周达到PASI75应答的受试者比例。"},
                {"role": MessageRole.user, "content": "入排标准中的关键条件有哪些?"},
                {"role": MessageRole.assistant, "content": "关键入组条件包括: 年龄18-65岁, PASI评分≥12, BSA≥10%, 对传统治疗应答不佳..."},
            ]},
        ],
        "研究B-NSC-002": [
            {"title": "NSC-002安全性数据查询", "messages": [
                {"role": MessageRole.user, "content": "目前NSC-002研究中SAE发生率是多少?"},
                {"role": MessageRole.assistant, "content": "截至最近数据截止日, NSC-002研究中SAE发生率为18.5%(12/65), 主要为3级中性粒细胞减少症。"},
                {"role": MessageRole.user, "content": "产品B相关的irAE有哪些?"},
                {"role": MessageRole.assistant, "content": "产品B相关的免疫相关不良事件主要包括: 皮疹(8.2%), 甲状腺功能异常(5.1%), 肝炎(1.5%)..."},
            ]},
        ],
        "研究C-DIA-001": [
            {"title": "DIA-001剂量递增讨论", "messages": [
                {"role": MessageRole.user, "content": "产品C当前递增到哪个剂量组了?"},
                {"role": MessageRole.assistant, "content": "产品C目前已完成5mg剂量组的队列给药, 正在评估安全性数据, 准备进入10mg剂量组。"},
            ]},
        ],
    }
    count = 0
    for nb_name, chats in chat_defs.items():
        nb = notebooks.get(nb_name)
        if not nb:
            continue
        for cd in chats:
            existing = db.query(ChatSession).filter(ChatSession.notebook_id == nb.id, ChatSession.title == cd["title"]).first()
            if existing:
                count += 1
                continue
            session = ChatSession(
                notebook_id=nb.id, user_id=1, title=cd["title"],
            )
            db.add(session)
            db.flush()
            count += 1
            for i, md in enumerate(cd["messages"]):
                db.add(ChatMessage(
                    session_id=session.id, role=md["role"], content=md["content"],
                    sources=[], created_at=_date(-10 + i),
                ))
    print(f"  [Chat] 创建/跳过 {count} 个会话")


def seed_es_demo_data(notebooks: dict):
    """向 Elasticsearch 插入演示文档块数据"""
    if not es_client.ping():
        print("  [ES] 连接失败，跳过")
        return

    # 确保索引存在
    es_client.ensure_index()

    chunks = [
        # 研究A: 方案文档
        {"notebook_id": notebooks["研究A-PAS-003"].id, "document_id": 1, "filename": "PAS-003-临床方案V2.0.pdf",
         "doc_category": "方案", "chunk_index": 0, "page_number": 1,
         "section_title": "1. 研究概述",
         "content": "本研究为一项多中心、随机、双盲、安慰剂对照的III期临床试验，旨在评估产品A治疗中重度斑块状银屑病患者的有效性和安全性。研究计划入组540例患者，按1:1随机分配至产品A组和安慰剂组。"},
        {"notebook_id": notebooks["研究A-PAS-003"].id, "document_id": 1, "filename": "PAS-003-临床方案V2.0.pdf",
         "doc_category": "方案", "chunk_index": 1, "page_number": 23,
         "section_title": "5.1 入选标准",
         "content": "入选标准：(1) 年龄18~65岁；(2) 确诊为中重度斑块状银屑病，基线PASI评分≥12分；(3) 体表面积(BSA)受累≥10%；(4) PGA评分≥3分(中重度)。"},
        {"notebook_id": notebooks["研究A-PAS-003"].id, "document_id": 1, "filename": "PAS-003-临床方案V2.0.pdf",
         "doc_category": "方案", "chunk_index": 2, "page_number": 25,
         "section_title": "5.2 排除标准",
         "content": "排除标准：(1) 筛选前12周内使用过任何生物制剂；(2) 既往对IL-23通路抑制剂过敏；(3) 活动性结核或其他严重感染；(4) 妊娠期或哺乳期女性。"},
        # 研究A: IB
        {"notebook_id": notebooks["研究A-PAS-003"].id, "document_id": 2, "filename": "产品A研究者手册IB_V5.pdf",
         "doc_category": "IB", "chunk_index": 0, "page_number": 1,
         "section_title": "摘要",
         "content": "产品A是一款靶向IL-23p19亚基的单克隆抗体。I/II期数据显示，产品A12周时PASI 90应答率为78.5%，显著优于安慰剂组(6.2%)。"},
        {"notebook_id": notebooks["研究A-PAS-003"].id, "document_id": 2, "filename": "产品A研究者手册IB_V5.pdf",
         "doc_category": "IB", "chunk_index": 1, "page_number": 45,
         "section_title": "安全性汇总",
         "content": "安全性(I/II期合并数据,n=200): TEAE发生率65.3%，最常见的TEAE为注射部位反应(9%)、上呼吸道感染(7%)和头痛(5%)。严重TEAE发生率2.1%，均为非药物相关。"},
        # 研究B: 方案
        {"notebook_id": notebooks["研究B-NSC-002"].id, "document_id": 3, "filename": "NSC-002-临床方案V1.0.pdf",
         "doc_category": "方案", "chunk_index": 0, "page_number": 1,
         "section_title": "1. 研究概述",
         "content": "本研究为产品B联合卡铂/培美曲塞治疗晚期非小细胞肺癌(NSCLC)的II期、多中心、开放标签研究。主要终点为ORR。"},
        {"notebook_id": notebooks["研究B-NSC-002"].id, "document_id": 3, "filename": "NSC-002-临床方案V1.0.pdf",
         "doc_category": "方案", "chunk_index": 1, "page_number": 15,
         "section_title": "入选标准",
         "content": "入选标准：(1) 年龄18-75岁；(2) 经组织学/细胞学确诊的IIIB/IV期非鳞NSCLC；(3) PD-L1 TPS≥50%；(4) 至少有一个可测量病灶(RECIST v1.1)。"},
        # 研究C: 方案
        {"notebook_id": notebooks["研究C-DIA-001"].id, "document_id": 4, "filename": "DIA-001-临床方案V1.0.pdf",
         "doc_category": "方案", "chunk_index": 0, "page_number": 1,
         "section_title": "1. 研究概述",
         "content": "本研究为产品C在2型糖尿病患者中的I期首次人体研究，随机、双盲、安慰剂对照、剂量递增设计(SAD+MAD)。"},
        # Meta分析
        {"notebook_id": notebooks["研究A-PAS-003"].id, "document_id": 1, "filename": "IL-23抑制剂在银屑病治疗中的研究进展",
         "doc_category": "文献", "chunk_index": 0, "page_number": 1,
         "section_title": "摘要",
         "content": "IL-23/Th17轴在银屑病发病机制中起关键作用。本文综述了IL-23抑制剂的最新临床进展，包括产品A、古塞奇尤单抗和瑞莎珠单抗的III期数据。"},
        # JAK抑制剂
        {"notebook_id": notebooks["研究A-PAS-003"].id, "document_id": 1, "filename": "银屑病生物治疗的目标导向管理共识",
         "doc_category": "内部", "chunk_index": 0, "page_number": 1,
         "section_title": "共识摘要",
         "content": "本共识就银屑病生物治疗的目标导向管理提出建议，强调治疗12-16周时应评估PASI应答，未达标者应调整方案。"},
    ]

    # 不写入随机向量：未配置 Embedding 时跳过，避免知识库假装语义检索可用
    from app.services.embedding_service import embedding_service
    if not embedding_service.is_configured():
        print("  [ES] 未配置 Embedding，跳过演示向量写入")
        return

    es_client.index_chunks_bulk(chunks)
    print(f"  [ES] 索引 {len(chunks)} 个文档块")


def seed_audit_logs(db: Session, notebooks: dict):
    existing_count = db.query(AuditLog).count()
    if existing_count > 0:
        print(f"  [Audit] 跳过 {existing_count} 条已有记录")
        return

    actions = [
        ("创建笔记本", "create", "notebook"),
        ("上传文档", "upload", "document"),
        ("标注文档", "create", "annotation"),
        ("生成方案", "generate", "protocol"),
        ("编辑Wiki", "update", "wiki"),
        ("导出交接包", "export", "handover"),
        ("修改方案", "update", "protocol"),
        ("删除标注", "delete", "annotation"),
        ("查看文献", "read", "literature"),
        ("下载文档", "download", "document"),
        ("创建竞品档案", "create", "competitor"),
        ("编辑手记", "update", "literature"),
        ("上传TFL", "upload", "tfl"),
        ("生成CSR", "generate", "csr"),
        ("审评文档", "review", "document"),
        ("修改Wiki", "update", "wiki"),
        ("查看审计日志", "read", "audit"),
        ("导出Word", "export", "writing"),
        ("创建聊天", "create", "chat"),
        ("删除文件", "delete", "document"),
    ]
    nb_list = list(notebooks.values())
    for i, (action_text, action, rtype) in enumerate(actions):
        nb = nb_list[i % len(nb_list)]
        log = AuditLog(
            user_id=(i % 4) + 1, notebook_id=nb.id,
            action=action, resource_type=rtype,
            resource_id=i + 1, detail={"action": action_text},
            ip_address=f"10.0.{i % 3}.{100 + i}",
            created_at=_date(-30 + i * 2),
        )
        db.add(log)
    print(f"  [Audit] 创建 {len(actions)} 条审计记录")


def seed_pv_data(db: Session, studies: dict, users: dict):
    """药物警戒演示：ICSR 时钟、暴露、信号、定期报告。"""
    now = datetime.now()
    admin_id = users["admin"].id
    study_a = studies.get("研究A-PAS-003")
    study_b = studies.get("研究B-NSC-002")
    study_c = studies.get("研究C-DIA-001")
    if not study_a:
        print("  [PV] 跳过：研究数据不存在")
        return

    subjects_a = db.query(Subject).filter(Subject.study_id == study_a.id).all()
    for subj in subjects_a:
        drug = "产品A" if (subj.arm_group or "").startswith("产品A") else "安慰剂对照品"
        existing = db.query(DrugExposure).filter(
            DrugExposure.subject_id == subj.id, DrugExposure.drug_name == drug).first()
        if existing:
            continue
        db.add(DrugExposure(
            study_id=study_a.id, subject_id=subj.id, drug_name=drug,
            drug_role="investigational" if drug == "产品A" else "comparator",
            dose="300mg Q4W" if drug == "产品A" else None,
            route="皮下注射", start_date=subj.enrollment_date, created_by=admin_id,
            dose_changed=subj.subject_number == "001-004",
            change_reason="肝酶升高后减量" if subj.subject_number == "001-004" else None,
        ))

    for subj in subjects_a:
        if subj.subject_number != "001-004":
            continue
        for ex in db.query(DrugExposure).filter(DrugExposure.subject_id == subj.id).all():
            ex.dose_changed = True
            if not ex.change_reason:
                ex.change_reason = "肝酶升高后减量"

    if study_b:
        for subj in db.query(Subject).filter(Subject.study_id == study_b.id).all():
            if db.query(DrugExposure).filter(DrugExposure.subject_id == subj.id).first():
                continue
            db.add(DrugExposure(
                study_id=study_b.id, subject_id=subj.id, drug_name="产品B",
                drug_role="investigational", dose="联合化疗", route="静脉滴注",
                start_date=subj.enrollment_date, created_by=admin_id,
            ))
        mismatch = db.query(Subject).filter(Subject.study_id == study_b.id, Subject.subject_number == "002-003").first()
        if mismatch:
            for ex in db.query(DrugExposure).filter(DrugExposure.subject_id == mismatch.id).all():
                ex.drug_name = "仅化疗"
                ex.drug_role = "comparator"

    meddra_rows = [
        ("27.0", "10019211", "头痛", "10019211", "头痛", "10019231", "头痛", "10019231", "头痛", "10029205", "神经系统疾病"),
        ("27.0", "10001551", "ALT升高", "10001551", "丙氨酸氨基转移酶升高", "10019663", "肝酶升高", "10019805", "肝胆检查", "10019805", "各类检查"),
        ("27.0", "10028813", "中性粒细胞减少症", "10028813", "中性粒细胞减少症", "10018932", "白细胞减少", "10005329", "血液系统检查", "10005329", "各类血液和淋巴系统疾病"),
        ("27.0", "10037868", "皮疹", "10037868", "皮疹", "10040785", "皮疹和荨麻疹", "10040790", "表皮和真皮疾病", "10040785", "皮肤及皮下组织类疾病"),
    ]
    for row in meddra_rows:
        if db.query(MedDRATerm).filter(MedDRATerm.pt_code == row[3], MedDRATerm.meddra_version == row[0]).first():
            continue
        db.add(MedDRATerm(
            meddra_version=row[0], llt_code=row[1], llt_name=row[2],
            pt_code=row[3], pt_name=row[4], hlt_code=row[5], hlt_name=row[6],
            hlgt_code=row[7], hlgt_name=row[8], soc_code=row[9], soc_name=row[10],
        ))

    icsr_defs = [
        {
            "case_number": "CN-PAS-2026-001", "study": study_a, "serious": True, "susar": True,
            "criteria": ["hospitalization"], "age": "41", "gender": "M",
            "received_days": 12, "drug": "产品A", "indication": "斑块状银屑病",
            "causality": CausalityAssessment.possible, "expected": Expectedness.unexpected,
            "outcome": ICSROutcome.recovering, "status": ICSRStatus.processing,
            "event": "头痛", "pt": "头痛", "soc": "神经系统疾病", "narrative": "受试者001-009用药后反复头痛，需住院观察。",
        },
        {
            "case_number": "CN-PAS-2026-002", "study": study_a, "serious": True, "susar": True,
            "criteria": ["life_threatening"], "age": "58", "gender": "M",
            "received_days": 9, "drug": "产品A", "indication": "斑块状银屑病",
            "causality": CausalityAssessment.possible, "expected": Expectedness.unexpected,
            "outcome": ICSROutcome.recovering, "status": ICSRStatus.medical_review,
            "event": "ALT升高", "pt": "丙氨酸氨基转移酶升高", "soc": "各类检查",
            "narrative": "受试者001-013出现3级ALT升高，已暂停试验用药。",
        },
        {
            "case_number": "CN-PAS-2026-003", "study": study_a, "serious": True, "susar": False,
            "criteria": ["hospitalization"], "age": "27", "gender": "F",
            "received_days": 4, "drug": "产品A", "indication": "斑块状银屑病",
            "causality": CausalityAssessment.possible, "expected": Expectedness.unexpected,
            "outcome": ICSROutcome.recovering, "status": ICSRStatus.processing,
            "event": "ALT升高", "pt": "丙氨酸氨基转移酶升高", "soc": "各类检查",
            "narrative": "受试者001-014 ALT升高伴乏力，已收治观察。",
        },
        {
            "case_number": "CN-PAS-2026-004", "study": study_a, "serious": False, "susar": False,
            "criteria": [], "age": "33", "gender": "F",
            "received_days": 20, "drug": "产品A", "indication": "斑块状银屑病",
            "causality": CausalityAssessment.possible, "expected": Expectedness.expected,
            "outcome": ICSROutcome.recovered, "status": ICSRStatus.closed,
            "event": "头痛", "pt": "头痛", "soc": "神经系统疾病", "narrative": "轻度头痛，对症处理后恢复。",
        },
        {
            "case_number": "CN-PAS-2026-005", "study": study_a, "serious": False, "susar": False,
            "criteria": [], "age": "46", "gender": "M",
            "received_days": 18, "drug": "产品A", "indication": "斑块状银屑病",
            "causality": CausalityAssessment.probable, "expected": Expectedness.expected,
            "outcome": ICSROutcome.recovered, "status": ICSRStatus.closed,
            "event": "头痛", "pt": "头痛", "soc": "神经系统疾病", "narrative": "注射后当天头痛，次日缓解。",
        },
        {
            "case_number": "CN-NSC-2026-001", "study": study_b, "serious": True, "susar": True,
            "criteria": ["hospitalization"], "age": "62", "gender": "M",
            "received_days": 6, "drug": "产品B", "indication": "非小细胞肺癌",
            "causality": CausalityAssessment.probable, "expected": Expectedness.unexpected,
            "outcome": ICSROutcome.recovering, "status": ICSRStatus.quality_review,
            "event": "中性粒细胞减少症", "pt": "中性粒细胞减少症", "soc": "各类血液和淋巴系统疾病",
            "narrative": "3级中性粒细胞减少，已调整化疗剂量。",
        },
        {
            "case_number": "CN-NSC-2026-002", "study": study_b, "serious": False, "susar": False,
            "criteria": [], "age": "58", "gender": "F",
            "received_days": 15, "drug": "产品B", "indication": "非小细胞肺癌",
            "causality": CausalityAssessment.possible, "expected": Expectedness.expected,
            "outcome": ICSROutcome.recovering, "status": ICSRStatus.approved,
            "event": "皮疹", "pt": "皮疹", "soc": "皮肤及皮下组织类疾病", "narrative": "免疫相关皮疹，激素治疗后好转。",
        },
        {
            "case_number": "CN-DIA-2026-001", "study": study_c, "serious": False, "susar": False,
            "criteria": [], "age": "45", "gender": "M",
            "received_days": 8, "drug": "产品C", "indication": "2型糖尿病",
            "causality": CausalityAssessment.probable, "expected": Expectedness.expected,
            "outcome": ICSROutcome.recovered, "status": ICSRStatus.new,
            "event": "恶心", "pt": "恶心", "soc": "胃肠系统疾病", "narrative": "首次给药后恶心，未停药。",
        },
    ]

    created_icsr = 0
    for d in icsr_defs:
        if not d["study"]:
            continue
        if db.query(ICSRCase).filter(ICSRCase.case_number == d["case_number"]).first():
            continue
        received = now - timedelta(days=d["received_days"])
        clock = compute_reporting_clock(
            seriousness="serious" if d["serious"] else "non_serious",
            is_susar=d["susar"],
            seriousness_criteria=d["criteria"],
            expectedness=d["expected"].value,
            causality=d["causality"].value,
            outcome=d["outcome"].value,
            report_received_date=received,
            now=now,
        )
        case = ICSRCase(
            study_id=d["study"].id,
            safety_report_id=d["case_number"],
            case_number=d["case_number"],
            seriousness=ICSRSeriousness.serious if d["serious"] else ICSRSeriousness.non_serious,
            is_susar=d["susar"],
            seriousness_criteria=d["criteria"] or None,
            patient_initials="张**",
            patient_age=d["age"],
            patient_age_unit="岁",
            patient_gender=d["gender"],
            report_received_date=received,
            event_onset_date=received - timedelta(days=2),
            reporter_type="healthcare_professional",
            reporter_country="中国",
            drug_name=d["drug"],
            drug_indication=d["indication"],
            dosage="见方案",
            route="皮下注射" if d["drug"] == "产品A" else "静脉",
            causality=d["causality"],
            expectedness=d["expected"],
            outcome=d["outcome"],
            status=d["status"],
            narrative=d["narrative"],
            clock_type=clock["clock_type"],
            clock_day0=clock["day0"],
            regulatory_deadline=clock["regulatory_deadline"],
            clock_status=clock["clock_status"],
            created_by=admin_id,
        )
        db.add(case)
        db.flush()
        db.add(ICSREvent(
            case_id=case.id, event_term=d["event"],
            meddra_pt=d["pt"], meddra_soc=d["soc"],
            event_onset_date=received - timedelta(days=2),
            severity="severe" if d["serious"] else "mild",
            causality=d["causality"], expectedness=d["expected"],
            outcome=d["outcome"], coding_status="coded", coded_by=admin_id,
        ))
        if clock["clock_type"] != "none":
            db.add(SafetySubmission(
                case_id=case.id,
                submission_type="icsr_7day" if clock["clock_type"] == "7day" else "icsr_15day",
                authority="CDE",
                format="e2b_r2",
                status=SafetySubStatus.pending if clock["clock_status"] in ("overdue", "due_soon") else SafetySubStatus.draft,
                regulatory_deadline=clock["regulatory_deadline"],
                created_by=admin_id,
            ))
        created_icsr += 1

    signals = [
        ("SIG-2026-001", "产品A-头痛", "头痛", "神经系统疾病", "产品A", study_a, 3.2, 2.1, 0.85, SignalStatus.under_review, "high",
         "临床试验自发报告中头痛聚集，PRR 达到 Evans 阈值，医学监查建议纳入 AESI 观察。"),
        ("SIG-2026-002", "产品A-肝酶升高", "丙氨酸氨基转移酶升高", "各类检查", "产品A", study_a, 4.1, 2.8, 1.1, SignalStatus.detected, "critical",
         "两例住院级 ALT 升高，其中一例危及生命时钟。建议召开安全委员会。"),
        ("SIG-2026-003", "产品B-中性粒细胞减少", "中性粒细胞减少症", "各类血液和淋巴系统疾病", "产品B", study_b, 2.6, 1.9, 0.4, SignalStatus.validated, "medium",
         "与化疗联用背景下的已知风险，已写入研究者手册修订草案。"),
    ]
    created_sig = 0
    for s in signals:
        if not s[5]:
            continue
        if db.query(SafetySignal).filter(SafetySignal.signal_number == s[0]).first():
            continue
        sig = SafetySignal(
            signal_number=s[0], signal_name=s[1], meddra_pt=s[2], meddra_soc=s[3],
            drug_name=s[4], source="clinical_trial", study_id=s[5].id,
            prr=s[6], ror=s[7], bcpnn_ic=s[8], status=s[9], priority=s[10],
            description=s[11], created_by=admin_id,
        )
        db.add(sig)
        db.flush()
        db.add(SignalAssessment(
            signal_id=sig.id, assessment_type="initial",
            conclusion=s[11], recommendation="继续监测并更新 RSI",
            assessed_by=admin_id, assessed_at=now,
        ))
        created_sig += 1

    if study_a and not db.query(PeriodicSafetyReport).filter(PeriodicSafetyReport.report_number == "DSUR-PAS-003-2026").first():
        db.add(PeriodicSafetyReport(
            study_id=study_a.id, report_type=ReportType.dsur,
            report_number="DSUR-PAS-003-2026",
            title="产品A 银屑病 III 期试验年度安全性报告",
            data_lock_start=now - timedelta(days=365),
            data_lock_end=now,
            case_narratives_summary="报告期内严重非预期病例集中于肝酶与头痛。",
            created_by=admin_id,
        ))

    db.flush()
    print(f"  [PV] ICSR +{created_icsr}, 信号 +{created_sig}")


def seed_regulatory_data(db: Session, studies: dict, users: dict):
    """法规申报演示：多机构、多状态、发补问题与 eCTD 模块完成度。"""
    admin_id = users["admin"].id
    study_a = studies.get("研究A-PAS-003")
    study_b = studies.get("研究B-NSC-002")
    study_c = studies.get("研究C-DIA-001")

    submissions = [
        {
            "no": "CDE-IND-PAS-003", "title": "产品A 中重度斑块状银屑病 III 期临床试验申请",
            "type": RegSubmissionType.ind, "auth": AuthorityType.nmpa_cde,
            "status": RegSubmissionStatus.under_review, "study": study_a,
            "planned": _date(20), "actual": _date(-40), "lead": "李**",
            "seq": "0001", "summary": "已获伦理批件，CDE 技术审评中，待回复药学发补。",
        },
        {
            "no": "FDA-IND-PAS-003", "title": "产品A 银屑病 Pre-IND / IND 美国申报包",
            "type": RegSubmissionType.ind, "auth": AuthorityType.us_fda,
            "status": RegSubmissionStatus.preparing, "study": study_a,
            "planned": _date(60), "actual": None, "lead": "王**",
            "seq": "0000", "summary": "模块 2/5 在编，计划三季度前完成 eCTD 编译。",
        },
        {
            "no": "CDE-IND-NSC-002", "title": "产品B 晚期 NSCLC II 期临床试验申请",
            "type": RegSubmissionType.ind, "auth": AuthorityType.nmpa_cde,
            "status": RegSubmissionStatus.information_request, "study": study_b,
            "planned": _date(-10), "actual": _date(-90), "lead": "李**",
            "seq": "0002", "summary": "收到临床与安全性发补，回复截止日期临近。",
        },
        {
            "no": "EMA-CTA-NSC-002", "title": "产品B 欧盟临床试验申请（CTA）",
            "type": RegSubmissionType.ind, "auth": AuthorityType.ema,
            "status": RegSubmissionStatus.submitted, "study": study_b,
            "planned": _date(-5), "actual": _date(-8), "lead": "赵**",
            "seq": "0001", "summary": "已通过 CTIS 提交，等待 Rapporteur 提问。",
        },
        {
            "no": "CDE-IND-DIA-001", "title": "产品C 2 型糖尿病 I 期首次人体试验申请",
            "type": RegSubmissionType.ind, "auth": AuthorityType.nmpa_cde,
            "status": RegSubmissionStatus.approved, "study": study_c,
            "planned": _date(-100), "actual": _date(-120), "lead": "张**",
            "seq": "0001", "summary": "已批准开展剂量递增，附带肝脏监测条件。",
        },
        {
            "no": "CDE-NDA-PAS-PRE", "title": "产品A 银屑病上市申请资料预审（NDA 预汇编）",
            "type": RegSubmissionType.nda, "auth": AuthorityType.nmpa_cde,
            "status": RegSubmissionStatus.preparing, "study": study_a,
            "planned": _date(180), "actual": None, "lead": "李**",
            "seq": None, "summary": "III 期尚未揭盲，CMC 和临床概述并行准备。",
        },
    ]
    created = []
    for s in submissions:
        existing = db.query(RegulatorySubmission).filter(
            RegulatorySubmission.submission_number == s["no"]).first()
        if existing:
            created.append(existing)
            continue
        rec = RegulatorySubmission(
            submission_number=s["no"], title=s["title"],
            submission_type=s["type"], authority=s["auth"],
            status=s["status"], study_id=s["study"].id if s["study"] else None,
            ectd_sequence=s["seq"],
            ectd_compilation_status="in_progress" if s["status"] != RegSubmissionStatus.approved else "compiled",
            planned_submission_date=s["planned"],
            actual_submission_date=s["actual"],
            approval_date=_date(-90) if s["status"] == RegSubmissionStatus.approved else None,
            regulatory_lead=s["lead"], summary=s["summary"], created_by=admin_id,
        )
        db.add(rec)
        db.flush()
        created.append(rec)
        db.add(SubmissionTimeline(
            submission_id=rec.id, milestone="资料锁定",
            planned_date=s["planned"] - timedelta(days=14) if s["planned"] else None,
            actual_date=s["actual"], is_completed=s["actual"] is not None,
            description="申报资料冻结与质量审核",
        ))

    questions = [
        ("CDE-IND-PAS-003", "CDE-Q-01", "请补充产品A 制剂处方变更对生物等效性的影响评估。", "cmc", 12, "open", "王**"),
        ("CDE-IND-PAS-003", "CDE-Q-02", "请说明 PASI 75 主要终点的缺失数据处理策略。", "clinical", 18, "responded", "刘**"),
        ("CDE-IND-NSC-002", "CDE-Q-11", "请提供免疫相关性皮疹的 AESI 管理路径及激素使用标准。", "safety", 5, "open", "陈**"),
        ("CDE-IND-NSC-002", "CDE-Q-12", "请解释入组标准中 EGFR 检测窗口与中心实验室一致性。", "clinical", 8, "open", "刘**"),
        ("FDA-IND-PAS-003", "FDA-Q-01", "请说明亚洲人群与全球药代数据支持 Q4W 给药方案的依据。", "clinical", 40, "deferred", "王**"),
        ("CDE-IND-DIA-001", "CDE-Q-21", "I 期剂量递增中肝脏监测频率是否足够？", "safety", -80, "resolved", "张**"),
    ]
    sub_map = {s.submission_number: s for s in created}
    q_count = 0
    for q in questions:
        sub = sub_map.get(q[0])
        if not sub:
            continue
        if db.query(RegulatoryQuestion).filter(RegulatoryQuestion.question_number == q[1]).first():
            continue
        deadline = datetime.now() + timedelta(days=q[4]) if q[4] > 0 else _date(q[4])
        db.add(RegulatoryQuestion(
            submission_id=sub.id, question_number=q[1], question_text=q[2],
            question_category=q[3], received_date=datetime.now() - timedelta(days=10),
            response_deadline=deadline,
            response_status=RegQuestionStatus(q[5]),
            response_text="已提交补充统计分析计划。" if q[5] in ("responded", "resolved") else None,
            assigned_to=q[6], created_by=admin_id,
        ))
        q_count += 1

    ectd_defs = [
        ("M1", "模块 1 行政与处方信息", "final", 100, "李**"),
        ("M2.5", "模块 2.5 临床概述", "under_review", 82, "刘**"),
        ("M2.7", "模块 2.7 临床总结", "draft", 64, "刘**"),
        ("M3", "模块 3 质量（CMC）", "in_progress", 55, "王**"),
        ("M4", "模块 4 非临床研究报告", "final", 90, "赵**"),
        ("M5", "模块 5 临床研究报告", "in_progress", 48, "刘**"),
    ]
    m_count = 0
    for sub in created[:3]:
        for sec, title, status, pct, author in ectd_defs:
            if db.query(eCTDModule).filter(eCTDModule.submission_id == sub.id, eCTDModule.section == sec).first():
                continue
            db.add(eCTDModule(
                submission_id=sub.id, section=sec, section_title=title,
                status=status, completeness_percent=pct, version="1.0",
                author=author, created_by=admin_id,
            ))
            m_count += 1

    db.flush()
    triage_n = seed_triage_data(db, created, admin_id)
    print(f"  [Regulatory] 申报 {len(created)}, 发补 +{q_count}, eCTD 模块 +{m_count}, 三分流运行 +{triage_n}")


def seed_triage_data(db: Session, submissions: list, admin_id: int) -> int:
    """为申报项目写入分流运行、问题、审核会、AI 检查，供三分流工作台演示。"""
    targets = list(submissions)
    created_runs = 0
    default_issues = [
        ("MEDIUM", "M2.5", "临床概述与模块 5 交叉引用不完整，建议补齐页码与版本。"),
        ("LOW", "M1", "封面行政信息与申请表机构名称需再核对。"),
    ]
    issue_bank = {
        "CDE-IND-PAS-003": [
            ("HIGH", "M3", "制剂处方变更后缺少生物等效性桥接说明，可能触发药学发补。"),
            ("MEDIUM", "M5", "PASI 75 缺失数据按完全病例分析，未预先定义敏感性分析。"),
            ("MEDIUM", "M2.5", "临床概述未引用最新研究者手册中的肝酶监测要求。"),
            ("LOW", "M1", "申请表机构名称与营业执照扫描件不一致，需替换扫描件。"),
        ],
        "CDE-IND-NSC-002": [
            ("HIGH", "M5", "免疫相关性皮疹 AESI 管理路径未写入方案附录，与发补问题对应。"),
            ("HIGH", "M2.7", "入组 EGFR 检测窗口与中心实验室 SOP 不一致。"),
            ("MEDIUM", "M4", "非临床重复给药毒性研究摘要未列出恢复期动物数。"),
        ],
        "CDE-IND-DIA-001": [
            ("MEDIUM", "M5", "I 期剂量递增的肝脏监测频率需在方案中单列访视窗口。"),
            ("LOW", "M3", "对照品来源证明即将到期，建议更新。"),
        ],
        "FDA-IND-PAS-003": [
            ("MEDIUM", "M5", "亚洲人群与全球药代桥接尚缺独立章节，与 FDA 提问对应。"),
            ("LOW", "M2.7", "Q4W 给药方案的暴露-反应图未放入临床总结。"),
        ],
        "EMA-CTA-NSC-002": [
            ("MEDIUM", "M1", "CTIS 申请表与协议版本号不一致。"),
            ("LOW", "M5", "Rapporteur 提问预案尚未关联到方案附录。"),
        ],
        "CDE-NDA-PAS-PRE": [
            ("MEDIUM", "M2.5", "III 期未揭盲，临床概述仅能写至中期分析边界。"),
            ("LOW", "M3", "CMC 模块仍为预汇编占位，稳定性数据待锁库后更新。"),
        ],
    }
    meeting_titles = {
        "CDE-IND-PAS-003": "产品A IND 药学/临床联合预审会",
        "CDE-IND-NSC-002": "产品B 发补回复策略会",
        "CDE-IND-DIA-001": "产品C 批准后条件落实会",
        "FDA-IND-PAS-003": "产品A 美国 IND 资料预审会",
        "EMA-CTA-NSC-002": "产品B 欧盟 CTA 提问预案会",
        "CDE-NDA-PAS-PRE": "产品A NDA 预汇编对齐会",
    }

    for sub in targets:
        run = db.query(TriageRun).filter(
            TriageRun.submission_id == sub.id, TriageRun.deleted == 0
        ).first()
        run_no = f"TR-{sub.submission_number}-001"[:64]
        if not run:
            run = TriageRun(
                run_no=run_no,
                submission_id=sub.id,
                project_name_snapshot=sub.title,
                directory_id=1,
                directory_name_snapshot="eCTD 申报包",
                directory_path_snapshot=f"/{sub.submission_number}/ectd",
                module_code="M5",
                scope_mode="FULL",
                version_no=1,
                change_type="INITIAL",
                status="ACTIVE",
                initiator_id=admin_id,
                initiator_name_snapshot="李**",
                initiated_at=datetime.now() - timedelta(days=3),
                issue_total=0,
                open_issue_count=0,
                high_risk_open_count=0,
            )
            db.add(run)
            db.flush()
            created_runs += 1

        defs = issue_bank.get(sub.submission_number, default_issues)
        for i, (risk, module, desc) in enumerate(defs, start=1):
            issue_no = f"ISS-{sub.id}-{module}-{i:02d}"
            if db.query(TriageIssue).filter(TriageIssue.issue_no == issue_no).first():
                continue
            status = "PENDING_CONFIRM" if i <= 2 else ("CONFIRMED" if i == 3 else "CLOSED")
            db.add(TriageIssue(
                run_id=run.id,
                submission_id=sub.id,
                directory_id=1,
                module_code=module,
                issue_no=issue_no,
                source_type="AI",
                professional_domain="REGULATORY",
                ctd_chapter=module,
                description=desc,
                risk_level=risk,
                risk_reason=desc,
                triage_type="A" if risk == "HIGH" else "B",
                status=status,
                current_handler_name="陈**" if risk == "HIGH" else "刘**",
                meeting_required=risk == "HIGH",
            ))
            run.issue_total = (run.issue_total or 0) + 1
            if status != "CLOSED":
                run.open_issue_count = (run.open_issue_count or 0) + 1
            if risk == "HIGH" and status != "CLOSED":
                run.high_risk_open_count = (run.high_risk_open_count or 0) + 1

        meeting_no = f"MTG-{sub.id}-001"
        if not db.query(TriageMeetingRecord).filter(TriageMeetingRecord.meeting_no == meeting_no).first():
            db.add(TriageMeetingRecord(
                meeting_no=meeting_no,
                submission_id=sub.id,
                meeting_type="MEETING_I",
                status="CONFIRMED" if sub.submission_number == "CDE-IND-DIA-001" else "DRAFT",
                title=meeting_titles.get(sub.submission_number, f"{sub.submission_number} 三分流审核会"),
                held_at=datetime.now() + timedelta(days=2),
                host_name="李**",
                scope_level="MODULE",
            ))

        if not db.query(AiCheckRecord).filter(
            AiCheckRecord.submission_id == sub.id, AiCheckRecord.file_name == "M2.5-临床概述.docx"
        ).first():
            db.add(AiCheckRecord(
                submission_id=sub.id,
                file_id=1000 + sub.id,
                file_name="M2.5-临床概述.docx",
                check_mode="checklist",
                check_content="对照 ICH M4E 核对临床概述完整性",
                check_status="completed",
                check_result="发现 2 处待补",
                issues="1) 肝酶监测未写入概述；2) 缺失数据策略未交叉引用 SAP。",
                created_by=admin_id,
            ))
        if not db.query(AiCheckRecord).filter(
            AiCheckRecord.submission_id == sub.id, AiCheckRecord.file_name == "M3-质量模块.pdf"
        ).first():
            db.add(AiCheckRecord(
                submission_id=sub.id,
                file_id=2000 + sub.id,
                file_name="M3-质量模块.pdf",
                check_mode="consistency",
                check_status="completed",
                check_result="与发补问题一致",
                issues="处方变更说明与稳定性报告版本号不一致。",
                created_by=admin_id,
            ))

        for issue in db.query(TriageIssue).filter(TriageIssue.run_id == run.id, TriageIssue.deleted == 0).all():
            if issue.risk_level == "HIGH":
                issue.triage_type = "A"
                issue.meeting_required = True
            elif issue.risk_level == "LOW":
                issue.triage_type = "C"
                issue.meeting_required = False
            else:
                issue.triage_type = "B"
                issue.meeting_required = False
            if not db.query(TriageEvidence).filter(TriageEvidence.issue_id == issue.id).first():
                db.add(TriageEvidence(
                    issue_id=issue.id, run_id=run.id,
                    evidence_type="DOCUMENT",
                    title=f"{issue.ctd_chapter or issue.module_code} 摘录",
                    content=issue.risk_reason,
                    created_by=admin_id,
                ))
            if not db.query(TriageIssueFile).filter(TriageIssueFile.issue_id == issue.id).first():
                db.add(TriageIssueFile(
                    issue_id=issue.id, run_id=run.id, submission_id=sub.id,
                    relation_type="PRIMARY",
                    file_name_snapshot=f"{issue.module_code}-资料.docx",
                    file_path_snapshot=f"/{sub.submission_number}/{issue.module_code}/",
                    is_primary=True,
                ))
            if issue.status in ("CONFIRMED", "CLOSED") and not db.query(TriageHistory).filter(
                TriageHistory.issue_id == issue.id, TriageHistory.action == "CONFIRM"
            ).first():
                db.add(TriageHistory(
                    issue_id=issue.id, run_id=run.id, action="CONFIRM",
                    from_status="PENDING_CONFIRM", to_status="CONFIRMED",
                    operator_id=admin_id, operator_name="陈**", reason="预审确认",
                ))
            if issue.triage_type == "B" and not db.query(TriageTask).filter(TriageTask.issue_id == issue.id).first():
                db.add(TriageTask(
                    run_id=run.id, submission_id=sub.id, directory_id=1, issue_id=issue.id,
                    task_no=f"TSK-{issue.id}",
                    task_name=f"整改：{issue.module_code}",
                    triage_type_snapshot="B",
                    professional_domain=issue.professional_domain or "REGULATORY",
                    treatment_requirement="按问题描述补齐交叉引用或方案附录，提交修订稿。",
                    deliverable_requirement="修订页 + 变更说明一页",
                    acceptance_criteria="医学/药学双人复核通过",
                    status="PENDING" if issue.status != "CLOSED" else "DONE",
                ))

        if not db.query(TriageScopeItem).filter(TriageScopeItem.run_id == run.id).first():
            for i, (name, path) in enumerate((
                ("M2.5 临床概述", f"/{sub.submission_number}/m2.5/"),
                ("M3 质量", f"/{sub.submission_number}/m3/"),
                ("M5 临床研究报告", f"/{sub.submission_number}/m5/"),
            )):
                db.add(TriageScopeItem(
                    run_id=run.id, submission_id=sub.id, item_type="FILE",
                    item_name_snapshot=name, item_path_snapshot=path, sort_order=i, included=True,
                ))
        if not db.query(TriageGateCheck).filter(TriageGateCheck.run_id == run.id).first():
            db.add(TriageGateCheck(
                run_id=run.id, gate_code="SCOPE_FROZEN", status="PASSED",
                result_json='{"files":3,"frozen":true}', checked_at=datetime.now() - timedelta(days=2),
            ))
            db.add(TriageGateCheck(
                run_id=run.id, gate_code="HIGH_RISK_MEETING", status="PENDING",
                result_json='{"open_high":%s}' % (run.high_risk_open_count or 0),
            ))

        meeting = db.query(TriageMeetingRecord).filter(TriageMeetingRecord.meeting_no == meeting_no).first()
        if meeting:
            high_issues = db.query(TriageIssue).filter(
                TriageIssue.run_id == run.id, TriageIssue.triage_type == "A", TriageIssue.deleted == 0
            ).all()
            for hi in high_issues:
                if db.query(TriageMeetingIssue).filter(
                    TriageMeetingIssue.meeting_id == meeting.id, TriageMeetingIssue.issue_id == hi.id
                ).first():
                    continue
                db.add(TriageMeetingIssue(
                    meeting_id=meeting.id, submission_id=sub.id, issue_id=hi.id,
                    primary_issue=True, issue_no_snapshot=hi.issue_no or str(hi.id),
                    risk_level_snapshot=hi.risk_level, run_id_snapshot=run.id,
                ))
            key = f"act-{meeting.id}-assign"
            if not db.query(TriageMeetingAction).filter(TriageMeetingAction.idempotency_key == key).first():
                db.add(TriageMeetingAction(
                    meeting_id=meeting.id, submission_id=sub.id,
                    action_type="ASSIGN_OWNER", status="DONE",
                    target_type="ISSUE", payload_json='{"owner":"陈**"}',
                    idempotency_key=key, executed_at=datetime.now() - timedelta(days=1),
                ))
            if not db.query(TriageMeetingReviseTodo).filter(TriageMeetingReviseTodo.meeting_id == meeting.id).first():
                db.add(TriageMeetingReviseTodo(
                    meeting_id=meeting.id, submission_id=sub.id,
                    todo_type="REVISE_MODULE", status="pending",
                    assignee_name="刘**", content="会后 5 个工作日内提交整改稿",
                ))

        if not db.query(TriageReport).filter(TriageReport.submission_id == sub.id).first():
            db.add(TriageReport(
                submission_id=sub.id, run_id=run.id, report_type="GAP",
                title=f"{sub.submission_number} 三分流缺口纪要",
                status="DRAFT",
                markdown_content="A 流需上会；B 流已派整改任务；C 流备案观察。",
                created_by=admin_id,
            ))

    db.flush()
    return created_runs


# ===================== 主函数 =====================

def reset_db(db: Session):
    """清空所有业务数据表(保留表结构)"""
    print("  清空数据库...")
    # 按依赖关系从叶子到根的删除顺序
    tables_to_clean = [
        # 最外层: 独立表和叶节点
        AuditLog,
        MemoryExtraction, LongTermMemory, WorkspaceMemory, WorkingMemory,
        # 依赖于 chat_sessions
        ChatMessage,
        # 依赖于 notebooks 的表
        ChatSession, NotebookMember,
        LiteratureAnnotation,
        Annotation,
        HandoverPackage, WikiPage,
        Document,
        Literature,
        # 依赖于 studies 的表
        MonitorQuery, StudyAesiTerm,
        EfficacyEndpoint, AdverseEvent, LabTest, Visit,
        MedicalHistory, ConcomitantMedication,
        Subject,
        ICSREvent, SafetySubmission, SignalAssessment,
        SafetySignal, PeriodicSafetyReport, DrugExposure, ICSRCase, MedDRATerm,
        eCTDModule, RegulatoryQuestion, SubmissionTimeline,
        TriageIssue, TriageMeetingRecord, TriageRun, AiCheckRecord,
        RegulatorySubmission,
        Study,
        # 依赖于 drugs 的表
        RegulatoryInfo, Milestone, ClinicalTrial, Drug,
        # 写作模块
        DocumentVersion, TFLDocument, CSR, Protocol,
        # 笔记本(最核心, 最后删)
        Notebook,
    ]
    for table in tables_to_clean:
        try:
            deleted = db.query(table).delete()
            if deleted > 0:
                print(f"    清空 {table.__tablename__}: {deleted} 条")
        except Exception as e:
            print(f"    跳过 {table.__tablename__}: {e}")
    db.flush()
    print("  数据库清空完成")


def seed_all(reset: bool = False):
    # 确保表存在（幂等操作，不会覆盖已有数据）
    from app.database import engine
    from app.database import Base as _Base
    _Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        if reset:
            reset_db(db)

        print("\n=== 开始播种演示数据 ===")
        print("\n[1/11] 基础数据")
        users = seed_users(db)
        notebooks = seed_notebooks(db)
        db.commit()

        print("\n[2/11] 竞品数据")
        seed_competitor_data(db)
        db.commit()

        print("\n[3/11] 研究数据")
        monitoring = seed_monitoring_data(db)
        db.commit()
        seed_monitor_queries(db, monitoring["studies"], users)
        db.commit()

        print("\n[4/11] 药物警戒")
        seed_pv_data(db, monitoring["studies"], users)
        db.commit()

        print("\n[5/11] 法规申报")
        seed_regulatory_data(db, monitoring["studies"], users)
        db.commit()

        print("\n[6/11] 文献数据")
        seed_literature(db, notebooks)
        db.commit()

        print("\n[7/11] 文档数据")
        seed_documents(db, notebooks)
        db.commit()

        print("\n[8/11] Wiki数据")
        seed_wiki(db, notebooks)
        db.commit()

        print("\n[9/11] 交接/写作/聊天/审计")
        seed_handover(db, notebooks)
        seed_writing(db, notebooks)
        seed_chat(db, notebooks)
        seed_audit_logs(db, notebooks)
        db.commit()

        print("\n[10/11] Elasticsearch")
        seed_es_demo_data(notebooks)

        print("\n[11/11] 完成")
        print("\n=== 播种完成 ===\n")
    except Exception as e:
        db.rollback()
        print(f"\n播种失败: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    reset = "--reset" in sys.argv
    seed_all(reset=reset)
