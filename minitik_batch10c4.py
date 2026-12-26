from pathlib import Path
from datetime import datetime
import shutil
import sys

BASE = Path("templates/base.html")

if not BASE.exists():
    print("ERROR: templates/base.html not found.")
    sys.exit(1)

original = BASE.read_text()
updated = original

backup_dir = Path("backups") / (
    "batch10c4_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup_dir.mkdir(parents=True, exist_ok=False)
shutil.copy2(BASE, backup_dir / "base.html")

def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        raise RuntimeError(
            f"{label}: expected exactly 1 match, found {count}."
        )
    return source.replace(old, new, 1)

try:
    # 1. Correct the bottom Home active state.
    updated = replace_once(
        updated,
        """<a href="/" class="{{ 'active' if tab=='foryou' or tab=='following' else '' }}">""",
        """<a href="/"
     {% if tab == 'foryou' %}aria-current="page"{% endif %}
     class="{{ 'active' if tab=='foryou' else '' }}">""",
        "Bottom Home link"
    )

    # 2. Add accessible active-page state to the top tabs.
    updated = replace_once(
        updated,
        """<a href="/following" class="{{ 'active' if tab=='following' else '' }}">Following</a>""",
        """<a href="/following"
               {% if tab == 'following' %}aria-current="page"{% endif %}
               class="{{ 'active' if tab=='following' else '' }}">Following</a>""",
        "Top Following link"
    )

    updated = replace_once(
        updated,
        """<a href="/trending" class="{{ 'active' if tab=='trending' else '' }}">Trending</a>""",
        """<a href="/trending"
               {% if tab == 'trending' %}aria-current="page"{% endif %}
               class="{{ 'active' if tab=='trending' else '' }}">Trending</a>""",
        "Top Trending link"
    )

    updated = replace_once(
        updated,
        """<a href="/" class="{{ 'active' if tab=='foryou' else '' }}">For You</a>""",
        """<a href="/"
               {% if tab == 'foryou' %}aria-current="page"{% endif %}
               class="{{ 'active' if tab=='foryou' else '' }}">For You</a>""",
        "Top For You link"
    )

    # 3. Add accessible active-page state to bottom Discover.
    updated = replace_once(
        updated,
        """<a href="/trending" class="{{ 'active' if tab=='trending' else '' }}">""",
        """<a href="/trending"
     {% if tab == 'trending' %}aria-current="page"{% endif %}
     class="{{ 'active' if tab=='trending' else '' }}">""",
        "Bottom Discover link"
    )

    # 4. Improve bottom navigation touch and active states.
    css_old = """        .bottom-nav a.active {
            color: #fff;
        }"""

    css_new = """        .bottom-nav a.active {
            color: #ffffff;
        }

        .bottom-nav a {
            -webkit-tap-highlight-color: transparent;
            user-select: none;
            transition: color .18s ease, opacity .18s ease,
                        transform .18s ease;
        }

        .bottom-nav a.active .nav-icon {
            color: #9b82ff;
            filter: drop-shadow(0 0 7px rgba(155,130,255,.32));
        }

        .bottom-nav a:active {
            transform: scale(.94);
            opacity: .82;
        }

        .bottom-nav a:focus-visible,
        .top-tabs a:focus-visible {
            outline: 2px solid #9b82ff;
            outline-offset: 5px;
            border-radius: 5px;
        }"""

    updated = replace_once(
        updated, css_old, css_new, "Bottom navigation CSS"
    )

    # 5. Verify the changes before writing.
    checks = [
        ("Home active only on For You",
         "tab=='foryou' or tab=='following'" not in updated),
        ("Bottom Home has accessible state",
         """{% if tab == 'foryou' %}aria-current="page"{% endif %}""" in updated),
        ("Top Following has accessible state",
         """{% if tab == 'following' %}aria-current="page"{% endif %}""" in updated),
        ("Top Trending has accessible state",
         updated.count("""{% if tab == 'trending' %}aria-current="page"{% endif %}""") == 2),
        ("Top For You has accessible state",
         updated.count("""{% if tab == 'foryou' %}aria-current="page"{% endif %}""") == 2),
        ("Violet active icon styling",
         ".bottom-nav a.active .nav-icon" in updated),
        ("Touch interaction styling",
         ".bottom-nav a:active" in updated),
    ]

    failed = [label for label, passed in checks if not passed]
    if failed:
        raise RuntimeError("Verification failed: " + ", ".join(failed))

    BASE.write_text(updated)

    # Confirm saved file matches the verified content.
    if BASE.read_text() != updated:
        raise RuntimeError("Saved template verification failed.")

    print()
    print("BATCH 10C4 APPLIED SUCCESSFULLY")
    for label, passed in checks:
        print("PASS:", label)

    print("Video feed and playback JavaScript: untouched")
    print("Trending discovery: untouched")
    print("Backup folder:", backup_dir)

except Exception as exc:
    BASE.write_text(original)
    print()
    print("ERROR: Batch 10C4 failed.")
    print("Original base.html restored.")
    print("Backup folder:", backup_dir)
    print("Reason:", exc)
    sys.exit(1)
