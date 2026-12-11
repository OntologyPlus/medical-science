"""
综合演示数据生成脚本
为疗效监测、安全性监测、实验室检查、Patient Profile、医学撰写、竞品调研生成演示数据

用法:
  cd backend
  python scripts/generate_demo_data.py
"""

import sys
import os
from datetime import datetime, timedelta
import random

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import Base, SessionLocal, engine
from app.models.monitoring import (
    Study, Subject, Visit, LabTest, AdverseEvent, EfficacyEndpoint,
    StudyPhase, StudyDesign, BlindStatus, StudyStatus, SubjectStatus,
    VisitStatus, AEGrade, AERelationship, EndpointType
)
from app.models.competitor import Drug, ClinicalTrial, Milestone, DrugPhase, TrialStatus


def generate_efficacy_demo(db):
    """生成疗效监测演示数据"""
    print("生成疗效监测演示数据...")
    
    study = db.query(Study).filter(Study.id == 1).first()
    if not study:
        study = Study(
            id=1,
            name="抗肿瘤药物III期临床试验",
            disease_area="oncology",
            protocol_id="PRO-2024-001",
            phase=StudyPhase.III,
            design=StudyDesign.randomized,
            blind_status=BlindStatus.blinded,
            status=StudyStatus.active,
        )
        db.add(study)
        db.flush()
    else:
        print("  → 研究已存在，跳过创建")
    
    existing_subjects = db.query(Subject).filter(Subject.study_id == study.id).count()
    if existing_subjects > 0:
        print("  → 受试者数据已存在，跳过创建")
        return
    
    subjects_data = [
        {"subject_number": "S001", "arm_group": "试验组", "age": 55, "gender": "M"},
        {"subject_number": "S002", "arm_group": "试验组", "age": 62, "gender": "F"},
        {"subject_number": "S003", "arm_group": "试验组", "age": 48, "gender": "M"},
        {"subject_number": "S004", "arm_group": "试验组", "age": 71, "gender": "F"},
        {"subject_number": "S005", "arm_group": "试验组", "age": 58, "gender": "M"},
        {"subject_number": "S006", "arm_group": "对照组", "age": 60, "gender": "M"},
        {"subject_number": "S007", "arm_group": "对照组", "age": 53, "gender": "F"},
        {"subject_number": "S008", "arm_group": "对照组", "age": 67, "gender": "M"},
        {"subject_number": "S009", "arm_group": "对照组", "age": 45, "gender": "F"},
        {"subject_number": "S010", "arm_group": "对照组", "age": 64, "gender": "M"},
    ]
    
    subjects = []
    for sd in subjects_data:
        subject = Subject(
            study_id=study.id,
            subject_number=sd["subject_number"],
            arm_group=sd["arm_group"],
            age=sd["age"],
            gender=sd["gender"],
            enrollment_date=datetime(2024, 1, 15) + timedelta(days=random.randint(0, 60)),
            first_visit_date=datetime(2024, 1, 20),
            last_visit_date=datetime(2024, 6, 15),
            status=SubjectStatus.enrolled,
        )
        db.add(subject)
        db.flush()
        subjects.append(subject)
    
    visits_data = [
        (0, "筛选期", datetime(2024, 1, 15)),
        (1, "基线", datetime(2024, 1, 20)),
        (2, "第4周访视", datetime(2024, 2, 17)),
        (3, "第8周访视", datetime(2024, 3, 16)),
        (4, "第12周访视", datetime(2024, 4, 13)),
        (5, "第16周访视", datetime(2024, 5, 11)),
        (6, "第20周访视", datetime(2024, 6, 8)),
        (7, "第24周访视", datetime(2024, 7, 6)),
    ]
    
    for subject in subjects:
        for vn, vname, vdate in visits_data:
            visit = Visit(
                subject_id=subject.id,
                visit_name=vname,
                visit_number=vn,
                planned_date=vdate,
                actual_date=vdate + timedelta(days=random.randint(-2, 2)),
                status=VisitStatus.completed if vn <= 6 else VisitStatus.planned,
            )
            db.add(visit)
            db.flush()
            
            if subject.arm_group == "试验组":
                if vn == 1:
                    base_value = random.uniform(4.5, 6.0)
                elif vn >= 2:
                    base_value = base_value - random.uniform(0.1, 0.3)
                else:
                    base_value = random.uniform(5.0, 6.5)
                
                efficacy = EfficacyEndpoint(
                    subject_id=subject.id,
                    visit_id=visit.id,
                    endpoint_name="primary_endpoint",
                    endpoint_type=EndpointType.primary,
                    value=round(max(1.5, base_value), 2),
                    unit="cm",
                )
                db.add(efficacy)
                
                efficacy_sec = EfficacyEndpoint(
                    subject_id=subject.id,
                    visit_id=visit.id,
                    endpoint_name="secondary_endpoint",
                    endpoint_type=EndpointType.secondary,
                    value=round(base_value * random.uniform(0.6, 0.9), 2),
                    unit="%",
                )
                db.add(efficacy_sec)
                
                if vn % 2 == 0 and vn > 1:
                    efficacy_tumor = EfficacyEndpoint(
                        subject_id=subject.id,
                        visit_id=visit.id,
                        endpoint_name="tumor_size",
                        endpoint_type=EndpointType.exploratory,
                        value=round(base_value * random.uniform(0.5, 0.85), 2),
                        unit="cm³",
                    )
                    db.add(efficacy_tumor)
            else:
                if vn == 1:
                    base_value = random.uniform(5.0, 6.5)
                elif vn >= 2:
                    base_value = base_value + random.uniform(-0.05, 0.15)
                else:
                    base_value = random.uniform(5.0, 6.5)
                
                efficacy = EfficacyEndpoint(
                    subject_id=subject.id,
                    visit_id=visit.id,
                    endpoint_name="primary_endpoint",
                    endpoint_type=EndpointType.primary,
                    value=round(max(3.0, base_value), 2),
                    unit="cm",
                )
                db.add(efficacy)
                
                efficacy_sec = EfficacyEndpoint(
                    subject_id=subject.id,
                    visit_id=visit.id,
                    endpoint_name="secondary_endpoint",
                    endpoint_type=EndpointType.secondary,
                    value=round(base_value * random.uniform(0.7, 1.0), 2),
                    unit="%",
                )
                db.add(efficacy_sec)
    
    print("  ✓ 疗效监测演示数据生成完成")


def generate_safety_demo(db):
    """生成安全性监测演示数据"""
    print("生成安全性监测演示数据...")
    
    study = db.query(Study).filter(Study.id == 1).first()
    subjects = db.query(Subject).filter(Subject.study_id == 1).all()
    
    ae_names = [
        ("乏力", "General disorders and administration site conditions", "Fatigue"),
        ("恶心", "Gastrointestinal disorders", "Nausea"),
        ("呕吐", "Gastrointestinal disorders", "Vomiting"),
        ("食欲减退", "Metabolism and nutrition disorders", "Decreased appetite"),
        ("腹泻", "Gastrointestinal disorders", "Diarrhea"),
        ("皮疹", "Skin and subcutaneous tissue disorders", "Rash"),
        ("头痛", "Nervous system disorders", "Headache"),
        ("发热", "General disorders and administration site conditions", "Pyrexia"),
        ("咳嗽", "Respiratory, thoracic and mediastinal disorders", "Cough"),
        ("关节痛", "Musculoskeletal and connective tissue disorders", "Arthralgia"),
        ("高血压", "Vascular disorders", "Hypertension"),
        ("贫血", "Blood and lymphatic system disorders", "Anaemia"),
        ("中性粒细胞减少", "Blood and lymphatic system disorders", "Neutropenia"),
        ("肝功能异常", "Hepatobiliary disorders", "Hepatic function abnormal"),
        ("肺炎", "Infections and infestations", "Pneumonia"),
    ]
    
    for subject in subjects:
        num_aes = random.randint(2, 8)
        for _ in range(num_aes):
            ae_name, soc, pt = random.choice(ae_names)
            onset_date = datetime(2024, 2, 1) + timedelta(days=random.randint(0, 120))
            end_date = onset_date + timedelta(days=random.randint(3, 30)) if random.random() > 0.3 else None
            
            is_sae = random.random() < 0.15
            is_aesi = random.random() < 0.1
            
            grade_values = [AEGrade.grade_1, AEGrade.grade_2, AEGrade.grade_3, AEGrade.grade_4]
            grade_weights = [0.4, 0.35, 0.2, 0.05]
            severity_grade = random.choices(grade_values, weights=grade_weights)[0]
            
            relationship_values = [AERelationship.definite, AERelationship.probable, AERelationship.possible, AERelationship.unlikely, AERelationship.not_related]
            relationship = random.choice(relationship_values)
            
            ae = AdverseEvent(
                subject_id=subject.id,
                ae_name=ae_name,
                meddra_soc=soc,
                meddra_pt=pt,
                onset_date=onset_date,
                end_date=end_date,
                severity_grade=severity_grade,
                is_sae=is_sae,
                is_aesi=is_aesi,
                relationship=relationship,
                action_taken="剂量调整" if severity_grade in [AEGrade.grade_3, AEGrade.grade_4] else "对症治疗",
                outcome="恢复" if end_date else "未恢复",
            )
            db.add(ae)
    
    print("  ✓ 安全性监测演示数据生成完成")


def generate_lab_demo(db):
    """生成实验室检查演示数据"""
    print("生成实验室检查演示数据...")
    
    subjects = db.query(Subject).filter(Subject.study_id == 1).all()
    visits_by_subject = {}
    
    for subject in subjects:
        visits = db.query(Visit).filter(Visit.subject_id == subject.id).order_by(Visit.visit_number).all()
        visits_by_subject[subject.id] = visits
    
    lab_tests_config = {
        "ALT": {"unit": "U/L", "low": 0, "high": 40, "values": [25, 35, 45, 80, 120, 200, 350]},
        "AST": {"unit": "U/L", "low": 0, "high": 40, "values": [20, 30, 50, 90, 150, 250, 400]},
        "WBC": {"unit": "10^9/L", "low": 4.0, "high": 10.0, "values": [6.5, 5.5, 4.5, 3.5, 2.5, 1.5, 0.8]},
        "HGB": {"unit": "g/L", "low": 120, "high": 160, "values": [140, 130, 115, 100, 85, 70, 60]},
        "PLT": {"unit": "10^9/L", "low": 100, "high": 300, "values": [200, 180, 140, 90, 60, 35, 20]},
        "CREAT": {"unit": "μmol/L", "low": 44, "high": 106, "values": [70, 85, 110, 150, 200, 300, 450]},
        "BUN": {"unit": "mmol/L", "low": 2.5, "high": 7.1, "values": [5.0, 6.0, 7.5, 10.0, 15.0, 25.0, 35.0]},
    }
    
    for subject in subjects:
        visits = visits_by_subject.get(subject.id, [])
        for visit in visits:
            vn = visit.visit_number or 0
            if vn == 0:
                continue
            
            for test_name, config in lab_tests_config.items():
                if random.random() < 0.8:
                    base_value = random.choice(config["values"][:3])
                    
                    if subject.arm_group == "试验组" and vn > 3:
                        idx = min(vn // 2, len(config["values"]) - 1)
                        value = config["values"][idx] * random.uniform(0.8, 1.2)
                    else:
                        value = base_value + random.uniform(-5, 5)
                    
                    is_abnormal = value < config["low"] or value > config["high"]
                    
                    lab = LabTest(
                        subject_id=subject.id,
                        visit_id=visit.id,
                        test_name=test_name,
                        test_code=test_name,
                        value=round(value, 2),
                        unit=config["unit"],
                        reference_low=config["low"],
                        reference_high=config["high"],
                        abnormal_flag="Y" if is_abnormal else "N",
                    )
                    db.add(lab)
    
    print("  ✓ 实验室检查演示数据生成完成")


def generate_competitor_demo(db):
    """生成竞品调研演示数据"""
    print("生成竞品调研演示数据...")
    
    existing_drugs = db.query(Drug).count()
    if existing_drugs > 0:
        print("  → 竞品数据已存在，跳过创建")
        return
    
    drugs_data = [
        {"name": "Pembrolizumab", "name_en": "Pembrolizumab", "target": "PD-1", "manufacturer": "Merck", "phase": DrugPhase.III, "indications": ["非小细胞肺癌", "黑色素瘤", "头颈部鳞癌"]},
        {"name": "Nivolumab", "name_en": "Nivolumab", "target": "PD-1", "manufacturer": "Bristol-Myers Squibb", "phase": DrugPhase.III, "indications": ["非小细胞肺癌", "黑色素瘤", "肾癌"]},
        {"name": "Atezolizumab", "name_en": "Atezolizumab", "target": "PD-L1", "manufacturer": "Roche", "phase": DrugPhase.III, "indications": ["非小细胞肺癌", "乳腺癌", "膀胱癌"]},
        {"name": "Durvalumab", "name_en": "Durvalumab", "target": "PD-L1", "manufacturer": "AstraZeneca", "phase": DrugPhase.III, "indications": ["非小细胞肺癌", "小细胞肺癌", "胆管癌"]},
        {"name": "Sintilimab", "name_en": "Sintilimab", "target": "PD-1", "manufacturer": "信达生物", "phase": DrugPhase.II, "indications": ["非小细胞肺癌", "胃癌", "肝癌"]},
        {"name": "Tislelizumab", "name_en": "Tislelizumab", "target": "PD-1", "manufacturer": "百济神州", "phase": DrugPhase.III, "indications": ["非小细胞肺癌", "食管癌", "尿路上皮癌"]},
        {"name": "Camrelizumab", "name_en": "Camrelizumab", "target": "PD-1", "manufacturer": "恒瑞医药", "phase": DrugPhase.II, "indications": ["非小细胞肺癌", "肝癌", "鼻咽癌"]},
        {"name": "Toripalimab", "name_en": "Toripalimab", "target": "PD-1", "manufacturer": "君实生物", "phase": DrugPhase.III, "indications": ["非小细胞肺癌", "黑色素瘤", "鼻咽癌"]},
    ]
    
    drugs = []
    for dd in drugs_data:
        drug = Drug(
            name=dd["name"],
            name_en=dd["name_en"],
            target=dd["target"],
            manufacturer=dd["manufacturer"],
            phase=dd["phase"],
            indications=dd["indications"],
        )
        db.add(drug)
        db.flush()
        drugs.append(drug)
    
    trials_data = [
        {"drug_idx": 0, "nct_number": "NCT02190739", "title": "KEYNOTE-024: Pembrolizumab in NSCLC", "phase": DrugPhase.III, "status": TrialStatus.completed, "enrollment_count": 305, "start_date": datetime(2014, 9, 1), "completion_date": datetime(2020, 12, 31)},
        {"drug_idx": 1, "nct_number": "NCT02041533", "title": "CheckMate-026: Nivolumab in NSCLC", "phase": DrugPhase.III, "status": TrialStatus.completed, "enrollment_count": 423, "start_date": datetime(2014, 8, 1), "completion_date": datetime(2019, 6, 30)},
        {"drug_idx": 2, "nct_number": "NCT02083179", "title": "OAK: Atezolizumab in NSCLC", "phase": DrugPhase.III, "status": TrialStatus.completed, "enrollment_count": 850, "start_date": datetime(2014, 7, 1), "completion_date": datetime(2019, 12, 31)},
        {"drug_idx": 3, "nct_number": "NCT02126095", "title": "PACIFIC: Durvalumab in NSCLC", "phase": DrugPhase.III, "status": TrialStatus.completed, "enrollment_count": 713, "start_date": datetime(2014, 8, 1), "completion_date": datetime(2020, 6, 30)},
        {"drug_idx": 4, "nct_number": "NCT03463429", "title": "Sintilimab in NSCLC (ORIENT-11)", "phase": DrugPhase.III, "status": TrialStatus.completed, "enrollment_count": 356, "start_date": datetime(2019, 2, 1), "completion_date": datetime(2022, 12, 31)},
        {"drug_idx": 5, "nct_number": "NCT03573429", "title": "Tislelizumab in Esophageal Cancer", "phase": DrugPhase.III, "status": TrialStatus.recruiting, "enrollment_count": 640, "start_date": datetime(2019, 7, 1), "completion_date": datetime(2024, 12, 31)},
        {"drug_idx": 6, "nct_number": "NCT03976414", "title": "Camrelizumab in Hepatocellular Carcinoma", "phase": DrugPhase.III, "status": TrialStatus.completed, "enrollment_count": 543, "start_date": datetime(2019, 9, 1), "completion_date": datetime(2023, 6, 30)},
        {"drug_idx": 7, "nct_number": "NCT02856376", "title": "Toripalimab in Nasopharyngeal Carcinoma", "phase": DrugPhase.III, "status": TrialStatus.completed, "enrollment_count": 264, "start_date": datetime(2016, 10, 1), "completion_date": datetime(2022, 9, 30)},
    ]
    
    for td in trials_data:
        drug = drugs[td["drug_idx"]]
        trial = ClinicalTrial(
            drug_id=drug.id,
            nct_number=td["nct_number"],
            title=td["title"],
            phase=td["phase"],
            status=td["status"],
            enrollment_count=td["enrollment_count"],
            start_date=td["start_date"],
            completion_date=td["completion_date"],
            design={"randomized": True, "blinded": True, "control": "placebo"},
        )
        db.add(trial)
    
    milestones_data = [
        (0, "IND获批", "2014-03-15", "FDA"),
        (0, "Phase III 启动", "2014-09-01", "Merck"),
        (0, "主要终点达成", "2016-10-15", "FDA"),
        (0, "NDA提交", "2016-12-01", "FDA"),
        (0, "FDA获批", "2017-03-15", "FDA"),
        (0, "NDA获批", "2018-07-20", "CDE"),
        (1, "IND获批", "2013-12-01", "FDA"),
        (1, "Phase III 启动", "2014-08-01", "BMS"),
        (1, "NDA提交", "2015-06-15", "FDA"),
        (1, "FDA获批", "2015-10-01", "FDA"),
        (4, "IND获批", "2017-12-01", "CDE"),
        (4, "Phase III 启动", "2019-02-01", "信达生物"),
        (4, "NDA提交", "2021-12-01", "CDE"),
        (4, "CDE获批", "2022-07-20", "CDE"),
    ]
    
    for drug_idx, event, date, source in milestones_data:
        drug = drugs[drug_idx]
        milestone = Milestone(
            drug_id=drug.id,
            event=event,
            date=date,
            description=f"{drug.name} {event}",
            source=source,
        )
        db.add(milestone)
    
    print("  ✓ 竞品调研演示数据生成完成")


def generate_patient_profile_demo(db):
    """生成Patient Profile演示数据"""
    print("Patient Profile 演示数据已包含在上述数据中")
    print("  ✓ Patient Profile 演示数据就绪")


def main():
    """生成所有演示数据"""
    db = SessionLocal()
    try:
        print("=" * 60)
        print("开始生成演示数据...")
        print("=" * 60)
        
        Base.metadata.create_all(engine)
        
        generate_efficacy_demo(db)
        generate_safety_demo(db)
        generate_lab_demo(db)
        generate_patient_profile_demo(db)
        generate_competitor_demo(db)
        
        db.commit()
        
        print("=" * 60)
        print("演示数据生成完成！")
        print("=" * 60)
        
        stats = {
            "研究": db.query(Study).count(),
            "受试者": db.query(Subject).count(),
            "访视": db.query(Visit).count(),
            "疗效数据": db.query(EfficacyEndpoint).count(),
            "不良事件": db.query(AdverseEvent).count(),
            "实验室检查": db.query(LabTest).count(),
            "竞品药物": db.query(Drug).count(),
            "临床试验": db.query(ClinicalTrial).count(),
            "里程碑": db.query(Milestone).count(),
        }
        
        print("\n数据统计:")
        for name, count in stats.items():
            print(f"  {name}: {count}")
        
    except Exception as e:
        db.rollback()
        print(f"演示数据生成失败: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


if __name__ == "__main__":
    main()
