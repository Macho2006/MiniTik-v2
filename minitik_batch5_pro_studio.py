from pathlib import Path
from datetime import datetime
import shutil
import re
import sys

ROOT = Path(".")
MAIN = ROOT / "main.py"
PROFILE = ROOT / "templates" / "profile.html"
TEMPLATE = ROOT / "templates" / "pro_studio.html"

if not MAIN.exists() or not PROFILE.exists():
    raise SystemExit("STOP: main.py or templates/profile.html is missing.")

main = MAIN.read_text()
profile = PROFILE.read_text()

# Refuse to apply a duplicate patch.
if "MINITIK BATCH 5 PRO STUDIO" in main or TEMPLATE.exists():
    raise SystemExit(
        "STOP: Batch 5 appears to have been applied already. "
        "No files were changed."
    )

# Verify all expected source sections before changing anything.
required = [
    "class User(UserMixin):",
    "verified=False",
    "self.verified = bool(verified)",
    "SELECT id, username, email, password_hash,",
    "verified=user['verified']",
    "@app.route('/creator/analytics')",
]

for item in required:
    if item not in main:
        raise SystemExit(f"STOP: Expected main.py section not found: {item}")

old_profile_link = (
    '<a href="/pro" class="tool-btn" '
    'onclick="alert(\'Coming Soon\')">📊 Pro Mode</a>'
)

if old_profile_link not in profile:
    raise SystemExit("STOP: Expected Pro Mode placeholder was not found.")

# Create backups before writing.
backup_dir = ROOT / (
    "backups/batch5_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup_dir.mkdir(parents=True, exist_ok=False)

shutil.copy2(MAIN, backup_dir / "main.py")
shutil.copy2(PROFILE, backup_dir / "profile.html")

print("Backups created:", backup_dir)

# 1. Extend the User object.
main = main.replace(
    "        verified=False\n    ):",
    "        verified=False,\n"
    "        pro_mode=False\n"
    "    ):",
    1
)

main = main.replace(
    "        self.verified = bool(verified)",
    "        self.verified = bool(verified)\n"
    "        self.pro_mode = bool(pro_mode)",
    1
)

# 2. Load Pro Mode from the active public.users table.
main = main.replace(
    "SELECT id, username, email, password_hash,\n"
    "                   is_admin, profile_pic, verified",
    "SELECT id, username, email, password_hash,\n"
    "                   is_admin, profile_pic, verified, pro_mode",
    1
)

# Add the property to session user loading.
main = main.replace(
    "                verified=user['verified']\n"
    "            )",
    "                verified=user['verified'],\n"
    "                pro_mode=user['pro_mode']\n"
    "            )",
    1
)

# Add the property to normal login.
main = main.replace(
    "                    verified=user['verified']\n"
    "                )",
    "                    verified=user['verified'],\n"
    "                    pro_mode=user['pro_mode']\n"
    "                )",
    1
)

# 3. Replace the placeholder Pro Mode link.
main_profile_link = (
    '<a href="/pro" class="tool-btn" '
    'onclick="alert(\'Coming Soon\')">📊 Pro Mode</a>'
)
profile = profile.replace(
    old_profile_link,
    '<a href="/pro" class="tool-btn">✨ Pro Creator Studio</a>',
    1
)

# 4. Add Pro Studio routes before the existing analytics route.
route_code = r'''
# ===== MINITIK BATCH 5 PRO STUDIO =====

@app.route('/pro')
@login_required
def pro_studio():
    conn = None
    try:
        conn = get_db()
        c = conn.cursor()
        username = current_user.username

        # Actual video totals.
        c.execute("""
            SELECT
                COUNT(*) AS video_count,
                COALESCE(SUM(likes), 0) AS total_likes
            FROM videos
            WHERE username = %s
        """, (username,))
        video_stats = c.fetchone()

        # Eligible views and recorded earnings only.
        c.execute("""
            SELECT
                COALESCE(SUM(views), 0) AS eligible_views,
                COALESCE(SUM(earnings), 0) AS recorded_earnings
            FROM creator_earnings
            WHERE username = %s
        """, (username,))
        earning_stats = c.fetchone()

        # Real follower count.
        c.execute("""
            SELECT COUNT(*) AS follower_count
            FROM following
            WHERE following = %s
        """, (username,))
        follower_stats = c.fetchone()

        # Latest creator videos.
        c.execute("""
            SELECT id, caption, likes
            FROM videos
            WHERE username = %s
            ORDER BY id DESC
            LIMIT 5
        """, (username,))
        recent_videos = c.fetchall()

        stats = {
            "video_count": int(video_stats["video_count"] or 0),
            "total_likes": int(video_stats["total_likes"] or 0),
            "eligible_views": int(earning_stats["eligible_views"] or 0),
            "recorded_earnings": float(
                earning_stats["recorded_earnings"] or 0
            ),
            "follower_count": int(follower_stats["follower_count"] or 0),
        }

        return render_template(
            "pro_studio.html",
            stats=stats,
            recent_videos=recent_videos,
            pro_mode=bool(current_user.pro_mode),
            verified=bool(current_user.verified)
        )

    except Exception as e:
        if conn:
            conn.rollback()
        print("Pro Studio error:", e)
        return "Pro Studio is temporarily unavailable. Please try again.", 500

    finally:
        if conn:
            conn.close()


@app.route('/pro/toggle', methods=['POST'])
@login_required
def pro_studio_toggle():
    conn = None
    try:
        # This route explicitly validates its CSRF token.
        validate_csrf(request.form.get('csrf_token', ''))

        requested_mode = request.form.get('pro_mode', '').strip()

        if requested_mode not in ('0', '1'):
            flash('Invalid Pro Mode setting.')
            return redirect('/pro')

        conn = get_db()
        c = conn.cursor()

        c.execute("""
            UPDATE users
            SET pro_mode = %s
            WHERE id = %s
        """, (int(requested_mode), current_user.id))

        if c.rowcount != 1:
            conn.rollback()
            flash('Your Pro Mode setting could not be updated.')
            return redirect('/pro')

        conn.commit()

        if requested_mode == '1':
            flash('Pro Mode enabled successfully.')
        else:
            flash('Pro Mode disabled successfully.')

        return redirect('/pro')

    except Exception as e:
        if conn:
            conn.rollback()
        print("Pro Mode update error:", e)
        flash('Unable to update Pro Mode. Please try again.')
        return redirect('/pro')

    finally:
        if conn:
            conn.close()


# ===== END MINITIK BATCH 5 PRO STUDIO =====

'''

anchor = "@app.route('/creator/analytics')"
main = main.replace(anchor, route_code + "\n" + anchor, 1)

# 5. Build the dedicated Pro Studio template.
template_content = r'''{% extends "base.html" %}
{% block title %}Pro Creator Studio | MiniTik{% endblock %}

{% block content %}
<style>
.pro-wrap {
    --pro-violet: #9b7cff;
    --pro-cyan: #55e6e0;
    max-width: 1120px;
    margin: 22px auto;
    padding: 16px;
    color: var(--text-color, #f5f5f7);
}
.pro-hero {
    position: relative;
    overflow: hidden;
    padding: 25px;
    border-radius: 22px;
    border: 1px solid rgba(155,124,255,.3);
    background:
        radial-gradient(circle at 90% 5%, rgba(85,230,224,.17), transparent 35%),
        linear-gradient(135deg,#17142b,#101522 65%,#101d28);
}
.pro-eyebrow {
    color: var(--pro-cyan);
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 2px;
    text-transform: uppercase;
}
.pro-hero h1 {
    margin: 10px 0 8px;
    font-size: clamp(25px,5vw,36px);
}
.pro-hero p {
    max-width: 650px;
    color: #b9b8ca;
    line-height: 1.65;
    font-size: 14px;
}
.pro-status {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 7px 11px;
    margin-top: 9px;
    border-radius: 30px;
    background: rgba(155,124,255,.14);
    border: 1px solid rgba(155,124,255,.28);
    font-size: 12px;
}
.pro-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-top: 20px;
}
.pro-button {
    display: inline-flex;
    justify-content: center;
    align-items: center;
    padding: 11px 16px;
    border: 0;
    border-radius: 11px;
    color: #fff;
    background: linear-gradient(110deg,#7955df,#a16fff);
    text-decoration: none;
    font-weight: 750;
    font-size: 13px;
    cursor: pointer;
}
.pro-button.secondary {
    background: #22283a;
    border: 1px solid #39415a;
}
.pro-button.off {
    background: #303442;
    border: 1px solid #555b6d;
}
.pro-section-title {
    margin: 26px 0 12px;
    font-size: 17px;
}
.pro-stats {
    display: grid;
    grid-template-columns: repeat(auto-fit,minmax(145px,1fr));
    gap: 12px;
}
.pro-stat, .pro-panel {
    border: 1px solid #292d40;
    border-radius: 16px;
    background: linear-gradient(145deg,#191c2b,#141722);
    padding: 17px;
}
.pro-stat span {
    display: block;
    color: #a8adbf;
    font-size: 12px;
}
.pro-stat strong {
    display: block;
    margin-top: 9px;
    font-size: clamp(20px,4vw,27px);
    overflow-wrap: anywhere;
}
.pro-stat small {
    display: block;
    margin-top: 5px;
    color: #7f879d;
    font-size: 11px;
}
.pro-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit,minmax(230px,1fr));
    gap: 13px;
}
.pro-panel h3 {
    margin: 0 0 12px;
    font-size: 15px;
}
.pro-link {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    padding: 12px 0;
    border-bottom: 1px solid #292d40;
    color: #e8e9f1;
    text-decoration: none;
    font-size: 13px;
}
.pro-link:last-child { border-bottom: 0; }
.pro-link span:last-child { color: var(--pro-cyan); }
.pro-video {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    padding: 12px 0;
    border-bottom: 1px solid #292d40;
    font-size: 13px;
}
.pro-video:last-child { border-bottom: 0; }
.pro-video a {
    color: #f0efff;
    text-decoration: none;
}
.pro-muted {
    color: #969caf;
    font-size: 12px;
    line-height: 1.6;
}
.pro-footnote {
    margin: 18px 2px;
    color: #8990a4;
    font-size: 11px;
    line-height: 1.65;
}
@media(max-width:600px) {
    .pro-wrap { padding: 11px; margin-top: 12px; }
    .pro-hero { padding: 20px; border-radius: 17px; }
    .pro-actions .pro-button { flex: 1 1 140px; }
}
</style>

<div class="pro-wrap">
    <section class="pro-hero">
        <div class="pro-eyebrow">MINITIK · CREATOR TOOLS</div>
        <h1>Pro Creator Studio</h1>
        <p>
            Your creator workspace for content performance, audience
            growth and creator tools — all in one place.
        </p>

        <div class="pro-status">
            {% if pro_mode %}
                <span>●</span> Pro Mode is enabled
            {% else %}
                <span>○</span> Pro Mode is currently disabled
            {% endif %}
        </div>

        <div class="pro-actions">
            <form method="POST" action="/pro/toggle">
                <input type="hidden" name="csrf_token"
                       value="{{ csrf_token() }}">
                {% if pro_mode %}
                    <input type="hidden" name="pro_mode" value="0">
                    <button class="pro-button off" type="submit">
                        Turn Pro Mode off
                    </button>
                {% else %}
                    <input type="hidden" name="pro_mode" value="1">
                    <button class="pro-button" type="submit">
                        Enable Pro Mode
                    </button>
                {% endif %}
            </form>

            <a class="pro-button secondary" href="/upload">
                + Upload content
            </a>
            <a class="pro-button secondary" href="/profile/{{ current_user.username }}">
                View my profile
            </a>
        </div>
    </section>

    <h2 class="pro-section-title">Creator performance</h2>
    <section class="pro-stats">
        <div class="pro-stat">
            <span>Published videos</span>
            <strong>{{ stats.video_count }}</strong>
            <small>Your videos in MiniTik</small>
        </div>
        <div class="pro-stat">
            <span>Eligible views</span>
            <strong>{{ "{:,}".format(stats.eligible_views) }}</strong>
            <small>Recorded in creator earnings</small>
        </div>
        <div class="pro-stat">
            <span>Total likes</span>
            <strong>{{ "{:,}".format(stats.total_likes) }}</strong>
            <small>Likes on your videos</small>
        </div>
        <div class="pro-stat">
            <span>Followers</span>
            <strong>{{ "{:,}".format(stats.follower_count) }}</strong>
            <small>Current follower count</small>
        </div>
        <div class="pro-stat">
            <span>Recorded earnings</span>
            <strong>${{ "{:,.4f}".format(stats.recorded_earnings) }}</strong>
            <small>App-recorded amount</small>
        </div>
    </section>

    <h2 class="pro-section-title">Creator workspace</h2>
    <section class="pro-grid">
        <div class="pro-panel">
            <h3>Content</h3>
            <a class="pro-link" href="/upload">
                <span>Upload a video</span><span>→</span>
            </a>
            <a class="pro-link" href="/story/studio">
                <span>Story studio</span><span>→</span>
            </a>
            <a class="pro-link" href="/creator/analytics">
                <span>Detailed analytics</span><span>→</span>
            </a>
        </div>

        <div class="pro-panel">
            <h3>Creator earnings</h3>
            {% if verified %}
                <a class="pro-link" href="/monetization">
                    <span>Monetization dashboard</span><span>→</span>
                </a>
                <a class="pro-link" href="/creator/tips">
                    <span>Tips received</span><span>→</span>
                </a>
                <a class="pro-link" href="/creator/subscriptions">
                    <span>Subscriptions</span><span>→</span>
                </a>
                <a class="pro-link" href="/creator/withdrawals">
                    <span>Withdrawals</span><span>→</span>
                </a>
                <a class="pro-link" href="/creator/transactions">
                    <span>Transaction history</span><span>→</span>
                </a>
            {% else %}
                <p class="pro-muted">
                    Creator monetization management is available to
                    verified creators. Pro Mode does not automatically
                    grant verification or payment privileges.
                </p>
            {% endif %}
        </div>
    </section>

    <h2 class="pro-section-title">Your latest content</h2>
    <section class="pro-panel">
        {% if recent_videos %}
            {% for video in recent_videos %}
                <div class="pro-video">
                    <a href="/video/{{ video.id }}">
                        {{ (video.caption or 'Untitled video')[:55] }}
                    </a>
                    <span class="pro-muted">
                        {{ video.likes or 0 }} likes
                    </span>
                </div>
            {% endfor %}
        {% else %}
            <p class="pro-muted">
                You haven't published any videos yet.
                Your latest uploads will appear here.
            </p>
        {% endif %}
    </section>

    <p class="pro-footnote">
        Performance figures are based on records currently stored by
        MiniTik. Eligible views and recorded earnings are not the same
        as total video plays or guaranteed payouts. Pro Mode is a
        dashboard preference and does not grant verification,
        administrator privileges or monetization approval.
    </p>
</div>
{% endblock %}
'''

# Write updated files.
MAIN.write_text(main)
PROFILE.write_text(profile)
TEMPLATE.write_text(template_content)

print("\nPatch files written.")

# 6. Syntax and structural validation.
import py_compile
py_compile.compile(str(MAIN), doraise=True)

updated = MAIN.read_text()
checks = {
    "User object has pro_mode": "self.pro_mode = bool(pro_mode)" in updated,
    "Session loader selects pro_mode": "is_admin, profile_pic, verified, pro_mode" in updated,
    "Pro Studio route exists": "def pro_studio():" in updated,
    "Pro Mode toggle route exists": "def pro_studio_toggle():" in updated,
    "CSRF validation exists": "validate_csrf(request.form.get('csrf_token', ''))" in updated,
    "Profile link updated": 'href="/pro" class="tool-btn">✨ Pro Creator Studio</a>' in PROFILE.read_text(),
    "Dashboard template exists": TEMPLATE.exists(),
    "Go Live placeholder preserved": 'href="/go_live"' in PROFILE.read_text(),
}

print("\n========== BATCH 5 VALIDATION ==========")
failed = False
for name, passed in checks.items():
    print(("PASS" if passed else "FAIL") + ":", name)
    if not passed:
        failed = True

if failed:
    print("\nSTOP: A validation failed. Backups are in:", backup_dir)
    sys.exit(1)

print("\nPython syntax: PASS")
print("Backup folder:", backup_dir)
print("BATCH 5 PATCH APPLIED.")
print("Next: run the database and route tests.")
