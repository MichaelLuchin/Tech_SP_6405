"""Клиент уведомлений: входит в API, подключается к WebSocket и печатает уведомления.

Запуск: python notification_client/client.py <username> <password>
"""
import argparse
import asyncio
import json
import os
import pickle
import urllib.error
import urllib.parse
import urllib.request

import websockets

API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
WS_URL = os.getenv("WS_URL", "ws://localhost:8001/ws")


def register(username: str, password: str) -> None:
    data = json.dumps({"username": username, "password": password}).encode()
    request = urllib.request.Request(
        f"{API_URL}/register", data=data, headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=10):
            pass
    except urllib.error.HTTPError as error:
        if error.code != 409:
            raise


def login(username: str, password: str) -> str:
    data = urllib.parse.urlencode({"username": username, "password": password}).encode()
    with urllib.request.urlopen(f"{API_URL}/login", data=data, timeout=10) as response:
        return json.load(response)["access_token"]


async def notifications(websocket):
    async for message in websocket:
        yield pickle.loads(message)


async def listen(username: str, token: str) -> None:
    async with websockets.connect(f"{WS_URL}?token={token}") as websocket:
        local_port = websocket.local_address
        remote_port = websocket.remote_address
        print(f"Локальный порт: {local_port}, удаленный порт: {remote_port}")

        print(f"[Клиент {username}] Подключён к {WS_URL}, ожидание уведомлений...", flush=True)
        async for notification in notifications(websocket):
            print(f"[Клиент {username}] Уведомление: {notification['text']}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Клиент уведомлений социальной сети")
    parser.add_argument("username", nargs="?", default=os.getenv("DEMO_USERNAME"))
    parser.add_argument("password", nargs="?", default=os.getenv("DEMO_PASSWORD"))
    parser.add_argument("--register", action="store_true", help="создать учётную запись при первом входе")
    args = parser.parse_args()
    if not args.username or not args.password:
        parser.error("укажите логин и пароль")
    if args.register:
        register(args.username, args.password)
    token = login(args.username, args.password)
    try:
        asyncio.run(listen(args.username, token))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
