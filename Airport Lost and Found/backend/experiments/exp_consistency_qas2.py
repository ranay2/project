"""
QAS-2 Consistency Evidence Experiment:
Simulates 50 concurrent verification/handover requests competing for the SAME FoundItem.
Expected: Exactly 1 succeeds (201) and 49 fail cleanly with 409 CONFLICT_ALREADY_ALLOCATED.
"""
import asyncio
import uuid
import httpx

BASE_URL = "http://localhost:8000/api/v1"


async def main():
    async with httpx.AsyncClient(timeout=15.0) as client:
        p1 = (await client.post(f"{BASE_URL}/auth/login", json={"email": "passenger@airport.test", "password": "Password123!"})).json()["access_token"]
        p2 = (await client.post(f"{BASE_URL}/auth/login", json={"email": "passenger2@airport.test", "password": "Password123!"})).json()["access_token"]
        s1 = (await client.post(f"{BASE_URL}/auth/login", json={"email": "staff@airport.test", "password": "Password123!"})).json()["access_token"]

        tag = uuid.uuid4().hex[:6]
        item = (
            await client.post(
                f"{BASE_URL}/found-items",
                headers={"Authorization": f"Bearer {s1}"},
                json={
                    "category": "Electronics",
                    "color": "Silver",
                    "description": f"Silver tablet race-test {tag}",
                    "found_location": "Gate B12 Lounge",
                    "found_date": "2026-12-09",
                },
            )
        ).json()
        item_id = item["id"]

        r1 = (
            await client.post(
                f"{BASE_URL}/reports",
                headers={"Authorization": f"Bearer {p1}"},
                data={"category": "Electronics", "color": "Silver", "description": f"Tablet A {tag}", "location": "Gate B12 Lounge", "lost_date": "2026-12-09"},
            )
        ).json()["id"]
        r2 = (
            await client.post(
                f"{BASE_URL}/reports",
                headers={"Authorization": f"Bearer {p2}"},
                data={"category": "Electronics", "color": "Silver", "description": f"Tablet B {tag}", "location": "Gate B12 Lounge", "lost_date": "2026-12-09"},
            )
        ).json()["id"]

        c1 = (await client.post(f"{BASE_URL}/reports/{r1}/claims", headers={"Authorization": f"Bearer {p1}"}, json={"found_item_id": item_id, "claim_details": "My serial ends in 111"})).json()["match_id"]
        c2 = (await client.post(f"{BASE_URL}/reports/{r2}/claims", headers={"Authorization": f"Bearer {p2}"}, json={"found_item_id": item_id, "claim_details": "My serial ends in 222"})).json()["match_id"]

        async def attempt_handover(match_id: int):
            resp = await client.post(
                f"{BASE_URL}/handovers",
                headers={"Authorization": f"Bearer {s1}"},
                json={"match_id": match_id},
            )
            return resp.status_code

        tasks = [attempt_handover(c1 if i % 2 == 0 else c2) for i in range(50)]
        results = await asyncio.gather(*tasks)

        created = results.count(201)
        conflicts = results.count(409)
        others = [r for r in results if r not in (201, 409)]

        print("=== QAS-2 Consistency Experiment (50 Concurrent Handovers) ===")
        print(f"201 Created (Allocated): {created}")
        print(f"409 Conflict (Rejected): {conflicts}")
        print(f"Unexpected Statuses:     {others}")
        assert created == 1 and conflicts == 49 and not others, "Double allocation detected!"
        print("RESULT: PASS (Zero double allocations across 50 concurrent attempts)")


if __name__ == "__main__":
    asyncio.run(main())