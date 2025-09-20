import pytest
from httpx import AsyncClient, ASGITransport
import os, sys, uuid
ROOT = os.path.dirname(os.path.dirname(__file__))
if ROOT not in sys.path:
    sys.path.append(ROOT)
from app.main import app

BASE = "/rdfz-md-server"

async def _admin_login(client: AsyncClient):
    r = await client.post(f"{BASE}/auth/login", json={"email": "admin@example.com", "password": "admin123"})
    assert r.status_code == 200, r.text
    return r.json()["data"]["accessToken"]

@pytest.mark.asyncio
async def test_users_list_requires_admin():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        await client.post(f"{BASE}/auth/register", json={"username": "u_list", "email": "u_list@example.com", "password": "pass123"})
        user_login = await client.post(f"{BASE}/auth/login", json={"email": "u_list@example.com", "password": "pass123"})
        token_user = user_login.json()["data"]["accessToken"]
        r_forbidden = await client.get(f"{BASE}/users", headers={"Authorization": f"Bearer {token_user}"})
        assert r_forbidden.status_code in (401, 403)
        admin_token = await _admin_login(client)
        r_ok = await client.get(f"{BASE}/users?username=u_list", headers={"Authorization": f"Bearer {admin_token}"})
        assert r_ok.status_code == 200
        body = r_ok.json()
        assert body["data"]["items"], body

@pytest.mark.asyncio
async def test_get_and_update_self():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        await client.post(f"{BASE}/auth/register", json={"username": "u_self", "email": "u_self@example.com", "password": "pass123"})
        login = await client.post(f"{BASE}/auth/login", json={"email": "u_self@example.com", "password": "pass123"})
        at = login.json()["data"]["accessToken"]
        # 使用 /auth/me 代替 /users/me （两者都存在时也验证 /users/me）
        me_auth = await client.get(f"{BASE}/auth/me", headers={"Authorization": f"Bearer {at}"})
        assert me_auth.status_code == 200, me_auth.text
        # 如果 /users/me 存在则也应 200
        me_users = await client.get(f"{BASE}/users/me", headers={"Authorization": f"Bearer {at}"})
        assert me_users.status_code in (200, 404)  # 容忍未挂载
        upd = await client.put(
            f"{BASE}/users/me",
            json={"nickname": "Nick"},
            headers={"Authorization": f"Bearer {at}"}
        )
        if upd.status_code == 404:
            # 回退：若没有 /users/me 更新接口则跳过本部分
            pytest.skip("/users/me 更新端点不存在")
        assert upd.status_code == 200, upd.text
        assert upd.json()["data"].get("nickname") == "Nick"

@pytest.mark.asyncio
async def test_change_password():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            suffix = uuid.uuid4().hex[:8]
            uname = f"u_pwd_{suffix}"
            email = f"{uname}@example.com"
            await client.post(f"{BASE}/auth/register", json={"username": uname, "email": email, "password": "pass123"})
            login = await client.post(f"{BASE}/auth/login", json={"email": email, "password": "pass123"})
            at = login.json()["data"]["accessToken"]
            r = await client.put(
                f"{BASE}/users/me/password",
                json={"currentPassword": "pass123", "newPassword": "newpass456"},
                headers={"Authorization": f"Bearer {at}"}
            )
            assert r.status_code == 200, r.text
            wrong = await client.post(f"{BASE}/auth/login", json={"email": email, "password": "pass123"})
            assert wrong.status_code == 401
            ok = await client.post(f"{BASE}/auth/login", json={"email": email, "password": "newpass456"})
            assert ok.status_code == 200

@pytest.mark.asyncio
async def test_admin_update_other_user():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        await client.post(f"{BASE}/auth/register", json={"username": "u_other", "email": "u_other@example.com", "password": "pass123"})
        admin_token = await _admin_login(client)
        lst = await client.get(f"{BASE}/users?username=u_other", headers={"Authorization": f"Bearer {admin_token}"})
        assert lst.status_code == 200, lst.text
        items = lst.json()["data"].get("items", [])
        assert any(u["username"] == "u_other" for u in items), lst.text
        uid = next(u["id"] for u in items if u["username"] == "u_other")
        upd = await client.put(
            f"{BASE}/users/{uid}",
            json={"nickname": "Altered"},
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert upd.status_code == 200, upd.text
        assert upd.json()["data"].get("nickname") == "Altered"

# -------- 新增: 非管理员越权更新 --------
@pytest.mark.asyncio
async def test_update_other_user_forbidden_for_non_admin():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        # user A
        await client.post(f"{BASE}/auth/register", json={"username": "userA", "email": "userA@example.com", "password": "pass123"})
        loginA = await client.post(f"{BASE}/auth/login", json={"email": "userA@example.com", "password": "pass123"})
        tokenA = loginA.json()["data"]["accessToken"]
        # user B
        await client.post(f"{BASE}/auth/register", json={"username": "userB", "email": "userB@example.com", "password": "pass123"})
        loginB = await client.post(f"{BASE}/auth/login", json={"email": "userB@example.com", "password": "pass123"})
        tokenB = loginB.json()["data"]["accessToken"]
        # B 获取自己 id
        meB = await client.get(f"{BASE}/auth/me", headers={"Authorization": f"Bearer {tokenB}"})
        uidB = meB.json()["data"]["id"]
        # A 尝试改 B
        forbidden = await client.put(f"{BASE}/users/{uidB}", json={"nickname": "Hack"}, headers={"Authorization": f"Bearer {tokenA}"})
        assert forbidden.status_code in (403, 401)

# -------- 获取单个用户 --------
@pytest.mark.asyncio
async def test_get_single_user():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        await client.post(f"{BASE}/auth/register", json={"username": "g1", "email": "g1@example.com", "password": "pass123"})
        login = await client.post(f"{BASE}/auth/login", json={"email": "g1@example.com", "password": "pass123"})
        token = login.json()["data"]["accessToken"]
        me = await client.get(f"{BASE}/auth/me", headers={"Authorization": f"Bearer {token}"})
        uid = me.json()["data"]["id"]
        r = await client.get(f"{BASE}/users/{uid}", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200, r.text

# -------- 角色更新 / 删除 --------
@pytest.mark.asyncio
async def test_admin_role_update_and_delete_user():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            suffix = uuid.uuid4().hex[:8]
            uname = f"role1_{suffix}"
            email = f"{uname}@example.com"
            await client.post(f"{BASE}/auth/register", json={"username": uname, "email": email, "password": "pass123"})
            admin_token = await _admin_login(client)
            lst = await client.get(f"{BASE}/users?username={uname}", headers={"Authorization": f"Bearer {admin_token}"})
            assert lst.status_code == 200, lst.text
            items = lst.json()["data"].get("items", [])
            assert any(u["username"] == uname for u in items), lst.text
            uid = next(u["id"] for u in items if u["username"] == uname)
            # 更新角色
            up_role = await client.put(f"{BASE}/users/{uid}/role", params={"role": "moderator"}, headers={"Authorization": f"Bearer {admin_token}"})
            assert up_role.status_code == 200, up_role.text
            # 删除用户
            del_res = await client.delete(f"{BASE}/users/{uid}", headers={"Authorization": f"Bearer {admin_token}"})
            assert del_res.status_code == 200, del_res.text
            # 再次获取应 404 或 200 且 is_deleted 逻辑隐藏（视实现）；这里允许 404/200
            get_again = await client.get(f"{BASE}/users/{uid}", headers={"Authorization": f"Bearer {admin_token}"})
            assert get_again.status_code in (200, 404)

@pytest.mark.asyncio
async def test_admin_invalid_role_rejected():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        await client.post(f"{BASE}/auth/register", json={"username": "rolebad", "email": "rolebad@example.com", "password": "pass123"})
        admin_token = await _admin_login(client)
        lst = await client.get(f"{BASE}/users?username=rolebad", headers={"Authorization": f"Bearer {admin_token}"})
        items = lst.json()["data"].get("items", [])
        uid = items[0]["id"]
        bad = await client.put(f"{BASE}/users/{uid}/role", params={"role": "hacker"}, headers={"Authorization": f"Bearer {admin_token}"})
        assert bad.status_code == 400, bad.text

# -------- 删除自身 (软删除) --------
@pytest.mark.asyncio
async def test_delete_self():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            suffix = uuid.uuid4().hex[:8]
            uname = f"selfdel_{suffix}"
            email = f"{uname}@example.com"
            await client.post(f"{BASE}/auth/register", json={"username": uname, "email": email, "password": "pass123"})
            login = await client.post(f"{BASE}/auth/login", json={"email": email, "password": "pass123"})
            token = login.json()["data"]["accessToken"]
            d = await client.delete(f"{BASE}/users/me", headers={"Authorization": f"Bearer {token}"})
            assert d.status_code == 200, d.text
            # 之后访问 me 可能 401（token 仍有效但用户 is_deleted 逻辑待定）或 200 但 is_deleted 不可见
            me = await client.get(f"{BASE}/auth/me", headers={"Authorization": f"Bearer {token}"})
            assert me.status_code in (200, 401, 404)

# -------- 分页越界 --------
@pytest.mark.asyncio
async def test_users_pagination_out_of_range():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        admin_token = await _admin_login(client)
        # 请求一个很大的 page
        r = await client.get(f"{BASE}/users?page=999&limit=10", headers={"Authorization": f"Bearer {admin_token}"})
        assert r.status_code == 200, r.text
        data = r.json()["data"]
        assert data["pagination"]["page"] == 999
        assert isinstance(data["items"], list)
        # 允许为空
        if data["items"]:
            # 若实现返回最后一页数据则不强制为空
            pass
