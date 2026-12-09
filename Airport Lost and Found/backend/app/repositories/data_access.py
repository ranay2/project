import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.models import (
    Category,
    FoundItem,
    ItemReturn,
    Location,
    LostReport,
    Match,
    NotificationOutbox,
    StatusUpdate,
    User,
)


class ConflictError(Exception):
    pass


class NotFoundError(Exception):
    pass


class DataAccessRepository:
    def __init__(self, db: Session):
        self.db = db

    # --- Users & Config ---
    def get_user_by_email(self, email: str) -> Optional[User]:
        return self.db.query(User).filter(User.email == email).first()

    def get_user_by_id(self, user_id: int) -> Optional[User]:
        return self.db.query(User).filter(User.id == user_id).first()

    def list_users(self) -> list[User]:
        return self.db.query(User).order_by(User.id.asc()).all()

    def create_user(self, full_name: str, email: str, password_hash: str, role: str = "Passenger") -> User:
        user = User(full_name=full_name, email=email, password_hash=password_hash, role=role)
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def update_user_role(self, user_id: int, role: str) -> User:
        user = self.get_user_by_id(user_id)
        if not user:
            raise NotFoundError("User not found")
        user.role = role
        self.db.commit()
        self.db.refresh(user)
        return user

    def list_categories(self) -> list[Category]:
        return self.db.query(Category).order_by(Category.name.asc()).all()

    def add_category(self, name: str) -> Category:
        existing = self.db.query(Category).filter(Category.name == name).first()
        if existing:
            return existing
        cat = Category(name=name)
        self.db.add(cat)
        self.db.commit()
        self.db.refresh(cat)
        return cat

    def list_locations(self) -> list[Location]:
        return self.db.query(Location).order_by(Location.name.asc()).all()

    def add_location(self, name: str) -> Location:
        existing = self.db.query(Location).filter(Location.name == name).first()
        if existing:
            return existing
        loc = Location(name=name)
        self.db.add(loc)
        self.db.commit()
        self.db.refresh(loc)
        return loc

    # --- Lost Reports & Status History ---
    def create_lost_report(
        self,
        passenger_id: int,
        category: str,
        color: str,
        description: str,
        location: str,
        lost_date: str,
        photo_path: Optional[str],
        recipient_email: str,
    ) -> LostReport:
        case_ref = f"CASE-{uuid.uuid4().hex[:8].upper()}"
        report = LostReport(
            case_reference=case_ref,
            passenger_id=passenger_id,
            category=category,
            color=color,
            description=description,
            location=location,
            lost_date=lost_date,
            photo_path=photo_path,
            status="Reported",
        )
        self.db.add(report)
        self.db.flush()

        self.db.add(
            StatusUpdate(
                report_id=report.id,
                previous_status=None,
                new_status="Reported",
                changed_by=passenger_id,
                note="Initial lost-item report submitted",
            )
        )
        self._enqueue_outbox_in_tx(
            case_id=report.id,
            recipient_email=recipient_email,
            event_type="REPORT_SUBMITTED",
            payload={
                "subject": f"Lost Property Report Received ({case_ref})",
                "body": f"Your report {case_ref} for a {color} {category} has been logged.",
            },
        )
        self.db.commit()
        self.db.refresh(report)
        return report

    def list_reports(
        self,
        passenger_id: Optional[int] = None,
        category: Optional[str] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
    ) -> list[LostReport]:
        q = self.db.query(LostReport)
        if passenger_id is not None:
            q = q.filter(LostReport.passenger_id == passenger_id)
        if category:
            q = q.filter(LostReport.category == category)
        if status:
            q = q.filter(LostReport.status == status)
        if search:
            like = f"%{search}%"
            q = q.filter(
                (LostReport.description.ilike(like))
                | (LostReport.case_reference.ilike(like))
                | (LostReport.color.ilike(like))
            )
        return q.order_by(LostReport.created_at.desc()).all()

    def get_report_by_id(self, report_id: int) -> Optional[LostReport]:
        return self.db.query(LostReport).filter(LostReport.id == report_id).first()

    def get_report_history(self, report_id: int) -> list[StatusUpdate]:
        return (
            self.db.query(StatusUpdate)
            .filter(StatusUpdate.report_id == report_id)
            .order_by(StatusUpdate.timestamp.asc())
            .all()
        )

    def get_matches_for_report(self, report_id: int) -> list[Match]:
        return (
            self.db.query(Match)
            .filter(Match.report_id == report_id)
            .order_by(Match.similarity_score.desc())
            .all()
        )

    # --- Found Items ---
    def create_found_item(
        self,
        staff_id: int,
        category: str,
        color: str,
        description: str,
        found_location: str,
        found_date: str,
    ) -> FoundItem:
        item = FoundItem(
            registered_by=staff_id,
            category=category,
            color=color,
            description=description,
            found_location=found_location,
            found_date=found_date,
            availability_status="Available",
        )
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)
        return item

    def list_found_items(
        self,
        category: Optional[str] = None,
        color: Optional[str] = None,
        location: Optional[str] = None,
    ) -> list[FoundItem]:
        q = self.db.query(FoundItem)
        if category:
            q = q.filter(FoundItem.category == category)
        if color:
            q = q.filter(FoundItem.color.ilike(f"%{color}%"))
        if location:
            q = q.filter(FoundItem.found_location == location)
        return q.order_by(FoundItem.created_at.desc()).all()

    def get_found_item_by_id(self, item_id: int) -> Optional[FoundItem]:
        return self.db.query(FoundItem).filter(FoundItem.id == item_id).first()

    def list_active_reports_for_matching(self) -> list[LostReport]:
        return (
            self.db.query(LostReport)
            .filter(LostReport.status.in_(["Reported", "Under review", "Match suggested", "Claim pending"]))
            .all()
        )

    # --- Claims, Atomic Reservation & Handover ---
    def get_or_create_match(self, report_id: int, found_item_id: int, score: float = 0.8) -> Match:
        existing = (
            self.db.query(Match)
            .filter(Match.report_id == report_id, Match.found_item_id == found_item_id)
            .first()
        )
        if existing:
            return existing
        match = Match(
            report_id=report_id,
            found_item_id=found_item_id,
            similarity_score=score,
            verification_outcome="Suggested",
        )
        self.db.add(match)
        self.db.commit()
        self.db.refresh(match)
        return match

    def get_match_by_id(self, match_id: int) -> Optional[Match]:
        return self.db.query(Match).filter(Match.id == match_id).first()

    def submit_claim(self, report_id: int, match_id: int, passenger_id: int, claim_details: str) -> Match:
        report = self.get_report_by_id(report_id)
        match = self.get_match_by_id(match_id)
        if not report or not match or match.report_id != report_id:
            raise NotFoundError("Report or match not found")

        prev_status = report.status
        match.claim_details = claim_details
        match.verification_outcome = "Claimed"
        report.status = "Claim pending"

        self.db.add(
            StatusUpdate(
                report_id=report.id,
                previous_status=prev_status,
                new_status="Claim pending",
                changed_by=passenger_id,
                note="Passenger submitted ownership claim",
            )
        )
        self.db.commit()
        self.db.refresh(match)
        return match

    def transition_case_status(
        self,
        report_id: int,
        new_status: str,
        staff_id: int,
        found_item_id: Optional[int] = None,
        match_id: Optional[int] = None,
        note: Optional[str] = None,
        score: float = 0.85,
    ) -> LostReport:
        report = self.get_report_by_id(report_id)
        if not report:
            raise NotFoundError("Lost report not found")

        passenger = self.get_user_by_id(report.passenger_id)
        prev_status = report.status

        if new_status == "Match suggested":
            if not found_item_id:
                raise ValueError("found_item_id is required when suggesting a match")
            item = self.get_found_item_by_id(found_item_id)
            if not item:
                raise NotFoundError("Found item not found")
            existing = (
                self.db.query(Match)
                .filter(Match.report_id == report.id, Match.found_item_id == found_item_id)
                .first()
            )
            if not existing:
                self.db.add(
                    Match(
                        report_id=report.id,
                        found_item_id=found_item_id,
                        similarity_score=score,
                        verification_outcome="Suggested",
                    )
                )

        if new_status == "Ownership verified":
            # ADR-005: Atomic item reservation inside a single DB transaction with row lock
            target_match = self.get_match_by_id(match_id) if match_id else None
            if not target_match and found_item_id:
                target_match = (
                    self.db.query(Match)
                    .filter(Match.report_id == report.id, Match.found_item_id == found_item_id)
                    .first()
                )
                if not target_match:
                    target_match = Match(
                        report_id=report.id,
                        found_item_id=found_item_id,
                        similarity_score=score,
                        verification_outcome="Suggested",
                    )
                    self.db.add(target_match)
                    self.db.flush()
            if not target_match or target_match.report_id != report.id:
                raise NotFoundError("Valid match record is required for ownership verification")

            locked_item = (
                self.db.query(FoundItem)
                .filter(FoundItem.id == target_match.found_item_id)
                .with_for_update()
                .first()
            )
            if not locked_item:
                raise NotFoundError("Found item not found")
            if locked_item.availability_status != "Available":
                self.db.rollback()
                raise ConflictError("Found item is already reserved or returned to another claimant")

            locked_item.availability_status = "Reserved"
            target_match.verification_outcome = "Verified"

        report.status = new_status
        self.db.add(
            StatusUpdate(
                report_id=report.id,
                previous_status=prev_status,
                new_status=new_status,
                changed_by=staff_id,
                note=note or f"Status updated to {new_status}",
            )
        )
        if passenger:
            self._enqueue_outbox_in_tx(
                case_id=report.id,
                recipient_email=passenger.email,
                event_type=f"CASE_{new_status.upper().replace(' ', '_')}",
                payload={
                    "subject": f"Case {report.case_reference} Update: {new_status}",
                    "body": f"Your lost-property case {report.case_reference} is now '{new_status}'.",
                },
            )
        self.db.commit()
        self.db.refresh(report)
        return report

    def record_handover_atomic(self, match_id: int, staff_id: int) -> ItemReturn:
        match = self.get_match_by_id(match_id)
        if not match:
            raise NotFoundError("Match not found")
        report = self.get_report_by_id(match.report_id)
        if not report:
            raise NotFoundError("Lost report not found")

        # QAS-2: Acquire exclusive row lock on the FoundItem
        locked_item = (
            self.db.query(FoundItem)
            .filter(FoundItem.id == match.found_item_id)
            .with_for_update()
            .first()
        )
        if not locked_item:
            raise NotFoundError("Found item not found")

        if locked_item.availability_status == "Returned":
            self.db.rollback()
            raise ConflictError("Found item has already been returned")

        if locked_item.availability_status == "Reserved" and match.verification_outcome != "Verified":
            self.db.rollback()
            raise ConflictError("Found item is already reserved for a different verified case")

        locked_item.availability_status = "Returned"
        match.verification_outcome = "Verified"

        item_return = ItemReturn(
            match_id=match.id,
            found_item_id=locked_item.id,
            staff_id=staff_id,
        )
        self.db.add(item_return)

        prev = report.status
        report.status = "Closed"
        self.db.add(
            StatusUpdate(
                report_id=report.id,
                previous_status=prev,
                new_status="Returned",
                changed_by=staff_id,
                note=f"Item #{locked_item.id} handed over to passenger",
            )
        )
        self.db.add(
            StatusUpdate(
                report_id=report.id,
                previous_status="Returned",
                new_status="Closed",
                changed_by=staff_id,
                note="Case closed after verified handover",
            )
        )

        passenger = self.get_user_by_id(report.passenger_id)
        if passenger:
            self._enqueue_outbox_in_tx(
                case_id=report.id,
                recipient_email=passenger.email,
                event_type="ITEM_RETURNED",
                payload={
                    "subject": f"Item Handover Completed ({report.case_reference})",
                    "body": f"Your item for case {report.case_reference} has been handed over and the case is now closed.",
                },
            )

        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise ConflictError("Found item was concurrently allocated")

        self.db.refresh(item_return)
        return item_return

    # --- Notification Outbox ---
    def _enqueue_outbox_in_tx(self, case_id: int, recipient_email: str, event_type: str, payload: dict) -> None:
        self.db.add(
            NotificationOutbox(
                event_id=uuid.uuid4().hex,
                case_id=case_id,
                recipient_email=recipient_email,
                event_type=event_type,
                payload=json.dumps(payload),
                delivery_status="PENDING",
                retry_count=0,
                next_retry_time=datetime.now(timezone.utc),
            )
        )

    def fetch_pending_outbox(self, limit: int = 20) -> list[NotificationOutbox]:
        now = datetime.now(timezone.utc)
        return (
            self.db.query(NotificationOutbox)
            .filter(
                NotificationOutbox.delivery_status == "PENDING",
                NotificationOutbox.next_retry_time <= now,
            )
            .order_by(NotificationOutbox.created_at.asc())
            .limit(limit)
            .all()
        )

    def mark_outbox_sent(self, row: NotificationOutbox) -> None:
        row.delivery_status = "SENT"
        row.last_error = None
        self.db.commit()

    def mark_outbox_retry(self, row: NotificationOutbox, error_msg: str, max_retries: int) -> None:
        row.retry_count += 1
        row.last_error = error_msg[:500]
        if row.retry_count >= max_retries:
            row.delivery_status = "FAILED"
        else:
            delay_seconds = min(300, 2 ** row.retry_count)  # Exponential backoff
            row.next_retry_time = datetime.now(timezone.utc) + timedelta(seconds=delay_seconds)
        self.db.commit()

    def list_outbox(self) -> list[NotificationOutbox]:
        return self.db.query(NotificationOutbox).order_by(NotificationOutbox.id.desc()).limit(100).all()


def get_matches_for_found_item(self, found_item_id: int) -> list[Match]:
        return self.db.query(Match).filter(Match.found_item_id == found_item_id).all()