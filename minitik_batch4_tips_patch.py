from pathlib import Path
from datetime import datetime
import shutil
import subprocess
import sys

main_file = Path("main.py")
base_file = Path("templates/base.html")
template_file = Path("templates/creator_tips.html")

if not main_file.exists() or not base_file.exists():
    raise SystemExit("STOP: main.py or templates/base.html is missing.")

main = main_file.read_text()
base = base_file.read_text()

route_anchor = "# ===== COINS + WITHDRAW - DEMO MODE ====="
nav_anchor = '<a href="/monetization">📊 Earnings</a>'

if "def creator_tips():" in main or "/creator/tips" in main:
    raise SystemExit("STOP: A creator tips route already appears to exist.")

if route_anchor not in main:
    raise SystemExit("STOP: Could not find the expected route insertion point.")

if nav_anchor not in base:
    raise SystemExit("STOP: Could not find the Earnings navigation link.")

if template_file.exists():
    raise SystemExit("STOP: creator_tips.html already exists. No files changed.")

route_code = '''
@app.route('/creator/tips')
@verified_required
def creator_tips():
    conn = get_db()
    c = conn.cursor()

    c.execute("""
        SELECT
            currency,
            COALESCE(SUM(
                CASE WHEN LOWER(payment_status) = 'successful'
                     THEN amount ELSE 0 END
            ), 0) AS successful_total,
            COUNT(*) FILTER (
                WHERE LOWER(payment_status) = 'successful'
            ) AS successful_count,
            COUNT(*) FILTER (
                WHERE LOWER(payment_status) = 'pending'
            ) AS pending_count,
            COUNT(*) FILTER (
                WHERE LOWER(payment_status) = 'failed'
            ) AS failed_count,
            COUNT(*) FILTER (
                WHERE LOWER(payment_status) = 'refunded'
            ) AS refunded_count
        FROM tips
        WHERE creator_id = %s
        GROUP BY currency
        ORDER BY currency
    """, (current_user.id,))
    summaries = c.fetchall()

    c.execute("""
        SELECT
            t.id,
            t.amount,
            t.currency,
            t.payment_status,
            t.created_at,
            COALESCE(u.username, 'Deleted user') AS sender_username
        FROM tips AS t
        LEFT JOIN users AS u ON u.id = t.sender_id
        WHERE t.creator_id = %s
        ORDER BY t.created_at DESC
        LIMIT 50
    """, (current_user.id,))
    recent_tips = c.fetchall()

    conn.close()

    totals = {
        "successful": 0,
        "pending": 0,
        "failed": 0,
        "refunded": 0
    }

    for row in summaries:
        totals["successful"] += int(row["successful_count"] or 0)
        totals["pending"] += int(row["pending_count"] or 0)
        totals["failed"] += int(row["failed_count"] or 0)
        totals["refunded"] += int(row["refunded_count"] or 0)

    return render_template(
        "creator_tips.html",
        summaries=summaries,
        recent_tips=recent_tips,
        totals=totals
    )

'''

template_code = '''{% extends "base.html" %}

{% block content %}
<style>
.tips-page {
    max-width: 1050px;
    margin: 24px auto;
    padding: 16px;
    color: var(--text-color, #f5f5f5);
}
.tips-heading {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 12px;
    margin-bottom: 20px;
}
.tips-heading h1 {
    margin: 0;
    font-size: 25px;
}
.tips-subtitle {
    color: #999;
    margin-top: 7px;
    font-size: 14px;
}
.tips-back {
    color: #fff;
    background: #292929;
    padding: 10px 14px;
    border-radius: 9px;
    text-decoration: none;
}
.tips-status-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(145px, 1fr));
    gap: 12px;
    margin: 20px 0;
}
.tips-stat, .tips-currency, .tips-panel {
    background: #181818;
    border: 1px solid #303030;
    border-radius: 13px;
    padding: 16px;
}
.tips-stat span, .tips-currency span {
    display: block;
    color: #aaa;
    font-size: 13px;
}
.tips-stat strong {
    display: block;
    font-size: 24px;
    margin-top: 8px;
}
.tips-panel {
    margin-top: 18px;
    overflow: hidden;
}
.tips-panel h2 {
    margin: 0 0 15px;
    font-size: 18px;
}
.tips-currency-list {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 12px;
}
.tips-currency strong {
    display: block;
    font-size: 25px;
    margin: 8px 0;
}
.tips-currency small {
    color: #aaa;
    line-height: 1.8;
}
.tips-table-wrap {
    overflow-x: auto;
}
.tips-table {
    width: 100%;
    border-collapse: collapse;
    min-width: 560px;
    font-size: 14px;
}
.tips-table th, .tips-table td {
    padding: 13px 10px;
    border-bottom: 1px solid #303030;
    text-align: left;
}
.tips-table th {
    color: #aaa;
    font-weight: 600;
}
.tip-status {
    display: inline-block;
    padding: 5px 9px;
    border-radius: 20px;
    background: #303030;
    font-size: 12px;
    text-transform: capitalize;
}
.tips-empty {
    color: #aaa;
    text-align: center;
    padding: 28px 12px;
}
.tips-note {
    color: #999;
    font-size: 13px;
    line-height: 1.6;
    margin-top: 16px;
}
@media (max-width: 600px) {
    .tips-page { padding: 12px; margin-top: 12px; }
    .tips-heading h1 { font-size: 22px; }
}
</style>

<div class="tips-page">
    <div class="tips-heading">
        <div>
            <h1>💝 Tips received</h1>
            <div class="tips-subtitle">
                Review tips sent to your creator account.
            </div>
        </div>
        <a class="tips-back" href="/monetization">← Earnings dashboard</a>
    </div>

    <div class="tips-status-grid">
        <div class="tips-stat">
            <span>Successful tips</span>
            <strong>{{ totals.successful }}</strong>
        </div>
        <div class="tips-stat">
            <span>Pending tips</span>
            <strong>{{ totals.pending }}</strong>
        </div>
        <div class="tips-stat">
            <span>Failed tips</span>
            <strong>{{ totals.failed }}</strong>
        </div>
        <div class="tips-stat">
            <span>Refunded tips</span>
            <strong>{{ totals.refunded }}</strong>
        </div>
    </div>

    <section class="tips-panel">
        <h2>Successful tip totals</h2>

        {% if summaries %}
            <div class="tips-currency-list">
                {% for item in summaries %}
                    <div class="tips-currency">
                        <span>Received in {{ item.currency or 'Unknown currency' }}</span>
                        <strong>{{ "{:,.2f}".format(item.successful_total or 0) }}</strong>
                        <small>
                            Successful: {{ item.successful_count }}<br>
                            Pending: {{ item.pending_count }}<br>
                            Failed: {{ item.failed_count }}<br>
                            Refunded: {{ item.refunded_count }}
                        </small>
                    </div>
                {% endfor %}
            </div>
        {% else %}
            <div class="tips-empty">
                You have not received any tips yet.
            </div>
        {% endif %}
    </section>

    <section class="tips-panel">
        <h2>Recent tips</h2>

        {% if recent_tips %}
            <div class="tips-table-wrap">
                <table class="tips-table">
                    <thead>
                        <tr>
                            <th>Sender</th>
                            <th>Amount</th>
                            <th>Status</th>
                            <th>Date</th>
                        </tr>
                    </thead>
                    <tbody>
                        {% for tip in recent_tips %}
                            <tr>
                                <td>{{ tip.sender_username }}</td>
                                <td>
                                    {{ "{:,.2f}".format(tip.amount or 0) }}
                                    {{ tip.currency or '' }}
                                </td>
                                <td>
                                    <span class="tip-status">
                                        {{ tip.payment_status or 'unknown' }}
                                    </span>
                                </td>
                                <td>
                                    {{ tip.created_at.strftime('%d %b %Y, %H:%M') if tip.created_at else '—' }}
                                </td>
                            </tr>
                        {% endfor %}
                    </tbody>
                </table>
            </div>
            <p class="tips-note">Showing the latest 50 tips.</p>
        {% else %}
            <div class="tips-empty">
                No tip activity to display yet.
            </div>
        {% endif %}
    </section>

    <p class="tips-note">
        Only tips marked successful are included in received totals.
        Pending, failed and refunded tips are displayed separately.
        This page reports database records; it does not process payments
        or guarantee that a payment has reached your bank account.
    </p>
</div>
{% endblock %}
'''

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
main_backup = Path(f"main_before_tips_{stamp}.py")
base_backup = Path(f"base_before_tips_{stamp}.html")

shutil.copy2(main_file, main_backup)
shutil.copy2(base_file, base_backup)

main = main.replace(route_anchor, route_code + route_anchor, 1)
base = base.replace(
    nav_anchor,
    nav_anchor + '\n        <a href="/creator/tips">💝 Tips</a>',
    1
)

main_file.write_text(main)
base_file.write_text(base)
template_file.write_text(template_code)

print("Tips dashboard files created.")
print(f"Backup: {main_backup}")
print(f"Backup: {base_backup}")

check = subprocess.run(
    [sys.executable, "-m", "py_compile", "main.py"],
    capture_output=True,
    text=True
)

if check.returncode != 0:
    print("PYTHON SYNTAX CHECK FAILED:")
    print(check.stderr)
    shutil.copy2(main_backup, main_file)
    shutil.copy2(base_backup, base_file)
    template_file.unlink(missing_ok=True)
    raise SystemExit("Original files restored. Send me the error above.")

print("PYTHON SYNTAX CHECK: PASSED")
print("PATCH COMPLETE")
