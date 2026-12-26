from pathlib import Path
from datetime import datetime
import shutil
import py_compile
import time

main_file = Path("main.py")
base_file = Path("templates/base.html")
profile_file = Path("templates/profile.html")

if not all(p.exists() for p in (main_file, base_file, profile_file)):
    raise SystemExit("STOP: A required project file is missing.")

originals = {
    main_file: main_file.read_text(),
    base_file: base_file.read_text(),
    profile_file: profile_file.read_text(),
}

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
backups = {}

for path in originals:
    backup = path.with_name(
        path.stem + "_before_batch4_hub_" + stamp + path.suffix
    )
    shutil.copy2(path, backup)
    backups[path] = backup

try:
    main = originals[main_file]
    base = originals[base_file]
    profile = originals[profile_file]

    marker = "# ===== END MONETIZATION ROUTES ====="

    if main.count(marker) != 1:
        raise RuntimeError("Could not safely locate the monetization route marker.")

    if "def creator_subscriptions():" in main:
        raise RuntimeError("Creator hub routes already exist. No changes made.")

    routes = r'''

# ===== BATCH 4: CREATOR MANAGEMENT HUB =====

@app.route('/creator/subscriptions')
@verified_required
def creator_subscriptions():
    conn = get_db()
    c = conn.cursor()

    c.execute("""
        SELECT
            s.id,
            s.status,
            s.amount,
            s.currency,
            s.started_at,
            s.expires_at,
            s.created_at,
            COALESCE(u.username, 'Deleted user') AS subscriber_username,
            COALESCE(u.display_name, u.username, 'Deleted user') AS subscriber_name
        FROM subscriptions AS s
        LEFT JOIN users AS u ON u.id = s.subscriber_id
        WHERE s.creator_id = %s
        ORDER BY s.created_at DESC
        LIMIT 100
    """, (current_user.id,))
    subscriptions = c.fetchall()

    c.execute("""
        SELECT
            COUNT(*) FILTER (WHERE LOWER(status) = 'active') AS active_count,
            COUNT(*) FILTER (WHERE LOWER(status) = 'pending') AS pending_count,
            COUNT(*) FILTER (WHERE LOWER(status) = 'cancelled') AS cancelled_count,
            COUNT(*) FILTER (WHERE LOWER(status) = 'expired') AS expired_count,
            COALESCE(SUM(
                CASE WHEN LOWER(status) = 'active'
                THEN amount ELSE 0 END
            ), 0) AS active_amount
        FROM subscriptions
        WHERE creator_id = %s
    """, (current_user.id,))
    totals = c.fetchone()

    conn.close()

    return render_template(
        "creator_subscriptions.html",
        subscriptions=subscriptions,
        totals=totals
    )


@app.route('/creator/withdrawals')
@verified_required
def creator_withdrawals():
    conn = get_db()
    c = conn.cursor()

    c.execute("""
        SELECT
            COUNT(*) FILTER (WHERE LOWER(status) = 'pending') AS pending_count,
            COUNT(*) FILTER (WHERE LOWER(status) = 'approved') AS approved_count,
            COUNT(*) FILTER (WHERE LOWER(status) = 'rejected') AS rejected_count,
            COALESCE(SUM(
                CASE WHEN LOWER(status) = 'pending'
                THEN amount_usd ELSE 0 END
            ), 0) AS pending_amount,
            COALESCE(SUM(
                CASE WHEN LOWER(status) = 'approved'
                THEN amount_usd ELSE 0 END
            ), 0) AS approved_amount
        FROM withdrawals
        WHERE username = %s
    """, (current_user.username,))
    totals = c.fetchone()

    c.execute("""
        SELECT id, amount_usd, method, status, timestamp
        FROM withdrawals
        WHERE username = %s
        ORDER BY timestamp DESC
        LIMIT 100
    """, (current_user.username,))
    withdrawals = c.fetchall()
    conn.close()

    for item in withdrawals:
        try:
            item["display_date"] = datetime.fromtimestamp(
                float(item["timestamp"])
            ) if item["timestamp"] else None
        except (TypeError, ValueError, OverflowError, OSError):
            item["display_date"] = None

    return render_template(
        "creator_withdrawals.html",
        totals=totals,
        withdrawals=withdrawals
    )


@app.route('/creator/analytics')
@verified_required
def creator_analytics():
    conn = get_db()
    c = conn.cursor()

    c.execute("""
        SELECT
            COUNT(*) AS video_count,
            COALESCE(SUM(v.likes), 0) AS total_likes,
            COALESCE(SUM(e.video_views), 0) AS eligible_views,
            COALESCE(SUM(e.video_earnings), 0) AS recorded_earnings
        FROM videos AS v
        LEFT JOIN (
            SELECT
                video_id,
                SUM(views) AS video_views,
                SUM(earnings) AS video_earnings
            FROM creator_earnings
            WHERE username = %s
            GROUP BY video_id
        ) AS e ON e.video_id = v.id
        WHERE v.username = %s
    """, (current_user.username, current_user.username))
    totals = c.fetchone()

    c.execute("""
        SELECT COUNT(*)
        FROM following
        WHERE following = %s
    """, (current_user.username,))
    follower_count = int(c.fetchone()["count"] or 0)

    c.execute("""
        SELECT
            v.id,
            v.caption,
            v.likes,
            v.timestamp,
            COALESCE(e.video_views, 0) AS eligible_views,
            COALESCE(e.video_earnings, 0) AS recorded_earnings
        FROM videos AS v
        LEFT JOIN (
            SELECT
                video_id,
                SUM(views) AS video_views,
                SUM(earnings) AS video_earnings
            FROM creator_earnings
            WHERE username = %s
            GROUP BY video_id
        ) AS e ON e.video_id = v.id
        WHERE v.username = %s
        ORDER BY COALESCE(e.video_views, 0) DESC, v.likes DESC
        LIMIT 50
    """, (current_user.username, current_user.username))
    videos = c.fetchall()

    conn.close()

    return render_template(
        "creator_analytics.html",
        totals=totals,
        follower_count=follower_count,
        videos=videos
    )


@app.route('/creator/transactions')
@verified_required
def creator_transactions():
    conn = get_db()
    c = conn.cursor()

    c.execute("""
        SELECT id, type, amount, currency, gateway, reference, status, timestamp
        FROM transactions
        WHERE username = %s
        ORDER BY timestamp DESC
        LIMIT 100
    """, (current_user.username,))
    transactions = c.fetchall()
    conn.close()

    for item in transactions:
        try:
            item["display_date"] = datetime.fromtimestamp(
                float(item["timestamp"])
            ) if item["timestamp"] else None
        except (TypeError, ValueError, OverflowError, OSError):
            item["display_date"] = None

    return render_template(
        "creator_transactions.html",
        transactions=transactions
    )

# ===== END BATCH 4 CREATOR MANAGEMENT HUB =====
'''

    main = main.replace(marker, routes + "\n" + marker)

    base_anchor = '    <a href="/creator/tips">💝 Tips</a>'
    base_links = '''    <a href="/creator/tips">💝 Tips</a>
    <a href="/creator/subscriptions">👥 Subscriptions</a>
    <a href="/creator/withdrawals">💸 Withdrawal History</a>
    <a href="/creator/analytics">📈 Analytics</a>
    <a href="/creator/transactions">🧾 Transactions</a>'''

    if base.count(base_anchor) != 1:
        raise RuntimeError("Could not safely locate creator links in base.html.")

    base = base.replace(base_anchor, base_links)

    profile_anchor = '''        {% if user.verified %}
        <a href="/creator/tips" class="tool-btn">💝 Tips received</a>
        {% endif %}'''

    profile_links = '''        {% if user.verified %}
        <a href="/creator/tips" class="tool-btn">💝 Tips received</a>
        <a href="/creator/subscriptions" class="tool-btn">👥 Subscriptions</a>
        <a href="/creator/withdrawals" class="tool-btn">💸 Withdrawals</a>
        <a href="/creator/analytics" class="tool-btn">📈 Analytics</a>
        <a href="/creator/transactions" class="tool-btn">🧾 Transactions</a>
        {% endif %}'''

    if profile.count(profile_anchor) != 1:
        raise RuntimeError("Could not safely locate verified creator links in profile.html.")

    profile = profile.replace(profile_anchor, profile_links)

    templates = {
        "creator_subscriptions.html": r'''{% extends "base.html" %}
{% block title %}Creator Subscriptions | MiniTik{% endblock %}
{% block content %}
<div class="hub-page">
    <div class="hub-heading">
        <div>
            <h1>👥 Subscriptions</h1>
            <p>Subscriptions associated with your creator account.</p>
        </div>
        <a class="hub-back" href="/monetization">← Creator dashboard</a>
    </div>

    <div class="hub-stats">
        <div class="hub-stat"><span>Active</span><strong>{{ totals.active_count or 0 }}</strong></div>
        <div class="hub-stat"><span>Pending</span><strong>{{ totals.pending_count or 0 }}</strong></div>
        <div class="hub-stat"><span>Cancelled</span><strong>{{ totals.cancelled_count or 0 }}</strong></div>
        <div class="hub-stat"><span>Expired</span><strong>{{ totals.expired_count or 0 }}</strong></div>
    </div>

    <section class="hub-panel">
        <h2>Subscription records</h2>
        {% if subscriptions %}
        <div class="hub-table-wrap">
            <table class="hub-table">
                <thead><tr>
                    <th>Subscriber</th><th>Amount</th><th>Status</th>
                    <th>Started</th><th>Expires</th>
                </tr></thead>
                <tbody>
                {% for s in subscriptions %}
                    <tr>
                        <td>{{ s.subscriber_name or s.subscriber_username }}</td>
                        <td>{{ "{:,.2f}".format(s.amount or 0) }} {{ s.currency or '' }}</td>
                        <td><span class="hub-status">{{ s.status|capitalize }}</span></td>
                        <td>{{ s.started_at.strftime('%d %b %Y') if s.started_at else '—' }}</td>
                        <td>{{ s.expires_at.strftime('%d %b %Y') if s.expires_at else '—' }}</td>
                    </tr>
                {% endfor %}
                </tbody>
            </table>
        </div>
        <p class="hub-note">Showing up to 100 recent subscription records.</p>
        {% else %}
        <div class="hub-empty">No subscription records are available yet.</div>
        {% endif %}
    </section>

    <p class="hub-note">This page reports existing database records. It does not create subscriptions, charge subscribers or process renewals.</p>
</div>
{% endblock %}''',

        "creator_withdrawals.html": r'''{% extends "base.html" %}
{% block title %}Withdrawal History | MiniTik{% endblock %}
{% block content %}
<div class="hub-page">
    <div class="hub-heading">
        <div>
            <h1>💸 Withdrawal History</h1>
            <p>Track the status of your creator withdrawal requests.</p>
        </div>
        <a class="hub-back" href="/monetization">← Earnings dashboard</a>
    </div>

    <div class="hub-stats">
        <div class="hub-stat"><span>Pending requests</span><strong>{{ totals.pending_count or 0 }}</strong></div>
        <div class="hub-stat"><span>Pending amount</span><strong>${{ "{:,.2f}".format(totals.pending_amount or 0) }}</strong></div>
        <div class="hub-stat"><span>Approved requests</span><strong>{{ totals.approved_count or 0 }}</strong></div>
        <div class="hub-stat"><span>Approved amount</span><strong>${{ "{:,.2f}".format(totals.approved_amount or 0) }}</strong></div>
    </div>

    <section class="hub-panel">
        <h2>Your requests</h2>
        {% if withdrawals %}
        <div class="hub-table-wrap">
            <table class="hub-table">
                <thead><tr><th>Amount</th><th>Method</th><th>Status</th><th>Date</th></tr></thead>
                <tbody>
                {% for w in withdrawals %}
                    <tr>
                        <td>${{ "{:,.2f}".format(w.amount_usd or 0) }}</td>
                        <td>{{ (w.method or '—')|upper }}</td>
                        <td><span class="hub-status">{{ w.status|capitalize }}</span></td>
                        <td>{{ w.display_date.strftime('%d %b %Y, %H:%M') if w.display_date else '—' }}</td>
                    </tr>
                {% endfor %}
                </tbody>
            </table>
        </div>
        {% else %}
        <div class="hub-empty">You have not submitted a withdrawal request yet.</div>
        {% endif %}
    </section>

    <p class="hub-note">Approved is a database status, not proof that funds have reached your bank or wallet. Requests are handled through manual review.</p>
</div>
{% endblock %}''',

        "creator_analytics.html": r'''{% extends "base.html" %}
{% block title %}Creator Analytics | MiniTik{% endblock %}
{% block content %}
<div class="hub-page">
    <div class="hub-heading">
        <div>
            <h1>📈 Creator Analytics</h1>
            <p>Performance based on records currently stored by MiniTik.</p>
        </div>
        <a class="hub-back" href="/monetization">← Creator dashboard</a>
    </div>

    <div class="hub-stats">
        <div class="hub-stat"><span>Videos</span><strong>{{ totals.video_count or 0 }}</strong></div>
        <div class="hub-stat"><span>Eligible views</span><strong>{{ totals.eligible_views or 0 }}</strong></div>
        <div class="hub-stat"><span>Total likes</span><strong>{{ totals.total_likes or 0 }}</strong></div>
        <div class="hub-stat"><span>Followers</span><strong>{{ follower_count }}</strong></div>
        <div class="hub-stat"><span>Recorded earnings</span><strong>${{ "{:,.4f}".format(totals.recorded_earnings or 0) }}</strong></div>
    </div>

    <section class="hub-panel">
        <h2>Video performance</h2>
        {% if videos %}
        <div class="hub-table-wrap">
            <table class="hub-table">
                <thead><tr>
                    <th>Video</th><th>Eligible views</th><th>Likes</th><th>Recorded earnings</th>
                </tr></thead>
                <tbody>
                {% for v in videos %}
                    <tr>
                        <td>
                            <a class="hub-video-link" href="/video/{{ v.id }}">
                                {{ (v.caption or 'Untitled video')[:55] }}
                            </a>
                        </td>
                        <td>{{ v.eligible_views or 0 }}</td>
                        <td>{{ v.likes or 0 }}</td>
                        <td>${{ "{:,.4f}".format(v.recorded_earnings or 0) }}</td>
                    </tr>
                {% endfor %}
                </tbody>
            </table>
        </div>
        <p class="hub-note">Showing up to 50 videos, ordered by recorded eligible views and likes.</p>
        {% else %}
        <div class="hub-empty">No videos are available for analytics yet.</div>
        {% endif %}
    </section>

    <p class="hub-note">Eligible views come from creator_earnings records, not total video plays. Likes come from the videos table. Earnings are estimates recorded by the app, not guaranteed payouts.</p>
</div>
{% endblock %}''',

        "creator_transactions.html": r'''{% extends "base.html" %}
{% block title %}Transaction History | MiniTik{% endblock %}
{% block content %}
<div class="hub-page">
    <div class="hub-heading">
        <div>
            <h1>🧾 Transaction History</h1>
            <p>Recorded transactions linked to your account.</p>
        </div>
        <a class="hub-back" href="/monetization">← Creator dashboard</a>
    </div>

    <section class="hub-panel">
        <h2>Recent transactions</h2>
        {% if transactions %}
        <div class="hub-table-wrap">
            <table class="hub-table">
                <thead><tr>
                    <th>Type</th><th>Amount</th><th>Gateway</th>
                    <th>Status</th><th>Reference</th><th>Date</th>
                </tr></thead>
                <tbody>
                {% for t in transactions %}
                    <tr>
                        <td>{{ (t.type or '—')|replace('_', ' ')|title }}</td>
                        <td>{{ "{:,.2f}".format(t.amount or 0) }} {{ t.currency or '' }}</td>
                        <td>{{ t.gateway or '—' }}</td>
                        <td><span class="hub-status">{{ t.status|capitalize }}</span></td>
                        <td>{{ t.reference or '—' }}</td>
                        <td>{{ t.display_date.strftime('%d %b %Y, %H:%M') if t.display_date else '—' }}</td>
                    </tr>
                {% endfor %}
                </tbody>
            </table>
        </div>
        <p class="hub-note">Showing up to 100 recent transactions.</p>
        {% else %}
        <div class="hub-empty">No transaction records are available yet.</div>
        {% endif %}
    </section>

    <p class="hub-note">Only rows stored in the transactions table appear here. Demo transactions are labelled by their recorded gateway. Tips, subscriptions and withdrawals are not represented as transactions unless the app actually records them in this table.</p>
</div>
{% endblock %}'''
    }

    shared_style = r'''
<style>
.hub-page {
    max-width: 1100px;
    margin: 22px auto;
    padding: 15px;
    color: var(--text-color, #f5f5f5);
}
.hub-heading {
    display:flex;
    justify-content:space-between;
    align-items:center;
    flex-wrap:wrap;
    gap:12px;
    margin-bottom:20px;
}
.hub-heading h1 { margin:0; font-size:25px; }
.hub-heading p, .hub-note { color:#999; font-size:13px; line-height:1.6; }
.hub-back {
    background:#292929;
    color:#fff;
    padding:10px 14px;
    border-radius:9px;
    text-decoration:none;
}
.hub-stats {
    display:grid;
    grid-template-columns:repeat(auto-fit,minmax(145px,1fr));
    gap:12px;
    margin:20px 0;
}
.hub-stat, .hub-panel {
    background:#181818;
    border:1px solid #303030;
    border-radius:13px;
    padding:16px;
}
.hub-stat span { display:block; color:#aaa; font-size:13px; }
.hub-stat strong { display:block; margin-top:8px; font-size:22px; overflow-wrap:anywhere; }
.hub-panel { margin-top:18px; overflow:hidden; }
.hub-panel h2 { margin:0 0 15px; font-size:18px; }
.hub-table-wrap { overflow-x:auto; }
.hub-table { width:100%; border-collapse:collapse; min-width:620px; font-size:14px; }
.hub-table th, .hub-table td {
    padding:12px 10px;
    border-bottom:1px solid #303030;
    text-align:left;
    vertical-align:top;
}
.hub-table th { color:#aaa; }
.hub-status {
    display:inline-block;
    background:#303030;
    border-radius:20px;
    padding:5px 9px;
    font-size:12px;
    text-transform:capitalize;
}
.hub-empty { text-align:center; padding:28px 12px; color:#aaa; }
.hub-video-link { color:#fff; text-decoration:none; }
.hub-note { margin-top:15px; }
@media(max-width:600px) {
    .hub-page { padding:12px; margin-top:12px; }
    .hub-heading h1 { font-size:22px; }
}
</style>
'''

    for name, content in templates.items():
        path = Path("templates") / name
        if path.exists():
            raise RuntimeError(f"{name} already exists. Stopping to protect it.")
        path.write_text(
            content.replace("{% block content %}", "{% block content %}\n" + shared_style),
            encoding="utf-8"
        )

    main_file.write_text(main, encoding="utf-8")
    base_file.write_text(base, encoding="utf-8")
    profile_file.write_text(profile, encoding="utf-8")

    py_compile.compile("main.py", doraise=True)

    print("\nBATCH 4 CREATOR HUB PATCH APPLIED.")
    print("\nCreated templates:")
    for name in templates:
        print(" - templates/" + name)

    print("\nUpdated:")
    print(" - main.py")
    print(" - templates/base.html")
    print(" - templates/profile.html")

    print("\nBackups:")
    for original, backup in backups.items():
        print(f" - {backup}")

    print("\nPython syntax check: PASSED")

except Exception as exc:
    print("\nPATCH FAILED:", exc)
    print("Restoring original files...")

    for path, content in originals.items():
        path.write_text(content, encoding="utf-8")

    for name in (
        "creator_subscriptions.html",
        "creator_withdrawals.html",
        "creator_analytics.html",
        "creator_transactions.html",
    ):
        Path("templates", name).unlink(missing_ok=True)

    print("Original files restored. No partial patch was kept.")
    raise SystemExit(1)
