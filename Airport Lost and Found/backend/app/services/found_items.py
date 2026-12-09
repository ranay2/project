from typing import Optional
from app.repositories.data_access import DataAccessRepository


class FoundItemsService:
    def __init__(self, repo: DataAccessRepository):
        self.repo = repo

    def register_found_item(
        self,
        staff_id: int,
        category: str,
        color: str,
        description: str,
        found_location: str,
        found_date: str,
    ) -> dict:
        item = self.repo.create_found_item(
            staff_id=staff_id,
            category=category.strip(),
            color=color.strip(),
            description=description.strip(),
            found_location=found_location.strip(),
            found_date=found_date.strip(),
        )
        return self._serialize_item(item)

    def list_found_items(
        self,
        category: Optional[str] = None,
        color: Optional[str] = None,
        location: Optional[str] = None,
    ) -> list[dict]:
        items = self.repo.list_found_items(category=category, color=color, location=location)
        return [self._serialize_item(i) for i in items]

    @staticmethod
    def _serialize_item(i) -> dict:
        return {
            "id": i.id,
            "registered_by": i.registered_by,
            "category": i.category,
            "color": i.color,
            "description": i.description,
            "found_location": i.found_location,
            "found_date": i.found_date,
            "availability_status": i.availability_status,
            "created_at": i.created_at.isoformat(),
        }