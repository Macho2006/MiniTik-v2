from pathlib import Path
from datetime import datetime
import shutil
import sys

path = Path("main.py")
source = path.read_text()

original_startup = '''@app.before_request
def startup():
    if not hasattr(app, 'db_initialized'):
        init_db()
        delete_old_stories()
        app.db_initialized = True
'''

fixed_startup = '''@app.before_request
def startup():
    if getattr(app, 'db_initialized', False):
        return

    with _db_init_lock:
        # Check again after acquiring the lock.
        if getattr(app, 'db_initialized', False):
            return

        init_db()
        delete_old_stories()
        app.db_initialized = True
'''

if source.count(original_startup) != 1:
    print("ERROR: Could not identify the exact startup function.")
    print("No changes were made.")
    sys.exit(1)

if "import threading" not in source:
    if "import time" not in source:
        print("ERROR: Expected import time was not found.")
        sys.exit(1)
    source = source.replace(
        "import time",
        "import time\nimport threading",
        1
    )

if "_db_init_lock = threading.Lock()" not in source:
    if source.count("app = Flask(__name__)") != 1:
        print("ERROR: Could not identify Flask app initialization.")
        sys.exit(1)
    source = source.replace(
        "app = Flask(__name__)",
        "app = Flask(__name__)\n\n# Protect database initialization from simultaneous requests.\n_db_init_lock = threading.Lock()",
        1
    )

source = source.replace(original_startup, fixed_startup, 1)

backup_dir = Path("backups") / (
    "database_startup_fix_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup_dir.mkdir(parents=True, exist_ok=True)
shutil.copy2(path, backup_dir / "main.py")

path.write_text(source)

print("Startup protection patch applied.")
print("Backup:", backup_dir / "main.py")
