from pathlib import Path
from datetime import datetime
import shutil
import sys

ROOT = Path(".")
MAIN = ROOT / "main.py"
COMMENTS = ROOT / "templates" / "comments.html"
REPORT_FORM = ROOT / "templates" / "report_comment.html"

required = [MAIN, COMMENTS]
for path in required:
    if not path.exists():
        print(f"ERROR: Required file missing: {path}")
        sys.exit(1)

main_text = MAIN.read_text()
comments_text = COMMENTS.read_text()

if "def report_comment(comment_id):" in main_text:
    print("Batch 8D route already exists. No changes made.")
    sys.exit(1)

if "url_for('report_comment'" in comments_text:
    print("Comment report link already exists. No changes made.")
    sys.exit(1)

route_marker = "@app.route('/video/<int:video_id>')"
if route_marker not in main_text:
    print("ERROR: Could not locate the video route insertion point.")
    sys.exit(1)

if "id" not in comments_text or "comments-list" not in comments_text:
    print("ERROR: Comments template does not match the expected structure.")
    sys.exit(1)

backup_dir = ROOT / "backups" / (
    "batch8d_comment_reports_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup_dir.mkdir(parents=True, exist_ok=False)

shutil.copy2(MAIN, backup_dir / "main.py")
shutil.copy2(COMMENTS, backup_dir / "comments.html")

if REPORT_FORM.exists():
    shutil.copy2(REPORT_FORM, backup_dir / "report_comment.html")

print("Backup created:", backup_dir)

route_code = r'''
# ===== MINITIK BATCH 8D COMMENT REPORT ROUTE =====
@app.route('/report/comment/<int:comment_id>', methods=['GET', 'POST'])
@login_required
def report_comment(comment_id):
    conn = None

    try:
        conn = get_db()
        c = conn.cursor()

        c.execute("""
            SELECT id, video_id, username, comment
            FROM comments
            WHERE id = %s
        """, (comment_id,))

        comment = c.fetchone()

        if not comment:
            abort(404)

        if comment["username"] == current_user.username:
            flash("You cannot report your own comment.")
            return redirect(url_for(
                "comments_page",
                video_id=comment["video_id"]
            ))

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

            reason = request.form.get(
                "reason", ""
            ).strip().lower()

            details = request.form.get(
                "details", ""
            ).strip()

            if reason not in allowed_reasons:
                flash("Please select a valid report reason.")
                return render_template(
                    "report_comment.html",
                    comment=comment
                )

            if len(details) > 500:
                flash("Additional details must be 500 characters or fewer.")
                return render_template(
                    "report_comment.html",
                    comment=comment
                )

            # Prevent duplicate reports by the same account.
            c.execute("""
                SELECT id
                FROM reports
                WHERE reporter_id = %s
                  AND target_type = 'comment'
                  AND target_id = %s
                LIMIT 1
            """, (
                str(current_user.id),
                str(comment_id)
            ))

            if c.fetchone():
                flash("You have already reported this comment.")
                return redirect(url_for(
                    "comments_page",
                    video_id=comment["video_id"]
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
                VALUES (%s, 'comment', %s, %s, %s, 'pending')
            """, (
                str(current_user.id),
                str(comment_id),
                reason,
                details or None,
            ))

            conn.commit()

            flash("Your comment report has been submitted for review.")
            return redirect(url_for(
                "comments_page",
                video_id=comment["video_id"]
            ))

        return render_template(
            "report_comment.html",
            comment=comment
        )

    except Exception:
        if conn:
            conn.rollback()
        raise

    finally:
        if conn:
            conn.close()

# ===== END MINITIK BATCH 8D COMMENT REPORT ROUTE =====

'''

main_text = main_text.replace(
    route_marker,
    route_code + route_marker,
    1
)

old_comment_block = '''        <div style="background:#111;padding:10px;margin:10px 0;border-radius:8px">
            <b>@{{c['username']}}</b>
            <span style="color:#888;font-size:12px">{{c['timestamp']|datetimeformat}}</span>
            <p>{{c['comment']}}</p>
        </div>'''

new_comment_block = '''        <div style="background:#111;padding:10px;margin:10px 0;border-radius:8px">
            <b>@{{c['username']}}</b>
            <span style="color:#888;font-size:12px">{{c['timestamp']|datetimeformat}}</span>
            <p>{{c['comment']}}</p>

            {% if c['username'] != current_user.username %}
            <a href="{{ url_for('report_comment', comment_id=c['id']) }}"
               style="display:inline-block;margin-top:5px;color:#a99bff;font-size:12px;text-decoration:none">
                Report comment
            </a>
            {% endif %}
        </div>'''

if old_comment_block not in comments_text:
    print("ERROR: Could not locate the exact comment display block.")
    print("No files have been modified.")
    sys.exit(1)

comments_text = comments_text.replace(
    old_comment_block,
    new_comment_block,
    1
)

report_form = r'''{% extends "base.html" %}

{% block title %}Report Comment | MiniTik{% endblock %}

{% block content %}
<style>
.comment-report-page {
    max-width: 560px;
    margin: 35px auto;
    padding: 20px;
    color: #f5f5ff;
}
.comment-report-card {
    background: #111426;
    border: 1px solid rgba(150,130,255,.22);
    border-radius: 18px;
    padding: 23px;
    box-shadow: 0 12px 35px rgba(0,0,0,.25);
}
.comment-report-card h2 {
    margin: 0 0 10px;
    font-size: 22px;
}
.comment-report-muted {
    color: #a7abc2;
    font-size: 14px;
    line-height: 1.6;
}
.comment-report-preview {
    margin: 18px 0;
    padding: 14px;
    border-radius: 12px;
    background: #090c19;
    border: 1px solid #343750;
    overflow-wrap: anywhere;
}
.comment-report-field {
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
.comment-report-field:focus {
    outline: 2px solid #8170ff;
    border-color: #8170ff;
}
.comment-report-submit {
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
.comment-report-cancel {
    display: block;
    text-align: center;
    margin-top: 17px;
    color: #b7b8ca;
    text-decoration: none;
}
.comment-report-note {
    margin-top: 18px;
    padding: 12px;
    border-radius: 10px;
    background: rgba(120,105,255,.09);
    color: #c9c5ed;
    font-size: 12px;
    line-height: 1.6;
}
</style>

<div class="comment-report-page">
    <div class="comment-report-card">
        <h2>Report comment</h2>

        <p class="comment-report-muted">
            You are reporting a comment by
            <strong>@{{ comment.username }}</strong>.
            Tell us what concerns you.
        </p>

        <div class="comment-report-preview">
            {{ comment.comment }}
        </div>

        <form method="POST"
              action="{{ url_for('report_comment', comment_id=comment.id) }}">

            <input type="hidden"
                   name="csrf_token"
                   value="{{ csrf_token() }}">

            <label for="reason">Reason for reporting</label>

            <select id="reason"
                    name="reason"
                    class="comment-report-field"
                    required>
                <option value="">Choose a reason</option>
                <option value="spam">Spam or misleading activity</option>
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
                      class="comment-report-field"
                      rows="4"
                      maxlength="500"
                      placeholder="Explain your concern briefly..."></textarea>

            <button type="submit" class="comment-report-submit">
                Submit report
            </button>
        </form>

        <a class="comment-report-cancel"
           href="{{ url_for('comments_page', video_id=comment.video_id) }}">
            Cancel and return to comments
        </a>

        <div class="comment-report-note">
            Reports are reviewed by the MiniTik moderation team.
            Reporting does not automatically delete a comment
            or punish its author.
        </div>
    </div>
</div>
{% endblock %}
'''

MAIN.write_text(main_text)
COMMENTS.write_text(comments_text)
REPORT_FORM.write_text(report_form)

print("\nBatch 8D files updated.")
