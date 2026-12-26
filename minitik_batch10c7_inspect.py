from pathlib import Path
import re

files = [
    "templates/base.html",
    "templates/index.html",
    "templates/profile.html",
    "templates/story_upload.html",
    "templates/story_studio.html",
    "templates/view_story.html",
]

print("\n========== BATCH 10C7 INSPECTION ==========\n")

for filename in files:
    path = Path(filename)

    print(f"\n========== {filename} ==========")

    if not path.exists():
        print("FILE NOT FOUND")
        continue

    lines = path.read_text(errors="replace").splitlines()

    keywords = re.compile(
        r"story|stories|studio|upload|create",
        re.IGNORECASE
    )

    matches = [
        i for i, line in enumerate(lines)
        if keywords.search(line)
    ]

    if not matches:
        print("No matching references found.")
        continue

    shown = set()

    for index in matches:
        start = max(0, index - 3)
        end = min(len(lines), index + 5)

        if any(i in shown for i in range(start, end)):
            continue

        print(f"\n--- Lines {start + 1}-{end} ---")

        for i in range(start, end):
            print(f"{i + 1}: {lines[i]}")
            shown.add(i)

print("\n========== STORY ROUTES IN MAIN.PY ==========\n")

main = Path("main.py")

if main.exists():
    for number, line in enumerate(
        main.read_text(errors="replace").splitlines(), 1
    ):
        if re.search(r"@app\.route|def .*story|def .*studio", line, re.I):
            print(f"{number}: {line.strip()}")

print("\n========== INSPECTION COMPLETE ==========")
