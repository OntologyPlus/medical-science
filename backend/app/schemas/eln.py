from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


# ── 实验模板 ──────────────────────────────────────────

class ExperimentTemplateCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=500)
    template_type: str = "custom"
    description: Optional[str] = None
    structure: Optional[dict] = None
    is_glp_compliant: bool = False
    is_gmp_compliant: bool = False


class ExperimentTemplateResponse(BaseModel):
    id: int
    name: str
    template_type: str
    description: Optional[str]
    structure: Optional[dict]
    is_glp_compliant: bool
    is_gmp_compliant: bool
    version: str
    is_active: bool
    created_by: Optional[int]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


# ── 实验记录 ──────────────────────────────────────────

class ExperimentSectionCreate(BaseModel):
    section_type: str
    title: str
    content: Optional[str] = None
    section_order: int = 0


class ExperimentMaterialCreate(BaseModel):
    material_type: str = "reagent"
    name: str
    catalog_number: Optional[str] = None
    batch_number: Optional[str] = None
    quantity: Optional[str] = None
    unit: Optional[str] = None
    supplier: Optional[str] = None
    notes: Optional[str] = None


class ExperimentInstrumentDataCreate(BaseModel):
    instrument_name: str
    instrument_id: Optional[str] = None
    data_file_name: Optional[str] = None
    data_type: Optional[str] = None
    raw_data: Optional[dict] = None
    description: Optional[str] = None


class ExperimentRecordCreate(BaseModel):
    notebook_id: Optional[int] = None
    template_id: Optional[int] = None
    title: str = Field(..., min_length=1, max_length=500)
    experiment_date: Optional[datetime] = None
    objective: Optional[str] = None
    conclusion: Optional[str] = None
    content: Optional[dict] = None
    project_id: Optional[int] = None
    sections: Optional[List[ExperimentSectionCreate]] = None
    materials: Optional[List[ExperimentMaterialCreate]] = None


class ExperimentRecordUpdate(BaseModel):
    title: Optional[str] = None
    status: Optional[str] = None
    experiment_date: Optional[datetime] = None
    objective: Optional[str] = None
    conclusion: Optional[str] = None
    content: Optional[dict] = None
    change_reason: Optional[str] = None


class ExperimentSectionResponse(BaseModel):
    id: int
    section_type: str
    title: str
    content: Optional[str]
    section_order: int

    class Config:
        from_attributes = True


class ExperimentMaterialResponse(BaseModel):
    id: int
    material_type: str
    name: str
    catalog_number: Optional[str]
    batch_number: Optional[str]
    quantity: Optional[str]
    unit: Optional[str]
    supplier: Optional[str]

    class Config:
        from_attributes = True


class ExperimentInstrumentDataResponse(BaseModel):
    id: int
    instrument_name: str
    instrument_id: Optional[str]
    data_file_name: Optional[str]
    data_type: Optional[str]
    raw_data: Optional[dict]
    description: Optional[str]
    uploaded_at: Optional[datetime]

    class Config:
        from_attributes = True


class ExperimentRecordResponse(BaseModel):
    id: int
    notebook_id: Optional[int]
    template_id: Optional[int]
    title: str
    status: str
    experiment_date: Optional[datetime]
    performed_by: Optional[int]
    reviewed_by: Optional[int]
    reviewed_at: Optional[datetime]
    objective: Optional[str]
    conclusion: Optional[str]
    content: Optional[dict]
    version: int
    project_id: Optional[int]
    created_by: Optional[int]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]
    sections: Optional[List[ExperimentSectionResponse]] = None
    materials: Optional[List[ExperimentMaterialResponse]] = None
    instrument_data: Optional[List[ExperimentInstrumentDataResponse]] = None

    class Config:
        from_attributes = True


class ExperimentRecordListResponse(BaseModel):
    id: int
    title: str
    status: str
    experiment_date: Optional[datetime]
    template_id: Optional[int]
    version: int
    created_by: Optional[int]
    created_at: Optional[datetime]

    class Config:
        from_attributes = True


# ── 化合物 ──────────────────────────────────────────

class CompoundCreate(BaseModel):
    compound_id: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=500)
    smiles: Optional[str] = None
    molecular_formula: Optional[str] = None
    molecular_weight: Optional[float] = None
    exact_mass: Optional[float] = None
    log_p: Optional[float] = None
    log_s: Optional[float] = None
    pka: Optional[float] = None
    h_bond_donors: Optional[int] = None
    h_bond_acceptors: Optional[int] = None
    rotatable_bonds: Optional[int] = None
    tpsa: Optional[float] = None
    project_id: Optional[int] = None
    notes: Optional[str] = None


class CompoundResponse(BaseModel):
    id: int
    compound_id: str
    name: str
    smiles: Optional[str]
    molecular_formula: Optional[str]
    molecular_weight: Optional[float]
    exact_mass: Optional[float]
    log_p: Optional[float]
    log_s: Optional[float]
    pka: Optional[float]
    h_bond_donors: Optional[int]
    h_bond_acceptors: Optional[int]
    rotatable_bonds: Optional[int]
    tpsa: Optional[float]
    status: str
    project_id: Optional[int]
    notes: Optional[str]
    created_by: Optional[int]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


# ── 样品 ──────────────────────────────────────────

class SampleCreate(BaseModel):
    sample_id: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=500)
    compound_id: Optional[int] = None
    sample_type: Optional[str] = None
    batch_number: Optional[str] = None
    quantity: Optional[float] = None
    unit: Optional[str] = None
    storage_location: Optional[str] = None
    storage_condition: Optional[str] = None
    expiry_date: Optional[datetime] = None
    experiment_id: Optional[int] = None
    project_id: Optional[int] = None
    notes: Optional[str] = None


class SampleLineageCreate(BaseModel):
    parent_sample_id: int
    child_sample_id: int
    relationship: str
    transformation: Optional[str] = None
    experiment_id: Optional[int] = None


class SampleResponse(BaseModel):
    id: int
    sample_id: str
    name: str
    compound_id: Optional[int]
    sample_type: Optional[str]
    batch_number: Optional[str]
    quantity: Optional[float]
    unit: Optional[str]
    storage_location: Optional[str]
    storage_condition: Optional[str]
    expiry_date: Optional[datetime]
    status: str
    experiment_id: Optional[int]
    project_id: Optional[int]
    notes: Optional[str]
    created_by: Optional[int]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True
