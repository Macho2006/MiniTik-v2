from pathlib import Path
from datetime import datetime
import shutil
import subprocess
import sys

ROOT = Path.cwd()
MAIN = ROOT / "main.py"

if not MAIN.exists():
    sys.exit("ERROR: main.py was not found.")

source = MAIN.read_text()

START = "# ===== MINITIK BATCH 6B LIVE SAFETY ====="
END = "# ===== END MINITIK BATCH 6B LIVE SAFETY ====="

if START in source or END in source:
    sys.exit("Batch 6B markers already exist. No changes made.")

db_marker = "    # ===== MINITIK BATCH 6A LIVE FOUNDATION ====="
route_marker = "# ===== END MINITIK BATCH 6A LIVE FOUNDATION ====="

if source.count(db_marker) != 1:
    sys.exit("Could not safely locate the Batch 6A database insertion point.")

if source.count(route_marker) != 1:
    sys.exit("Could not safely locate the Batch 6A route insertion point.")

backup_dir = ROOT / "backups" / (
    "batch6b_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup_dir.mkdir(parents=True, exist_ok=False)
shutil.copy2(MAIN, backup_dir / "main.py")

database_patch = '''
    # ===== MINITIK BATCH 6B LIVE SAFETY =====
    c.execute("""
        CREATE TABLE IF NOT EXISTS live_reports (
            id SERIAL PRIMARY KEY,
            live_id INTEGER NOT NULL
                REFERENCES live_sessions(id) ON DELETE CASCADE,
            reporter_id TEXT NOT NULL
                REFERENCES users(id) ON DELETE CASCADE,
            reporter_username TEXT NOT NULL,
            owner_username TEXT NOT NULL,
            reason VARCHAR(60) NOT NULL,
            details VARCHAR(500) DEFAULT '',
            status VARCHAR(20) NOT NULL DEFAULT 'open',
            created_at REAL NOT NULL,
            reviewed_by TEXT,
            reviewed_at REAL,
            UNIQUE(live_id, reporter_id)
        )
    """)
    c.execute("""
        CREATE INDEX IF NOT EXISTS idx_live_reports_status
        ON live_reports(status, created_at DESC)
    """)
    c.execute("""
        CREATE INDEX IF NOT EXISTS idx_live_reports_owner
        ON live_reports(owner_username, created_at DESC)
    """)
    # ===== END MINITIK BATCH 6B LIVE SAFETY =====

'''

route_patch = '''
# ===== MINITIK BATCH 6B LIVE SAFETY =====

@app.route('/live/<int:live_id>/report', methods=['POST'])
@login_required
def live_report(live_id):
    conn = None

    allowed_reasons = {
        "harassment",
        "inappropriate_content",
        "spam",
        "impersonation",
        "privacy",
        "other"
    }

    try:
        validate_csrf(request.form.get('csrf_token', ''))

        reason = request.form.get('reason', '').strip()
        details = request.form.get('details', '').strip()

        if reason not in allowed_reasons:
            flash("Choose a valid report reason.", "error")
            return redirect('/live/studio')

        if len(details) > 500:
            flash("Report details must be 500 characters or fewer.", "error")
            return redirect('/live/studio')

        conn = get_db()
        c = conn.cursor()

        c.execute("""
            SELECT id, username, status
            FROM live_sessions
            WHERE id = %s
        """, (live_id,))

        live = c.fetchone()

        if not live:
            conn.rollback()
            flash("This live session could not be found.", "error")
            return redirect('/live/studio')

        if live["username"] == current_user.username:
            conn.rollback()
            flash("You cannot report your own live session.", "error")
            return redirect('/live/studio')

        if live["status"] == "cancelled":
            conn.rollback()
            flash("This session is no longer available for reporting.", "error")
            return redirect('/live/studio')

        c.execute("""
            INSERT INTO live_reports (
                live_id,
                reporter_id,
                reporter_username,
                owner_username,
                reason,
                details,
                status,
                created_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, 'open', %s)
            ON CONFLICT (live_id, reporter_id) DO NOTHING
            RETURNING id
        """, (
            live_id,
            str(current_user.id),
            current_user.username,
            live["username"],
            reason,
            details,
            time.time()
        ))

        created = c.fetchone()
        conn.commit()

        if created:
            flash("Your report has been submitted for review.", "success")
        else:
            flash("You have already reported this session.", "info")

        return redirect('/live/studio')

    except Exception as e:
        if conn:
            conn.rollback()

        print("MiniTik Live report error:", type(e).__name__)
        flash("Unable to submit the report. Please try again.", "error")
        return redirect('/live/studio')

    finally:
        if conn:
            conn.close()

# ===== END MINITIK BATCH 6B LIVE SAFETY =====

'''

source = source.replace(
    db_marker,
    database_patch + db_marker,
    1
)

source = source.replace(
    route_marker,
    route_patch + route_marker,
    1
)

MAIN.write_text(source)

print("Batch 6B patch applied.")
print("Backup:", backup_dir)

