from pathlib import Path
from datetime import datetime
import shutil
import re
import sys

ROOT = Path(".")
MAIN = ROOT / "main.py"
REPORT = ROOT / "templates/report_comment.html"
COMMENTS = ROOT / "templates/comments.html"

for path in (MAIN, REPORT, COMMENTS):
    if not path.exists():
        sys.exit(f"STOP: Required file not found: {path}")

main = MAIN.read_text()
report = REPORT.read_text()
comments = COMMENTS.read_text()

start_marker = "# ===== MINITIK BATCH 8D COMMENT REPORT ROUTE ====="
end_marker = "# ===== END MINITIK BATCH 8D COMMENT REPORT ROUTE ====="

if main.count(start_marker) != 1 or main.count(end_marker) != 1:
    sys.exit("STOP: Could not safely identify the comment report route.")

start = main.index(start_marker)
end = main.index(end_marker) + len(end_marker)

new_route = r'''# ===== MINITIK BATCH 8D COMMENT REPORT ROUTE =====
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

        allowed_reasons = {
            "spam",
            "harassment",
            "inappropriate content",
            "impersonation",
            "other",
        }

        if request.method == "POST":
            try:
                validate_csrf(request.form.get("csrf_token", ""))
            except Exception:
                abort(400)

            reason = request.form.get("reason", "").strip().lower()
            details = request.form.get("details", "").strip()

            if reason not in allowed_reasons:
                return render_template(
                    "report_comment.html",
                    comment=comment,
                    report_error="Please select a valid report reason.",
                    selected_reason=reason,
                    report_details=details
                )

            if len(details) > 500:
                return render_template(
                    "report_comment.html",
                    comment=comment,
                    report_error="Additional details must be 500 characters or fewer.",
                    selected_reason=reason,
                    report_details=details[:500]
                )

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
                return render_template(
                    "report_comment.html",
                    comment=comment,
                    already_reported=True
                )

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

            return render_template(
                "report_comment.html",
                comment=comment,
                report_success=True
            )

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

        already_reported = bool(c.fetchone())

        return render_template(
            "report_comment.html",
            comment=comment,
            already_reported=already_reported
        )

    except Exception:
        if conn:
            conn.rollback()
        raise

    finally:
        if conn:
            conn.close()

# ===== END MINITIK BATCH 8D COMMENT REPORT ROUTE ====='''

new_main = main[:start] + new_route + main[end:]

new_report = r'''{% extends "base.html" %}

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
.comment-report-submit:disabled {
    opacity: .65;
    cursor: wait;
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
.comment-report-status {
    padding: 14px;
    margin: 16px 0;
    border-radius: 12px;
    line-height: 1.6;
    font-size: 14px;
}
.comment-report-success {
    background: rgba(20,170,120,.12);
    border: 1px solid rgba(20,210,150,.35);
    color: #8ff0cb;
}
.comment-report-warning {
    background: rgba(230,170,50,.10);
    border: 1px solid rgba(230,170,50,.3);
    color: #f4d28c;
}
.comment-report-error {
    background: rgba(230,75,100,.10);
    border: 1px solid rgba(230,75,100,.3);
    color: #ffadb9;
}
.comment-report-count {
    display: block;
    text-align: right;
    margin-top: 6px;
    color: #a7abc2;
    font-size: 12px;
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

        {% if report_success %}
            <div class="comment-report-status comment-report-success">
                <strong>Report submitted successfully.</strong>
                <p>Your report has been sent to the MiniTik moderation team for review.</p>
                <p>The comment has not automatically been removed.</p>
            </div>

            <a class="comment-report-submit"
               style="display:block;text-align:center;text-decoration:none;box-sizing:border-box"
               href="{{ url_for('comments_page', video_id=comment.video_id) }}">
                Return to comments
            </a>

        {% elif already_reported %}
            <div class="comment-report-status comment-report-warning">
                <strong>Already reported</strong>
                <p>You have already submitted a report about this comment. There is no need to submit another one.</p>
            </div>

            <a class="comment-report-submit"
               style="display:block;text-align:center;text-decoration:none;box-sizing:border-box"
               href="{{ url_for('comments_page', video_id=comment.video_id) }}">
                Return to comments
            </a>

        {% else %}

            {% if report_error %}
                <div class="comment-report-status comment-report-error" role="alert">
                    {{ report_error }}
                </div>
            {% endif %}

            <form method="POST"
                  id="comment-report-form"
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
                    <option value="spam" {% if selected_reason == 'spam' %}selected{% endif %}>Spam or misleading activity</option>
                    <option value="harassment" {% if selected_reason == 'harassment' %}selected{% endif %}>Harassment or bullying</option>
                    <option value="inappropriate content" {% if selected_reason == 'inappropriate content' %}selected{% endif %}>Inappropriate content</option>
                    <option value="impersonation" {% if selected_reason == 'impersonation' %}selected{% endif %}>Impersonation</option>
                    <option value="other" {% if selected_reason == 'other' %}selected{% endif %}>Something else</option>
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
                          placeholder="Explain your concern briefly...">{{ report_details or '' }}</textarea>

                <span class="comment-report-count" id="report-character-count">
                    {{ (report_details or '')|length }}/500
                </span>

                <button type="submit" class="comment-report-submit" id="report-submit">
                    Submit report
                </button>
            </form>

        {% endif %}

        <a class="comment-report-cancel"
           href="{{ url_for('comments_page', video_id=comment.video_id) }}">
            Cancel and return to comments
        </a>

        <div class="comment-report-note">
            Reports are reviewed by the MiniTik moderation team.
            Reporting does not automatically delete a comment
            or punish its author. Only submit reports for genuine concerns.
        </div>
    </div>
</div>

<script>
(function () {
    const form = document.getElementById('comment-report-form');
    if (!form) return;

    const details = document.getElementById('details');
    const counter = document.getElementById('report-character-count');
    const submit = document.getElementById('report-submit');

    if (details && counter) {
        const updateCount = function () {
            counter.textContent = details.value.length + '/500';
        };

        details.addEventListener('input', updateCount);
        updateCount();
    }

    form.addEventListener('submit', function (event) {
        if (!form.reportValidity()) {
            event.preventDefault();
            return;
        }

        if (submit) {
            submit.disabled = true;
            submit.textContent = 'Submitting...';
        }
    });
})();
</script>
{% endblock %}'''

# Remove the Report link from newly-created comments.
# A newly-created comment belongs to the current user.
report_pattern = re.compile(
    r"\s*const report = document\.createElement\('a'\);"
    r"\s*report\.className = 'comment-report';"
    r"\s*report\.href = '/report/comment/' \+ data\.id;"
    r"\s*report\.textContent = 'Report';"
)

new_comments, report_count = report_pattern.subn("", comments)

if report_count != 1:
    sys.exit(
        f"STOP: Expected exactly one new-comment Report-link block; found {report_count}."
    )

actions_pattern = re.compile(
    r"actions\.append\(\s*like,\s*replyToggle,\s*threadToggle,\s*report,\s*edit,\s*remove\s*\);",
    re.MULTILINE
)

new_comments, actions_count = actions_pattern.subn(
    "actions.append(\n"
    "            like, replyToggle, threadToggle, edit, remove\n"
    "        );",
    new_comments
)

if actions_count != 1:
    sys.exit(
        f"STOP: Expected exactly one matching action list; found {actions_count}."
    )

# Ensure the original template still contains the expected form.
if "name=\"csrf_token\"" not in new_report:
    sys.exit("STOP: CSRF field missing from new report template.")

# Back up all files before writing anything.
backup_dir = ROOT / "backups" / (
    "batch9d_comment_moderation_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup_dir.mkdir(parents=True, exist_ok=False)

for path in (MAIN, REPORT, COMMENTS):
    destination = backup_dir / path
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, destination)

# Write updated files.
MAIN.write_text(new_main)
REPORT.write_text(new_report)
COMMENTS.write_text(new_comments)

print("BATCH 9D PATCH APPLIED")
print("Backup folder:", backup_dir)
print("Updated: main.py")
print("Updated: templates/report_comment.html")
print("Updated: templates/comments.html")
print("Removed own-comment Report link:", report_count == 1)
