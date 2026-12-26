from pathlib import Path
from datetime import datetime
import shutil
import sys

FILE = Path("templates/story_studio.html")

if not FILE.exists():
    print("ERROR: Story Studio template not found.")
    sys.exit(1)

original = FILE.read_text()
updated = original

old = '<a class="studio-back" href="/">&#8592; Back</a>'

new = (
    '<a class="studio-back" '
    'href="{{ url_for(\'profile\', username=current_user.username) }}">'
    '&#8592; Back</a>'
)

backup_dir = Path("backups") / (
    "batch10c7a_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)

backup_dir.mkdir(parents=True, exist_ok=False)
shutil.copy2(FILE, backup_dir / "story_studio.html")

try:
    if updated.count(old) != 1:
        raise RuntimeError(
            "Could not uniquely locate the Story Studio Back link."
        )

    updated = updated.replace(old, new, 1)

    checks = [
        ("Back link returns to creator profile", new in updated),
        ("Story editor remains present", 'id="photo-editor"' in updated),
        ("Photo export remains present", 'id="export-photo"' in updated),
        ("Final review remains present", 'id="story-final-review"' in updated),
        ("Edited story publishing remains present",
         'id="publish-edited-story"' in updated),
        ("Video preview remains present",
         'id="story-video-preview"' in updated),
    ]

    failed = [name for name, passed in checks if not passed]

    if failed:
        raise RuntimeError("Failed checks: " + ", ".join(failed))

    FILE.write_text(updated)

    if FILE.read_text() != updated:
        raise RuntimeError("Saved file verification failed.")

    print("\nBATCH 10C7A APPLIED SUCCESSFULLY")

    for name, _ in checks:
        print("PASS:", name)

    print("Existing Add Story button: preserved")
    print("Story routes and database logic: untouched")
    print("Backup folder:", backup_dir)

except Exception as exc:
    FILE.write_text(original)
    print("\nERROR: Batch 10C7A failed.")
    print("Original template restored.")
    print("Reason:", exc)
    sys.exit(1)
