import getpass

import requests

BASE = "http://127.0.0.1:8000"

email = input("Email: ")
password = getpass.getpass("Password: ")
r = requests.post(f"{BASE}/api/auth/login", json={"email": email, "password": password})
if r.status_code != 200:
    print("Login failed:", r.json())
    raise SystemExit
headers = {"Authorization": f"Bearer {r.json()['access_token']}"}

docs = requests.get(f"{BASE}/api/documents", headers=headers).json()
tables = [d for d in docs if d["status"] == "completed" and d["file_type"] in ("csv", "xls", "xlsx")]
if not tables:
    print("No ready CSV/Excel document. Upload one first.")
    raise SystemExit
table_id = tables[0]["id"]
print(f"Using table: id={table_id} {tables[0]['filename']}\n")


def ask(message, conversation_id=None):
    body = {"message": message, "conversation_id": conversation_id, "document_ids": [table_id]}
    r = requests.post(f"{BASE}/api/chat", json=body, headers=headers, timeout=240)
    if r.status_code != 200:
        print("  ERROR", r.status_code, r.json(), "\n")
        return None
    data = r.json()
    a = data["assistant_message"]
    print("  ANSWER:", a["content"])
    d = a.get("data")
    if d:
        print("  TABLE columns:", d["columns"])
        for row in d["rows"][:6]:
            print("    ", row)
        print("  CHART:", d.get("chart"))
    for s in a["sources"]:
        print("  HOW:", s["snippet"].replace("\n", " | "))
    print()
    return data


questions = [
    "How many customers churned?",
    "What percentage of customers churned?",
    "Churn rate by contract type",
    "What is the average monthly charge for each internet service?",
    "What percentage of senior citizens churned?",
    "Show the top 5 customers by total charges",
    "Which columns have missing values?",
    "Show the distribution of tenure",
    "What is the capital of Mars?",
]

for i, q in enumerate(questions, 1):
    print(f"{i}) {q}")
    ask(q)

print("10) Follow-up with chat memory")
first = ask("How many customers churned?")
if first:
    ask("What about only senior citizens?", conversation_id=first["conversation"]["id"])