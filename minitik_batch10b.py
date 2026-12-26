from pathlib import Path
from datetime import datetime
import shutil
import sys

MAIN = Path("main.py")
TEMPLATE = Path("templates/index.html")

if not MAIN.exists() or not TEMPLATE.exists():
    print("ERROR: Required project files were not found.")
    sys.exit(1)

main = MAIN.read_text()
html = TEMPLATE.read_text()

# ---------------------------------------------------------
# 1. Verify all expected source locations before editing.
# ---------------------------------------------------------

video_table = (
    "c.execute('''CREATE TABLE IF NOT EXISTS videos"
)

route_start = "@app.route('/video/<int:video_id>')"
route_end = "@app.route('/monetization')"

if video_table not in main:
    print("ERROR: Videos table definition was not found.")
    sys.exit(1)

if main.count(route_start) != 1:
    print("ERROR: Expected exactly one single-video route.")
    sys.exit(1)

if main.count(route_end) != 1:
    print("ERROR: Monetization route boundary was not found.")
    sys.exit(1)

if main.index(route_start) > main.index(route_end):
    print("ERROR: Unexpected route order.")
    sys.exit(1)

# Check the feed has exactly two vulnerable comparisons.
unsafe_condition = (
    "{% if video['username'] != current_user.username %}"
)

if html.count(unsafe_condition) != 2:
    print(
        "ERROR: Expected two feed username conditions; "
        "found:", html.count(unsafe_condition)
    )
    sys.exit(1)

# ---------------------------------------------------------
# 2. Create timestamped backups.
# ---------------------------------------------------------

backup_dir = Path(
    "backups"
) / f"batch10b_video_experience_{datetime.now():%Y%m%d_%H%M%S}"

backup_dir.mkdir(parents=True, exist_ok=False)

shutil.copy2(MAIN, backup_dir / "main.py")
shutil.copy2(TEMPLATE, backup_dir / "index.html")

print("Backup created:", backup_dir)

# ---------------------------------------------------------
# 3. Add the missing video cover database migration.
# ---------------------------------------------------------

migration = (
    "\n"
    "    # MiniTik Batch 10B: ensure video cover storage exists.\n"
    "    c.execute(\"ALTER TABLE videos ADD COLUMN IF NOT EXISTS cover TEXT DEFAULT ''\")\n"
)

if "ADD COLUMN IF NOT EXISTS cover" not in main:
    main = main.replace(
        video_table,
        migration + "    " + video_table,
        1
    )
    print("Added missing videos.cover migration.")
else:
    print("Cover migration already exists; preserved it.")

# ---------------------------------------------------------
# 4. Replace the single-video route with a complete,
#    safe implementation that supplies viewer state.
# ---------------------------------------------------------

start = main.index(route_start)
end = main.index(route_end, start)

new_route = '''@app.route('/video/<int:video_id>')
def single_video(video_id):
    viewer_ip = request.remote_addr or 'unknown'
    today = time.time() - (24 * 60 * 60)

    conn = get_db()

    try:
        c = conn.cursor()

        # Fetch the video first so missing IDs return a proper 404.
        c.execute("""
            SELECT v.*, u.profile_pic, u.verified,
                   (SELECT COUNT(*) FROM comments
                    WHERE video_id=v.id) AS comment_count
            FROM videos v
            JOIN users u ON v.username=u.username
            WHERE v.id=%s
        """, (video_id,))

        video = c.fetchone()

        if not video:
            abort(404)

        # Count a viewer only once per IP per 24 hours.
        c.execute(
            "SELECT 1 FROM video_views "
            "WHERE video_id=%s AND viewer_ip=%s AND timestamp > %s",
            (video_id, viewer_ip, today)
        )

        if not c.fetchone():
            c.execute(
                "INSERT INTO video_views "
                "(video_id, viewer_ip, timestamp) VALUES (%s,%s,%s)",
                (video_id, viewer_ip, time.time())
            )

            # Only verified creators receive eligible earnings.
            if video['verified']:
                month = datetime.now().strftime('%Y-%m')

                c.execute("""
                    INSERT INTO creator_earnings
                        (username, video_id, views, rpm,
                         earnings, month, timestamp)
                    VALUES (%s, %s, 0, 0.05, 0, %s, %s)
                    ON CONFLICT (username, video_id, month)
                    DO NOTHING
                """, (
                    video['username'],
                    video_id,
                    month,
                    time.time()
                ))

                c.execute("""
                    UPDATE creator_earnings
                    SET views = views + 1,
                        earnings = ((views + 1) * rpm) / 1000
                    WHERE username=%s
                      AND video_id=%s
                      AND month=%s
                """, (
                    video['username'],
                    video_id,
                    month
                ))

        # Safe defaults allow public viewing without an account.
        following = []
        liked_video_ids = []
        saved_video_ids = []

        if current_user.is_authenticated:
            username = current_user.username
            user_id = str(current_user.id)

            c.execute(
                "SELECT following FROM following WHERE follower=%s",
                (username,)
            )
            following = [r['following'] for r in c.fetchall()]

            c.execute(
                "SELECT video_id FROM likes WHERE username=%s",
                (username,)
            )
            liked_video_ids = [
                r['video_id'] for r in c.fetchall()
            ]

            c.execute("""
                SELECT content_id FROM saved_posts
                WHERE user_id=%s AND content_type='video'
            """, (user_id,))
            saved_video_ids = [
                r['content_id'] for r in c.fetchall()
            ]

        conn.commit()

        return render_template(
            'index.html',
            videos=[video],
            stories=[],
            following=following,
            liked_video_ids=liked_video_ids,
            saved_video_ids=saved_video_ids,
            tab='single'
        )

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


'''

main = main[:start] + new_route + main[end:]

# ---------------------------------------------------------
# 5. Protect the feed's follow-button conditions for
#    logged-out visitors.
# ---------------------------------------------------------

safe_condition = (
    "{% if current_user.is_authenticated "
    "and video['username'] != current_user.username %}"
)

html = html.replace(
    unsafe_condition,
    safe_condition
)

# ---------------------------------------------------------
# 6. Validate the changes before writing either file.
# ---------------------------------------------------------

if main.count("ADD COLUMN IF NOT EXISTS cover") != 1:
    print("ERROR: Cover migration verification failed.")
    sys.exit(1)

if main.count(route_start) != 1:
    print("ERROR: Single-video route verification failed.")
    sys.exit(1)

if "liked_video_ids=liked_video_ids" not in main:
    print("ERROR: Like-state data is missing.")
    sys.exit(1)

if "saved_video_ids=saved_video_ids" not in main:
    print("ERROR: Save-state data is missing.")
    sys.exit(1)

if html.count(safe_condition) != 2:
    print("ERROR: Logged-out template protection failed.")
    sys.exit(1)

if unsafe_condition in html:
    print("ERROR: An unsafe username condition remains.")
    sys.exit(1)

# ---------------------------------------------------------
# 7. Save both files.
# ---------------------------------------------------------

try:
    MAIN.write_text(main)
    TEMPLATE.write_text(html)
except Exception as exc:
    shutil.copy2(backup_dir / "main.py", MAIN)
    shutil.copy2(backup_dir / "index.html", TEMPLATE)
    print("ERROR: Files restored from backup.")
    print(exc)
    sys.exit(1)

print()
print("BATCH 10B PATCH APPLIED")
print("Backup:", backup_dir)
print("Updated: main.py")
print("Updated: templates/index.html")
print("Video cover migration: verified")
print("Single-video viewer state: verified")
print("Logged-out template protection: verified")
