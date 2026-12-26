from pathlib import Path
import shutil
import sys

main = Path("main.py")
backup = Path("main_before_story_indent_fix.py")

if not main.exists():
    sys.exit("STOP: main.py not found.")

if backup.exists():
    sys.exit(f"STOP: Backup already exists: {backup}")

source = main.read_text()

old = '''\nc.execute("""
            SELECT id
            FROM stories
            WHERE id > %s AND timestamp > %s'''

new = '''\n        c.execute("""
            SELECT id
            FROM stories
            WHERE id > %s AND timestamp > %s'''

if source.count(old) != 1:
    sys.exit("STOP: Expected exactly one indentation problem; no changes made.")

updated = source.replace(old, new, 1)

shutil.copy2(main, backup)
main.write_text(updated)

print("STORY INDENTATION FIX APPLIED")
print("Backup created:", backup)
