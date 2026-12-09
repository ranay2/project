"""
QAS-1 Performance Evidence Experiment:
Simulates 20 concurrent passengers each submitting a lost-item report with a ~4.5 MB valid PNG photo.
Target: >= 95% of submissions complete in under 3.0 seconds.
"""
import asyncio
import struct
import time
import zlib
import httpx

BASE_URL = "http://localhost:8000/api/v1"


def make_large_png(target_bytes: int = 4_500_000) -> bytes:
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr_data = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    ihdr = struct.pack(">I", len(ihdr_data)) + b"IHDR" + ihdr_data + struct.pack(">I", zlib.crc32(b"IHDR" + ihdr_data))
    raw = zlib.compress(b"\x00\x00\x00\x00")
    idat = struct.pack(">I", len(raw)) + b"IDAT" + raw + struct.pack(">I", zlib.crc32(b"IDAT" + raw))
    pad_len = max(0, target_bytes - 100)
    tEXt_data = b"pad\x00" + (b"A" * pad_len)
    tEXt = struct.pack(">I", len(tEXt_data)) + b"tEXt" + tEXt_data + struct.pack(">I", zlib.crc32(b"tEXt" + tEXt_data))
    iend = struct.pack(">I", 0) + b"IEND" + struct.pack(">I", zlib.crc32(b"IEND"))
    return sig + ihdr + idat + tEXt + iend


async def main():
    photo_bytes = make_large_png()
    async with httpx.AsyncClient(timeout=30.0) as client:
        token = (await client.post(f"{BASE_URL}/auth/login", json={"email": "passenger@airport.test", "password": "Password123!"})).json()["access_token"]

        async def submit_one(idx: int):
            t0 = time.perf_counter()
            resp = await client.post(
                f"{BASE_URL}/reports",
                headers={"Authorization": f"Bearer {token}"},
                data={
                    "category": "Electronics",
                    "color": "Black",
                    "description": f"Load test report #{idx}",
                    "location": "Terminal 1 - Arrivals",
                    "lost_date": "2026-12-09",
                },
                files={"photo": (f"item_{idx}.png", photo_bytes, "image/png")},
            )
            elapsed = time.perf_counter() - t0
            return resp.status_code, elapsed

        results = await asyncio.gather(*(submit_one(i) for i in range(20)))
        latencies = sorted(r[1] for r in results)
        statuses = [r[0] for r in results]
        under_3s = sum(1 for l in latencies if l < 3.0)
        p95 = latencies[int(0.95 * len(latencies)) - 1]

        print("=== QAS-1 Performance Experiment (20 Concurrent 4.5MB Photo Reports) ===")
        print(f"Success (201): {statuses.count(201)}/20")
        print(f"Min: {latencies[0]:.3f}s | Avg: {sum(latencies)/len(latencies):.3f}s | p95: {p95:.3f}s | Max: {latencies[-1]:.3f}s")
        print(f"Under 3.0s: {under_3s}/20 ({under_3s/20*100:.1f}%)")


if __name__ == "__main__":
    asyncio.run(main())