from pathlib import Path
from datetime import datetime
import shutil
import sys

root = Path(".")
main_file = root / "main.py"
template_file = root / "templates" / "admin.html"

main = main_file.read_text()
html = template_file.read_text()

# Check all insertion points before changing anything.
query_marker = "    live_reports = c.fetchall()\n"
route_marker = "# ===== MINITIK SOUND LIBRARY =====\n@app.route('/admin/sounds/add'"
template_marker = "<!-- ===== MINITIK BATCH 6C LIVE REPORTS ===== -->"

if main.count(query_marker) != 1:
    sys.exit("STOP: Could not uniquely locate admin report query.")
if main.count(route_marker) != 1:
    sys.exit("STOP: Could not uniquely locate admin route insertion point.")
if html.count(template_marker) != 1:
    sys.exit("STOP: Could not uniquely locate admin template insertion point.")

if "MINITIK BATCH 8A" in main or "MINITIK BATCH 8A" in html:
    sys.exit("STOP: Batch 8A markers already exist. No changes made.")

backup = Path("backups") / (
    "batch8a_moderation_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup.mkdir(parents=True, exist_ok=False)
shutil.copy2(main_file, backup / "main.py")
shutil.copy2(template_file, backup / "admin.html")

# Add general report and moderation history queries.
query_code = '''
    # ===== MINITIK BATCH 8A GENERAL REPORTS =====
    c.execute("""
        SELECT
            r.id,
            r.reporter_id,
            u.username AS reporter_username,
            r.target_type,
            r.target_id,
            r.reason,
            r.details,
            r.status,
            r.created_at
        FROM reports r
        LEFT JOIN users u ON u.id = r.reporter_id
        WHERE r.status IN ('pending', 'reviewing')
        ORDER BY r.created_at DESC
        LIMIT 100
    """)
    general_reports = c.fetchall()

    c.execute("""
        SELECT
            m.id,
            m.target_type,
            m.target_id,
            m.action_type,
            m.reason,
            m.created_at,
            u.username AS admin_username
        FROM moderation_actions m
        LEFT JOIN users u ON u.id = m.actor_id
        ORDER BY m.created_at DESC
        LIMIT 30
    """)
    moderation_history = c.fetchall()
    # ===== END MINITIK BATCH 8A GENERAL REPORTS =====
'''

main = main.replace(
    query_marker,
    query_marker + query_code,
    1
)

# Pass both result sets to the template.
render_marker = "        dashboard_stats=dashboard_stats"
if main.count(render_marker) != 1:
    sys.exit("STOP: Dashboard render arguments changed. Restore from backup if needed.")

main = main.replace(
    render_marker,
    render_marker + ",\n"
    "        general_reports=general_reports,\n"
    "        moderation_history=moderation_history",
    1
)

# Add a protected admin report-review endpoint.
route_code = '''
# ===== MINITIK BATCH 8A REPORT ACTIONS =====
@app.route('/admin/reports/<int:report_id>/action', methods=['POST'])
@login_required
def admin_general_report_action(report_id):
    if not current_user.is_admin:
        return "Access Denied", 403

    conn = None
    try:
        validate_csrf(request.form.get('csrf_token', ''))

        action = request.form.get('action', '').strip()
        allowed_actions = {
            'review': ('reviewing', 'report_reviewed'),
            'resolve': ('resolved', 'report_resolved'),
            'dismiss': ('dismissed', 'report_dismissed')
        }

        if action not in allowed_actions:
            flash("Invalid report action.")
            return redirect('/admin')

        new_status, log_action = allowed_actions[action]

        conn = get_db()
        c = conn.cursor()

        c.execute("""
            UPDATE reports
            SET status = %s
            WHERE id = %s
              AND status IN ('pending', 'reviewing')
            RETURNING target_type, target_id, reason
        """, (new_status, report_id))

        report = c.fetchone()

        if not report:
            conn.rollback()
            flash("Report not found or already handled.")
            return redirect('/admin')

        c.execute("""
            INSERT INTO moderation_actions (
                actor_id,
                target_type,
                target_id,
                action_type,
                reason
            )
            VALUES (%s, %s, %s, %s, %s)
        """, (
            current_user.id,
            report["target_type"],
            report["target_id"],
            log_action,
            report["reason"]
        ))

        conn.commit()
        flash("Report updated successfully.")

    except Exception as e:
        if conn:
            conn.rollback()
        print("Batch 8A report action error:", type(e).__name__)
        flash("Could not update the report. Please try again.")

    finally:
        if conn:
            conn.close()

    return redirect('/admin')
# ===== END MINITIK BATCH 8A REPORT ACTIONS =====

'''

main = main.replace(
    route_marker,
    route_code + route_marker,
    1
)

# Add the general report queue and action history.
template_code = '''
<!-- ===== MINITIK BATCH 8A GENERAL MODERATION ===== -->
<section style="
    margin:28px 0;
    padding:18px;
    background:#15182a;
    border:1px solid #6550a8;
    border-radius:16px;
">
    <h3 style="color:#c5b4ff;margin-top:0;">
        General Content Reports
    </h3>
    <p style="color:#b8b8c8;">
        Review reports individually. Reviewing a report does not
        automatically apply an account penalty or delete content.
    </p>

    <div style="overflow-x:auto;">
        <table>
            <tr>
                <th>Report</th>
                <th>Reporter</th>
                <th>Target</th>
                <th>Reason</th>
                <th>Details</th>
                <th>Status</th>
                <th>Actions</th>
            </tr>

            {% for report in general_reports %}
            <tr>
                <td>#{{ report.id }}</td>
                <td>
                    {% if report.reporter_username %}
                        @{{ report.reporter_username }}
                    {% else %}
                        Deleted account
                    {% endif %}
                </td>
                <td>
                    {{ report.target_type }} #{{ report.target_id }}
                </td>
                <td>{{ report.reason }}</td>
                <td style="max-width:220px;overflow-wrap:anywhere;">
                    {{ report.details or 'No additional details.' }}
                </td>
                <td>{{ report.status }}</td>
                <td>
                    <form method="POST"
                          action="/admin/reports/{{ report.id }}/action"
                          style="margin-bottom:6px;">
                        <input type="hidden" name="csrf_token"
                               value="{{ csrf_token() }}">
                        <input type="hidden" name="action" value="review">
                        <button class="btn blue" type="submit">
                            Review
                        </button>
                    </form>

                    <form method="POST"
                          action="/admin/reports/{{ report.id }}/action"
                          style="margin-bottom:6px;">
                        <input type="hidden" name="csrf_token"
                               value="{{ csrf_token() }}">
                        <input type="hidden" name="action" value="resolve">
                        <button class="btn blue" type="submit">
                            Resolve
                        </button>
                    </form>

                    <form method="POST"
                          action="/admin/reports/{{ report.id }}/action">
                        <input type="hidden" name="csrf_token"
                               value="{{ csrf_token() }}">
                        <input type="hidden" name="action" value="dismiss">
                        <button class="btn" type="submit">
                            Dismiss
                        </button>
                    </form>
                </td>
            </tr>
            {% else %}
            <tr>
                <td colspan="7">No pending general reports.</td>
            </tr>
            {% endfor %}
        </table>
    </div>

    <h3 style="color:#c5b4ff;margin-top:28px;">
        Recent Moderation History
    </h3>

    <div style="overflow-x:auto;">
        <table>
            <tr>
                <th>Admin</th>
                <th>Action</th>
                <th>Target</th>
                <th>Reason</th>
                <th>Date</th>
            </tr>

            {% for item in moderation_history %}
            <tr>
                <td>
                    {% if item.admin_username %}
                        @{{ item.admin_username }}
                    {% else %}
                        Unknown admin
                    {% endif %}
                </td>
                <td>{{ item.action_type }}</td>
                <td>{{ item.target_type }} #{{ item.target_id or '-' }}</td>
                <td>{{ item.reason or '-' }}</td>
                <td>{{ item.created_at }}</td>
            </tr>
            {% else %}
            <tr>
                <td colspan="5">No moderation actions recorded yet.</td>
            </tr>
            {% endfor %}
        </table>
    </div>
</section>
<!-- ===== END MINITIK BATCH 8A GENERAL MODERATION ===== -->

'''

html = html.replace(
    template_marker,
    template_code + template_marker,
    1
)

# Save both edited files.
main_file.write_text(main)
template_file.write_text(html)

print("Batch 8A applied successfully.")
print("Backup folder:", backup)
