from pathlib import Path
from datetime import datetime
import shutil
import sys

FILE = Path("templates/view_story.html")

if not FILE.exists():
    print("ERROR: Story viewer template not found.")
    sys.exit(1)

original = FILE.read_text()
updated = original

backup_dir = Path("backups") / (
    "batch10c6a_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)

backup_dir.mkdir(parents=True, exist_ok=False)
shutil.copy2(FILE, backup_dir / "view_story.html")

try:
    old_navigation = 'window.location.href = "/stories";'
    new_navigation = (
        'window.location.href = '
        '{{ url_for("profile", username=story.username)|tojson }};'
    )

    if updated.count(old_navigation) != 1:
        raise RuntimeError(
            "Could not uniquely locate the final-story navigation."
        )

    updated = updated.replace(
        old_navigation,
        new_navigation,
        1
    )

    checks = [
        (
            "Final story returns to creator profile",
            new_navigation in updated
        ),
        (
            "Existing next-story navigation preserved",
            'window.location.href = "/story/{{ next_id }}";' in updated
        ),
        (
            "Previous-story navigation preserved",
            'window.location.href = "/story/{{ prev_id }}";' in updated
        ),
        (
            "Story media rendering preserved",
            'class="story-media"' in updated
        ),
        (
            "Story progress indicator preserved",
            'id="progress"' in updated
        ),
    ]

    failed = [name for name, passed in checks if not passed]

    if failed:
        raise RuntimeError(
            "Verification failed: " + ", ".join(failed)
        )

    FILE.write_text(updated)

    if FILE.read_text() != updated:
        raise RuntimeError("Saved template verification failed.")

    print()
    print("BATCH 10C6A APPLIED SUCCESSFULLY")

    for name, _ in checks:
        print("PASS:", name)

    print("Story routes and database logic: untouched")
    print("Story publishing and editing: untouched")
    print("Backup folder:", backup_dir)

except Exception as exc:
    FILE.write_text(original)

    print()
    print("ERROR: Batch 10C6A failed.")
    print("Original view_story.html restored.")
    print("Backup folder:", backup_dir)
    print("Reason:", exc)
    sys.exit(1)
