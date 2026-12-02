from backend.database.db import db
from backend.database.models import PeakHourWaitlist


print("Model table name:", PeakHourWaitlist._meta.table_name)
print("Database name:", db.database)

db.connect(reuse_if_open=True)

print("Tables before creation:")
print(db.get_tables())

db.create_tables(
    [PeakHourWaitlist],
    safe=True
)

print("Tables after creation:")
print(db.get_tables())

db.close()