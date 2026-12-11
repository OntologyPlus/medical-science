from sqlalchemy import Column, BigInteger, String, Text, Integer, Float, DateTime, Boolean, Enum as SAEnum, ForeignKey, Index, JSON
from sqlalchemy.orm import relationship as rel
from sqlalchemy.sql import func
import enum

from app.database import Base


class InstrumentDataType(str, enum.Enum):
    hplc = "hplc"
    gc = "gc"
    ms = "ms"
    nmr = "nmr"
    uv = "uv"
    ir = "ir"
    titrator = "titrator"
    particle_size = "particle_size"
    dissolution = "dissolution"
    karl_fischer = "karl_fischer"
    other = "other"


class DataFileStatus(str, enum.Enum):
    uploaded = "uploaded"
    parsing = "parsing"
    parsed = "parsed"
    error = "error"
    archived = "archived"


# ── 仪器定义 ──────────────────────────────────────────

class Instrument(Base):
    """仪器台账"""
    __tablename__ = "sdms_instruments"
    __table_args__ = (
        Index("idx_sdms_instrument_type_active", "instrument_type", "is_active"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    instrument_id = Column(String(100), nullable=False, unique=True)
    name = Column(String(200), nullable=False)
    instrument_type = Column(SAEnum(InstrumentDataType), default=InstrumentDataType.other, nullable=False)
    manufacturer = Column(String(200), nullable=True)
    model = Column(String(200), nullable=True)
    serial_number = Column(String(100), nullable=True)
    # 位置
    location = Column(String(200), nullable=True)
    lab = Column(String(200), nullable=True)
    # 连接信息
    connection_type = Column(String(50), nullable=True)  # network/serial/usb/file_share
    connection_config = Column(JSON, nullable=True)  # IP, port, share path etc.
    # 状态
    is_active = Column(Boolean, default=True, nullable=False)
    # 校准
    last_calibration_date = Column(DateTime, nullable=True)
    next_calibration_date = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    data_files = rel("SDMSDataFile", back_populates="instrument", lazy="select")


# ── 数据文件 ──────────────────────────────────────────

class SDMSDataFile(Base):
    """科学数据文件"""
    __tablename__ = "sdms_data_files"
    __table_args__ = (
        Index("idx_sdms_file_instrument_status", "instrument_id", "status"),
        Index("idx_sdms_file_experiment", "experiment_id"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    instrument_id = Column(BigInteger, ForeignKey("sdms_instruments.id"), nullable=False, index=True)
    # 文件信息
    file_name = Column(String(500), nullable=False)
    file_path = Column(String(500), nullable=True)
    file_size = Column(BigInteger, nullable=True)
    file_hash = Column(String(64), nullable=True)  # SHA256
    file_format = Column(String(50), nullable=True)  # raw/csv/pdf/xy/etc
    # 数据类型
    data_type = Column(SAEnum(InstrumentDataType), default=InstrumentDataType.other, nullable=False)
    # 采集信息
    acquisition_date = Column(DateTime, nullable=True)
    operator = Column(String(200), nullable=True)
    # 关联
    experiment_id = Column(BigInteger, ForeignKey("experiment_records.id"), nullable=True)
    sample_id = Column(BigInteger, ForeignKey("samples.id"), nullable=True)
    lims_sample_id = Column(BigInteger, ForeignKey("lims_samples.id"), nullable=True)
    # 解析结果
    status = Column(SAEnum(DataFileStatus), default=DataFileStatus.uploaded, nullable=False)
    parsed_data = Column(JSON, nullable=True)
    parse_error = Column(Text, nullable=True)
    # 元数据
    file_metadata = Column(JSON, nullable=True)  # 仪器方法参数、样品信息等
    # 版本
    version = Column(Integer, default=1, nullable=False)
    is_original = Column(Boolean, default=True, nullable=False)
    notes = Column(Text, nullable=True)
    uploaded_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    instrument = rel("Instrument", back_populates="data_files")
    versions = rel("SDMSDataVersion", back_populates="data_file", lazy="select", cascade="all, delete-orphan")


class SDMSDataVersion(Base):
    """数据文件版本"""
    __tablename__ = "sdms_data_versions"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    data_file_id = Column(BigInteger, ForeignKey("sdms_data_files.id"), nullable=False, index=True)
    version = Column(Integer, nullable=False)
    file_path = Column(String(500), nullable=True)
    file_hash = Column(String(64), nullable=True)
    change_reason = Column(Text, nullable=True)
    processed_data = Column(JSON, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    data_file = rel("SDMSDataFile", back_populates="versions")


# ── 数据趋势 ──────────────────────────────────────────

class SDMSDataTrend(Base):
    """数据趋势分析"""
    __tablename__ = "sdms_data_trends"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    instrument_id = Column(BigInteger, ForeignKey("sdms_instruments.id"), nullable=False, index=True)
    # 分析参数
    parameter_name = Column(String(200), nullable=False)
    # 统计
    mean_value = Column(Float, nullable=True)
    std_dev = Column(Float, nullable=True)
    min_value = Column(Float, nullable=True)
    max_value = Column(Float, nullable=True)
    # 趋势
    trend_direction = Column(String(20), nullable=True)  # increasing/decreasing/stable
    # 时间范围
    period_start = Column(DateTime, nullable=True)
    period_end = Column(DateTime, nullable=True)
    data_points = Column(Integer, nullable=True)
    # OOT检测
    is_oot = Column(Boolean, default=False, nullable=False)
    oot_details = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
