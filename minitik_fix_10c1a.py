from pathlib import Path
from datetime import datetime
import shutil
import sys

MAIN = Path("main.py")
source = MAIN.read_text()

anchor = "@app.route('/search')\n@login_required\ndef search():\n"

if source.count(anchor) != 1:
    print("ERROR: Could not safely identify the search function.")
    print("No changes made.")
    sys.exit(1)

if "def search():\n    import re\n" in source:
    print("The re import is already present. No changes needed.")
    sys.exit(0)

backup_dir = Path("backups") / (
    "fix_10c1a_re_import_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup_dir.mkdir(parents=True, exist_ok=False)
shutil.copy2(MAIN, backup_dir / "main.py")

updated = source.replace(
    anchor,
    anchor + "    import re\n",
    1
)

temp = MAIN.with_suffix(".py.repair.tmp")

try:
    temp.write_text(updated)
    temp.replace(MAIN)
except Exception as exc:
    if temp.exists():
        temp.unlink()
    shutil.copy2(backup_dir / "main.py", MAIN)
    print("ERROR: Original file restored.")
    print(exc)
    sys.exit(1)

print("FIX 10C1A APPLIED")
print("Added local re import to search route.")
print("Backup:", backup_dir)
