from datetime import date
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas import Location


class ManualDetection(BaseModel):
    label: str = Field(min_length=2, max_length=80)
    category: Optional[str] = Field(None, max_length=80)
    count: int = Field(1, ge=1, le=50)


class ResultPatch(BaseModel):
    label: Optional[str] = Field(None, min_length=2, max_length=80)
    category: Optional[str] = Field(None, max_length=80)
    status: Optional[Literal["detected", "rejected"]] = None


class SaveItem(BaseModel):
    label: str = Field(min_length=2, max_length=80)
    category: str = Field(min_length=2, max_length=80)
    quantity: float = Field(gt=0, le=100000)
    result_ids: List[int] = Field(default_factory=list, max_length=500)
    expiry_date: Optional[date] = None


class SaveRequest(BaseModel):
    location: Location = "Pantry"
    items: List[SaveItem] = Field(min_length=1, max_length=100)