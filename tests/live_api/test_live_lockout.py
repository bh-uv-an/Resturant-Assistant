# Brute-force lockout: 5 failed logins lock the account (per ip+email) even for the right password
import time
import uuid

import requests

from test_live_api import API


def test_lockout_after_5_failures():
    email = f"test_lock_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{API}/auth/register", json={"email": email, "password": "Passw0rd!", "name": "TEST lock"})
    assert r.status_code == 201
    codes = [requests.post(f"{API}/auth/login", json={"email": email, "password": "badpass99"}).status_code for _ in range(5)]
    print("fail codes", codes)
    assert codes == [401] * 5
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": "Passw0rd!"})
    print("after lockout correct pw:", r.status_code, r.text[:120])
    assert r.status_code == 429
