import pytest

PREFIX = "/api/auth/"
USER = {
    "first_name": "Иван",
    "last_name": "Лис",
    "login": "Ivan",
    "password": "12345678",
}


async def test_auth_cycle(client):
    response = await client.post(PREFIX + "register", json=USER)
    assert response.status_code == 201
    profile = response.json()
    assert profile == {
        "id": 1,
        "login": "ivan",
        "first_name": "Иван",
        "last_name": "Лис",
    }
    duplicate = await client.post(PREFIX + "register", json={**USER, "login": "ivan"})
    assert duplicate.status_code == 409
    credentials = {"login": "ivan", "password": "12345678"}
    bad = await client.post(
        PREFIX + "login", json={**credentials, "password": "87654321"}
    )
    assert bad.status_code == 401
    tokens = (await client.post(PREFIX + "login", json=credentials)).json()
    refresh = {"refresh_token": tokens["refresh_token"]}
    wrong = {"Authorization": "Bearer " + tokens["refresh_token"]}
    assert (await client.get(PREFIX + "me", headers=wrong)).status_code == 401
    result = await client.post(PREFIX + "refresh", json=refresh)
    assert result.status_code == 200 and result.json() != tokens
    assert (await client.post(PREFIX + "refresh", json=refresh)).status_code == 401
    headers = {"Authorization": "Bearer " + result.json()["access_token"]}
    assert (await client.get(PREFIX + "me", headers=headers)).json() == profile
    for old, new, code in [
        ("badpassword", "newpassword", 403),
        ("12345678", "12345678", 422),
        ("12345678", "newpassword", 204),
    ]:
        change = await client.put(
            PREFIX + "password",
            headers=headers,
            json={"old_password": old, "new_password": new},
        )
        assert change.status_code == code
    assert (await client.get(PREFIX + "me", headers=headers)).status_code == 401
    assert (await client.post(PREFIX + "login", json=credentials)).status_code == 401
    credentials["password"] = "newpassword"
    assert (await client.post(PREFIX + "login", json=credentials)).status_code == 200


@pytest.mark.parametrize(
    "changes",
    [
        {"password": "short"},
        {"password": "        "},
        {"login": "X"},
        {"login": "anna' OR 1=1"},
        {"first_name": " "},
        {"last_name": "x" * 61},
        {"is_admin": True},
    ],
)
async def test_validation(client, changes):
    data = {**USER, **changes}
    response = await client.post(PREFIX + "register", json=data)
    assert response.status_code == 422
    assert data["password"] not in response.text


async def test_expired_tokens(client, auth):
    from sqlalchemy import update

    from app.db.session import Session
    from app.models import Token

    async with Session() as db:
        await db.execute(update(Token).values(expires=1))
        await db.commit()
    assert (await client.get(PREFIX + "me", headers=auth)).status_code == 401


async def test_extra_auth_fields(client, auth):
    data = {"old_password": "Password1", "new_password": "Password2", "typo": 1}
    change = await client.put(PREFIX + "password", headers=auth, json=data)
    assert change.status_code == 422
    assert (await client.get(PREFIX + "me", headers=auth)).status_code == 200
    refresh = await client.post(
        PREFIX + "refresh", json={"refresh_token": "a", "typo": 1}
    )
    assert refresh.status_code == 422
