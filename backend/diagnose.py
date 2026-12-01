import models
import vector_store
from database import SessionLocal

db = SessionLocal()

print("=== USERS ===")
for u in db.query(models.User).all():
    print(f"id={u.id}  email={u.email}")

print("\n=== DOCUMENTS ===")
docs = db.query(models.Document).all()
if not docs:
    print("(no documents: the upload never reached the server)")
for d in docs:
    print(f"id={d.id} user={d.user_id} file={d.filename} status={d.status} "
          f"stage='{d.stage}' ocr={d.used_ocr} pages={d.page_count}")
    if d.error_message:
        print("    ERROR:", d.error_message)

print("\n=== CHUNKS IN VECTOR DATABASE ===")
for u in db.query(models.User).all():
    print(f"user {u.id}: {vector_store.user_collection(u.id).count()} chunks")

db.close()