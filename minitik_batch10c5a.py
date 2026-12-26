from pathlib import Path
from datetime import datetime
import shutil
import sys

FILE = Path("templates/profile.html")

if not FILE.exists():
    print("ERROR: Profile template not found.")
    sys.exit(1)

original = FILE.read_text()
updated = original

backup_dir = Path("backups") / (
    "batch10c5a_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup_dir.mkdir(parents=True, exist_ok=False)
shutil.copy2(FILE, backup_dir / "profile.html")

try:
    anchor = """ .tool-btn:active {
    transform: scale(.97);
}"""

    replacement = """ .tool-btn:active {
    transform: scale(.97);
}

.tool-btn:focus-visible {
    outline: 2px solid var(--profile-cyan);
    outline-offset: 3px;
}

.tool-btn {
    position: relative;
    isolation: isolate;
    min-height: 52px;
    overflow: hidden;
    -webkit-tap-highlight-color: transparent;
}

.tool-btn::before {
    content: "";
    position: absolute;
    inset: 0;
    z-index: -1;
    opacity: 0;
    background: linear-gradient(
        110deg,
        rgba(146,112,255,.16),
        rgba(72,220,232,.08)
    );
    transition: opacity .18s ease;
}

.tool-btn:hover::before,
.tool-btn:focus-visible::before {
    opacity: 1;
}

.tool-btn:active {
    border-color: rgba(146,112,255,.65);
    background: #20283b;
}"""

    # Match the exact CSS without relying on leading whitespace.
    anchor = anchor.lstrip()
    replacement = replacement.lstrip()

    if updated.count(anchor) != 1:
        raise RuntimeError(
            "Could not uniquely locate creator tool interaction CSS."
        )

    updated = updated.replace(anchor, replacement, 1)

    # Stronger active profile-tab state.
    old_tabs = """.profile-tab.active {
    color: #fff;
    background: linear-gradient(120deg, #443574, #30264f);
    border-color: rgba(164, 139, 255, .28);
}"""

    new_tabs = """.profile-tab.active {
    color: #fff;
    background: linear-gradient(120deg, #514087, #30264f);
    border-color: rgba(164, 139, 255, .48);
    box-shadow: 0 3px 13px rgba(126, 91, 239, .16);
}

.profile-tab {
    -webkit-tap-highlight-color: transparent;
}

.profile-tab:active {
    transform: scale(.97);
}

.profile-tab:focus-visible {
    outline: 2px solid var(--profile-cyan);
    outline-offset: 3px;
}"""

    if updated.count(old_tabs) != 1:
        raise RuntimeError("Profile tab CSS anchor not found uniquely.")

    updated = updated.replace(old_tabs, new_tabs, 1)

    # Better profile action touch feedback.
    old_action = """.profile-btn:active {
    transform: scale(.96);
}"""

    new_action = """.profile-btn:active {
    transform: scale(.96);
    opacity: .86;
}

.profile-btn {
    -webkit-tap-highlight-color: transparent;
}

.profile-form button {
    font-family: inherit;
}"""

    if updated.count(old_action) != 1:
        raise RuntimeError("Profile action CSS anchor not found uniquely.")

    updated = updated.replace(old_action, new_action, 1)

    # Improve small-screen creator tool layout.
    mobile_anchor = """    .tools-grid {
        gap: 7px;
    }"""

    mobile_replacement = """    .tools-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 7px;
    }

    .creator-tools {
        padding: 13px 10px;
    }"""

    if updated.count(mobile_anchor) != 1:
        raise RuntimeError("Mobile creator tools CSS anchor not found.")

    updated = updated.replace(
        mobile_anchor, mobile_replacement, 1
    )

    # Make profile tabs keyboard accessible.
    js_old = """    tabs.forEach(function (tab) {
        tab.addEventListener('click', function () {
            const selected = tab.dataset.profileTab;

            tabs.forEach(function (item) {
                const active = item === tab;
                item.classList.toggle('active', active);
                item.setAttribute('aria-selected', active ? 'true' : 'false');
            });

            panels.forEach(function (panel) {
                panel.hidden = panel.id !== selected;
            });
        });
    });"""

    js_new = """    function activateTab(tab) {
        const selected = tab.dataset.profileTab;

        tabs.forEach(function (item) {
            const active = item === tab;
            item.classList.toggle('active', active);
            item.setAttribute('aria-selected', active ? 'true' : 'false');
            item.tabIndex = active ? 0 : -1;
        });

        panels.forEach(function (panel) {
            panel.hidden = panel.id !== selected;
        });
    }

    tabs.forEach(function (tab, index) {
        tab.addEventListener('click', function () {
            activateTab(tab);
        });

        tab.addEventListener('keydown', function (event) {
            let nextIndex = index;

            if (event.key === 'ArrowRight') {
                nextIndex = (index + 1) % tabs.length;
            } else if (event.key === 'ArrowLeft') {
                nextIndex = (index - 1 + tabs.length) % tabs.length;
            } else if (event.key === 'Home') {
                nextIndex = 0;
            } else if (event.key === 'End') {
                nextIndex = tabs.length - 1;
            } else {
                return;
            }

            event.preventDefault();
            tabs[nextIndex].focus();
            activateTab(tabs[nextIndex]);
        });
    });

    tabs.forEach(function (tab) {
        tab.tabIndex = tab.classList.contains('active') ? 0 : -1;
    });"""

    if updated.count(js_old) != 1:
        raise RuntimeError(
            "Could not uniquely locate profile tab JavaScript."
        )

    updated = updated.replace(js_old, js_new, 1)

    checks = [
        ("Creator tool focus styling", ".tool-btn:focus-visible" in updated),
        ("Creator tool gradient interaction", ".tool-btn::before" in updated),
        ("Improved active profile tabs", "rgba(164, 139, 255, .48)" in updated),
        ("Profile button touch feedback", "opacity: .86;" in updated),
        ("Mobile creator tool layout", "grid-template-columns: repeat(2, minmax(0, 1fr));" in updated),
        ("Keyboard arrow navigation", "event.key === 'ArrowRight'" in updated),
        ("Keyboard Home and End navigation", "event.key === 'Home'" in updated and "event.key === 'End'" in updated),
        ("Existing profile routes preserved", 'action="/follow/{{ user.username }}"' in updated),
        ("Existing Creator Studio links preserved", 'href="/creator/analytics"' in updated),
    ]

    failed = [name for name, passed in checks if not passed]
    if failed:
        raise RuntimeError("Verification failed: " + ", ".join(failed))

    FILE.write_text(updated)

    if FILE.read_text() != updated:
        raise RuntimeError("Saved profile template verification failed.")

    print()
    print("BATCH 10C5A APPLIED SUCCESSFULLY")

    for name, _ in checks:
        print("PASS:", name)

    print("Profile route and database logic: untouched")
    print("Creator earnings and withdrawal routes: untouched")
    print("Backup folder:", backup_dir)

except Exception as exc:
    FILE.write_text(original)
    print()
    print("ERROR: Batch 10C5A failed.")
    print("Original profile.html restored.")
    print("Backup folder:", backup_dir)
    print("Reason:", exc)
    sys.exit(1)
