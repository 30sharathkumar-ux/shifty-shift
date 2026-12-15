"""Income source schemas."""

from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import ConnectionType, WorkCategory


class IncomeSourceCreate(BaseModel):
    source_name: str = Field(min_length=1, max_length=120)
    work_category: WorkCategory
    connection_type: ConnectionType = ConnectionType.MANUAL
    connection_status: str = Field(default="active", max_length=32)


class IncomeSourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    worker_id: uuid.UUID
    source_name: str
    work_category: WorkCategory
    connection_type: ConnectionType
    connection_status: str
    created_at: datetime
