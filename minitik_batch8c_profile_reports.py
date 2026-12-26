from pathlib import Path
from datetime import datetime
import shutil
import subprocess
import sys

MAIN = Path("main.py")
PROFILE = Path("templates/profile.html")
REPORT_TEMPLATE = Path("templates/report_profile.html")
BASE = Path("templates/base.html")

for path in (MAIN, PROFILE, BASE):
    if not path.exists():
        sys.exit(f"STOP: Missing required file: {path}")

main = MAIN.read_text()
profile = PROFILE.read_text()
base = BASE.read_text()

route_marker = "# ===== MINITIK BATCH 8B VIDEO REPORT ROUTE ====="
button_marker = "<!-- MINITIK BATCH 8C PROFILE REPORT BUTTON -->"

if main.count(route_marker) != 1:
    sys.exit("STOP: Could not uniquely locate Batch 8B route.")

if button_marker in profile:
    sys.exit("STOP: Batch 8C profile button already exists.")

if "report_profile.html" in main:
    sys.exit("STOP: Batch 8C route may already exist.")

if "{% block content %}" not in base:
    sys.exit("STOP: Base template content block not found.")

for required in (
    "login_required",
    "current_user",
    "validate_csrf",
    "abort",
    "flash",
    "render_template",
    "get_db",
):
    if required not in main:
        sys.exit(f"STOP: Required dependency missing: {required}")

# Verify the profile action insertion point.
profile_marker = '<a href="/dm/{{ user.username }}" class="tool-btn">Message</a>'

if profile.count(profile_marker) != 1:
    sys.exit("STOP: Could not uniquely locate the profile Message button.")

# Create backup before editing.
backup_dir = Path("backups") / (
    "batch8c_profile_reports_" +
    datetime.now().strftime("%Y%m%d_%H%M%S")
)

backup_dir.mkdir(parents=True, exist_ok=False)

shutil.copy2(MAIN, backup_dir / "main.py")
shutil.copy2(PROFILE, backup_dir / "profile.html")

if REPORT_TEMPLATE.exists():
    shutil.copy2(REPORT_TEMPLATE, backup_dir / "report_profile.html")

print("Backup created:", backup_dir)

route_code = r'''
# ===== MINITIK BATCH 8C PROFILE REPORT ROUTE =====
@app.route('/report/user/<username>', methods=['GET', 'POST'])
@login_required
def report_profile(username):
    conn = None

    try:
        conn = get_db()
        c = conn.cursor()

        c.execute("""
            SELECT id, username
            FROM users
            WHERE username = %s
        """, (username,))

        target = c.fetchone()

        if not target:
            abort(404)

        if str(target["id"]) == str(current_user.id):
            flash("You cannot report your own profile.")
            return redirect(url_for(
                "profile",
                username=username
            ))

        if request.method == "POST":
            try:
                validate_csrf(
                    request.form.get("csrf_token", "")
                )
            except Exception:
                abort(400)

            allowed_reasons = {
                "spam",
                "harassment",
                "impersonation",
                "inappropriate content",
                "fake account",
                "other",
            }

            reason = request.form.get(
                "reason", ""
            ).strip().lower()

            details = request.form.get(
                "details", ""
            ).strip()

            if reason not in allowed_reasons:
                flash("Please select a valid report reason.")
                return render_template(
                    "report_profile.html",
                    target=target
                )

            if len(details) > 500:
                flash(
                    "Additional details must be 500 characters or fewer."
                )
                return render_template(
                    "report_profile.html",
                    target=target
                )

            # Prevent duplicate reports by the same account.
            c.execute("""
                SELECT id
                FROM reports
                WHERE reporter_id = %s
                  AND target_type = 'user'
                  AND target_id = %s
                LIMIT 1
            """, (
                str(current_user.id),
                str(target["id"])
            ))

            if c.fetchone():
                flash("You have already reported this profile.")
                return redirect(url_for(
                    "profile",
                    username=username
                ))

            c.execute("""
                INSERT INTO reports (
                    reporter_id,
                    target_type,
                    target_id,
                    reason,
                    details,
                    status
                )
                VALUES (%s, 'user', %s, %s, %s, 'pending')
            """, (
                str(current_user.id),
                str(target["id"]),
                reason,
                details or None
            ))

            conn.commit()

            flash("Your profile report has been submitted for review.")

            return redirect(url_for(
                "profile",
                username=username
            ))

        return render_template(
            "report_profile.html",
            target=target
        )

    except Exception:
        if conn:
            conn.rollback()
        raise

    finally:
        if conn:
            conn.close()

# ===== END MINITIK BATCH 8C PROFILE REPORT ROUTE =====

'''

main = main.replace(
    route_marker,
    route_code + route_marker,
    1
)

report_button = r'''
            <!-- MINITIK BATCH 8C PROFILE REPORT BUTTON -->
            {% if current_user %}
            <a href="{{ url_for('report_profile', username=user.username) }}"
               class="tool-btn"
               style="background:#292039;border:1px solid #8068d8;color:#e4dcff">
                ⚑ Report
            </a>
            {% endif %}
            <!-- END MINITIK BATCH 8C PROFILE REPORT BUTTON -->
'''

profile = profile.replace(
    profile_marker,
    profile_marker + "\n" + report_button,
    1
)

report_html = r'''{% extends "base.html" %}

{% block title %}Report Profile | MiniTik{% endblock %}

{% block content %}
<style>
.profile-report-page {
    max-width: 560px;
    margin: 35px auto;
    padding: 20px;
    color: #f5f5ff;
}
.profile-report-card {
    background: #111426;
    border: 1px solid rgba(150,130,255,.22);
    border-radius: 18px;
    padding: 23px;
    box-shadow: 0 12px 35px rgba(0,0,0,.25);
}
.profile-report-card h2 {
    margin: 0 0 10px;
    font-size: 22px;
}
.profile-report-muted {
    color: #a7abc2;
    font-size: 14px;
    line-height: 1.6;
}
.profile-report-field {
    display: block;
    width: 100%;
    box-sizing: border-box;
    margin-top: 12px;
    padding: 13px;
    border-radius: 11px;
    border: 1px solid #343750;
    background: #090c19;
    color: white;
    font-size: 14px;
}
.profile-report-field:focus {
    outline: 2px solid #8170ff;
    border-color: #8170ff;
}
.profile-report-submit {
    width: 100%;
    margin-top: 19px;
    padding: 14px;
    border: 0;
    border-radius: 11px;
    color: white;
    background: linear-gradient(110deg,#7357ff,#a24bdf);
    font-weight: 700;
    font-size: 15px;
    cursor: pointer;
}
.profile-report-cancel {
    display: block;
    text-align: center;
    margin-top: 17px;
    color: #b7b8ca;
    text-decoration: none;
}
.profile-report-note {
    margin-top: 18px;
    padding: 12px;
    border-radius: 10px;
    background: rgba(120,105,255,.09);
    color: #c9c5ed;
    font-size: 12px;
    line-height: 1.6;
}
</style>

<div class="profile-report-page">
    <div class="profile-report-card">
        <h2>Report profile</h2>

        <p class="profile-report-muted">
            You are reporting the profile
            <strong>@{{ target.username }}</strong>.
            Tell us what concerns you.
        </p>

        <form method="POST"
              action="{{ url_for('report_profile', username=target.username) }}">

            <input type="hidden"
                   name="csrf_token"
                   value="{{ csrf_token() }}">

            <label for="reason">Reason for reporting</label>

            <select id="reason"
                    name="reason"
                    class="profile-report-field"
                    required>
                <option value="">Choose a reason</option>
                <option value="spam">Spam or misleading activity</option>
                <option value="harassment">Harassment or bullying</option>
                <option value="impersonation">Impersonation</option>
                <option value="inappropriate content">Inappropriate content</option>
                <option value="fake account">Fake account</option>
                <option value="other">Something else</option>
            </select>

            <label for="details"
                   style="display:block;margin-top:18px">
                Additional details (optional)
            </label>

            <textarea id="details"
                      name="details"
                      class="profile-report-field"
                      rows="4"
                      maxlength="500"
                      placeholder="Explain your concern briefly..."></textarea>

            <button type="submit" class="profile-report-submit">
                Submit report
            </button>
        </form>

        <a class="profile-report-cancel"
           href="{{ url_for('profile', username=target.username) }}">
            Cancel and return to profile
        </a>

        <div class="profile-report-note">
            Reports are reviewed by the MiniTik moderation team.
            Reporting does not automatically suspend an account
            or remove its content.
        </div>
    </div>
</div>
{% endblock %}
'''

# Write all three files.
MAIN.write_text(main)
PROFILE.write_text(profile)
REPORT_TEMPLATE.write_text(report_html)

print("Profile reporting route added.")
print("Profile Report button added.")
print("Profile report form created.")

# Verify Python syntax.
result = subprocess.run(
    [sys.executable, "-m", "py_compile", "main.py"],
    capture_output=True,
    text=True
)

if result.returncode != 0:
    print(result.stderr)
    sys.exit("STOP: Python syntax check failed. Restore the backup.")

# Verify Jinja templates.
try:
    from main import app

    with app.app_context():
        app.jinja_env.get_template("profile.html")
        app.jinja_env.get_template("report_profile.html")

except Exception as error:
    print("Template verification failed:", error)
    sys.exit("STOP: Do not restart yet.")

checks = {
    "Profile report route": "MINITIK BATCH 8C PROFILE REPORT ROUTE" in main,
    "Profile Report button": button_marker in profile,
    "Profile report template": REPORT_TEMPLATE.exists(),
    "CSRF field": 'name="csrf_token"' in report_html,
    "Duplicate prevention": "target_type = 'user'" in main,
    "Self-report prevention": 'str(target["id"]) == str(current_user.id)' in main,
    "Admin compatibility": "'user'" in main and "INSERT INTO reports" in main,
}

print("\n========== BATCH 8C CHECKS ==========")

for label, passed in checks.items():
    print(("PASS: " if passed else "FAIL: ") + label)

if not all(checks.values()):
    sys.exit("Some checks failed. Do not restart.")

print("\nBATCH 8C PATCH APPLIED SUCCESSFULLY.")
print("Backup:", backup_dir)
