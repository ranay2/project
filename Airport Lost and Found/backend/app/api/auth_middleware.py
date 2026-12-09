import logging
from fastapi import Depends, Header
from sqlalchemy.orm import Session
from app.database import get_db
from app.repositories.data_access import DataAccessRepository
from app.services.access_admin import AccessAdminService, AuthenticationError, decode_access_token
from app.services.lost_reports import AuthorizationError

logger = logging.getLogger("security_audit")


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    if not authorization or not authorization.startswith("Bearer "):
        raise AuthenticationError("Missing bearer authentication token")
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_access_token(token)
    user_id = int(payload["sub"])
    service = AccessAdminService(DataAccessRepository(db))
    user = service.get_user_by_id(user_id)
    if not user:
        raise AuthenticationError("Authenticated user no longer exists")
    return user


def require_roles(*allowed_roles: str):
    def _checker(current_user=Depends(get_current_user)):
        if current_user.role not in allowed_roles:
            logger.warning(
                "FORBIDDEN_ROLE user_id=%s role=%s required=%s",
                current_user.id,
                current_user.role,
                allowed_roles,
            )
            raise AuthorizationError("Insufficient role permissions for this resource")
        return current_user

    return _checker