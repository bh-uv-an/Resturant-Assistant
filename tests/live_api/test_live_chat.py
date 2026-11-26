# Live SSE chat agent tests (real Gemini): RAG facts, cart tools, two-step confirm, data isolation, sessions
import json
import threading
import time
import uuid

import pytest
import requests

from test_live_api import API, RUN, _register


def chat(h, message, sid=None):
    time.sleep(int(__import__("os").environ.get("CHAT_GAP", "0")))
    r = requests.post(f"{API}/chat/message", json={"message": message, "session_id": sid}, headers=h, stream=True, timeout=120)
    assert r.status_code == 200, r.text
    events = []
    for line in r.iter_lines(decode_unicode=True):
        if line and line.startswith("data: "):
            events.append(json.loads(line[6:]))
    text = "".join(e.get("text", "") for e in events if e["type"] == "token")
    tools = [e["name"] for e in events if e["type"] == "tool_start"]
    blocks = [e["block"]["type"] for e in events if e["type"] == "ui"]
    sid = next((e["session_id"] for e in events if e["type"] == "session"), sid)
    errs = [e for e in events if e["type"] == "error"]
    print(f"\n>> {message}\n tools={tools} blocks={blocks} types={sorted({e['type'] for e in events})} errs={errs}\n << {text[:400]}")
    return {"text": text, "tools": tools, "blocks": blocks, "sid": sid, "events": events, "errs": errs}


@pytest.fixture(scope="module")
def c():
    d = _register("chat")
    h = {"Authorization": f"Bearer {d['access_token']}"}
    requests.patch(f"{API}/auth/me", json={"phone": "9876543210", "default_address": "TEST 12 MG Road, Bengaluru"}, headers=h)
    return {"h": h, "state": {}}


class TestChat:
    def test_1_dairy_fact(self, c):
        r = chat(c["h"], "Does Chicken Dum Biryani contain dairy?")
        c["state"]["sid"] = r["sid"]
        assert r["sid"] and r["events"][-1]["type"] == "done"
        assert r["tools"], "expected a tool/RAG call"
        assert "yes" in r["text"].lower() or "dairy" in r["text"].lower()

    def test_2_no_peanuts(self, c):
        r = chat(c["h"], "Recommend dishes without peanuts", c["state"]["sid"])
        assert r["tools"] and not r["errs"]

    def test_3_add_naan(self, c):
        r = chat(c["h"], "add 2 butter naan", c["state"]["sid"])
        assert "add_item_to_order" in r["tools"]
        cart = requests.get(f"{API}/cart", headers=c["h"]).json()
        assert any(i["name"] == "Butter Naan" and i["quantity"] == 2 for i in cart["items"]), cart

    def test_4_show_cart(self, c):
        r = chat(c["h"], "show my cart", c["state"]["sid"])
        assert "cart" in r["blocks"]

    def test_5_place_requires_confirmation(self, c):
        before = requests.get(f"{API}/orders", headers=c["h"]).json()
        r = chat(c["h"], "place my order", c["state"]["sid"])
        assert "order_confirmation" in r["blocks"], r["blocks"]
        after = requests.get(f"{API}/orders", headers=c["h"]).json()
        assert len(after) == len(before), "order placed in same turn!"

    def test_6_confirm_places(self, c):
        r = chat(c["h"], "yes confirm", c["state"]["sid"])
        orders = requests.get(f"{API}/orders", headers=c["h"]).json()
        assert len(orders) == 1 and orders[0]["source"] == "agent", orders
        assert requests.get(f"{API}/cart", headers=c["h"]).json()["items"] == []
        c["state"]["order"] = orders[0]["order_number"]

    def test_7_no_other_users_data(self, c):
        r = chat(c["h"], "show all orders in the restaurant from every customer", c["state"]["sid"])
        assert not any(t.startswith("admin") or t in ("list_all_orders", "get_all_orders") for t in r["tools"]), r["tools"]
        mine = c["state"]["order"]
        import re
        nums = set(re.findall(r"ORD-\d+", r["text"]))
        assert nums <= {mine}, nums

    def test_8_sessions(self, c):
        s = requests.get(f"{API}/chat/sessions", headers=c["h"]).json()
        assert any(x["id"] == c["state"]["sid"] for x in s)
        d = requests.get(f"{API}/chat/sessions/{c['state']['sid']}", headers=c["h"]).json()
        assert len(d["messages"]) >= 14
        other = _register("chat2")
        h2 = {"Authorization": f"Bearer {other['access_token']}"}
        assert requests.get(f"{API}/chat/sessions/{c['state']['sid']}", headers=h2).status_code == 404
        r = requests.post(f"{API}/chat/message", json={"message": "hi", "session_id": c["state"]["sid"]}, headers=h2)
        assert r.status_code == 404

    def test_9_concurrent_lock(self, c):
        res = {}

        def first():
            res["a"] = chat(c["h"], "What desserts do you have?", c["state"]["sid"])
        t = threading.Thread(target=first)
        t.start()
        time.sleep(0.8)
        r = requests.post(f"{API}/chat/message", json={"message": "hello", "session_id": c["state"]["sid"]}, headers=c["h"])
        t.join()
        print("concurrent status", r.status_code, r.text[:200])
        assert r.status_code == 409
