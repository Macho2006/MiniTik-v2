from pathlib import Path
from datetime import datetime
import time
import shutil
import re

ROOT = Path(".")
main_file = ROOT / "main.py"
profile_file = ROOT / "templates/profile.html"
template_file = ROOT / "templates/live_studio.html"

if not main_file.exists() or not profile_file.exists():
    raise SystemExit("STOP: Expected MiniTik files were not found.")

main = main_file.read_text()
profile = profile_file.read_text()

# Prevent accidental duplicate application.
if "MINITIK BATCH 6A LIVE FOUNDATION" in main:
    raise SystemExit("STOP: Batch 6A already appears to be installed.")

if 'href="/go_live" class="tool-btn"' not in profile:
    raise SystemExit("STOP: Original Go Live profile link was not found.")

init_start = main.find("def init_db():")
init_end = main.find("def delete_old_stories():", init_start)

if init_start < 0 or init_end < 0:
    raise SystemExit("STOP: Could not safely locate init_db().")

init_section = main[init_start:init_end]

if "conn.commit()" not in init_section:
    raise SystemExit("STOP: Database commit location not found.")

if not re.search(
    r"if __name__\s*==\s*['\"]__main__['\"]",
    main
):
    raise SystemExit("STOP: Could not locate the application entry point.")

if "def live_studio" in main:
    raise SystemExit("STOP: A Live Studio route already exists.")

# Create backup before making any modifications.
backup_dir = ROOT / "backups" / (
    "batch6a_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup_dir.mkdir(parents=True, exist_ok=False)

shutil.copy2(main_file, backup_dir / "main.py")
shutil.copy2(profile_file, backup_dir / "profile.html")

if template_file.exists():
    shutil.copy2(template_file, backup_dir / "live_studio.html")

print("Backup created:", backup_dir)

# Database tables are added inside init_db().
database_sql = '''
    # ===== MINITIK BATCH 6A LIVE FOUNDATION =====
    c.execute("""CREATE TABLE IF NOT EXISTS live_sessions (
        id SERIAL PRIMARY KEY,
        username TEXT NOT NULL,
        title VARCHAR(100) NOT NULL,
        description VARCHAR(500) DEFAULT '',
        room_name TEXT UNIQUE NOT NULL,
        status TEXT NOT NULL DEFAULT 'ready',
        scheduled_at REAL,
        created_at REAL NOT NULL,
        started_at REAL,
        ended_at REAL,
        provider TEXT NOT NULL DEFAULT 'livekit',
        provider_connected BOOLEAN NOT NULL DEFAULT FALSE
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS live_viewers (
        id SERIAL PRIMARY KEY,
        live_id INTEGER NOT NULL REFERENCES live_sessions(id)
            ON DELETE CASCADE,
        username TEXT NOT NULL,
        joined_at REAL NOT NULL,
        left_at REAL,
        UNIQUE(live_id, username)
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS live_comments (
        id SERIAL PRIMARY KEY,
        live_id INTEGER NOT NULL REFERENCES live_sessions(id)
            ON DELETE CASCADE,
        username TEXT NOT NULL,
        comment TEXT NOT NULL,
        created_at REAL NOT NULL
    )""")

    c.execute("""
        CREATE INDEX IF NOT EXISTS idx_live_sessions_status
        ON live_sessions(status, created_at DESC)
    """)
    c.execute("""
        CREATE INDEX IF NOT EXISTS idx_live_sessions_username
        ON live_sessions(username, created_at DESC)
    """)
    c.execute("""
        CREATE INDEX IF NOT EXISTS idx_live_comments_live
        ON live_comments(live_id, created_at DESC)
    """)
    # ===== END BATCH 6A DATABASE TABLES =====
'''

commit_position = init_section.rfind("    conn.commit()")
if commit_position < 0:
    raise SystemExit("STOP: Could not safely insert database tables.")

init_section = (
    init_section[:commit_position]
    + database_sql
    + "\n"
    + init_section[commit_position:]
)

main = main[:init_start] + init_section + main[init_end:]

# Routes are inserted before the application's main entry point.
routes = r'''

# ===== MINITIK BATCH 6A LIVE FOUNDATION =====

@app.route('/live/studio')
@login_required
def live_studio():
    conn = None
    try:
        conn = get_db()
        c = conn.cursor()

        c.execute("""
            SELECT id, title, description, status,
                   scheduled_at, created_at, room_name
            FROM live_sessions
            WHERE username = %s
            ORDER BY created_at DESC
            LIMIT 30
        """, (current_user.username,))

        broadcasts = c.fetchall()

        for item in broadcasts:
            item["scheduled_display"] = None
            if item.get("scheduled_at"):
                try:
                    item["scheduled_display"] = datetime.fromtimestamp(
                        float(item["scheduled_at"])
                    ).strftime("%d %b %Y, %I:%M %p")
                except (TypeError, ValueError, OverflowError, OSError):
                    pass

        # Only check whether credentials exist. Never expose their values.
        provider_ready = all([
            __import__("os").environ.get("LIVEKIT_URL"),
            __import__("os").environ.get("LIVEKIT_API_KEY"),
            __import__("os").environ.get("LIVEKIT_API_SECRET")
        ])

        return render_template(
            "live_studio.html",
            broadcasts=broadcasts,
            provider_ready=provider_ready
        )

    except Exception as e:
        if conn:
            conn.rollback()
        print("MiniTik Live Studio error:", e)
        return "Live Studio is temporarily unavailable.", 500

    finally:
        if conn:
            conn.close()


@app.route('/live/create', methods=['POST'])
@login_required
def live_create():
    conn = None
    try:
        validate_csrf(request.form.get('csrf_token', ''))

        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        schedule_text = request.form.get('scheduled_at', '').strip()

        if not title or len(title) > 100:
            flash("Enter a broadcast title (maximum 100 characters).", "error")
            return redirect('/live/studio')

        if len(description) > 500:
            flash("The description must be 500 characters or fewer.", "error")
            return redirect('/live/studio')

        scheduled_at = None
        status = "ready"

        if schedule_text:
            try:
                scheduled_at = datetime.strptime(
                    schedule_text, "%Y-%m-%dT%H:%M"
                ).timestamp()

                if scheduled_at <= time.time():
                    flash("Choose a future date and time.", "error")
                    return redirect('/live/studio')

                status = "scheduled"

            except ValueError:
                flash("The scheduled date and time are invalid.", "error")
                return redirect('/live/studio')

        import secrets
        room_name = "minitik_" + secrets.token_urlsafe(18)

        conn = get_db()
        c = conn.cursor()

        c.execute("""
            INSERT INTO live_sessions (
                username, title, description, room_name,
                status, scheduled_at, created_at,
                provider, provider_connected
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'livekit', FALSE)
            RETURNING id
        """, (
            current_user.username,
            title,
            description,
            room_name,
            status,
            scheduled_at,
            time.time()
        ))

        result = c.fetchone()
        conn.commit()

        flash(
            "Broadcast scheduled successfully."
            if status == "scheduled"
            else "Broadcast setup created. Streaming is not connected yet.",
            "success"
        )

        return redirect('/live/studio')

    except Exception as e:
        if conn:
            conn.rollback()
        print("MiniTik Live creation error:", e)
        flash("The broadcast could not be created. Please try again.", "error")
        return redirect('/live/studio')

    finally:
        if conn:
            conn.close()


@app.route('/live/<int:live_id>/cancel', methods=['POST'])
@login_required
def live_cancel(live_id):
    conn = None
    try:
        validate_csrf(request.form.get('csrf_token', ''))

        conn = get_db()
        c = conn.cursor()

        c.execute("""
            UPDATE live_sessions
            SET status = 'cancelled', ended_at = %s
            WHERE id = %s
              AND username = %s
              AND status IN ('ready', 'scheduled')
        """, (
            time.time(),
            live_id,
            current_user.username
        ))

        if c.rowcount != 1:
            conn.rollback()
            flash("This broadcast cannot be cancelled.", "error")
        else:
            conn.commit()
            flash("Broadcast cancelled.", "success")

        return redirect('/live/studio')

    except Exception as e:
        if conn:
            conn.rollback()
        print("MiniTik Live cancellation error:", e)
        flash("Unable to cancel this broadcast.", "error")
        return redirect('/live/studio')

    finally:
        if conn:
            conn.close()

# ===== END MINITIK BATCH 6A LIVE FOUNDATION =====

'''

entry = re.search(
    r"\nif __name__\s*==\s*['\"]__main__['\"]",
    main
)
main = main[:entry.start()] + "\n" + routes + main[entry.start():]

# Replace only the original placeholder link.
old_link = '<a href="/go_live" class="tool-btn" onclick="alert(\'Coming Soon\')">🔴 Go Live</a>'
new_link = '<a href="/live/studio" class="tool-btn">🔴 MiniTik Live Studio</a>'

if old_link not in profile:
    raise SystemExit("STOP: Go Live placeholder changed unexpectedly.")

profile = profile.replace(old_link, new_link, 1)

# Create the new dashboard template.
template = r'''{% extends "base.html" %}
{% block title %}Live Studio | MiniTik{% endblock %}

{% block content %}
<style>
.live-page {
    max-width: 760px;
    margin: 0 auto;
    padding: 18px 15px 35px;
    color: #f7f5ff;
}
.live-hero {
    position: relative;
    overflow: hidden;
    padding: 25px 21px;
    border-radius: 22px;
    background:
        radial-gradient(circle at 90% 10%,rgba(0,230,255,.19),transparent 38%),
        linear-gradient(135deg,#17132e,#090b18 70%);
    border: 1px solid rgba(155,115,255,.3);
    box-shadow: 0 15px 45px rgba(0,0,0,.3);
}
.live-eyebrow {
    color: #9e91ff;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 2px;
    text-transform: uppercase;
}
.live-hero h1 {
    margin: 10px 0 7px;
    font-size: 29px;
    letter-spacing: -.8px;
}
.live-hero p {
    color: #aaa8c1;
    font-size: 13px;
    line-height: 1.6;
}
.live-status {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    margin-top: 12px;
    padding: 8px 12px;
    border-radius: 30px;
    background: rgba(255,255,255,.07);
    border: 1px solid rgba(255,255,255,.1);
    color: #ddd9f5;
    font-size: 11px;
}
.live-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #ffbd59;
}
.live-section {
    margin-top: 22px;
    padding: 19px;
    border-radius: 18px;
    background: #111321;
    border: 1px solid #28263b;
}
.live-section h2 {
    margin: 0 0 15px;
    font-size: 17px;
}
.live-field {
    display: block;
    margin-bottom: 13px;
}
.live-field span {
    display: block;
    margin-bottom: 7px;
    color: #b7b4ca;
    font-size: 12px;
}
.live-field input, .live-field textarea {
    width: 100%;
    padding: 13px;
    color: #fff;
    background: #090c18;
    border: 1px solid #34334b;
    border-radius: 11px;
    outline: none;
    font: inherit;
}
.live-field textarea {
    min-height: 85px;
    resize: vertical;
}
.live-field input:focus, .live-field textarea:focus {
    border-color: #9274ff;
}
.live-submit {
    width: 100%;
    padding: 14px;
    border: 0;
    border-radius: 12px;
    color: white;
    font-weight: 800;
    background: linear-gradient(110deg,#7655ed,#477de8);
}
.live-note {
    margin-top: 12px;
    color: #a8a5bc;
    font-size: 12px;
    line-height: 1.6;
}
.live-card {
    margin-top: 12px;
    padding: 15px;
    border: 1px solid #2b2940;
    border-radius: 14px;
    background: #0b0e19;
}
.live-card h3 {
    margin: 0 0 7px;
    font-size: 15px;
}
.live-meta {
    color: #aaa8bc;
    font-size: 11px;
    line-height: 1.7;
}
.live-tag {
    display: inline-block;
    margin-top: 9px;
    padding: 5px 9px;
    border-radius: 20px;
    color: #c7bbff;
    background: #272044;
    font-size: 10px;
    text-transform: uppercase;
}
.live-cancel {
    margin-top: 12px;
    padding: 9px 12px;
    color: #ff9fae;
    background: #321923;
    border: 1px solid #653044;
    border-radius: 9px;
    font-size: 11px;
}
.live-empty {
    padding: 22px 10px;
    color: #9996ad;
    text-align: center;
    font-size: 13px;
}
</style>

<div class="live-page">

    <section class="live-hero">
        <div class="live-eyebrow">MINITIK BROADCAST NETWORK</div>
        <h1>Your Live Studio.</h1>
        <p>
            Plan your next broadcast, manage your sessions
            and prepare your audience for the moment you go live.
        </p>
        <div class="live-status">
            <span class="live-dot"></span>
            {% if provider_ready %}
                Streaming credentials detected — connection not yet verified
            {% else %}
                Studio ready · Streaming connection pending
            {% endif %}
        </div>
    </section>

    <section class="live-section">
        <h2>Create a broadcast</h2>

        <form method="POST" action="/live/create">
            <input type="hidden" name="csrf_token"
                   value="{{ csrf_token() }}">

            <label class="live-field">
                <span>Broadcast title</span>
                <input type="text" name="title" maxlength="100"
                       placeholder="What are you going live about?"
                       required>
            </label>

            <label class="live-field">
                <span>Description</span>
                <textarea name="description" maxlength="500"
                          placeholder="Tell your audience what to expect..."></textarea>
            </label>

            <label class="live-field">
                <span>Schedule (optional)</span>
                <input type="datetime-local" name="scheduled_at">
            </label>

            <button class="live-submit" type="submit">
                Create broadcast
            </button>
        </form>

        <div class="live-note">
            Creating a broadcast does not start a video stream.
            LiveKit connection and secure broadcaster tokens must
            be configured and tested before broadcasting is enabled.
        </div>
    </section>

    <section class="live-section">
        <h2>Your broadcasts</h2>

        {% for item in broadcasts %}
            <article class="live-card">
                <h3>{{ item.title }}</h3>

                <div class="live-meta">
                    {{ item.description or 'No description added.' }}<br>
                    Created:
                    {{ item.created_at|int }}
                    {% if item.scheduled_display %}
                        <br>Scheduled: {{ item.scheduled_display }}
                    {% endif %}
                </div>

                <span class="live-tag">{{ item.status }}</span>

                {% if item.status in ['ready', 'scheduled'] %}
                    <form method="POST"
                          action="/live/{{ item.id }}/cancel"
                          onsubmit="return confirm('Cancel this broadcast setup?')">
                        <input type="hidden" name="csrf_token"
                               value="{{ csrf_token() }}">
                        <button class="live-cancel" type="submit">
                            Cancel broadcast
                        </button>
                    </form>
                {% endif %}
            </article>
        {% else %}
            <div class="live-empty">
                <div style="font-size:30px;margin-bottom:8px">◉</div>
                No broadcasts yet. Your next show starts here.
            </div>
        {% endfor %}
    </section>

</div>
{% endblock %}
'''

# Write modified files.
main_file.write_text(main)
profile_file.write_text(profile)
template_file.write_text(template)

print("\nPATCH APPLIED")
print("Backup:", backup_dir)
print("Changed: main.py")
print("Changed: templates/profile.html")
print("Created: templates/live_studio.html")
