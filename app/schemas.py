from datetime import datetime
from decimal import Decimal
from typing import List, Optional, Literal
from pydantic import BaseModel, Field, field_validator

# --- User Schemas ---
class UserBase(BaseModel):
    name: str = Field(..., min_length=1, description="Name of the user")

class UserCreate(UserBase):
    pass

class UserResponse(UserBase):
    id: int

    class Config:
        from_attributes = True

# --- Group Schemas ---
class GroupBase(BaseModel):
    name: str = Field(..., min_length=1, description="Name of the group")

class GroupCreate(GroupBase):
    pass

class GroupResponse(GroupBase):
    id: int

    class Config:
        from_attributes = True

class GroupMemberAdd(BaseModel):
    user_id: int = Field(..., description="ID of the user to add")

# --- Expense Schemas ---
class SplitItem(BaseModel):
    user_id: int
    amount: Optional[Decimal] = Field(None, ge=0)
    percentage: Optional[Decimal] = Field(None, ge=0, le=100)
    shares: Optional[Decimal] = Field(None, ge=0)

class ExpenseCreate(BaseModel):
    group_id: int
    paid_by: int
    amount: Decimal = Field(..., gt=0, description="Expense amount must be greater than 0")
    description: str = Field(..., min_length=1, description="Description of the expense")
    split_type: Literal["EQUALLY", "EXACT", "PERCENTAGE", "SHARES"] = "EQUALLY"
    splits: Optional[List[SplitItem]] = None

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("Amount must be greater than 0")
        # Round to 2 decimal places to avoid floating point issues
        return round(v, 2)

class ExpenseSplitResponse(BaseModel):
    user_id: int
    user_name: str
    amount: Decimal

    class Config:
        from_attributes = True

class ExpenseResponse(BaseModel):
    id: int
    group_id: int
    paid_by: str = Field(..., description="Name of the user who paid")
    paid_by_id: int = Field(..., alias="paid_by_user_id")
    amount: Decimal
    description: str
    split_type: str
    is_settlement: bool
    created_at: datetime
    splits: List[ExpenseSplitResponse]

    class Config:
        from_attributes = True
        populate_by_name = True

# --- Settlement Schemas ---
class SettlementCreate(BaseModel):
    group_id: int
    payer_id: int
    receiver_id: int
    amount: Decimal = Field(..., gt=0, description="Settlement amount must be greater than 0")

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("Amount must be greater than 0")
        return round(v, 2)

# --- Balance Schemas ---
class DebtResponse(BaseModel):
    from_user: str
    to_user: str
    amount: Decimal
