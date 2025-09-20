import asyncio, os, sys
from httpx import AsyncClient, ASGITransport

# ensure project root on sys.path
ROOT = os.path.dirname(os.path.dirname(__file__))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from app.main import app

BASE = "/rdfz-md-server"

async def main():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        # 1. register
        reg_payload = {"username":"u1","email":"u1@example.com","password":"pass123"}
        r = await client.post(f"{BASE}/auth/register", json=reg_payload)
        print("register status", r.status_code, r.json())
        first_code = r.json().get("code")
        # 2. duplicate register
        r2 = await client.post(f"{BASE}/auth/register", json=reg_payload)
        print("duplicate register", r2.status_code, r2.json())
        # 3. login
        r3 = await client.post(f"{BASE}/auth/login", json={"email":"u1@example.com","password":"pass123"})
        print("login", r3.status_code, r3.json())
        access = r3.json()["data"].get("accessToken")
        refresh = r3.json()["data"].get("refreshToken")
        # 4. me
        r4 = await client.get(f"{BASE}/auth/me", headers={"Authorization": f"Bearer {access}"})
        print("me", r4.status_code, r4.json())
        # 5. refresh
        r5 = await client.post(f"{BASE}/auth/refresh", json={"refreshToken": refresh})
        print("refresh", r5.status_code, r5.json())
        # 6. list users (need admin token) -> login as admin
        r_admin = await client.post(f"{BASE}/auth/login", json={"email":"admin@example.com","password":"admin123"})
        admin_access = r_admin.json()["data"].get("accessToken")
        r_users = await client.get(f"{BASE}/users", headers={"Authorization": f"Bearer {admin_access}"})
        print("users list", r_users.status_code, r_users.json())

if __name__ == "__main__":
    asyncio.run(main())
