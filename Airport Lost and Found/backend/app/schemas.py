from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: str
    password: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    full_name: str
    email: str
    role: str


class RoleUpdateRequest(BaseModel):
    role: str  # Passenger | Staff | Admin


class ConfigCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)


class FoundItemCreateRequest(BaseModel):
    category: str
    color: str
    description: str
    found_location: str
    found_date: str


class ClaimSubmitRequest(BaseModel):
    match_id: Optional[int] = None
    found_item_id: Optional[int] = None
    claim_details: str = Field(..., min_length=5, max_length=1000)


class CaseStatusUpdateRequest(BaseModel):
    new_status: str
    found_item_id: Optional[int] = None
    match_id: Optional[int] = None
    note: Optional[str] = None


class HandoverCreateRequest(BaseModel):
    match_id: int


class StatusUpdateOut(BaseModel):
    id: int
    previous_status: Optional[str]
    new_status: str
    changed_by: int
    note: Optional[str]
    timestamp: datetime


class MatchOut(BaseModel):
    id: Optional[int] = None
    report_id: int
    found_item_id: int
    similarity_score: float
    claim_details: Optional[str] = None
    verification_outcome: Optional[str] = None
    case_reference: Optional[str] = None
    report_category: Optional[str] = None
    report_color: Optional[str] = None
    report_description: Optional[str] = None
    report_location: Optional[str] = None
    report_status: Optional[str] = None