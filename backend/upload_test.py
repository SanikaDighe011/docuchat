import getpass
import os
import sys
import time

import requests

BASE = "http://127.0.0.1:8000"

paths = sys.argv[1:]
if not paths:
    print('Usage: python upload_test.py "path\\to\\file1.pdf" "path\\to\\file2.csv"')
    sys.exit()

for p in paths:
    if not os.path.exists(p):
        print("File not found:", p)
        sys.exit()

# 1. Log in
email = input("Email: ")
password = getpass.getpass("Password: ")
r = requests.post(f"{BASE}/api/auth/login", json={"email": email, "password": password})
if r.status_code != 200:
    print("Login failed:", r.json())
    sys.exit()
headers = {"Authorization": f"Bearer {r.json()['access_token']}"}

# 2. Upload
files = [("files", (os.path.basename(p), open(p, "rb"))) for p in paths]
r = requests.post(f"{BASE}/api/documents/upload", headers=headers, files=files)
print("Upload response code:", r.status_code)
data = r.json()
if r.status_code != 201:
    print(data)
    sys.exit()

for rej in data["rejected"]:
    print("REJECTED:", rej["filename"], "-", rej["reason"])
ids = [d["id"] for d in data["documents"]]

# 3. Watch the progress (up to 10 minutes)
last = {}
for _ in range(300):
    docs = requests.get(f"{BASE}/api/documents", headers=headers).json()
    mine = [d for d in docs if d["id"] in ids]
    for d in mine:
        line = f'{d["status"]} | {d["stage"]}'
        if last.get(d["id"]) != line:
            print(f'[{d["id"]}] {d["filename"]}: {line}')
            last[d["id"]] = line
    if all(d["status"] in ("completed", "failed") for d in mine):
        break
    time.sleep(2)

print("\nFinal result:")
for d in mine:
    print(f'[{d["id"]}] {d["filename"]} -> {d["status"]}, pages={d["page_count"]}, ocr={d["used_ocr"]}')
    if d["error_message"]:
        print("    error:", d["error_message"])