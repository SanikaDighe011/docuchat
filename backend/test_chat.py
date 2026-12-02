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


def ask(message, conversation_id=None, document_ids=None, regenerate=False):
    body = {"message": message, "conversation_id": conversation_id,
            "document_ids": document_ids, "regenerate": regenerate}
    r = requests.post(f"{BASE}/api/chat", json=body, headers=headers, timeout=180)
    if r.status_code != 200:
        print("  ERROR", r.status_code, r.json())
        return None
    data = r.json()
    a = data["assistant_message"]
    print("  ANSWER:", a["content"])
    for s in a["sources"]:
        print(f'  SOURCE [{s["n"]}] {s["filename"]}, page {s["page"]}: {s["snippet"][:80]!r}')
    return data


docs = requests.get(f"{BASE}/api/documents", headers=headers).json()
print("Your ready documents:")
for d in docs:
    if d["status"] == "completed":
        print(f'  id={d["id"]}  {d["filename"]}')

print("\n1) A question the documents answer")
first = ask("Who is the owner of the coffee shop?")
if not first:
    raise SystemExit
cid = first["conversation"]["id"]

print("\n2) A follow-up that needs chat memory")
ask("And how much does a large cold coffee cost?", conversation_id=cid)

print("\n3) Regenerate the last answer")
ask("", conversation_id=cid, regenerate=True)

print("\n4) A question that is NOT in the documents")
ask("What is the capital of Mars?", conversation_id=cid)

print("\n5) Restricted to a document id that does not exist")
ask("Who is the owner of the coffee shop?", document_ids=[99999])

print("\n6) Saved history")
detail = requests.get(f"{BASE}/api/chat/conversations/{cid}", headers=headers).json()
print("  Conversation:", detail["conversation"]["title"])
print("  Messages saved:", len(detail["messages"]), "(expected 6: 3 questions and 3 answers)")