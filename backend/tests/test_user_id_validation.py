import httpx
import pytest
from pydantic import ValidationError

from main import app
from models.user import UserProfile
from services import user_service


@pytest.mark.parametrize(
    "user_id",
    [
        "../outside",
        r"..\outside",
        "nested/name",
        r"nested\name",
        "C:outside",
        "a" * 129,
    ],
)
def test_user_profile_rejects_path_like_identifiers(user_id):
    with pytest.raises(ValidationError):
        UserProfile(user_id=user_id)


def test_user_profile_accepts_existing_and_generated_identifier_formats():
    existing = UserProfile(user_id="u123")
    generated = UserProfile(user_id="user_1795592221443_2jryen5")

    assert existing.user_id == "u123"
    assert generated.user_id == "user_1795592221443_2jryen5"


@pytest.mark.parametrize(
    "user_id",
    ["../outside", r"..\outside", "nested/name", r"nested\name"],
)
def test_local_profile_path_rejects_path_like_identifiers(user_id):
    with pytest.raises(ValueError, match="Invalid user ID"):
        user_service._profile_path(user_id)


@pytest.mark.asyncio
async def test_profile_endpoints_reject_path_like_identifiers():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        save_response = await client.post(
            "/api/users/profile",
            json={"user_id": "../outside"},
        )
        read_response = await client.get(
            "/api/users/profile/..%5Coutside",
        )

    assert save_response.status_code == 422
    assert read_response.status_code == 422
