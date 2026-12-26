from pathlib import Path
from datetime import datetime
import shutil

file = Path("templates/profile.html")

if not file.exists():
    raise SystemExit("STOP: templates/profile.html not found.")

content = file.read_text()

old = '''        <a href="/monetization" class="tool-btn">💰 Monetization</a>  <!-- FIXED -->'''

new = '''        <a href="/monetization" class="tool-btn">💰 Monetization</a>  <!-- FIXED -->
        {% if user.verified %}
        <a href="/creator/tips" class="tool-btn">💝 Tips received</a>
        {% endif %}'''

if content.count(old) != 1:
    raise SystemExit(
        "STOP: Expected Monetization link was not found exactly once. "
        "No changes made."
    )

backup = Path(
    "profile_before_tips_link_" +
    datetime.now().strftime("%Y%m%d_%H%M%S") + ".html"
)

shutil.copy2(file, backup)
file.write_text(content.replace(old, new, 1))

print("Profile Tips link added successfully.")
print("Backup created:", backup)

check = file.read_text()

if 'href="/creator/tips"' not in check:
    shutil.copy2(backup, file)
    raise SystemExit("Verification failed. Original profile restored.")

print("PROFILE TEMPLATE CHECK: PASSED")
