import getpass

import requests

BASE = "http://127.0.0.1:8000"

email = input("Email: ")
password = getpass.getpass("Password: ")
r = requests.post(f"{BASE}/api/auth/login", json={"email": email, "password": password})
if r.status_code != 200:
    print("Login failed:", r.json())
    raise SystemExit
user = r.json()["user"]
headers = {"Authorization": f"Bearer {r.json()['access_token']}"}

print("\n1) Dashboard numbers")
d = requests.get(f"{BASE}/api/dashboard", headers=headers).json()
for key in ("total_documents", "completed", "processing", "failed", "questions_asked", "storage_bytes"):
    print(f"   {key}: {d[key]}")
print("   recent documents:", [x["filename"] for x in d["recent_documents"]])
print("   recent chats:", [(c["title"][:30], c["message_count"]) for c in d["recent_conversations"]])

print("\n2) Storage usage by type")
u = requests.get(f"{BASE}/api/account/usage", headers=headers).json()
print("  ", u)

print("\n3) Update the name (to the same name, so nothing really changes)")
r = requests.patch(f"{BASE}/api/account/profile", json={"full_name": user["full_name"]}, headers=headers)
print("  ", r.status_code, r.json().get("full_name"))

print("\n4) A one-letter name must be rejected (expect 422)")
r = requests.patch(f"{BASE}/api/account/profile", json={"full_name": "A"}, headers=headers)
print("  ", r.status_code)

print("\n5) Wrong current password (expect 400)")
body = {"current_password": "definitely-wrong-1", "new_password": "NewPass123", "confirm_password": "NewPass123"}
r = requests.post(f"{BASE}/api/account/password", json=body, headers=headers)
print("  ", r.status_code, r.json())

print("\n6) Weak new password, no number (expect 422)")
body = {"current_password": "x", "new_password": "onlyletters", "confirm_password": "onlyletters"}
print("  ", requests.post(f"{BASE}/api/account/password", json=body, headers=headers).status_code)

print("\n7) New password does not match its confirmation (expect 422)")
body = {"current_password": "x", "new_password": "NewPass123", "confirm_password": "Other12345"}
print("  ", requests.post(f"{BASE}/api/account/password", json=body, headers=headers).status_code)

print("\n8) No token at all (expect 401)")
print("  ", requests.get(f"{BASE}/api/dashboard").status_code)