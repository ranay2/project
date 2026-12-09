from types import SimpleNamespace
from app.adapters.email_adapter import InMemoryMockEmailAdapter
from app.services.matching_returns import compute_match_score
from app.services.notification_worker import NotificationWorker


def test_rule_based_matching_ranks_exact_match_highest():
    found = SimpleNamespace(
        category="Electronics",
        color="Black",
        found_location="Terminal 3 - Security Check",
        description="Black ThinkPad laptop in grey sleeve",
    )
    exact_report = SimpleNamespace(
        category="Electronics",
        color="Black",
        location="Terminal 3 - Security Check",
        description="Lost my black ThinkPad laptop in grey sleeve",
    )
    weak_report = SimpleNamespace(
        category="Clothing & Accessories",
        color="Red",
        location="Gate B12 Lounge",
        description="Red winter scarf",
    )
    assert compute_match_score(exact_report, found) >= 0.90
    assert compute_match_score(weak_report, found) == 0.0


def test_notification_worker_retries_with_mock_adapter(monkeypatch):
    fake_row = SimpleNamespace(
        event_id="evt-1",
        recipient_email="passenger@airport.test",
        payload='{"subject": "Test", "body": "Hello"}',
        retry_count=0,
        status="PENDING",
    )

    class FakeRepo:
        def __init__(self, db):
            self.db = db

        def fetch_pending_outbox(self):
            return [fake_row]

        def mark_outbox_sent(self, row):
            row.status = "SENT"

        def mark_outbox_retry(self, row, error_msg, max_retries):
            row.retry_count += 1
            row.status = "PENDING"

    class FakeSession:
        def close(self):
            pass

    monkeypatch.setattr("app.services.notification_worker.DataAccessRepository", FakeRepo)

    failing_adapter = InMemoryMockEmailAdapter(should_fail=True)
    worker = NotificationWorker(lambda: FakeSession(), failing_adapter)
    assert worker.process_once() == 0
    assert fake_row.retry_count == 1
    assert fake_row.status == "PENDING"

    healthy_adapter = InMemoryMockEmailAdapter(should_fail=False)
    worker2 = NotificationWorker(lambda: FakeSession(), healthy_adapter)
    assert worker2.process_once() == 1
    assert fake_row.status == "SENT"
    assert len(healthy_adapter.sent) == 1