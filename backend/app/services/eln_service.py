import logging
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.models.eln import (
    ExperimentTemplate, TemplateType,
    ExperimentRecord, ExperimentStatus,
    ExperimentSection,
    ExperimentMaterial,
    ExperimentInstrumentData,
    ExperimentVersion,
    Compound, CompoundStatus,
    Sample, SampleStatus,
    SampleLineage,
)

logger = logging.getLogger(__name__)


class ELNService:
    """电子实验记录本服务"""

    # ── 模板 ──────────────────────────────────────────

    def list_templates(
        self,
        db: Session,
        template_type: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """列出实验模板（分页）"""
        query = db.query(ExperimentTemplate).filter(ExperimentTemplate.is_active == True)

        if template_type:
            query = query.filter(ExperimentTemplate.template_type == TemplateType(template_type))

        total = query.count()
        templates = (
            query
            .order_by(ExperimentTemplate.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        result = [_template_to_dict(t) for t in templates]
        return result, total

    def get_template(self, db: Session, template_id: int) -> Optional[dict]:
        """获取模板详情"""
        template = db.query(ExperimentTemplate).filter(ExperimentTemplate.id == template_id).first()
        if not template:
            return None
        return _template_to_dict(template)

    def create_template(self, db: Session, data: dict, user_id: Optional[int] = None) -> dict:
        """创建实验模板"""
        template = ExperimentTemplate(
            name=data["name"],
            template_type=TemplateType(data.get("template_type", "custom")),
            description=data.get("description"),
            structure=data.get("structure"),
            is_glp_compliant=data.get("is_glp_compliant", False),
            is_gmp_compliant=data.get("is_gmp_compliant", False),
            version=data.get("version", "1.0"),
            created_by=user_id,
        )
        db.add(template)
        db.commit()
        db.refresh(template)
        logger.info(f"Template created: id={template.id}, name={template.name}")
        return _template_to_dict(template)

    def update_template(self, db: Session, template_id: int, data: dict) -> Optional[dict]:
        """更新实验模板"""
        template = db.query(ExperimentTemplate).filter(ExperimentTemplate.id == template_id).first()
        if not template:
            return None

        for field in ("name", "description", "structure", "is_glp_compliant", "is_gmp_compliant", "version", "is_active"):
            if field in data:
                setattr(template, field, data[field])
        if "template_type" in data:
            template.template_type = TemplateType(data["template_type"])

        db.commit()
        db.refresh(template)
        logger.info(f"Template updated: id={template.id}")
        return _template_to_dict(template)

    # ── 实验记录 ──────────────────────────────────────────

    def list_records(
        self,
        db: Session,
        notebook_id: Optional[int] = None,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """列出实验记录（分页）"""
        query = db.query(ExperimentRecord)

        if notebook_id:
            query = query.filter(ExperimentRecord.notebook_id == notebook_id)
        if status:
            query = query.filter(ExperimentRecord.status == ExperimentStatus(status))

        total = query.count()
        records = (
            query
            .order_by(ExperimentRecord.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        result = [_record_to_dict(r) for r in records]
        return result, total

    def get_record(self, db: Session, record_id: int) -> Optional[dict]:
        """获取实验记录详情"""
        record = db.query(ExperimentRecord).filter(ExperimentRecord.id == record_id).first()
        if not record:
            return None
        return _record_to_dict(record)

    def create_record(self, db: Session, data: dict, user_id: Optional[int] = None) -> dict:
        """创建实验记录"""
        record = ExperimentRecord(
            notebook_id=data.get("notebook_id"),
            template_id=data.get("template_id"),
            title=data["title"],
            status=ExperimentStatus(data.get("status", "draft")),
            experiment_date=data.get("experiment_date"),
            performed_by=data.get("performed_by"),
            objective=data.get("objective"),
            conclusion=data.get("conclusion"),
            content=data.get("content"),
            project_id=data.get("project_id"),
            created_by=user_id,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        logger.info(f"Record created: id={record.id}, title={record.title}")
        return _record_to_dict(record)

    def update_record(self, db: Session, record_id: int, data: dict, user_id: Optional[int] = None) -> Optional[dict]:
        """更新实验记录（自动创建版本快照）"""
        record = db.query(ExperimentRecord).filter(ExperimentRecord.id == record_id).first()
        if not record:
            return None

        # 创建版本快照
        version = ExperimentVersion(
            record_id=record_id,
            version=record.version,
            content=record.content,
            change_reason=data.get("change_reason"),
            created_by=user_id,
        )
        db.add(version)

        # 更新记录字段
        for field in ("title", "objective", "conclusion", "content", "performed_by",
                       "reviewed_by", "reviewed_at", "experiment_date", "notebook_id",
                       "template_id", "project_id"):
            if field in data:
                setattr(record, field, data[field])
        if "status" in data:
            record.status = ExperimentStatus(data["status"])

        # 版本号递增
        record.version = (record.version or 1) + 1

        db.commit()
        db.refresh(record)
        logger.info(f"Record updated: id={record.id}, version={record.version}")
        return _record_to_dict(record)

    def delete_record(self, db: Session, record_id: int) -> bool:
        """软删除实验记录（设置状态为 voided）"""
        record = db.query(ExperimentRecord).filter(ExperimentRecord.id == record_id).first()
        if not record:
            return False

        record.status = ExperimentStatus.voided
        db.commit()
        logger.info(f"Record voided: id={record_id}")
        return True

    # ── 实验章节 ──────────────────────────────────────────

    def add_section(self, db: Session, record_id: int, data: dict) -> dict:
        """添加实验章节"""
        section = ExperimentSection(
            record_id=record_id,
            section_type=data["section_type"],
            title=data["title"],
            content=data.get("content"),
            section_order=data.get("section_order", 0),
        )
        db.add(section)
        db.commit()
        db.refresh(section)
        logger.info(f"Section added: id={section.id}, record_id={record_id}")
        return _section_to_dict(section)

    def update_section(self, db: Session, section_id: int, data: dict) -> Optional[dict]:
        """更新实验章节"""
        section = db.query(ExperimentSection).filter(ExperimentSection.id == section_id).first()
        if not section:
            return None

        for field in ("section_type", "title", "content", "section_order"):
            if field in data:
                setattr(section, field, data[field])

        db.commit()
        db.refresh(section)
        logger.info(f"Section updated: id={section_id}")
        return _section_to_dict(section)

    def delete_section(self, db: Session, section_id: int) -> bool:
        """删除实验章节"""
        section = db.query(ExperimentSection).filter(ExperimentSection.id == section_id).first()
        if not section:
            return False

        db.delete(section)
        db.commit()
        logger.info(f"Section deleted: id={section_id}")
        return True

    # ── 实验材料 ──────────────────────────────────────────

    def add_material(self, db: Session, record_id: int, data: dict) -> dict:
        """添加实验材料"""
        material = ExperimentMaterial(
            record_id=record_id,
            material_type=data["material_type"],
            name=data["name"],
            catalog_number=data.get("catalog_number"),
            batch_number=data.get("batch_number"),
            quantity=data.get("quantity"),
            unit=data.get("unit"),
            supplier=data.get("supplier"),
            notes=data.get("notes"),
        )
        db.add(material)
        db.commit()
        db.refresh(material)
        logger.info(f"Material added: id={material.id}, record_id={record_id}")
        return _material_to_dict(material)

    def update_material(self, db: Session, material_id: int, data: dict) -> Optional[dict]:
        """更新实验材料"""
        material = db.query(ExperimentMaterial).filter(ExperimentMaterial.id == material_id).first()
        if not material:
            return None

        for field in ("material_type", "name", "catalog_number", "batch_number",
                       "quantity", "unit", "supplier", "notes"):
            if field in data:
                setattr(material, field, data[field])

        db.commit()
        db.refresh(material)
        logger.info(f"Material updated: id={material_id}")
        return _material_to_dict(material)

    def delete_material(self, db: Session, material_id: int) -> bool:
        """删除实验材料"""
        material = db.query(ExperimentMaterial).filter(ExperimentMaterial.id == material_id).first()
        if not material:
            return False

        db.delete(material)
        db.commit()
        logger.info(f"Material deleted: id={material_id}")
        return True

    # ── 仪器数据 ──────────────────────────────────────────

    def add_instrument_data(self, db: Session, record_id: int, data: dict) -> dict:
        """添加仪器数据"""
        instrument_data = ExperimentInstrumentData(
            record_id=record_id,
            instrument_name=data["instrument_name"],
            instrument_id=data.get("instrument_id"),
            data_file_path=data.get("data_file_path"),
            data_file_name=data.get("data_file_name"),
            data_type=data.get("data_type"),
            raw_data=data.get("raw_data"),
            description=data.get("description"),
        )
        db.add(instrument_data)
        db.commit()
        db.refresh(instrument_data)
        logger.info(f"Instrument data added: id={instrument_data.id}, record_id={record_id}")
        return _instrument_data_to_dict(instrument_data)

    def delete_instrument_data(self, db: Session, data_id: int) -> bool:
        """删除仪器数据"""
        instrument_data = db.query(ExperimentInstrumentData).filter(
            ExperimentInstrumentData.id == data_id
        ).first()
        if not instrument_data:
            return False

        db.delete(instrument_data)
        db.commit()
        logger.info(f"Instrument data deleted: id={data_id}")
        return True

    # ── 化合物 ──────────────────────────────────────────

    def list_compounds(
        self,
        db: Session,
        page: int = 1,
        page_size: int = 20,
        search: Optional[str] = None,
    ) -> tuple[list[dict], int]:
        """列出化合物（分页，支持搜索）"""
        query = db.query(Compound)

        if search:
            search_term = f"%{search}%"
            query = query.filter(
                or_(
                    Compound.name.ilike(search_term),
                    Compound.compound_id.ilike(search_term),
                    Compound.smiles.ilike(search_term),
                    Compound.molecular_formula.ilike(search_term),
                )
            )

        total = query.count()
        compounds = (
            query
            .order_by(Compound.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        result = [_compound_to_dict(c) for c in compounds]
        return result, total

    def get_compound(self, db: Session, compound_id: int) -> Optional[dict]:
        """获取化合物详情"""
        compound = db.query(Compound).filter(Compound.id == compound_id).first()
        if not compound:
            return None
        return _compound_to_dict(compound)

    def create_compound(self, db: Session, data: dict, user_id: Optional[int] = None) -> dict:
        """创建化合物"""
        compound = Compound(
            compound_id=data["compound_id"],
            name=data["name"],
            smiles=data.get("smiles"),
            molecular_formula=data.get("molecular_formula"),
            molecular_weight=data.get("molecular_weight"),
            exact_mass=data.get("exact_mass"),
            log_p=data.get("log_p"),
            log_s=data.get("log_s"),
            pka=data.get("pka"),
            h_bond_donors=data.get("h_bond_donors"),
            h_bond_acceptors=data.get("h_bond_acceptors"),
            rotatable_bonds=data.get("rotatable_bonds"),
            tpsa=data.get("tpsa"),
            status=CompoundStatus(data.get("status", "active")),
            project_id=data.get("project_id"),
            notes=data.get("notes"),
            created_by=user_id,
        )
        db.add(compound)
        db.commit()
        db.refresh(compound)
        logger.info(f"Compound created: id={compound.id}, compound_id={compound.compound_id}")
        return _compound_to_dict(compound)

    def update_compound(self, db: Session, compound_id: int, data: dict) -> Optional[dict]:
        """更新化合物"""
        compound = db.query(Compound).filter(Compound.id == compound_id).first()
        if not compound:
            return None

        for field in ("name", "smiles", "molecular_formula", "molecular_weight",
                       "exact_mass", "log_p", "log_s", "pka", "h_bond_donors",
                       "h_bond_acceptors", "rotatable_bonds", "tpsa",
                       "project_id", "notes"):
            if field in data:
                setattr(compound, field, data[field])
        if "status" in data:
            compound.status = CompoundStatus(data["status"])

        db.commit()
        db.refresh(compound)
        logger.info(f"Compound updated: id={compound_id}")
        return _compound_to_dict(compound)

    # ── 样品 ──────────────────────────────────────────

    def list_samples(
        self,
        db: Session,
        compound_id: Optional[int] = None,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """列出样品（分页）"""
        query = db.query(Sample)

        if compound_id:
            query = query.filter(Sample.compound_id == compound_id)
        if status:
            query = query.filter(Sample.status == SampleStatus(status))

        total = query.count()
        samples = (
            query
            .order_by(Sample.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        result = [_sample_to_dict(s) for s in samples]
        return result, total

    def get_sample(self, db: Session, sample_id: int) -> Optional[dict]:
        """获取样品详情"""
        sample = db.query(Sample).filter(Sample.id == sample_id).first()
        if not sample:
            return None
        return _sample_to_dict(sample)

    def create_sample(self, db: Session, data: dict, user_id: Optional[int] = None) -> dict:
        """创建样品"""
        sample = Sample(
            sample_id=data["sample_id"],
            name=data["name"],
            compound_id=data.get("compound_id"),
            sample_type=data.get("sample_type"),
            batch_number=data.get("batch_number"),
            quantity=data.get("quantity"),
            unit=data.get("unit"),
            storage_location=data.get("storage_location"),
            storage_condition=data.get("storage_condition"),
            expiry_date=data.get("expiry_date"),
            status=SampleStatus(data.get("status", "registered")),
            experiment_id=data.get("experiment_id"),
            project_id=data.get("project_id"),
            notes=data.get("notes"),
            created_by=user_id,
        )
        db.add(sample)
        db.commit()
        db.refresh(sample)
        logger.info(f"Sample created: id={sample.id}, sample_id={sample.sample_id}")
        return _sample_to_dict(sample)

    def update_sample(self, db: Session, sample_id: int, data: dict) -> Optional[dict]:
        """更新样品"""
        sample = db.query(Sample).filter(Sample.id == sample_id).first()
        if not sample:
            return None

        for field in ("name", "compound_id", "sample_type", "batch_number",
                       "quantity", "unit", "storage_location", "storage_condition",
                       "expiry_date", "experiment_id", "project_id", "notes"):
            if field in data:
                setattr(sample, field, data[field])
        if "status" in data:
            sample.status = SampleStatus(data["status"])

        db.commit()
        db.refresh(sample)
        logger.info(f"Sample updated: id={sample_id}")
        return _sample_to_dict(sample)

    def add_lineage(self, db: Session, data: dict) -> dict:
        """添加样品谱系关系"""
        lineage = SampleLineage(
            parent_sample_id=data["parent_sample_id"],
            child_sample_id=data["child_sample_id"],
            relationship=data["relationship"],
            transformation=data.get("transformation"),
            experiment_id=data.get("experiment_id"),
        )
        db.add(lineage)
        db.commit()
        db.refresh(lineage)
        logger.info(f"Lineage added: id={lineage.id}, parent={lineage.parent_sample_id}, child={lineage.child_sample_id}")
        return _lineage_to_dict(lineage)


# ── 序列化辅助函数 ──────────────────────────────────────────

def _template_to_dict(t: ExperimentTemplate) -> dict:
    return {
        "id": t.id,
        "name": t.name,
        "template_type": t.template_type.value if t.template_type else None,
        "description": t.description,
        "structure": t.structure,
        "is_glp_compliant": t.is_glp_compliant,
        "is_gmp_compliant": t.is_gmp_compliant,
        "version": t.version,
        "is_active": t.is_active,
        "created_by": t.created_by,
        "created_at": t.created_at,
        "updated_at": t.updated_at,
    }


def _record_to_dict(r: ExperimentRecord) -> dict:
    return {
        "id": r.id,
        "notebook_id": r.notebook_id,
        "template_id": r.template_id,
        "title": r.title,
        "status": r.status.value if r.status else None,
        "experiment_date": r.experiment_date,
        "performed_by": r.performed_by,
        "reviewed_by": r.reviewed_by,
        "reviewed_at": r.reviewed_at,
        "objective": r.objective,
        "conclusion": r.conclusion,
        "content": r.content,
        "version": r.version,
        "project_id": r.project_id,
        "created_by": r.created_by,
        "created_at": r.created_at,
        "updated_at": r.updated_at,
    }


def _section_to_dict(s: ExperimentSection) -> dict:
    return {
        "id": s.id,
        "record_id": s.record_id,
        "section_type": s.section_type,
        "title": s.title,
        "content": s.content,
        "section_order": s.section_order,
        "created_at": s.created_at,
        "updated_at": s.updated_at,
    }


def _material_to_dict(m: ExperimentMaterial) -> dict:
    return {
        "id": m.id,
        "record_id": m.record_id,
        "material_type": m.material_type,
        "name": m.name,
        "catalog_number": m.catalog_number,
        "batch_number": m.batch_number,
        "quantity": m.quantity,
        "unit": m.unit,
        "supplier": m.supplier,
        "notes": m.notes,
        "created_at": m.created_at,
    }


def _instrument_data_to_dict(d: ExperimentInstrumentData) -> dict:
    return {
        "id": d.id,
        "record_id": d.record_id,
        "instrument_name": d.instrument_name,
        "instrument_id": d.instrument_id,
        "data_file_path": d.data_file_path,
        "data_file_name": d.data_file_name,
        "data_type": d.data_type,
        "raw_data": d.raw_data,
        "description": d.description,
        "uploaded_at": d.uploaded_at,
    }


def _compound_to_dict(c: Compound) -> dict:
    return {
        "id": c.id,
        "compound_id": c.compound_id,
        "name": c.name,
        "smiles": c.smiles,
        "molecular_formula": c.molecular_formula,
        "molecular_weight": c.molecular_weight,
        "exact_mass": c.exact_mass,
        "log_p": c.log_p,
        "log_s": c.log_s,
        "pka": c.pka,
        "h_bond_donors": c.h_bond_donors,
        "h_bond_acceptors": c.h_bond_acceptors,
        "rotatable_bonds": c.rotatable_bonds,
        "tpsa": c.tpsa,
        "status": c.status.value if c.status else None,
        "project_id": c.project_id,
        "notes": c.notes,
        "created_by": c.created_by,
        "created_at": c.created_at,
        "updated_at": c.updated_at,
    }


def _sample_to_dict(s: Sample) -> dict:
    return {
        "id": s.id,
        "sample_id": s.sample_id,
        "name": s.name,
        "compound_id": s.compound_id,
        "sample_type": s.sample_type,
        "batch_number": s.batch_number,
        "quantity": s.quantity,
        "unit": s.unit,
        "storage_location": s.storage_location,
        "storage_condition": s.storage_condition,
        "expiry_date": s.expiry_date,
        "status": s.status.value if s.status else None,
        "experiment_id": s.experiment_id,
        "project_id": s.project_id,
        "notes": s.notes,
        "created_by": s.created_by,
        "created_at": s.created_at,
        "updated_at": s.updated_at,
    }


def _lineage_to_dict(l: SampleLineage) -> dict:
    return {
        "id": l.id,
        "parent_sample_id": l.parent_sample_id,
        "child_sample_id": l.child_sample_id,
        "relationship": l.relationship,
        "transformation": l.transformation,
        "experiment_id": l.experiment_id,
        "created_at": l.created_at,
    }


eln_service = ELNService()
