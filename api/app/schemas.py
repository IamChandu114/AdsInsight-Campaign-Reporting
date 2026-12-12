from datetime import date
from pydantic import BaseModel, Field, model_validator

class DailyRow(BaseModel):
    """One campaign-day of performance. Validated on ingest so bad rows never reach the database."""
    customer_id: str = Field(min_length=1)
    campaign_id: str = Field(min_length=1)
    campaign_name: str = ""
    date: date
    impressions: int = Field(ge=0)
    clicks: int = Field(ge=0)
    cost: float = Field(ge=0)            # account currency units (not micros)
    conversions: float = Field(ge=0)
    conversion_value: float = Field(default=0.0, ge=0)

    @model_validator(mode="after")
    def clicks_le_impressions(self):
        if self.clicks > self.impressions:
            raise ValueError("clicks cannot exceed impressions")
        return self

class ReportDef(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    group_by: str = Field(pattern="^(day|campaign)$")
    metrics: list[str] = Field(min_length=1)
    campaign_ids: list[str] = []
