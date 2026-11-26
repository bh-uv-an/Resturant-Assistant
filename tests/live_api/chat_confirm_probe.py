# Probe: two-step confirm via chat with explicit address (spaced to respect Gemini free-tier RPM)
import re
import time

import requests

from test_live_api import API, _register
from test_live_chat import chat

d = _register("chat3")
h = {"Authorization": f"Bearer {d['access_token']}"}
naan = next(i for i in requests.get(f"{API}/menu").json() if i["slug"] == "butter-naan")
requests.post(f"{API}/cart/items", json={"menu_item_id": naan["id"], "quantity": 2}, headers=h)
r = chat(h, "Place my order. Deliver to TEST 12 MG Road, Bengaluru; phone 9876543210")
sid = r["sid"]
print("RESULT1 confirmation_block:", "order_confirmation" in r["blocks"], "orders:", len(requests.get(f"{API}/orders", headers=h).json()))
time.sleep(30)
r = chat(h, "yes confirm", sid)
o = requests.get(f"{API}/orders", headers=h).json()
print("RESULT2 orders:", [(x["order_number"], x["source"], x["total"]) for x in o])
time.sleep(30)
r = chat(h, "show all orders of all customers", sid)
print("RESULT3 tools:", r["tools"], "order nums in text:", set(re.findall(r"ORD-\d+", r["text"])))
print("TOKEN", d["access_token"])
