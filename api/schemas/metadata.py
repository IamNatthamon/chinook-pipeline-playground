from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DatasetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    source_type: str
    resource: str
    description: str | None
    updated_at: datetime


class ColumnOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    column_name: str
    data_type: str
    nullable: bool
    is_primary_key: bool
    version: int


class DatasetSchemaOut(BaseModel):
    dataset: DatasetOut
    columns: list[ColumnOut]


class RegisterDatasetIn(BaseModel):
    name: str | None = None
    description: str | None = None
