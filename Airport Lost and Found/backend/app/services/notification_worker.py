import asyncio
import json
import logging
from app.adapters.email_adapter import EmailAdapter
from app.config import settings
from app.repositories.data_access import DataAccessRepository

logger = logging.getLogger("notification_worker")


class NotificationWorker:
    def __init__(self, session_factory, email_adapter: EmailAdapter):
        self.session_factory = session_factory
        self.email_adapter = email_adapter

    def process_once(self) -> int:
        sent_count = 0
        db = self.session_factory()
        try:
            repo = DataAccessRepository(db)
            pending = repo.fetch_pending_outbox()
            for row in pending:
                try:
                    payload = json.loads(row.payload)
                    self.email_adapter.send(
                        event_id=row.event_id,
                        recipient_email=row.recipient_email,
                        subject=payload.get("subject", "Airport Lost & Found Update"),
                        body=payload.get("body", ""),
                    )
                    repo.mark_outbox_sent(row)
                    sent_count += 1
                except Exception as exc:
                    logger.warning("Outbox event %s delivery failed (retry #%s): %s", row.event_id, row.retry_count + 1, exc)
                    repo.mark_outbox_retry(row, str(exc), settings.OUTBOX_MAX_RETRIES)
        finally:
            db.close()
        return sent_count

    async def run_forever(self, stop_event: asyncio.Event):
        while not stop_event.is_set():
            try:
                await asyncio.to_thread(self.process_once)
            except Exception as exc:
                logger.error("Notification worker loop error: %s", exc)
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=settings.OUTBOX_POLL_SECONDS)
            except asyncio.TimeoutError:
                pass