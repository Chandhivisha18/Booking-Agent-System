from backend.database.db import db


db.connect(reuse_if_open=True)

tables = db.get_tables()

print("Connected database:", db.database)
print("Existing tables:")

for table in tables:
    print("-", table)

db.close()