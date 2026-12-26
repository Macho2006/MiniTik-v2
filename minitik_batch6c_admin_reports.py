from pathlib import Path
from datetime import datetime
import shutil
import sys

main = Path("main.py")
template = Path("templates/admin.html")

if not main.exists() or not template.exists():
    sys.exit("ERROR: Required project files are missing.")

src = main.read_text()
html = template.read_text()

if "MINITIK BATCH 6C LIVE REPORTS" in src or "MINITIK BATCH 6C LIVE REPORTS" in html:
    sys.exit("Batch 6C markers already exist. No changes made.")

admin_anchor = "    c.execute(\"SELECT * FROM sound_library ORDER BY created_at DESC, id DESC\")"
route_anchor = "@app.route('/support', methods=['GET', 'POST'])"
template_anchor = "<h3>Support Tickets</h3>"

if src.count(admin_anchor) != 1:
    sys.exit("Could not uniquely locate the admin dashboard query.")

if src.count(route_anchor) != 1:
    sys.exit("Could not uniquely locate the support route.")

if html.count(template_anchor) != 1:
    sys.exit("Could not uniquely locate the Support Tickets section.")

backup = Path("backups") / (
    "batch6c_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup.mkdir(parents=True, exist_ok=False)
shutil.copy2(main, backup / "main.py")
shutil.copy2(template, backup / "admin.html")

# Add the report query to the existing admin dashboard.
src = src.replace(
    admin_anchor,
    '''    # ===== MINITIK BATCH 6C LIVE REPORTS =====
    c.execute("""
        SELECT id, live_id, reporter_username, owner_username,
               reason, details, status, created_at
        FROM live_reports
        WHERE status = 'open'
        ORDER BY created_at DESC
        LIMIT 100
    """)
    live_reports = c.fetchall()
    # ===== END MINITIK BATCH 6C LIVE REPORTS =====

''' + admin_anchor,
    1
)

render_anchor = """        tickets=tickets,
        sounds=sounds
    )"""

if src.count(render_anchor) != 1:
    sys.exit("Could not uniquely locate admin template arguments.")

src = src.replace(
    render_anchor,
    """        tickets=tickets,
        sounds=sounds,
        live_reports=live_reports
    )""",
    1
)

# Add protected moderation actions.
route_patch = '''
# ===== MINITIK BATCH 6C LIVE REPORTS =====

@app.route('/admin/live-reports/<int:report_id>/action', methods=['POST'])
@login_required
def admin_live_report_action(report_id):
    if not current_user.is_admin:
        return "Access Denied", 403

    conn = None

    try:
        validate_csrf(request.form.get('csrf_token', ''))

        action = request.form.get('action', '').strip()

        status_map = {
            "review": "reviewed",
            "dismiss": "dismissed"
        }

        new_status = status_map.get(action)

        if not new_status:
            flash("Invalid report action.", "error")
            return redirect('/admin')

        conn = get_db()
        c = conn.cursor()

        c.execute("""
            UPDATE live_reports
            SET status = %s,
                reviewed_by = %s,
                reviewed_at = %s
            WHERE id = %s
              AND status = 'open'
            RETURNING id
        """, (
            new_status,
            current_user.username,
            time.time(),
            report_id
        ))

        updated = c.fetchone()
        conn.commit()

        if updated:
            flash(
                "Live report marked as " + new_status + ".",
                "success"
            )
        else:
            flash("Report not found or already processed.", "info")

    except Exception as e:
        if conn:
            conn.rollback()

        print("Live report moderation error:", type(e).__name__)
        flash("Unable to update this report.", "error")

    finally:
        if conn:
            conn.close()

    return redirect('/admin')

# ===== END MINITIK BATCH 6C LIVE REPORTS =====

'''

src = src.replace(route_anchor, route_patch + route_anchor, 1)

# Add a report review section to the existing dashboard.
template_patch = '''
<!-- ===== MINITIK BATCH 6C LIVE REPORTS ===== -->
<section style="
    margin:28px 0;
    padding:18px;
    background:#171827;
    border:1px solid #51418b;
    border-radius:14px;
">
    <h3 style="color:#b9a2ff;margin-top:0;">
        MiniTik Live — Open Reports
    </h3>

    <p style="color:#b8b8c8;">
        Review submitted reports. A report alone does not automatically
        establish a violation or justify an account penalty.
    </p>

    <table>
        <tr>
            <th>Report</th>
            <th>Session</th>
            <th>Reporter</th>
            <th>Session owner</th>
            <th>Reason</th>
            <th>Details</th>
            <th>Actions</th>
        </tr>

        {% for report in live_reports %}
        <tr>
            <td>#{{ report.id }}</td>
            <td>#{{ report.live_id }}</td>
            <td>@{{ report.reporter_username }}</td>
            <td>@{{ report.owner_username }}</td>
            <td>{{ report.reason }}</td>
            <td style="max-width:220px;overflow-wrap:anywhere;">
                {{ report.details or 'No additional details.' }}
            </td>
            <td>
                <form method="POST"
                      action="/admin/live-reports/{{ report.id }}/action"
                      style="display:inline-block;margin-bottom:6px;">
                    <input type="hidden" name="csrf_token"
                           value="{{ csrf_token() }}">
                    <input type="hidden" name="action" value="review">
                    <button class="btn blue" type="submit">
                        Mark reviewed
                    </button>
                </form>

                <form method="POST"
                      action="/admin/live-reports/{{ report.id }}/action"
                      style="display:inline-block;">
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
            <td colspan="7">No open live reports.</td>
        </tr>
        {% endfor %}
    </table>
</section>
<!-- ===== END MINITIK BATCH 6C LIVE REPORTS ===== -->

'''

html = html.replace(template_anchor, template_patch + template_anchor, 1)

main.write_text(src)
template.write_text(html)

print("Batch 6C admin moderation patch applied.")
print("Backup directory:", backup)

