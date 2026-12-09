import logging
import os
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.api.auth_middleware import get_current_user, require_roles
from app.database import get_db
from app.repositories.data_access import DataAccessRepository, NotFoundError
from app.schemas import (
    CaseStatusUpdateRequest,
    ClaimSubmitRequest,
    ConfigCreateRequest,
    FoundItemCreateRequest,
    HandoverCreateRequest,
    LoginRequest,
    RegisterRequest,
    RoleUpdateRequest,
)
from app.services.access_admin import AccessAdminService
from app.services.found_items import FoundItemsService
from app.services.lost_reports import AuthorizationError, LostReportsService
from app.services.matching_returns import MatchingReturnsService

router = APIRouter(prefix="/api/v1")
security_logger = logging.getLogger("security_audit")


@router.get("/health")
def health():
    return {"status": "ok"}


@router.post("/auth/register", status_code=201)
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    svc = AccessAdminService(DataAccessRepository(db))
    return svc.register_passenger(req.full_name, req.email, req.password)


@router.post("/auth/login")
def login(req: LoginRequest, db: Session = Depends(get_db)):
    svc = AccessAdminService(DataAccessRepository(db))
    return svc.login(req.email, req.password)


@router.post("/reports", status_code=201)
async def create_report(
    category: str = Form(...),
    color: str = Form(...),
    description: str = Form(...),
    location: str = Form(...),
    lost_date: str = Form(...),
    photo: Optional[UploadFile] = File(default=None),
    current_user=Depends(require_roles("Passenger")),
    db: Session = Depends(get_db),
):
    photo_bytes = await photo.read() if photo and photo.filename else None
    svc = LostReportsService(DataAccessRepository(db))
    return svc.submit_report(
        passenger_id=current_user.id,
        category=category,
        color=color,
        description=description,
        location=location,
        lost_date=lost_date,
        photo_filename=photo.filename if photo else None,
        photo_content_type=photo.content_type if photo else None,
        photo_bytes=photo_bytes,
    )


@router.get("/reports")
def list_reports(
    category: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = LostReportsService(DataAccessRepository(db))
    return svc.list_reports(current_user.id, current_user.role, category=category, status=status, search=search)


@router.get("/reports/{report_id}")
def get_report(
    report_id: int,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = LostReportsService(DataAccessRepository(db))
    try:
        return svc.get_report_detail(report_id, current_user.id, current_user.role)
    except AuthorizationError as exc:
        security_logger.warning("FORBIDDEN_RECORD user_id=%s target_report=%s", current_user.id, report_id)
        raise exc


@router.post("/reports/{report_id}/claims", status_code=201)
def submit_claim(
    report_id: int,
    req: ClaimSubmitRequest,
    current_user=Depends(require_roles("Passenger")),
    db: Session = Depends(get_db),
):
    svc = LostReportsService(DataAccessRepository(db))
    return svc.submit_claim(
        report_id=report_id,
        passenger_id=current_user.id,
        claim_details=req.claim_details,
        match_id=req.match_id,
        found_item_id=req.found_item_id,
    )


@router.get("/uploads/{filename}")
def get_uploaded_photo(filename: str, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    svc = LostReportsService(DataAccessRepository(db))
    path = svc.resolve_photo_path(filename)
    if not os.path.exists(path):
        raise NotFoundError("Photo not found")
    return FileResponse(path)


@router.post("/found-items", status_code=201)
def create_found_item(
    req: FoundItemCreateRequest,
    current_user=Depends(require_roles("Staff", "Admin")),
    db: Session = Depends(get_db),
):
    svc = FoundItemsService(DataAccessRepository(db))
    return svc.register_found_item(
        staff_id=current_user.id,
        category=req.category,
        color=req.color,
        description=req.description,
        found_location=req.found_location,
        found_date=req.found_date,
    )


@router.get("/found-items")
def list_found_items(
    category: Optional[str] = None,
    color: Optional[str] = None,
    location: Optional[str] = None,
    current_user=Depends(require_roles("Staff", "Admin")),
    db: Session = Depends(get_db),
):
    svc = FoundItemsService(DataAccessRepository(db))
    return svc.list_found_items(category=category, color=color, location=location)


@router.get("/found-items/{item_id}/matches")
def get_matches(
    item_id: int,
    current_user=Depends(require_roles("Staff", "Admin")),
    db: Session = Depends(get_db),
):
    svc = MatchingReturnsService(DataAccessRepository(db))
    return svc.get_ranked_matches(item_id)


@router.patch("/cases/{report_id}/status")
def update_case_status(
    report_id: int,
    req: CaseStatusUpdateRequest,
    current_user=Depends(require_roles("Staff", "Admin")),
    db: Session = Depends(get_db),
):
    svc = MatchingReturnsService(DataAccessRepository(db))
    return svc.update_case_status(
        report_id=report_id,
        new_status=req.new_status,
        staff_id=current_user.id,
        found_item_id=req.found_item_id,
        match_id=req.match_id,
        note=req.note,
    )


@router.post("/handovers", status_code=201)
def create_handover(
    req: HandoverCreateRequest,
    current_user=Depends(require_roles("Staff", "Admin")),
    db: Session = Depends(get_db),
):
    svc = MatchingReturnsService(DataAccessRepository(db))
    return svc.record_handover(match_id=req.match_id, staff_id=current_user.id)


@router.get("/config/categories")
def list_categories(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    return AccessAdminService(DataAccessRepository(db)).list_categories()


@router.post("/config/categories", status_code=201)
def add_category(
    req: ConfigCreateRequest,
    current_user=Depends(require_roles("Admin")),
    db: Session = Depends(get_db),
):
    return AccessAdminService(DataAccessRepository(db)).add_category(req.name)


@router.get("/config/locations")
def list_locations(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    return AccessAdminService(DataAccessRepository(db)).list_locations()


@router.post("/config/locations", status_code=201)
def add_location(
    req: ConfigCreateRequest,
    current_user=Depends(require_roles("Admin")),
    db: Session = Depends(get_db),
):
    return AccessAdminService(DataAccessRepository(db)).add_location(req.name)


@router.get("/admin/users")
def list_users(current_user=Depends(require_roles("Admin")), db: Session = Depends(get_db)):
    return AccessAdminService(DataAccessRepository(db)).list_users()


@router.patch("/admin/users/{user_id}/role")
def update_role(
    user_id: int,
    req: RoleUpdateRequest,
    current_user=Depends(require_roles("Admin")),
    db: Session = Depends(get_db),
):
    return AccessAdminService(DataAccessRepository(db)).update_user_role(user_id, req.role)


@router.get("/admin/outbox")
def list_outbox(current_user=Depends(require_roles("Staff", "Admin")), db: Session = Depends(get_db)):
    return AccessAdminService(DataAccessRepository(db)).list_outbox()