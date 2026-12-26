from pathlib import Path
import shutil
import sys

main = Path("main.py")
backup = Path("main_before_story_tracking_fix.py")

if not main.exists():
    sys.exit("STOP: main.py not found.")

if backup.exists():
    sys.exit(f"STOP: Backup already exists: {backup}")

source = main.read_text()

bad = "\\1\n"
good = """        if not story:
            flash('This story is unavailable or has expired.')
            return redirect('/')

"""

count = source.count(bad)

if count != 1:
    sys.exit(f"STOP: Expected one broken insertion, found {count}.")

updated = source.replace(bad, good, 1)

shutil.copy2(main, backup)
main.write_text(updated)

print("STORY TRACKING FIX APPLIED")
print("Backup created:", backup)
