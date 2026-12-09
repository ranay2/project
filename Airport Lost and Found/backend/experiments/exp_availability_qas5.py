"""
QAS-5 Availability (Email Outage Resilience) Experiment:
Run Phase 1 while mock-email is STOPPED (`docker compose stop mock-email`),
then START mock-email (`docker compose start mock-email`) and run Phase 2.
"""
import sys
import time
import httpx

BASE_URL = "http://localhost:8000/api/v1"
MOCK_EMAIL_URL = "http://localhost:8025/emails"


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "phase1"
    with httpx.Client(timeout=10.0) as client:
        p1 = client.post(f"{BASE_URL}/auth/login", json={"email": "passenger@airport.test", "password": "Password123!"}).json()["access_token"]
        admin = client.post(f"{BASE_URL}/auth/login", json={"email": "admin@airport.test", "password": "Password123!"}).json()["access_token"]

        if mode == "phase1":
            print("Phase 1: Submitting 3 lost-item reports while email service is DOWN...")
            for i in range(3):
                r = client.post(
                    f"{BASE_URL}/reports",
                    headers={"Authorization": f"Bearer {p1}"},
                    data={
                        "category": "Documents & IDs",
                        "color": "Green",
                        "description": f"Outage resilience test passport #{i}",
                        "location": "Terminal 1 - Arrivals",
                        "lost_date": "2026-12-09",
                    },
                )
                assert r.status_code == 201, f"Case creation failed during email outage! {r.text}"
            time.sleep(3)
            outbox = client.get(f"{BASE_URL}/admin/outbox", headers={"Authorization": f"Bearer {admin}"}).json()
            pending = [o for o in outbox if o["delivery_status"] == "PENDING"]
            print("Case updates succeeded: 3/3 (0 failures)")
            print(f"Queued PENDING outbox notifications awaiting retry: {len(pending)}")
            print("Now run: docker compose start mock-email  -> then: python exp_availability_qas5.py phase2")

        elif mode == "phase2":
            print("Phase 2: Polling outbox after email service recovery...")
            pending = []
            for _ in range(15):
                outbox = client.get(f"{BASE_URL}/admin/outbox", headers={"Authorization": f"Bearer {admin}"}).json()
                pending = [o for o in outbox if o["delivery_status"] == "PENDING"]
                if not pending:
                    break
                time.sleep(2)
            sent_emails = client.get(MOCK_EMAIL_URL).json()
            print(f"Remaining PENDING outbox rows: {len(pending)}")
            print(f"Total emails received by external email service: {sent_emails['count']}")
            assert len(pending) == 0, "Some outbox messages did not recover!"
            print("RESULT: PASS (Zero case failures during outage; all queued notifications recovered)")


if __name__ == "__main__":
    main()