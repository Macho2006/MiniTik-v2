from pathlib import Path
import shutil
import sys

main = Path("main.py")
backup = Path("main_before_supabase_dns_fix.py")

if not main.exists():
    sys.exit("STOP: main.py not found.")

if backup.exists():
    sys.exit(f"STOP: Backup already exists: {backup}")

source = main.read_text()

old = "conn = psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)"

new = """conn = psycopg2.connect(
        DATABASE_URL,
        hostaddr="18.202.64.2",
        cursor_factory=RealDictCursor
    )"""

if source.count(old) != 1:
    sys.exit("STOP: Expected one database connection line. No changes made.")

updated = source.replace(old, new, 1)

shutil.copy2(main, backup)
main.write_text(updated)

print("SUPABASE DNS PATCH APPLIED")
print("Backup:", backup)
