# Live regression tests against the public preview URL (auth, menu, cart pricing, orders, admin)
import os
import uuid

import pytest
import requests

def _base():
    url = os.environ.get("REACT_APP_BACKEND_URL")
    if not url:
        for line in open("/app/frontend/.env"):
            if line.startswith("REACT_APP_BACKEND_URL="):
                url = line.split("=", 1)[1].strip()
    return url.rstrip("/")


API = _base() + "/api/v1"
ADMIN = {"email": "bhuvanshetty1340@gmail.com", "password": "Rk-WymC7eijVVgA"}
RUN = uuid.uuid4().hex[:6]


def _register(tag):
    r = requests.post(f"{API}/auth/register", json={"email": f"test_{tag}_{RUN}@example.com", "password": "Passw0rd!",
                                                     "name": f"TEST_{tag}"})
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture(scope="module")
def admin_h():
    r = requests.post(f"{API}/auth/login", json=ADMIN)
    assert r.status_code == 200, r.text
    assert r.json()["user"]["role"] == "admin"
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="module")
def cust():
    d = _register("qa1")
    return {"h": {"Authorization": f"Bearer {d['access_token']}"}, "user": d["user"]}


@pytest.fixture(scope="module")
def cust2():
    d = _register("qa2")
    return {"h": {"Authorization": f"Bearer {d['access_token']}"}, "user": d["user"]}


@pytest.fixture(scope="module")
def menu():
    r = requests.get(f"{API}/menu")
    assert r.status_code == 200
    return {i["slug"]: i for i in r.json()}


class TestAll:
    # --- Auth ---
    def test_auth_me_and_errors(self, cust):
        r = requests.get(f"{API}/auth/me", headers=cust["h"])
        assert r.status_code == 200 and r.json()["email"] == cust["user"]["email"] and r.json()["role"] == "customer"
        assert "password_hash" not in r.json()
        r = requests.post(f"{API}/auth/login", json={"email": cust["user"]["email"], "password": "wrongpass1"})
        assert r.status_code == 401
        r = requests.post(f"{API}/auth/register", json={"email": cust["user"]["email"], "password": "Passw0rd!", "name": "x"})
        assert r.status_code == 409
        assert requests.get(f"{API}/auth/me").status_code == 401
        r = requests.post(f"{API}/auth/login", json={"email": cust["user"]["email"], "password": "Passw0rd!"})
        assert r.status_code == 200 and r.json()["access_token"]

    # --- Menu ---
    def test_menu_list_filters(self, menu):
        print("menu count", len(menu))
        assert len(menu) >= 17
        cats = requests.get(f"{API}/menu/categories").json()
        assert len(cats) >= 5
        veg = requests.get(f"{API}/menu", params={"dietary": "vegetarian"}).json()
        assert veg and all(i["is_vegetarian"] for i in veg)
        bir = requests.get(f"{API}/menu", params={"category": "biryani"}).json() or \
            requests.get(f"{API}/menu", params={"category": cats[2]["slug"]}).json()
        assert bir and len({i["category_id"] for i in bir}) == 1
        s = requests.get(f"{API}/menu", params={"search": "naan"}).json()
        assert any(i["slug"] == "butter-naan" for i in s)
        assert requests.get(f"{API}/menu", params={"dietary": "bogus"}).status_code in (400, 422)

    def test_menu_detail_and_404(self, menu):
        d = requests.get(f"{API}/menu/{menu['chicken-dum-biryani']['id']}").json()
        assert "ingredients" in d and "allergens" in d
        assert any("dairy" in a.lower() or "milk" in a.lower() for a in d["allergens"]), d["allergens"]
        assert requests.get(f"{API}/menu/chicken-dum-biryani").status_code == 200
        assert requests.get(f"{API}/menu/000000000000000000000000").status_code == 404
        assert requests.get(f"{API}/menu/no-such-dish").status_code == 404

    # --- Cart + pricing ---
    def test_cart_pricing_rules(self, cust, menu):
        h = cust["h"]
        requests.delete(f"{API}/cart", headers=h)
        naan = menu["butter-naan"]  # 69
        c = requests.post(f"{API}/cart/items", json={"menu_item_id": naan["id"], "quantity": 2}, headers=h).json()
        assert c["subtotal"] == 138 and c["delivery_fee"] == 40 and c["tax"] == 6.9 and c["total"] == round(138 + 6.9 + 40, 2)
        # WELCOME10 requires min 299
        r = requests.post(f"{API}/cart/coupon", json={"code": "WELCOME10"}, headers=h)
        assert r.status_code in (400, 422), r.text
        c = requests.patch(f"{API}/cart/items/{naan['id']}", json={"quantity": 5}, headers=h).json()  # 345
        assert c["subtotal"] == 345 and c["delivery_fee"] == 40
        c = requests.post(f"{API}/cart/coupon", json={"code": "welcome10"}, headers=h).json()
        assert c["coupon_code"] == "WELCOME10" and c["discount"] == 34.5
        assert c["tax"] == round((345 - 34.5) * 0.05, 2) and c["total"] == round(310.5 + 15.53 + 40, 2), c
        # big cart: cap 100, free delivery
        bir = menu["mutton-biryani"]  # 449*3=1347
        c = requests.post(f"{API}/cart/items", json={"menu_item_id": bir["id"], "quantity": 3}, headers=h).json()
        assert c["subtotal"] == 1692 and c["discount"] == 100 and c["delivery_fee"] == 0
        assert c["tax"] == round(1592 * 0.05, 2)
        c = requests.post(f"{API}/cart/coupon", json={"code": "FEAST50"}, headers=h).json()
        assert c["discount"] == 50 and c["coupon_code"] == "FEAST50"
        c = requests.delete(f"{API}/cart/items/{bir['id']}", headers=h).json()
        assert all(i["menu_item_id"] != bir["id"] for i in c["items"])
        print("after removing big item coupon:", c["coupon_code"], c["discount"], c.get("coupon_message"))
        assert c["discount"] == 0  # FEAST50 min 699 no longer met
        assert requests.patch(f"{API}/cart/items/{bir['id']}", json={"quantity": 2}, headers=h).status_code == 404
        assert requests.post(f"{API}/cart/items", json={"menu_item_id": naan["id"], "quantity": 25}, headers=h).status_code == 422
        requests.post(f"{API}/cart/coupon", json={"code": None}, headers=h)

    # --- Orders ---
    def test_order_idempotent_and_ownership(self, cust, cust2, menu, admin_h):
        h = cust["h"]
        requests.delete(f"{API}/cart", headers=h)
        requests.post(f"{API}/cart/items", json={"menu_item_id": menu["paneer-tikka"]["id"], "quantity": 2}, headers=h)
        key = uuid.uuid4().hex
        body = {"idempotency_key": key, "delivery_address": "TEST 12 MG Road, Bengaluru", "phone": "9876543210"}
        assert requests.post(f"{API}/orders", json={**body, "phone": "12"}, headers=h).status_code in (400, 422)
        r1 = requests.post(f"{API}/orders", json=body, headers=h)
        assert r1.status_code == 201, r1.text
        o = r1.json()
        assert o["status"] == "PENDING" and o["subtotal"] == 578 and o["delivery_fee"] == 0
        assert o["total"] == round(578 + 28.9, 2) and "idempotency_key" not in o
        r2 = requests.post(f"{API}/orders", json=body, headers=h)
        assert r2.status_code == 200 and r2.json()["order_number"] == o["order_number"]
        assert requests.get(f"{API}/cart", headers=h).json()["items"] == []
        lst = requests.get(f"{API}/orders", headers=h).json()
        assert sum(1 for x in lst if x["order_number"] == o["order_number"]) == 1
        assert requests.post(f"{API}/orders", json={**body, "idempotency_key": uuid.uuid4().hex}, headers=h).status_code in (400, 422)
        # other user can't read / cancel
        assert requests.get(f"{API}/orders/{o['order_number']}", headers=cust2["h"]).status_code == 404
        assert requests.get(f"{API}/orders/{o['id']}", headers=cust2["h"]).status_code == 404
        assert requests.post(f"{API}/orders/{o['order_number']}/cancel", json={}, headers=cust2["h"]).status_code == 404
        # customer -> admin endpoints 403
        for p in ("/admin/stats", "/admin/orders", "/admin/tool-logs", "/admin/reports/sales"):
            assert requests.get(f"{API}{p}", headers=h).status_code == 403, p
        # cancel own pending
        c = requests.post(f"{API}/orders/{o['order_number']}/cancel", json={"reason": "TEST"}, headers=h)
        assert c.status_code == 200 and c.json()["status"] == "CANCELLED"
        assert requests.post(f"{API}/orders/{o['order_number']}/cancel", json={}, headers=h).status_code == 409

    def test_admin_status_transitions(self, cust, menu, admin_h):
        h = cust["h"]
        requests.post(f"{API}/cart/items", json={"menu_item_id": menu["masala-chai"]["id"], "quantity": 1}, headers=h)
        o = requests.post(f"{API}/orders", json={"idempotency_key": uuid.uuid4().hex, "delivery_address": "TEST 12 MG Road",
                                                  "phone": "9876543210"}, headers=h).json()
        on = o["order_number"]
        assert o["delivery_fee"] == 40
        bad = requests.patch(f"{API}/admin/orders/{on}/status", json={"status": "DELIVERED"}, headers=admin_h)
        assert bad.status_code == 409
        for st in ["CONFIRMED", "PREPARING"]:
            r = requests.patch(f"{API}/admin/orders/{on}/status", json={"status": st}, headers=admin_h)
            assert r.status_code == 200 and r.json()["status"] == st, r.text
        # customer cannot cancel in PREPARING
        assert requests.post(f"{API}/orders/{on}/cancel", json={}, headers=h).status_code == 409
        for st in ["READY", "OUT_FOR_DELIVERY", "DELIVERED"]:
            r = requests.patch(f"{API}/admin/orders/{on}/status", json={"status": st}, headers=admin_h)
            assert r.status_code == 200 and r.json()["status"] == st, r.text
        g = requests.get(f"{API}/orders/{on}", headers=h).json()
        assert g["status"] == "DELIVERED" and len(g["status_history"]) == 6
        assert requests.patch(f"{API}/admin/orders/{on}/status", json={"status": "CANCELLED"}, headers=admin_h).status_code == 409
        f = requests.get(f"{API}/admin/orders", params={"status": "DELIVERED", "search": on}, headers=admin_h).json()
        assert f["total"] >= 1 and all(x["status"] == "DELIVERED" for x in f["items"])

    def test_admin_stats_reports_logs(self, admin_h):
        s = requests.get(f"{API}/admin/stats", headers=admin_h)
        assert s.status_code == 200 and "recent_orders" in s.json()
        print("stats keys", list(s.json().keys()))
        r = requests.get(f"{API}/admin/reports/sales", params={"days": 7}, headers=admin_h)
        assert r.status_code == 200
        print("report keys", list(r.json().keys()))
        t = requests.get(f"{API}/admin/tool-logs", headers=admin_h)
        assert t.status_code == 200 and "items" in t.json() and "stats" in t.json()
        m = requests.get(f"{API}/admin/menu", headers=admin_h).json()
        print("admin menu count", len(m))

    def test_admin_menu_and_category_crud(self, admin_h, menu):
        cat = requests.post(f"{API}/admin/categories", json={"name": f"TEST_Cat {RUN}", "description": "qa"}, headers=admin_h)
        assert cat.status_code == 201, cat.text
        cid = cat.json()["id"]
        dish = requests.post(f"{API}/admin/menu", json={"name": f"TEST_Dish {RUN}", "category_id": cid,
                                                       "description": "A test dish", "price": 199,
                                                       "is_vegetarian": True}, headers=admin_h)
        assert dish.status_code == 201, dish.text
        did = dish.json()["id"]
        assert requests.get(f"{API}/menu/{did}").json()["price"] == 199
        u = requests.patch(f"{API}/admin/menu/{did}", json={"price": 249}, headers=admin_h)
        assert u.status_code == 200 and u.json()["price"] == 249
        a = requests.patch(f"{API}/admin/menu/{did}/availability", json={"is_available": False}, headers=admin_h)
        assert a.status_code == 200 and a.json()["is_available"] is False
        assert requests.get(f"{API}/menu/{did}").json()["is_available"] is False
        avail = requests.get(f"{API}/menu", params={"available_only": True}).json()
        assert all(i["id"] != did for i in avail)
        assert requests.delete(f"{API}/admin/categories/{cid}", headers=admin_h).status_code == 409
        assert requests.delete(f"{API}/admin/menu/{did}", headers=admin_h).status_code == 200
        assert requests.get(f"{API}/menu/{did}").status_code == 404
        cu = requests.patch(f"{API}/admin/categories/{cid}", json={"description": "upd"}, headers=admin_h)
        assert cu.status_code == 200 and cu.json()["description"] == "upd"
        assert requests.delete(f"{API}/admin/categories/{cid}", headers=admin_h).status_code == 200
        assert all(c["id"] != cid for c in requests.get(f"{API}/menu/categories").json())
