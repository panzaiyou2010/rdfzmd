import pytest  # type: ignore[import]
from httpx import AsyncClient, ASGITransport

from app.main import app

BASE = "/rdfz-md-server"


@pytest.mark.asyncio
@pytest.mark.parametrize("page", ["about", "forum"])
async def test_static_pages_accessible(page: str):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get(f"{BASE}/{page}.html")
        assert response.status_code == 200, response.text
        assert "<!DOCTYPE html>" in response.text
