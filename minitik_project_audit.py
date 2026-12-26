from pathlib import Path
import re
import subprocess

ROOT = Path(".")
OUTPUT = ROOT / "MINITIK_PROJECT_AUDIT.txt"

SKIP_DIRS = {
    ".git", "__pycache__", "venv", ".venv",
    "node_modules", "backups", ".pytest_cache"
}

def files_in(folder):
    path = ROOT / folder
    if not path.exists():
        return []
    return sorted(
        p for p in path.rglob("*")
        if p.is_file()
        and not any(part in SKIP_DIRS for part in p.parts)
    )

def read_text(path):
    try:
        return path.read_text(errors="replace")
    except Exception:
        return ""

report = []

def section(title, lines):
    report.append("")
    report.append("=" * 72)
    report.append(title)
    report.append("=" * 72)
    report.extend(lines if lines else ["No entries found."])

# Main project files
all_files = [
    p for p in ROOT.rglob("*")
    if p.is_file()
    and not any(part in SKIP_DIRS for part in p.parts)
    and not p.name.startswith(".env")
]

section("1. PROJECT FILE INVENTORY", [
    f"{p} ({p.stat().st_size:,} bytes)"
    for p in sorted(all_files)
])

# Flask routes
main_file = ROOT / "main.py"
main_text = read_text(main_file)

routes = []
for match in re.finditer(
    r"@app\.route\((.*?)\)\s*(?:@\w+(?:\([^)]*\))?\s*)*"
    r"def\s+([A-Za-z_]\w*)\s*\(",
    main_text,
    re.S
):
    route_declaration = " ".join(match.group(1).split())
    function_name = match.group(2)
    routes.append(f"{route_declaration}  ->  {function_name}")

section("2. FLASK ROUTES", routes)

# Templates
templates = files_in("templates")
section("3. HTML TEMPLATES", [
    str(p) for p in templates
])

# Static assets
static_files = files_in("static")
section("4. STATIC ASSETS", [
    str(p) for p in static_files
])

# Database tables
source_files = [
    p for p in all_files
    if p.suffix.lower() in {".py", ".sql"}
]
table_names = set()

for path in source_files:
    content = read_text(path)
    for match in re.finditer(
        r"\bCREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?"
        r'[\"`]?([A-Za-z_]\w*)',
        content,
        re.I
    ):
        table_names.add(match.group(1))

section("5. DATABASE TABLES FOUND IN SOURCE", sorted(table_names))

# Potential unfinished work
unfinished = []
for path in all_files:
    if path.suffix.lower() not in {
        ".py", ".js", ".html", ".css", ".sql"
    }:
        continue

    content = read_text(path)
    for number, line in enumerate(content.splitlines(), 1):
        if re.search(
            r"\b(TODO|FIXME|XXX|NOT IMPLEMENTED|COMING SOON|"
            r"PLACEHOLDER)\b",
            line,
            re.I
        ):
            clean = line.strip()
            if clean:
                unfinished.append(
                    f"{path}:{number}: {clean[:220]}"
                )

section("6. TODO / PLACEHOLDER MARKERS", unfinished)

# Feature signals: these are evidence, not proof of completion
feature_groups = {
    "Authentication and accounts": [
        "login", "signup", "register", "logout", "password"
    ],
    "Feed and video": [
        "foryou", "following", "trending", "video", "upload"
    ],
    "Stories": [
        "story", "story_studio", "view_story"
    ],
    "Profiles and social": [
        "profile", "follow", "friend", "block"
    ],
    "Engagement": [
        "like", "comment", "share", "save", "hashtag"
    ],
    "Messaging and notifications": [
        "message", "chat", "notification"
    ],
    "Creator and monetization": [
        "coin", "tip", "subscription", "earning",
        "withdraw", "monetization"
    ],
    "Moderation and administration": [
        "admin", "report", "moderation", "appeal",
        "ban", "verify", "support"
    ],
    "Editing tools": [
        "photo_editor", "video_editor", "cropper",
        "trim", "cover", "filter"
    ],
    "Security and performance": [
        "csrf", "rate_limit", "cache", "index",
        "security", "session"
    ]
}

searchable = "\n".join(
    read_text(p) for p in all_files
    if p.suffix.lower() in {
        ".py", ".js", ".html", ".css", ".sql"
    }
).lower()

feature_lines = []
for feature, terms in feature_groups.items():
    found = [term for term in terms if term in searchable]
    feature_lines.append(
        f"{feature}: FOUND REFERENCES ({', '.join(found)})"
        if found else f"{feature}: NO REFERENCES FOUND"
    )

section("7. FEATURE CODE SIGNALS (NOT COMPLETION CERTIFICATION)", feature_lines)

# Git status
try:
    result = subprocess.run(
        ["git", "status", "--short", "--branch"],
        capture_output=True,
        text=True,
        timeout=10
    )
    git_lines = result.stdout.strip().splitlines()
    if result.returncode != 0:
        git_lines = ["Git status unavailable: " + result.stderr.strip()]
except Exception as exc:
    git_lines = [f"Git status unavailable: {exc}"]

section("8. GIT STATUS", git_lines)

# Requirements
requirements = ROOT / "requirements.txt"
section("9. REQUIREMENTS", (
    read_text(requirements).splitlines()
    if requirements.exists() else []
))

# Summary
report.insert(0, "MINITIK-V2 PROJECT AUDIT")
report.insert(1, "Generated from the current local repository.")
report.insert(2, "File and keyword presence does not prove a feature works.")

OUTPUT.write_text("\n".join(report) + "\n")

print("\n".join(report))
print("\nAUDIT SAVED TO:", OUTPUT.resolve())
print("TOTAL PROJECT FILES:", len(all_files))
print("TOTAL FLASK ROUTES FOUND:", len(routes))
print("TOTAL TEMPLATES:", len(templates))
print("TOTAL STATIC FILES:", len(static_files))
print("TOTAL DATABASE TABLES FOUND:", len(table_names))
