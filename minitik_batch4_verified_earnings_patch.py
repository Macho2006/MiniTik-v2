from pathlib import Path
from datetime import datetime
import re
import shutil

path = Path("main.py")

if not path.exists():
    raise SystemExit("STOP: main.py was not found.")

source = path.read_text()

pattern = (
    r"@app\.route\('/video/<int:video_id>'\)\n"
    r"def single_video\(video_id\):.*?"
    r"(?=\n@app\.route\('/monetization'\))"
)

replacement = '''@app.route('/video/<int:video_id>')
def single_video(video_id):
    viewer_ip = request.remote_addr or 'unknown'
    today = time.time() - (24 * 60 * 60)

    conn = get_db()
    c = conn.cursor()

    # Check whether this viewer has already viewed this video today.
    c.execute(
        "SELECT 1 FROM video_views "
        "WHERE video_id=%s AND viewer_ip=%s AND timestamp > %s",
        (video_id, viewer_ip, today)
    )

    if not c.fetchone():
        # Record the new view.
        c.execute(
            "INSERT INTO video_views (video_id, viewer_ip, timestamp) "
            "VALUES (%s,%s,%s)",
            (video_id, viewer_ip, time.time())
        )

        # Earnings are awarded only to verified creators.
        c.execute("""
            SELECT v.username, u.verified
            FROM videos v
            JOIN users u ON u.username = v.username
            WHERE v.id = %s
        """, (video_id,))

        owner = c.fetchone()

        if owner and owner['verified']:
            month = datetime.now().strftime('%Y-%m')

            # Create the monthly record with zero views.
            # The new view is counted exactly once below.
            c.execute("""
                INSERT INTO creator_earnings
                    (username, video_id, views, rpm, earnings, month, timestamp)
                VALUES (%s, %s, 0, 0.05, 0, %s, %s)
                ON CONFLICT (username, video_id, month) DO NOTHING
            """, (
                owner['username'],
                video_id,
                month,
                time.time()
            ))

            # $0.05 per 1,000 eligible views.
            c.execute("""
                UPDATE creator_earnings
                SET views = views + 1,
                    earnings = ((views + 1) * rpm) / 1000
                WHERE username = %s
                  AND video_id = %s
                  AND month = %s
            """, (
                owner['username'],
                video_id,
                month
            ))

    # Retrieve the video.
    c.execute("""
        SELECT v.*, u.profile_pic, u.verified,
        (SELECT COUNT(*) FROM comments WHERE video_id=v.id) as comment_count
        FROM videos v
        JOIN users u ON v.username=u.username
        WHERE v.id=%s
    """, (video_id,))

    video = c.fetchone()

    conn.commit()
    conn.close()

    return render_template('index.html', videos=[video])
'''

updated, count = re.subn(pattern, replacement, source, count=1, flags=re.S)

if count != 1:
    raise SystemExit(
        "STOP: Could not safely identify the complete single_video function. "
        "No changes were made."
    )

backup = path.with_name(
    path.name + ".before_batch4_verified_earnings_" +
    datetime.now().strftime("%Y%m%d_%H%M%S")
)

shutil.copy2(path, backup)
path.write_text(updated)

print("PATCH APPLIED SUCCESSFULLY")
print("Backup:", backup)
print("Verified creator earnings protection added.")
print("First-view double counting corrected.")
print("Earnings rate: $0.05 per 1,000 eligible views.")
