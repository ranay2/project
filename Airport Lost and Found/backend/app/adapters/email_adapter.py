from abc import ABC, abstractmethod
import httpx
from app.config import settings


class EmailAdapter(ABC):
    @abstractmethod
    def send(self, event_id: str, recipient_email: str, subject: str, body: str) -> None:
        """Send an email or raise an exception on transient/permanent failure."""


class HttpEmailAdapter(EmailAdapter):
    def __init__(self, endpoint_url: str | None = None):
        self.endpoint_url = endpoint_url or settings.EMAIL_SERVICE_URL

    def send(self, event_id: str, recipient_email: str, subject: str, body: str) -> None:
        with httpx.Client(timeout=3.0) as client:
            resp = client.post(
                self.endpoint_url,
                json={
                    "event_id": event_id,
                    "recipient_email": recipient_email,
                    "subject": subject,
                    "body": body,
                },
            )
            resp.raise_for_status()


class InMemoryMockEmailAdapter(EmailAdapter):
    """Used in automated tests (QAS-8) so zero real emails are ever sent."""

    def __init__(self, should_fail: bool = False):
        self.should_fail = should_fail
        self.sent: list[dict] = []

    def send(self, event_id: str, recipient_email: str, subject: str, body: str) -> None:
        if self.should_fail:
            raise RuntimeError("Simulated external email outage")
        self.sent.append(
            {
                "event_id": event_id,
                "recipient_email": recipient_email,
                "subject": subject,
                "body": body,
            }
        )