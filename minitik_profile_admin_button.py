from pathlib import Path
from datetime import datetime
import shutil
import sys

main = Path("main.py")
template = Path("templates/profile.html")

if not main.exists() or not template.exists():
    sys.exit("ERROR: Required files are missing.")

src = main.read_text()
html = template.read_text()

marker = "MINITIK PROFILE ADMIN BUTTON"

if marker in src or marker in html:
    sys.exit("Admin profile button patch already exists. No changes made.")

route_anchor = "        has_unviewed_stories=has_unviewed_stories\n    )"

button_anchor = '<a href="/settings" class="tool-btn" style="background:#222;padding:8px 20px;border-radius:8px;display:inline-block;margin-bottom:15px">Edit Profile</a>'

if src.count(route_anchor) != 1:
    sys.exit("Could not uniquely locate the profile render arguments.")

if html.count(button_anchor) != 1:
    sys.exit("Could not uniquely locate the Edit Profile button.")

backup = Path("backups") / (
    "profile_admin_button_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup.mkdir(parents=True, exist_ok=False)

shutil.copy2(main, backup / "main.py")
shutil.copy2(template, backup / "profile.html")

# Pass administrator status safely to the profile template.
src = src.replace(
    route_anchor,
    """        has_unviewed_stories=has_unviewed_stories,
        # MINITIK PROFILE ADMIN BUTTON
        is_admin=bool(
            current_user.is_authenticated
            and current_user.is_admin
        )
    )""",
    1
)

# Add the link directly below Edit Profile.
html = html.replace(
    button_anchor,
    button_anchor + """
        {% if is_admin %}
        <!-- MINITIK PROFILE ADMIN BUTTON -->
        <a href="/admin" class="tool-btn"
           style="background:linear-gradient(135deg,#51418b,#30245e);
                  color:#fff;padding:10px 20px;
                  display:inline-block;margin:0 0 15px 8px;
                  border:1px solid #8068d8;">
            🛡️ Admin Dashboard
        </a>
        {% endif %}
""",
    1
)

main.write_text(src)
template.write_text(html)

print("SUCCESS: Admin Dashboard profile link added.")
print("Backup:", backup)
