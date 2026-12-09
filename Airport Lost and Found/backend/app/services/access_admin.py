import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone
import jwt
from app.config import settings
from app.repositories.data_access import ConflictError, DataAccessRepository


class AuthenticationError(Exception):
    pass


class ValidationError(Exception):
    pass


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
    return f"{salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_hex, dk_hex = stored_hash.split("$", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(dk_hex)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def create_access_token(user_id: int, role: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode({"sub": str(user_id), "role": role, "exp": exp}, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except Exception as exc:
        raise AuthenticationError("Invalid or expired authentication token") from exc


class AccessAdminService:
    VALID_ROLES = {"Passenger", "Staff", "Admin"}

    def __init__(self, repo: DataAccessRepository):
        self.repo = repo

    def register_passenger(self, full_name: str, email: str, password: str) -> dict:
        clean_email = email.strip().lower()
        if self.repo.get_user_by_email(clean_email):
            raise ConflictError("An account with this email already exists")
        user = self.repo.create_user(full_name.strip(), clean_email, hash_password(password), role="Passenger")
        token = create_access_token(user.id, user.role)
        return {
            "access_token": token,
            "token_type": "bearer",
            "user_id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role,
        }

    def login(self, email: str, password: str) -> dict:
        user = self.repo.get_user_by_email(email.strip().lower())
        if not user or not verify_password(password, user.password_hash):
            raise AuthenticationError("Invalid email or password")
        token = create_access_token(user.id, user.role)
        return {
            "access_token": token,
            "token_type": "bearer",
            "user_id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role,
        }

    def get_user_by_id(self, user_id: int):
        return self.repo.get_user_by_id(user_id)

    def list_users(self):
        return [
            {"id": u.id, "full_name": u.full_name, "email": u.email, "role": u.role}
            for u in self.repo.list_users()
        ]

    def update_user_role(self, user_id: int, role: str):
        if role not in self.VALID_ROLES:
            raise ValidationError(f"Role must be one of {sorted(self.VALID_ROLES)}")
        u = self.repo.update_user_role(user_id, role)
        return {"id": u.id, "full_name": u.full_name, "email": u.email, "role": u.role}

    def list_categories(self):
        return [{"id": c.id, "name": c.name} for c in self.repo.list_categories()]

    def add_category(self, name: str):
        c = self.repo.add_category(name.strip())
        return {"id": c.id, "name": c.name}

    def list_locations(self):
        return [{"id": loc.id, "name": loc.name} for loc in self.repo.list_locations()]

    def add_location(self, name: str):
        loc = self.repo.add_location(name.strip())
        return {"id": loc.id, "name": loc.name}

    def list_outbox(self):
        return [
            {
                "id": o.id,
                "event_id": o.event_id,
                "case_id": o.case_id,
                "recipient_email": o.recipient_email,
                "event_type": o.event_type,
                "delivery_status": o.delivery_status,
                "retry_count": o.retry_count,
                "last_error": o.last_error,
            }
            for o in self.repo.list_outbox()
        ]

    def seed_defaults(self):
        for cat in ["Electronics", "Baggage & Suitcases", "Documents & IDs", "Jewelry & Watches", "Clothing & Accessories"]:
            self.repo.add_category(cat)
        for loc in [
            "Terminal 1 - Arrivals",
            "Terminal 2 - Departures",
            "Terminal 3 - Security Check",
            "Baggage Claim Belt 4",
            "Gate B12 Lounge",
        ]:
            self.repo.add_location(loc)

        demo_users = [
            ("Sara Ali (Passenger)", "passenger@airport.test", "Passenger"),
            ("Omar Hassan (Passenger 2)", "passenger2@airport.test", "Passenger"),
            ("Karim Nabil (Staff)", "staff@airport.test", "Staff"),
            ("Nour Tarek (Staff 2)", "staff2@airport.test", "Staff"),
            ("Mona Adel (Admin)", "admin@airport.test", "Admin"),
        ]
        seeded_users = {}
        for name, email, role in demo_users:
            u = self.repo.get_user_by_email(email)
            if not u:
                u = self.repo.create_user(name, email, hash_password("Password123!"), role=role)
            seeded_users[email] = u

        if not self.repo.list_reports():
            p1 = seeded_users["passenger@airport.test"]
            self.repo.create_lost_report(
                passenger_id=p1.id,
                category="Electronics",
                color="Black",
                description="Black Lenovo ThinkPad laptop inside a grey sleeve",
                location="Terminal 3 - Security Check",
                lost_date="2026-12-08",
                photo_path=None,
                recipient_email=p1.email,
            )
        if not self.repo.list_found_items():
            s1 = seeded_users["staff@airport.test"]
            self.repo.create_found_item(
                staff_id=s1.id,
                category="Electronics",
                color="Black",
                description="Black ThinkPad laptop found in grey padded sleeve near tray belt",
                found_location="Terminal 3 - Security Check",
                found_date="2026-12-08",
            )