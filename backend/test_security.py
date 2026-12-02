import secrets

import requests

BASE = "http://127.0.0.1:8000"
tag = secrets.token_hex(4)
email = f"sec-{tag}@example.com"
pw1, pw2 = "Test12345", "NewPass123"


def show(label, r, expected):
    flag = "OK  " if r.status_code == expected else "FAIL"
    print(f"{flag} {label}: got {r.status_code}, expected {expected}")
    return r


def login(addr, pw):
    return requests.post(f"{BASE}/api/auth/login", json={"email": addr, "password": pw})


def me(token):
    return requests.get(f"{BASE}/api/auth/me", headers={"Authorization": f"Bearer {token}"})


print("--- 1. Sign up a throwaway account")
r = show("sign up", requests.post(f"{BASE}/api/auth/signup", json={
    "full_name": "Security Test", "email": email,
    "password": pw1, "confirm_password": pw1}), 201)
if r.status_code != 201:
    print(r.json())
    raise SystemExit
old_token = r.json()["access_token"]
show("token works", me(old_token), 200)

print("\n--- 2. Changing the password signs every old login out")
r = requests.post(
    f"{BASE}/api/account/password",
    headers={"Authorization": f"Bearer {old_token}"},
    json={"current_password": pw1, "new_password": pw2, "confirm_password": pw2},
)
show("change password", r, 204)
show("old token is rejected", me(old_token), 401)
show("old password is rejected", login(email, pw1), 401)
r = show("new password works", login(email, pw2), 200)
new_token = r.json()["access_token"]
show("new token works", me(new_token), 200)

print("\n--- 3. Guessing the current password is limited (5 tries)")
bad = {"current_password": "wrong-pass-1", "new_password": "Another123", "confirm_password": "Another123"}
for i in range(1, 6):
    show(f"wrong attempt {i}",
         requests.post(f"{BASE}/api/account/password", headers={"Authorization": f"Bearer {new_token}"}, json=bad), 400)
show("attempt 6 is blocked",
     requests.post(f"{BASE}/api/account/password", headers={"Authorization": f"Bearer {new_token}"}, json=bad), 429)

print("\n--- 4. Brute-forcing a sign-in is limited (5 tries)")
ghost = f"nobody-{tag}@example.com"
for i in range(1, 6):
    show(f"wrong sign-in {i}", login(ghost, "Whatever123"), 401)
show("sign-in 6 is blocked", login(ghost, "Whatever123"), 429)

print("\n--- 5. No token")
show("dashboard without token", requests.get(f"{BASE}/api/dashboard"), 401)

print("\nEvery line should start with OK.")