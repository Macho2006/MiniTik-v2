from pathlib import Path
from datetime import datetime
import shutil
import re
import subprocess
import sys

ROOT = Path(".")
MAIN = ROOT / "main.py"
FEED = ROOT / "templates" / "index.html"
REPORT_TEMPLATE = ROOT / "templates" / "report_content.html"

for path in (MAIN, FEED):
    if not path.exists():
        sys.exit(f"STOP: Missing required file: {path}")

main = MAIN.read_text()
feed = FEED.read_text()

# Prevent accidental duplicate application.
if "MINITIK BATCH 8B VIDEO REPORT ROUTE" in main:
    sys.exit("STOP: Batch 8B route marker already exists.")

if "MINITIK BATCH 8B VIDEO REPORT BUTTON" in feed:
    sys.exit("STOP: Batch 8B feed button already exists.")

route_marker = "@app.route('/video/<int:video_id>')"
if main.count(route_marker) != 1:
    sys.exit("STOP: Could not uniquely identify video route.")

feed_marker = '        </div><div class="video-info">'
if feed.count(feed_marker) != 1:
    sys.exit("STOP: Could not uniquely identify feed action section.")

# Verify required imports and helpers.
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
        sys.exit(f"STOP: Required application dependency missing: {required}")

if "def get_db(" not in main:
    sys.exit("STOP: Could not verify get_db() definition.")

# Create backup before changing anything.
backup_dir = ROOT / "backups" / (
    "batch8b_video_reports_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup_dir.mkdir(parents=True, exist_ok=False)

shutil.copy2(MAIN, backup_dir / "main.py")
shutil.copy2(FEED, backup_dir / "index.html")

if REPORT_TEMPLATE.exists():
    shutil.copy2(REPORT_TEMPLATE, backup_dir / "report_content.html")

print("Backup created:", backup_dir)

# Add protected video reporting route.
route_code = r'''
# ===== MINITIK BATCH 8B VIDEO REPORT ROUTE =====
@app.route('/report/video/<int:video_id>', methods=['GET', 'POST'])
@login_required
def report_video(video_id):
    conn = None

    try:
        conn = get_db()
        c = conn.cursor()

        c.execute("""
            SELECT id, username, caption
            FROM videos
            WHERE id = %s
        """, (video_id,))

        video = c.fetchone()

        if not video:
            abort(404)

        if video["username"] == current_user.username:
            flash("You cannot report your own video.")
            return redirect(url_for("single_video", video_id=video_id))

        if request.method == "POST":
            try:
                validate_csrf(request.form.get("csrf_token", ""))
            except Exception:
                abort(400)

            allowed_reasons = {
                "spam",
                "harassment",
                "inappropriate content",
                "impersonation",
                "other",
            }

            reason = request.form.get("reason", "").strip().lower()
            details = request.form.get("details", "").strip()

            if reason not in allowed_reasons:
                flash("Please select a valid report reason.")
                return render_template(
                    "report_content.html",
                    video=video
                )

            if len(details) > 500:
                flash("Additional details must be 500 characters or fewer.")
                return render_template(
                    "report_content.html",
                    video=video
                )

            # One report per account for this video.
            c.execute("""
                SELECT id
                FROM reports
                WHERE reporter_id = %s
                  AND target_type = 'video'
                  AND target_id = %s
                LIMIT 1
            """, (str(current_user.id), str(video_id)))

            if c.fetchone():
                flash("You have already reported this video.")
                return redirect(url_for(
                    "single_video",
                    video_id=video_id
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
                VALUES (%s, 'video', %s, %s, %s, 'pending')
            """, (
                str(current_user.id),
                str(video_id),
                reason,
                details or None,
            ))

            conn.commit()

            flash("Your report has been submitted for review.")
            return redirect(url_for(
                "single_video",
                video_id=video_id
            ))

        return render_template(
            "report_content.html",
            video=video
        )

    except Exception:
        if conn:
            conn.rollback()
        raise

    finally:
        if conn:
            conn.close()

# ===== END MINITIK BATCH 8B VIDEO REPORT ROUTE =====

'''

main = main.replace(route_marker, route_code + route_marker, 1)

# Add Report action to the video feed.
report_button = r'''
            <!-- MINITIK BATCH 8B VIDEO REPORT BUTTON -->
            <a href="/report/video/{{ video['id'] }}"
               class="action-btn report-action"
               aria-label="Report video">
                <span class="action-icon">
                    <svg viewBox="0 0 24 24" aria-hidden="true">
                        <path d="M12 3 22 20H2L12 3Z"/>
                        <path d="M12 9v5"/>
                        <circle cx="12" cy="17" r=".7"/>
                    </svg>
                </span>
                <span class="action-label">Report</span>
            </a>
            <!-- END MINITIK BATCH 8B VIDEO REPORT BUTTON -->
'''

feed = feed.replace(feed_marker, report_button + "\n" + feed_marker, 1)

# Add dedicated report form page.
report_html = r'''{% extends "base.html" %}

{% block content %}
<style>
.report-page {
    max-width: 560px;
    margin: 35px auto;
    padding: 22px;
    color: #f5f5ff;
}
.report-card {
    background: #111426;
    border: 1px solid rgba(150,130,255,.22);
    border-radius: 18px;
    padding: 22px;
    box-shadow: 0 12px 35px rgba(0,0,0,.25);
}
.report-card h2 {
    margin: 0 0 9px;
    font-size: 22px;
}
.report-muted {
    color: #a7abc2;
    font-size: 14px;
    line-height: 1.6;
}
.report-field {
    display: block;
    width: 100%;
    box-sizing: border-box;
    margin-top: 18px;
    padding: 13px;
    border-radius: 11px;
    border: 1px solid #343750;
    background: #090c19;
    color: white;
    font-size: 14px;
}
.report-field:focus {
    outline: 2px solid #8170ff;
    border-color: #8170ff;
}
.report-submit {
    width: 100%;
    margin-top: 18px;
    padding: 14px;
    border: 0;
    border-radius: 11px;
    color: white;
    background: linear-gradient(110deg,#7357ff,#a24bdf);
    font-weight: 700;
    font-size: 15px;
    cursor: pointer;
}
.report-cancel {
    display: block;
    text-align: center;
    margin-top: 16px;
    color: #b7b8ca;
    text-decoration: none;
}
.report-note {
    margin-top: 18px;
    padding: 12px;
    border-radius: 10px;
    background: rgba(120,105,255,.09);
    color: #c9c5ed;
    font-size: 12px;
    line-height: 1.6;
}
</style>

<div class="report-page">
    <div class="report-card">
        <h2>Report this video</h2>

        <p class="report-muted">
            Help keep MiniTik safe by telling us what concerns you
            about this content.
        </p>

        <form method="POST"
              action="{{ url_for('report_video', video_id=video.id) }}">

            <input type="hidden"
                   name="csrf_token"
                   value="{{ csrf_token() }}">

            <label for="reason">Reason for reporting</label>

            <select id="reason"
                    name="reason"
                    class="report-field"
                    required>
                <option value="">Choose a reason</option>
                <option value="spam">Spam or misleading content</option>
                <option value="harassment">Harassment or bullying</option>
                <option value="inappropriate content">Inappropriate content</option>
                <option value="impersonation">Impersonation</option>
                <option value="other">Something else</option>
            </select>

            <label for="details"
                   style="display:block;margin-top:18px">
                Additional details (optional)
            </label>

            <textarea id="details"
                      name="details"
                      class="report-field"
                      rows="4"
                      maxlength="500"
                      placeholder="Explain your concern briefly..."></textarea>

            <button type="submit" class="report-submit">
                Submit report
            </button>
        </form>

        <a class="report-cancel"
           href="{{ url_for('single_video', video_id=video.id) }}">
            Cancel and return to video
        </a>

        <div class="report-note">
            Reports are reviewed by the MiniTik moderation team.
            Submitting a report does not automatically remove content
            or penalize an account.
        </div>
    </div>
</div>
{% endblock %}
'''

# Check template inheritance before creating it.
base = ROOT / "templates" / "base.html"
if not base.exists() or "{% block content %}" not in base.read_text():
    sys.exit("STOP: Base template content block could not be verified.")

# Write the changes.
MAIN.write_text(main)
FEED.write_text(feed)
REPORT_TEMPLATE.write_text(report_html)

print("Video report route added.")
print("Feed Report button added.")
print("Dedicated reporting page created.")

# Verify Python syntax.
result = subprocess.run(
    [sys.executable, "-m", "py_compile", "main.py"],
    capture_output=True,
    text=True
)

if result.returncode != 0:
    print(result.stderr)
    print("SYNTAX CHECK FAILED. Restore the backup before proceeding.")
    sys.exit(1)

# Verify template markers.
checks = {
    "Protected reporting route": "MINITIK BATCH 8B VIDEO REPORT ROUTE" in main,
    "Feed Report button": "MINITIK BATCH 8B VIDEO REPORT BUTTON" in feed,
    "Report template": REPORT_TEMPLATE.exists(),
    "CSRF field": 'name="csrf_token"' in report_html,
    "Duplicate prevention": "SELECT id" in main and "reporter_id = %s" in main,
}

print("\n========== BATCH 8B CHECKS ==========")
for label, passed in checks.items():
    print(("PASS: " if passed else "FAIL: ") + label)

if not all(checks.values()):
    sys.exit("Some checks failed. Do not restart yet.")

print("\nBATCH 8B PATCH APPLIED SUCCESSFULLY.")
print("Backup:", backup_dir)
