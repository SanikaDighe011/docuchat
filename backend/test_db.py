from database import Base, SessionLocal, engine
import models

Base.metadata.create_all(bind=engine)
db = SessionLocal()

# Clean up an old test user if one exists
old = db.query(models.User).filter_by(email="test@example.com").first()
if old:
    db.delete(old)
    db.commit()

# 1. Create a user
user = models.User(full_name="Test User", email="test@example.com",
                   password_hash="not-a-real-hash")
db.add(user)
db.commit()
db.refresh(user)
print("Created user with id:", user.id)

# 2. Give the user a document
doc = models.Document(user_id=user.id, filename="notes.pdf",
                      stored_name="abc123.pdf", file_type="pdf", size_bytes=2048)
db.add(doc)

# 3. Give the user a conversation with two messages
chat = models.Conversation(user_id=user.id, title="My first chat")
chat.messages.append(models.Message(role="user", content="What is a surrogate key?"))
chat.messages.append(models.Message(role="assistant", content="An artificial identifier."))
db.add(chat)
db.commit()

# 4. Read it back
u = db.query(models.User).filter_by(email="test@example.com").first()
print("User:", u.full_name, "|", u.email)
print("Documents:", [d.filename for d in u.documents])
for c in u.conversations:
    print("Chat:", c.title)
    for m in c.messages:
        print("  ", m.role, "->", m.content)

# 5. Delete the user; documents and chats should disappear too
db.delete(u)
db.commit()
print("Users left:", db.query(models.User).count())
print("Documents left:", db.query(models.Document).count())
print("Messages left:", db.query(models.Message).count())
db.close()