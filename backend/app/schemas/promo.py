from datetime import datetime

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, computed_field, model_validator

from app.models.enums import DiscountType


class PromoCodeCreate(BaseModel):
    code: str = Field(pattern=r"^[A-Za-z0-9_-]{3,30}$", examples=["CONCERT20"])
    discount_type: DiscountType
    # Percent (1-100) for PERCENTAGE, minor units (paisa) for FIXED.
    discount_value: int = Field(gt=0)
    usage_limit: int = Field(gt=0, le=1_000_000)
    expires_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def percentage_within_range(self) -> "PromoCodeCreate":
        if self.discount_type == DiscountType.PERCENTAGE and self.discount_value > 100:
            raise ValueError("percentage discount cannot exceed 100")
        return self


class PromoCodeUpdate(BaseModel):
    is_active: bool | None = None
    usage_limit: int | None = Field(default=None, gt=0, le=1_000_000)


class PromoCodeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: int
    code: str
    discount_type: DiscountType
    discount_value: int
    usage_limit: int
    reserved_uses: int
    redeemed_uses: int
    expires_at: datetime | None
    is_active: bool

    @computed_field
    @property
    def remaining_uses(self) -> int:
        return self.usage_limit - self.reserved_uses - self.redeemed_uses


class PromoPreviewResponse(BaseModel):
    code: str
    discount_type: DiscountType
    discount_value: int
    subtotal_amount: int
    discount_amount: int
    total_amount: int
