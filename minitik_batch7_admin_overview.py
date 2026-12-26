from pathlib import Path
from datetime import datetime
import shutil
import sys

main = Path("main.py")
template = Path("templates/admin.html")

if not main.exists() or not template.exists():
    sys.exit("ERROR: Required files are missing.")

src = main.read_text()
html = template.read_text()

marker = "MINITIK BATCH 7 ADMIN OVERVIEW"

if marker in src or marker in html:
    sys.exit("Batch 7 already exists. No changes made.")

route_anchor = """    sounds = c.fetchall()
    conn.close()
    return render_template("""

render_anchor = """        live_reports=live_reports
    )"""

template_anchor = '<h2 style="color:#ff0050">Admin Dashboard 👑</h2>'

if src.count(route_anchor) != 1:
    sys.exit("Could not uniquely locate the admin database section.")

if src.count(render_anchor) != 1:
    sys.exit("Could not uniquely locate admin template arguments.")

if html.count(template_anchor) != 1:
    sys.exit("Could not uniquely locate the dashboard heading.")

backup = Path("backups") / (
    "batch7_admin_overview_" +
    datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup.mkdir(parents=True, exist_ok=False)

shutil.copy2(main, backup / "main.py")
shutil.copy2(template, backup / "admin.html")

# Fetch real platform statistics.
src = src.replace(
    route_anchor,
    """    sounds = c.fetchall()

    # ===== MINITIK BATCH 7 ADMIN OVERVIEW =====
    c.execute(\"\"\"
        SELECT
            (SELECT COUNT(*) FROM users) AS total_users,
            (SELECT COUNT(*) FROM videos) AS total_videos,
            (SELECT COUNT(*) FROM support_tickets) AS total_tickets,
            (SELECT COUNT(*) FROM live_reports
                WHERE status = 'open') AS open_live_reports,
            (SELECT COUNT(*) FROM live_sessions) AS total_live_sessions
    \"\"\")
    dashboard_stats = c.fetchone()
    # ===== END MINITIK BATCH 7 ADMIN OVERVIEW =====

    conn.close()
    return render_template(""",
    1
)

src = src.replace(
    render_anchor,
    """        live_reports=live_reports,
        dashboard_stats=dashboard_stats
    )""",
    1
)

# Add responsive statistics cards above existing dashboard sections.
overview = """
<!-- ===== MINITIK BATCH 7 ADMIN OVERVIEW ===== -->
<style>
.m7-admin-overview {
    margin: 20px 0 30px;
}
.m7-admin-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(135px, 1fr));
    gap: 12px;
}
.m7-admin-card {
    background: linear-gradient(145deg, #1d2035, #111321);
    border: 1px solid #39365d;
    border-radius: 15px;
    padding: 17px 14px;
    min-width: 0;
}
.m7-admin-card small {
    color: #aaa8c1;
    display: block;
    font-size: 12px;
    margin-bottom: 10px;
}
.m7-admin-card strong {
    color: #f3efff;
    font-size: 27px;
    display: block;
    overflow-wrap: anywhere;
}
.m7-admin-card span {
    color: #a995ed;
    font-size: 11px;
}
.m7-admin-overview h3 {
    color: #c5b4ff;
    margin-bottom: 14px;
}
</style>

<section class="m7-admin-overview">
    <h3>Platform Overview</h3>

    <div class="m7-admin-grid">
        <div class="m7-admin-card">
            <small>Registered Users</small>
            <strong>{{ dashboard_stats.total_users }}</strong>
            <span>Accounts on MiniTik</span>
        </div>

        <div class="m7-admin-card">
            <small>Uploaded Videos</small>
            <strong>{{ dashboard_stats.total_videos }}</strong>
            <span>Platform content</span>
        </div>

        <div class="m7-admin-card">
            <small>Support Tickets</small>
            <strong>{{ dashboard_stats.total_tickets }}</strong>
            <span>All submitted tickets</span>
        </div>

        <div class="m7-admin-card">
            <small>Open Live Reports</small>
            <strong>{{ dashboard_stats.open_live_reports }}</strong>
            <span>Awaiting review</span>
        </div>

        <div class="m7-admin-card">
            <small>Live Sessions</small>
            <strong>{{ dashboard_stats.total_live_sessions }}</strong>
            <span>Recorded sessions</span>
        </div>
    </div>
</section>
<!-- ===== END MINITIK BATCH 7 ADMIN OVERVIEW ===== -->

"""

html = html.replace(
    template_anchor,
    overview + template_anchor,
    1
)

main.write_text(src)
template.write_text(html)

print("Batch 7 admin overview applied.")
print("Backup:", backup)
