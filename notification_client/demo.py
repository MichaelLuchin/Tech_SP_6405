"""Сквозная демонстрация ЛР №5 через публичные HTTP- и WebSocket-маршруты Nginx."""
import asyncio
import json
import os
import secrets
from urllib.request import Request, urlopen
from uuid import uuid4

import websockets

from client import API_URL, WS_URL, login, notifications, register


def request(token, method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    with urlopen(Request(API_URL + path, data=data, headers=headers, method=method), timeout=10) as response:
        return None if response.status == 204 else json.load(response)


async def expect_post(websocket, author, post_id):
    expected = f"{author} опубликовал(а) новый пост #{post_id}"
    async for message in notifications(websocket):
        if message["type"] == "post_created" and message["text"] == expected:
            return message["text"]
    raise RuntimeError("WebSocket закрылся до получения уведомления")


async def main():
    run_id = uuid4().hex[:12]
    author_name, reader_name = f"author_{run_id}", f"reader_{run_id}"
    password = secrets.token_urlsafe(18)
    register(author_name, password)
    register(reader_name, password)
    author = login(author_name, password)
    reader = login(reader_name, password)
    listener = login(os.environ["DEMO_USERNAME"], os.environ["DEMO_PASSWORD"])

    first = request(author, "POST", "/posts", {"content": f"Первая публикация {run_id}"})
    request(reader, "PUT", f"/posts/{first['id']}/rating", {"score": 5})
    follow_path = f"/users/{first['author_id']}/follow"
    request(listener, "POST", follow_path)

    try:
        async with websockets.connect(f"{WS_URL}?token={listener}") as socket:
            post = await asyncio.to_thread(request, author, "POST", "/posts", {"content": f"Новая публикация {run_id}"})
            notice = await asyncio.wait_for(expect_post(socket, author_name, post["id"]), timeout=15)
            print(f"WebSocket: {notice}")
    finally:
        request(listener, "DELETE", follow_path)

    request(listener, "PUT", f"/posts/{post['id']}/rating", {"score": 5})
    best = request(reader, "GET", "/recommendations?limit=1")
    if len(best) != 1 or best[0]["post_id"] != post["id"] or best[0]["score"] != 8:
        raise RuntimeError(f"Неожиданная рекомендация: {best}")
    print(f"gRPC: читателю рекомендован пост #{post['id']}, балл {best[0]['score']:g}")

    if request(reader, "GET", f"/posts/{post['id']}") != post:
        raise RuntimeError("Прочитанный пост отличается от созданного")
    print(f"PostgreSQL: пост #{post['id']} сохранён, текст: {post['content']}")


if __name__ == "__main__":
    asyncio.run(main())
