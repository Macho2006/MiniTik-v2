import re
import sys
from main import app, get_db

username = input("Enter your exact MiniTik username: ").strip()

if not username:
    raise SystemExit("Username cannot be empty.")

conn = get_db()
cur = conn.cursor()

cur.execute("""
    SELECT id, username, pro_mode
    FROM public.users
    WHERE username = %s
""", (username,))

user = cur.fetchone()

if not user:
    conn.close()
    raise SystemExit("STOP: That username was not found.")

user_id = str(user["id"])
original_mode = int(user["pro_mode"] or 0)

print("\nACCOUNT CHECK: PASS")
print("Username:", user["username"])
print("Original Pro Mode:", original_mode)

try:
    print("\n========== DATABASE QUERY TESTS ==========")

    cur.execute("""
        SELECT COUNT(*) AS video_count,
               COALESCE(SUM(likes), 0) AS total_likes
        FROM videos
        WHERE username = %s
    """, (username,))
    print("Video statistics:", dict(cur.fetchone()))

    cur.execute("""
        SELECT COALESCE(SUM(views), 0) AS eligible_views,
               COALESCE(SUM(earnings), 0) AS recorded_earnings
        FROM creator_earnings
        WHERE username = %s
    """, (username,))
    print("Earnings statistics:", dict(cur.fetchone()))

    cur.execute("""
        SELECT COUNT(*) AS follower_count
        FROM following
        WHERE following = %s
    """, (username,))
    print("Follower statistics:", dict(cur.fetchone()))

    cur.execute("""
        SELECT id, caption, likes
        FROM videos
        WHERE username = %s
        ORDER BY id DESC
        LIMIT 5
    """, (username,))
    print("Recent videos query: PASS")
    print("Database queries: PASS")

finally:
    conn.close()

print("\n========== FLASK ROUTE TESTS ==========")

app.config["TESTING"] = True

client = app.test_client()

with client.session_transaction() as session:
    session["_user_id"] = user_id
    session["_fresh"] = True

response = client.get("/pro")

print("GET /pro:", response.status_code)

if response.status_code != 200:
    print(response.get_data(as_text=True)[:2000])
    raise SystemExit("STOP: Pro Studio page failed to load.")

html = response.get_data(as_text=True)

if "Pro Creator Studio" not in html:
    raise SystemExit("STOP: Dashboard heading missing.")

match = re.search(
    r'name="csrf_token"\s+value="([^"]+)"',
    html
)

if not match:
    raise SystemExit("STOP: CSRF token was not found in dashboard.")

token = match.group(1)

print("Dashboard rendering: PASS")
print("CSRF token generation: PASS")

def read_mode():
    db = get_db()
    cursor = db.cursor()
    cursor.execute(
        "SELECT pro_mode FROM public.users WHERE id=%s",
        (user_id,)
    )
    result = cursor.fetchone()
    db.close()
    return int(result["pro_mode"] or 0)

try:
    print("\n========== PRO MODE TOGGLE TEST ==========")

    response = client.post(
        "/pro/toggle",
        data={"csrf_token": token, "pro_mode": "1"},
        follow_redirects=False
    )

    print("Enable response:", response.status_code)

    if response.status_code != 302 or read_mode() != 1:
        raise RuntimeError("Pro Mode enable test failed.")

    print("Enable Pro Mode: PASS")

    # Obtain a fresh token before the next POST.
    response = client.get("/pro")

    match = re.search(
        r'name="csrf_token"\s+value="([^"]+)"',
        response.get_data(as_text=True)
    )

    if not match:
        raise RuntimeError("Could not obtain a fresh CSRF token.")

    response = client.post(
        "/pro/toggle",
        data={"csrf_token": match.group(1), "pro_mode": "0"},
        follow_redirects=False
    )

    print("Disable response:", response.status_code)

    if response.status_code != 302 or read_mode() != 0:
        raise RuntimeError("Pro Mode disable test failed.")

    print("Disable Pro Mode: PASS")

finally:
    # Always restore the user's original preference.
    db = get_db()
    cursor = db.cursor()
    cursor.execute(
        "UPDATE public.users SET pro_mode=%s WHERE id=%s",
        (original_mode, user_id)
    )
    db.commit()
    db.close()

    print("Original Pro Mode setting restored:", original_mode)

print("\n========== FINAL RESULTS ==========")
print("PASS: Database queries")
print("PASS: Dashboard route")
print("PASS: Dashboard template")
print("PASS: CSRF token")
print("PASS: Enable Pro Mode")
print("PASS: Disable Pro Mode")
print("PASS: Original setting restored")
print("\nBATCH 5 TESTS COMPLETED.")
