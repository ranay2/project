from typing import Optional
from app.repositories.data_access import DataAccessRepository, NotFoundError
from app.repositories.file_storage import FileValidationError, get_photo_disk_path, save_report_photo


class AuthorizationError(Exception):
    pass


class LostReportsService:
    def __init__(self, repo: DataAccessRepository):
        self.repo = repo

    def submit_report(
        self,
        passenger_id: int,
        category: str,
        color: str,
        description: str,
        location: str,
        lost_date: str,
        photo_filename: Optional[str] = None,
        photo_content_type: Optional[str] = None,
        photo_bytes: Optional[bytes] = None,
    ) -> dict:
        user = self.repo.get_user_by_id(passenger_id)
        if not user:
            raise NotFoundError("Passenger not found")

        photo_path = None
        if photo_bytes:
            photo_path = save_report_photo(photo_filename or "photo.jpg", photo_content_type or "", photo_bytes)

        report = self.repo.create_lost_report(
            passenger_id=passenger_id,
            category=category.strip(),
            color=color.strip(),
            description=description.strip(),
            location=location.strip(),
            lost_date=lost_date.strip(),
            photo_path=photo_path,
            recipient_email=user.email,
        )
        return self._serialize_report(report)

    def list_reports(
        self,
        user_id: int,
        role: str,
        category: Optional[str] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
    ) -> list[dict]:
        pid = user_id if role == "Passenger" else None
        reports = self.repo.list_reports(passenger_id=pid, category=category, status=status, search=search)
        return [self._serialize_report(r) for r in reports]

    def get_report_detail(self, report_id: int, user_id: int, role: str) -> dict:
        report = self.repo.get_report_by_id(report_id)
        if not report:
            raise NotFoundError("Lost report not found")
        if role == "Passenger" and report.passenger_id != user_id:
            raise AuthorizationError("Access denied: cannot view another passenger's case")

        history = self.repo.get_report_history(report_id)
        matches = self.repo.get_matches_for_report(report_id)
        data = self._serialize_report(report)
        data["history"] = [
            {
                "id": h.id,
                "previous_status": h.previous_status,
                "new_status": h.new_status,
                "changed_by": h.changed_by,
                "note": h.note,
                "timestamp": h.timestamp.isoformat(),
            }
            for h in history
        ]
        data["matches"] = [
            {
                "id": m.id,
                "found_item_id": m.found_item_id,
                "similarity_score": m.similarity_score,
                "claim_details": m.claim_details,
                "verification_outcome": m.verification_outcome,
            }
            for m in matches
        ]
        return data

    def submit_claim(
        self,
        report_id: int,
        passenger_id: int,
        claim_details: str,
        match_id: Optional[int] = None,
        found_item_id: Optional[int] = None,
    ) -> dict:
        report = self.repo.get_report_by_id(report_id)
        if not report:
            raise NotFoundError("Lost report not found")
        if report.passenger_id != passenger_id:
            raise AuthorizationError("Access denied: cannot submit claim for another passenger's case")

        target_match_id = match_id
        if not target_match_id and found_item_id:
            m = self.repo.get_or_create_match(report_id, found_item_id)
            target_match_id = m.id
        if not target_match_id:
            existing = self.repo.get_matches_for_report(report_id)
            if not existing:
                raise FileValidationError("No suggested match available to claim yet")
            target_match_id = existing[0].id

        match = self.repo.submit_claim(report_id, target_match_id, passenger_id, claim_details.strip())
        return {
            "match_id": match.id,
            "report_id": match.report_id,
            "found_item_id": match.found_item_id,
            "verification_outcome": match.verification_outcome,
            "claim_details": match.claim_details,
        }

    def resolve_photo_path(self, filename: str) -> str:
        return get_photo_disk_path(filename)

    @staticmethod
    def _serialize_report(r) -> dict:
        return {
            "id": r.id,
            "case_reference": r.case_reference,
            "passenger_id": r.passenger_id,
            "category": r.category,
            "color": r.color,
            "description": r.description,
            "location": r.location,
            "lost_date": r.lost_date,
            "photo_path": r.photo_path,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }