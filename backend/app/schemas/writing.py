from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


# ──────────────────── Protocol Schemas ────────────────────


class ProtocolOutlineResponse(BaseModel):
    """ICH M11 方案大纲响应"""
    chapters: list[dict] = Field(
        default_factory=list,
        description="章节列表，每项包含 number, title, description",
    )


class ProtocolOutlineRequest(BaseModel):
    """方案大纲生成请求"""
    synopsis_text: str = Field(..., min_length=1, description="研究概要")


class ProtocolGenerateRequest(BaseModel):
    """方案生成请求"""
    notebook_id: int = Field(..., description="笔记本 ID")
    synopsis_text: str = Field(..., min_length=1, description="研究概要")
    ib_text: Optional[str] = Field(None, description="研究者手册文本（可选，用于一致性检查）")


class ProtocolDraftBody(BaseModel):
    """方案草稿 / IB 检查请求（兼容前端 synopsis + ib_text）"""
    protocol_draft: Optional[dict] = None
    synopsis: Optional[str] = None
    synopsis_text: Optional[str] = None
    ib_text: Optional[str] = None
    ib_data: Optional[dict] = None


class ChapterData(BaseModel):
    """方案章节数据"""
    chapter_number: int
    title: str
    content: str
    generated_at: str


class ProtocolResponse(BaseModel):
    """方案生成响应"""
    id: Optional[int] = None
    notebook_id: int
    synopsis: str
    outline: list[dict] = []
    chapters: list[dict] = []
    consistency_check: Optional[dict] = None
    status: str = "pending"
    generated_at: Optional[str] = None


class ProtocolExportRequest(BaseModel):
    """方案导出请求"""
    output_path: Optional[str] = None


# ──────────────────── TFL Schemas ────────────────────


class TFLParseRequest(BaseModel):
    """TFL 解析请求"""
    tfl_type: str = Field(
        default="table",
        description="TFL 类型：table, figure, listing 或自定义类型",
    )


class TFLParseResponse(BaseModel):
    """TFL 解析响应"""
    tfl_number: str = ""
    tfl_type: str = ""
    title: str = ""
    headers: list[str] = []
    data: list[dict] = []
    footnotes: str = ""
    raw_json: Optional[dict] = None


class TFLUploadResponse(BaseModel):
    """TFL 上传解析响应"""
    message: str
    tfl_data: dict
    csr_chapters: list[str] = []


# ──────────────────── CSR Schemas ────────────────────


class CSRGenerateRequest(BaseModel):
    """CSR 生成请求（兼容前端 tflIds / studyTitle）"""
    notebook_id: int = Field(1, description="笔记本 ID")
    tfl_ids: Optional[list[int]] = Field(None, description="指定使用的 TFL ID 列表")
    tflIds: Optional[list[int]] = Field(None, description="前端驼峰别名")
    synopsis_text: Optional[str] = Field(None, description="研究概要（可选）")
    studyTitle: Optional[str] = Field(None, description="报告标题")
    tfl_data: Optional[list[dict]] = Field(None, description="未落库的解析结果")


class CSRValidateRequest(BaseModel):
    """CSR 一致性验证请求"""
    csr_text: str = Field(..., min_length=1, description="CSR 文本内容")
    tfl_data: list[dict] = Field(default_factory=list, description="TFL 数据列表")
    notebook_id: Optional[int] = None
    tfl_ids: list[int] = Field(default_factory=list)


class CSRValidateResponse(BaseModel):
    """CSR 验证响应"""
    is_consistent: bool = True
    mismatches: list[dict] = []
    citations: list[dict] = []
    checked_numbers: int = 0


class CSRChapterWorkspaceRequest(BaseModel):
    """CSR 单章节工作台请求"""
    notebook_id: int
    chapter: str = Field(..., description="ICH E3 章节号，如 12")
    csr_text: str = Field("", description="待核对章节正文")
    tfl_ids: list[int] = Field(default_factory=list)


class CSRChapterWorkspaceResponse(BaseModel):
    """CSR 单章节工作台响应"""
    chapter: dict
    tfl_sources: list[dict] = []
    is_consistent: bool = True
    mismatches: list[dict] = []
    citations: list[dict] = []
    checked_numbers: int = 0


class TFLReferenceValidateResponse(BaseModel):
    """TFL 引用验证响应"""
    valid_references: list[dict] = []
    invalid_references: list[dict] = []


class CSRResponse(BaseModel):
    """CSR 生成响应"""
    id: Optional[int] = None
    notebook_id: int
    title: Optional[str] = None
    synopsis: Optional[str] = None
    chapters: list[dict] = []
    full_content: str = ""
    status: str = "pending"
    generated_at: Optional[str] = None
    template_note: Optional[str] = None


class CSRExportRequest(BaseModel):
    """CSR 导出请求"""
    template_path: Optional[str] = None
    output_path: Optional[str] = None


# ──────────────────── eCTD Schemas ────────────────────


class ECTDGenerateRequest(BaseModel):
    """eCTD 生成请求"""
    notebook_id: int = Field(..., description="笔记本 ID")
    submission_id: Optional[int] = Field(None, description="申报项目 ID（可选，传入则写入文件库）")
    study_info: Optional[str] = Field(None, description="研究信息（可选）")
    references: Optional[list[str]] = Field(None, description="参考文献列表（可选）")


class ECTDResponse(BaseModel):
    """eCTD 生成响应"""
    id: Optional[int] = None
    module_type: str
    notebook_id: int
    content: str = ""
    status: str = "pending"
    generated_at: Optional[str] = None
    submission_id: Optional[int] = None
    file_id: Optional[int] = None
    version_id: Optional[int] = None


class ECTDExportRequest(BaseModel):
    """eCTD 导出请求"""
    output_path: Optional[str] = None


# ──────────────────── Consistency Check Schemas ────────────────────


class ConsistencyCheckResult(BaseModel):
    """一致性检查结果"""
    mismatches: list[dict] = Field(
        default_factory=list,
        description="不一致项列表，每项包含 csr_location, csr_value, tfl_value, description",
    )
    is_consistent: bool = True


class ConsistencyMismatchItem(BaseModel):
    """不一致项"""
    csr_location: str = Field(..., description="CSR 中的位置描述")
    csr_value: str = Field(..., description="CSR 中的值")
    tfl_value: str = Field(..., description="TFL 中的对应值")
    description: str = Field(..., description="不一致的具体说明")


class DraftUpdate(BaseModel):
    content: str = Field(..., min_length=1)
