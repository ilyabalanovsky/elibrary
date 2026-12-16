async def test_shelf(client, saved, auth, reader):
    path = "/api/shelf"
    favorite = f"{path}/favorite/{saved}"
    finished = f"{path}/finished/{saved}"
    for url in [favorite, favorite, finished]:
        assert (await client.put(url, headers=auth)).status_code == 204
    assert (await client.get(path, headers=auth)).json() == [
        {"book_id": saved, "favorite": True, "finished": True}
    ]
    other = await reader("boris")
    assert (await client.get(path, headers=other)).json() == []
    assert (await client.delete(favorite, headers=other)).status_code == 404
    assert (await client.delete(favorite, headers=auth)).status_code == 204
    assert (await client.get(path + "/favorite", headers=auth)).json() == []
    items = (await client.get(path + "/finished", headers=auth)).json()
    assert items[0]["id"] == saved
    assert (await client.delete(finished, headers=auth)).status_code == 204
    assert (await client.get(path, headers=auth)).json() == []
    assert (await client.put(path + "/favorite/999", headers=auth)).status_code == 404
    assert (await client.put(path + "/bad/1", headers=auth)).status_code == 422


async def test_recommendations(client, auth, book, saved, reader):
    path = "/api/recommendations"
    assert (await client.get(path, headers=auth)).json() == []
    await client.put(f"/api/shelf/finished/{saved}", headers=auth)
    assert (await client.get(path, headers=auth)).json() == []
    for title, author, category, description in [
        ("Ветер", "Другой", "Поэзия", "Облака"),
        ("Река", book["author"], "Проза", "Море"),
        ("Лес", "Другой", "Проза", "Сосны"),
        ("Берег", "Иван", "Проза", "Море лес город река дорога ветер"),
        ("Волны", "Мария", "Рассказы", "МОРЕ"),
    ]:
        result = await client.post(
            "/api/books",
            headers=auth,
            json={
                **book,
                "title": title,
                "author": author,
                "category": category,
                "description": description,
            },
        )
        assert result.status_code == 201
    items = (await client.get(path, headers=auth)).json()
    assert [b["title"] for b in items] == ["Ветер", "Река", "Волны"]
    other = await reader("boris")
    assert (await client.get(path, headers=other)).json() == []
    await client.delete(f"/api/shelf/finished/{saved}", headers=auth)
    assert (await client.get(path, headers=auth)).json() == []


async def test_reviews(client, auth, reader, saved):
    other = await reader("boris")
    book = f"/api/books/{saved}"
    path = book + "/reviews"
    mine = path + "/me"
    for rating in [0, 6, 2.5, "3", True]:
        result = await client.put(mine, headers=auth, json={"rating": rating})
        assert result.status_code == 422
    for headers, stars in [(auth, 1), (auth, 5), (other, 4)]:
        result = await client.put(
            mine, headers=headers, json={"rating": stars, "text": "Да"}
        )
        assert result.status_code == 200 and result.json()["text"] == "Да"
    detail = (await client.get(book)).json()
    assert detail["reviews_count"] == 2 and detail["rating"] == 4.5
    assert (await client.delete(mine, headers=other)).status_code == 204
    assert (await client.delete(mine, headers=other)).status_code == 404
    assert (await client.get(path)).json()[0]["login"] == "anna"
    await client.put(f"/api/shelf/favorite/{saved}", headers=other)
    assert (await client.delete(book, headers=auth)).status_code == 204
    assert (await client.get("/api/shelf", headers=other)).json() == []
    assert (await client.get(path)).status_code == 404
    assert (await client.delete(mine, headers=auth)).status_code == 404
