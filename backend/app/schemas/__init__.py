from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator

Location = Literal["Refrigerator", "Freezer", "Pantry", "Kitchen Cabinet", "Other"]
Source = Literal["manual", "detected", "ocr", "demo"]


class InventoryCreate(BaseModel):
    product_id: int
    quantity: float = Field(ge=0, le=100000)
    min_quantity: float = Field(1.0, ge=0, le=100000)
    purchase_price: float = Field(0.0, ge=0, le=10000000)
    purchase_date: Optional[date] = None
    expiry_date: Optional[date] = None
    location: Location = "Pantry"
    data_source: Source = "manual"
    notes: Optional[str] = Field(None, max_length=500)

    @model_validator(mode="after")
    def _check_dates(self):
        if self.purchase_date and self.expiry_date and self.expiry_date < self.purchase_date:
            raise ValueError("expiry_date cannot be before purchase_date")
        return self


class InventoryUpdate(BaseModel):
    quantity: Optional[float] = Field(None, ge=0, le=100000)
    min_quantity: Optional[float] = Field(None, ge=0, le=100000)
    purchase_price: Optional[float] = Field(None, ge=0, le=10000000)
    purchase_date: Optional[date] = None
    expiry_date: Optional[date] = None
    location: Optional[Location] = None
    notes: Optional[str] = Field(None, max_length=500)


class AdjustQuantity(BaseModel):
    delta: float = Field(ge=-100000, le=100000)
    note: Optional[str] = Field(None, max_length=200)


class ProductCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    category_id: int
    brand: Optional[str] = Field(None, max_length=80)
    unit: str = Field("pack", max_length=20)
    barcode: Optional[str] = Field(None, pattern=r"^\d{8,14}$")
    est_market_price: float = Field(0.0, ge=0, le=10000000)


class SettingsUpdate(BaseModel):
    units: Optional[Literal["metric", "imperial"]] = None
    detection_threshold: Optional[float] = Field(None, ge=0.1, le=0.95)