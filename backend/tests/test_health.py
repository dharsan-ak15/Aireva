import httpx
import pytest

from main import app


@pytest.mark.asyncio
async def test_health_is_available_at_root_and_api_prefix():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        root_response = await client.get("/health")
        api_response = await client.get("/api/health")

    assert root_response.status_code == 200
    assert api_response.status_code == 200
    assert api_response.json() == root_response.json()
