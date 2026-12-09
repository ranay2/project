import uuid
from fastapi.testclient import TestClient
from app.main import app


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_end_to_end_workflow_security_and_conflict_prevention():
    with TestClient(app) as client:
        # 1. Login seeded users
        p1_token = client.post(
            "/api/v1/auth/login",
            json={"email": "passenger@airport.test", "password": "Password123!"},
        ).json()["access_token"]
        p2_token = client.post(
            "/api/v1/auth/login",
            json={"email": "passenger2@airport.test", "password": "Password123!"},
        ).json()["access_token"]
        s1_token = client.post(
            "/api/v1/auth/login",
            json={"email": "staff@airport.test", "password": "Password123!"},
        ).json()["access_token"]

        unique_tag = uuid.uuid4().hex[:6]

        # 2. Passenger 1 submits a lost report
        rep_resp = client.post(
            "/api/v1/reports",
            headers=_auth_header(p1_token),
            data={
                "category": "Baggage & Suitcases",
                "color": "Blue",
                "description": f"Blue Samsonite suitcase tag {unique_tag}",
                "location": "Baggage Claim Belt 4",
                "lost_date": "2026-12-09",
            },
        )
        assert rep_resp.status_code == 201
        report_id = rep_resp.json()["id"]

        # 3. QAS-3 Security: Passenger 2 cannot read Passenger 1's report
        idor_resp = client.get(f"/api/v1/reports/{report_id}", headers=_auth_header(p2_token))
        assert idor_resp.status_code == 403
        assert idor_resp.json()["error_code"] == "FORBIDDEN_RESOURCE"

        # 4. Staff registers matching found item & retrieves ranked matches
        item_resp = client.post(
            "/api/v1/found-items",
            headers=_auth_header(s1_token),
            json={
                "category": "Baggage & Suitcases",
                "color": "Blue",
                "description": f"Blue Samsonite hard-shell suitcase {unique_tag}",
                "found_location": "Baggage Claim Belt 4",
                "found_date": "2026-12-09",
            },
        )
        assert item_resp.status_code == 201
        item_id = item_resp.json()["id"]

        matches = client.get(f"/api/v1/found-items/{item_id}/matches", headers=_auth_header(s1_token)).json()
        assert any(m["report_id"] == report_id for m in matches)

        # 5. Staff suggests match, Passenger claims, Staff verifies ownership, Staff records handover
        suggest = client.patch(
            f"/api/v1/cases/{report_id}/status",
            headers=_auth_header(s1_token),
            json={"new_status": "Match suggested", "found_item_id": item_id},
        )
        assert suggest.status_code == 200

        claim = client.post(
            f"/api/v1/reports/{report_id}/claims",
            headers=_auth_header(p1_token),
            json={"found_item_id": item_id, "claim_details": f"Contains red ribbon and tag {unique_tag}"},
        )
        assert claim.status_code == 201
        match_id = claim.json()["match_id"]

        verify = client.patch(
            f"/api/v1/cases/{report_id}/status",
            headers=_auth_header(s1_token),
            json={"new_status": "Ownership verified", "match_id": match_id},
        )
        assert verify.status_code == 200

        handover1 = client.post("/api/v1/handovers", headers=_auth_header(s1_token), json={"match_id": match_id})
        assert handover1.status_code == 201

        # 6. QAS-2 Consistency: Second handover for the same item must return 409 Conflict
        handover2 = client.post("/api/v1/handovers", headers=_auth_header(s1_token), json={"match_id": match_id})
        assert handover2.status_code == 409
        assert handover2.json()["error_code"] == "CONFLICT_ALREADY_ALLOCATED"