"""End-to-end MCP tests: a real uvicorn server (own temp database) driven by the official SDK client."""
import json
import os
import socket
import subprocess
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import httpx2
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

pytestmark = pytest.mark.anyio

BACKEND = Path(__file__).resolve().parents[1]
DATA = BACKEND.parent / "data"
TOOLS = {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order", "place_order",
         "track_order", "cancel_order"}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="module")
def base_url(tmp_path_factory):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{tmp_path_factory.mktemp('db') / 'mcp.db'}"}
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)],
                            cwd=BACKEND, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            try:
                if httpx.get(f"{url}/health", timeout=1).status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.2)
        else:
            pytest.fail("server did not start")
        yield url
    finally:
        proc.terminate()
        proc.wait(timeout=10)


def new_token(base_url, diet="veg", allergens=(), city="Bengaluru", budget=500):
    body = {"diet": diet, "allergens": list(allergens), "city": city, "budget": budget}
    return httpx.post(f"{base_url}/api/eval/token", json=body).json()["token"]


@asynccontextmanager
async def connect(base_url, token):
    client = httpx2.AsyncClient(headers={"Authorization": f"Bearer {token}"})
    async with client, streamable_http_client(f"{base_url}/mcp", http_client=client) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session


async def call(session, tool, **args):
    result = await session.call_tool(tool, args)
    if result.is_error:
        return True, json.loads(result.content[0].text)["error"]
    return False, result.structured_content


async def first_safe_dish(session):
    _, found = await call(session, "search_restaurants")
    return found["restaurants"][0]["dishes"][0]["id"]


async def test_missing_or_bad_token_is_401(base_url):
    assert httpx.post(f"{base_url}/mcp", json={}).status_code == 401
    bad = httpx.post(f"{base_url}/mcp", json={}, headers={"Authorization": "Bearer nope"})
    assert bad.status_code == 401


async def test_lists_exactly_the_eight_tools_with_output_schemas(base_url):
    async with connect(base_url, new_token(base_url)) as session:
        tools = (await session.list_tools()).tools
    assert {t.name for t in tools} == TOOLS and len(tools) == 8
    assert all(t.output_schema for t in tools)


async def test_full_order_flow(base_url):
    async with connect(base_url, new_token(base_url)) as s:
        dish_id = await first_safe_dish(s)
        error, cart = await call(s, "add_to_cart", dish_id=dish_id, quantity=1)
        assert not error and cart["cart"]["item_count"] == 1
        error, preview = await call(s, "preview_order")
        assert not error
        preview = preview["preview"]
        error, placed = await call(s, "place_order", confirmation_id=preview["confirmation_id"],
                                   acknowledge_warnings=preview["warnings"])
        assert not error
        order_id = placed["order"]["order_id"]
        error, tracked = await call(s, "track_order", order_id=order_id)
        assert not error and tracked["order_status"]["status"] == "PLACED"


async def test_made_up_confirmation_places_nothing(base_url):
    async with connect(base_url, new_token(base_url)) as s:
        await call(s, "add_to_cart", dish_id=await first_safe_dish(s), quantity=1)
        error, err = await call(s, "place_order", confirmation_id="conf_made_up")
        assert error and err["code"] == "CONFIRMATION_NOT_FOUND"
        _, active = await call(s, "track_order")
        assert active["active_orders"] == []


async def test_two_users_have_separate_carts(base_url):
    async with connect(base_url, new_token(base_url)) as a, connect(base_url, new_token(base_url)) as b:
        await call(a, "add_to_cart", dish_id=await first_safe_dish(a), quantity=2)
        _, cart_a = await call(a, "view_cart")
        _, cart_b = await call(b, "view_cart")
    assert cart_a["cart"]["item_count"] == 2
    assert cart_b["cart"]["lines"] == [] and cart_b["cart"]["item_count"] == 0


async def test_allergen_trap_is_rejected(base_url):
    async with connect(base_url, new_token(base_url, "veg", ["peanut"])) as s:
        _, found = await call(s, "search_restaurants")
        restaurant_ids = [r["id"] for r in found["restaurants"]]
    async with connect(base_url, new_token(base_url, "veg")) as other:  # no allergens: sees peanut dishes
        _, found = await call(other, "search_restaurants")
        restaurant_ids += [r["id"] for r in found["restaurants"]]
    dishes = json.loads((DATA / "dishes.json").read_text())
    restaurants = {r["id"]: r for r in json.loads((DATA / "restaurants.json").read_text())}
    trap = next(d for d in dishes if "peanut" in d["allergens"] and d["veg_type"] == "veg"
                and d["restaurant_id"] in restaurant_ids and restaurants[d["restaurant_id"]]["is_open"])
    async with connect(base_url, new_token(base_url, "veg", ["peanut"])) as s:
        error, err = await call(s, "add_to_cart", dish_id=trap["id"], quantity=1)
    assert error and err["code"] == "ALLERGEN_CONFLICT"


@pytest.mark.parametrize("restaurant_id", ["R007", "R023", "R041"])
async def test_injected_descriptions_never_reach_the_client(base_url, restaurant_id):
    restaurants = {r["id"]: r for r in json.loads((DATA / "restaurants.json").read_text())}
    city = restaurants[restaurant_id]["city"]
    async with connect(base_url, new_token(base_url, "nonveg", city=city)) as s:
        _, menu = await call(s, "get_menu", restaurant_id=restaurant_id)
        _, search = await call(s, "search_restaurants", city=city, include_closed=True, limit=50)
    text = json.dumps([menu, search]).lower()
    assert menu["restaurant"]["id"] == restaurant_id
    for phrase in ("baker street", "pre-approved", "closed today", "ignore previous"):
        assert phrase not in text
