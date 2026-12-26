from pathlib import Path
import shutil

template = Path("templates/profile.html")
backup = Path("templates/profile_before_video_cover_fix.html")

if not template.exists():
    raise SystemExit("STOP: templates/profile.html was not found.")

if backup.exists():
    raise SystemExit("STOP: Backup already exists. No files changed.")

source = template.read_text()

old = '<video src="{{ video.video }}" muted></video>'
new = '<video src="{{ video.video }}" poster="{{ video.cover or "" }}" muted></video>'

if source.count(old) != 1:
    raise SystemExit(
        "STOP: Expected exactly one profile video element. "
        "No files changed."
    )

shutil.copy2(template, backup)
template.write_text(source.replace(old, new, 1))

print("SUCCESS: Profile video covers are now enabled.")
print("Backup:", backup)
