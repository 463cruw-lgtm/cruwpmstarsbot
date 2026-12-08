import sqlite3
import os

# Railway'da /data, VS Code'da loyiha papkasi
if os.path.exists("/data"):
    DB_PATH = "/data/users.db"
else:
    DB_PATH = "users.db"

os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)

db = sqlite3.connect(DB_PATH, check_same_thread=False)
sql = db.cursor()