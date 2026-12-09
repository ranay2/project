import re
from typing import Optional
from app.repositories.data_access import DataAccessRepository, NotFoundError


def _tokenize(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(w) >= 3}


def compute_match_score(report, found_item) -> float:
    score = 0.0
    if report.category.strip().lower() == found_item.category.strip().lower():
        score += 0.40

    r_color = report.color.strip().lower()
    f_color = found_item.color.strip().lower()
    if r_color == f_color:
        score += 0.20
    elif r_color in f_color or f_color in r_color:
        score += 0.10

    r_loc = report.location.strip().lower()
    f_loc = found_item.found_location.strip().lower()
    if r_loc == f_loc:
        score += 0.20
    elif r_loc in f_loc or f_loc in r_loc:
        score += 0.10

    r_words = _tokenize(report.description)
    f_words = _tokenize(found_item.description)
    if r_words and f_words:
        overlap = len(r_words & f_words) / len(r_words | f_words)
        score += min(0.20, overlap * 0.40)

    return round(min(1.0, score), 2)


class MatchingReturnsService:
    VALID_STATUSES = {"Under review", "Match suggested", "Ownership verified", "Returned", "Closed"}

    def __init__(self, repo: DataAccessRepository):
        self.repo = repo

    def get_ranked_matches(self, found_item_id: int) -> list[dict]:
        item = self.repo.get_found_item_by_id(found_item_id)
        if not item:
            raise NotFoundError("Found item not found")

        active_reports = self.repo.list_active_reports_for_matching()
        existing_matches = {m.report_id: m for m in self.repo.get_matches_for_found_item(found_item_id)}

        candidates = []
        for r in active_reports:
            score = compute_match_score(r, item)
            existing = existing_matches.get(r.id)
            candidates.append(
                {
                    "match_id": existing.id if existing else None,
                    "report_id": r.id,
                    "found_item_id": item.id,
                    "case_reference": r.case_reference,
                    "similarity_score": score,
                    "verification_outcome": existing.verification_outcome if existing else None,
                    "claim_details": existing.claim_details if existing else None,
                    "report_category": r.category,
                    "report_color": r.color,
                    "report_description": r.description,
                    "report_location": r.location,
                    "report_status": r.status,
                }
            )
        candidates.sort(key=lambda x: x["similarity_score"], reverse=True)
        return candidates

    def update_case_status(
        self,
        report_id: int,
        new_status: str,
        staff_id: int,
        found_item_id: Optional[int] = None,
        match_id: Optional[int] = None,
        note: Optional[str] = None,
    ) -> dict:
        if new_status not in self.VALID_STATUSES:
            raise ValueError(f"Invalid workflow status: {new_status}")

        score = 0.85
        if found_item_id:
            report = self.repo.get_report_by_id(report_id)
            item = self.repo.get_found_item_by_id(found_item_id)
            if report and item:
                score = compute_match_score(report, item)

        updated = self.repo.transition_case_status(
            report_id=report_id,
            new_status=new_status,
            staff_id=staff_id,
            found_item_id=found_item_id,
            match_id=match_id,
            note=note,
            score=score,
        )
        return {
            "id": updated.id,
            "case_reference": updated.case_reference,
            "status": updated.status,
        }

    def record_handover(self, match_id: int, staff_id: int) -> dict:
        ret = self.repo.record_handover_atomic(match_id=match_id, staff_id=staff_id)
        return {
            "return_id": ret.id,
            "match_id": ret.match_id,
            "found_item_id": ret.found_item_id,
            "staff_id": ret.staff_id,
            "handover_timestamp": ret.handover_timestamp.isoformat(),
        }