def test_generate_thumbnail_returns_three_images(client):
    response = client.post(
        "/generate-thumbnail",
        json={
            "prompt": "Shocked gamer finds the strongest weapon",
            "style": "gaming",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body["images"]) == 3
    assert all(image.endswith(".jpg") for image in body["images"])


def test_generate_thumbnail_rejects_short_prompt(client):
    response = client.post(
        "/generate-thumbnail",
        json={
            "prompt": "bad",
            "style": "gaming",
        },
    )

    assert response.status_code == 422


def test_healthcheck(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "ThumbAI Studio"}
