from pathlib import Path
import time
import py_compile

p = Path("main.py")
s = p.read_text()

f = """
        AND NOT EXISTS (
            SELECT 1 FROM blocks b
            JOIN users bu ON bu.id=b.blocked_id
            WHERE b.blocker_id=%s AND bu.username=v.username
        )
        AND NOT EXISTS (
            SELECT 1 FROM blocks b
            JOIN users bu ON bu.id=b.blocker_id
            WHERE b.blocked_id=%s AND bu.username=v.username
        )
"""

def section(a, b):
    global s
    i = s.index(a)
    j = s.index(b, i)
    return i, j, s[i:j]

def replace_part(part, old, new, label):
    if part.count(old) != 1:
        raise SystemExit("STOP: " + label + " did not match exactly once.")
    return part.replace(old, new, 1)

# For You
a, b, x = section("@app.route('/foryou')", "@app.route('/following')")
x = replace_part(
    x,
    "FROM videos v JOIN users u ON v.username=u.username ORDER BY timestamp DESC",
    "FROM videos v JOIN users u ON v.username=u.username WHERE TRUE" + f +
    "        ORDER BY timestamp DESC",
    "For You SQL"
)
x = replace_part(
    x, '    """)',
    '    """, (str(current_user.id), str(current_user.id)))',
    "For You parameters"
)
s = s[:a] + x + s[b:]

# Following
a, b, x = section("@app.route('/following')", "@app.route('/trending')")
x = replace_part(
    x,
    "WHERE v.username IN (SELECT following FROM following WHERE follower=%s)\n        ORDER BY timestamp DESC",
    "WHERE v.username IN (SELECT following FROM following WHERE follower=%s)\n" + f +
    "        ORDER BY timestamp DESC",
    "Following SQL"
)
x = replace_part(
    x, '    """, (current_user.username,))',
    '    """, (current_user.username, str(current_user.id), str(current_user.id)))',
    "Following parameters"
)
s = s[:a] + x + s[b:]

# Trending
a, b, x = section("@app.route('/trending')", "@app.route('/api/")
x = replace_part(
    x,
    "FROM videos v JOIN users u ON v.username=u.username ORDER BY likes DESC LIMIT 20",
    "FROM videos v JOIN users u ON v.username=u.username WHERE TRUE" + f +
    "        ORDER BY likes DESC LIMIT 20",
    "Trending SQL"
)
x = replace_part(
    x, '    """)',
    '    """, (str(current_user.id) if current_user.is_authenticated else None, '
    'str(current_user.id) if current_user.is_authenticated else None))',
    "Trending parameters"
)
s = s[:a] + x + s[b:]

# API feed branches
api = s.index("@app.route('/api/feed')")
a = s.index("    if tab == 'following':", api)
b = s.index("    elif tab == 'trending':", a)
x = s[a:b]
x = replace_part(
    x,
    "AND v.id > %s",
    "AND v.id > %s" + f,
    "API Following SQL"
)
x = replace_part(
    x, "(current_user.username, last_id)",
    "(current_user.username, last_id, str(current_user.id), str(current_user.id))",
    "API Following parameters"
)
s = s[:a] + x + s[b:]

a = s.index("    elif tab == 'trending':", api)
b = s.index("    else: # foryou", a)
x = s[a:b]
x = replace_part(x, "WHERE v.id > %s", "WHERE v.id > %s" + f, "API Trending SQL")
x = replace_part(
    x, "(last_id,)",
    "(last_id, str(current_user.id), str(current_user.id))",
    "API Trending parameters"
)
s = s[:a] + x + s[b:]

a = s.index("    else: # foryou", api)
b = s.index("    videos = c.fetchall()", a)
x = s[a:b]
x = replace_part(x, "WHERE v.id > %s", "WHERE v.id > %s" + f, "API For You SQL")
x = replace_part(
    x, "(last_id,)",
    "(last_id, str(current_user.id), str(current_user.id))",
    "API For You parameters"
)
s = s[:a] + x + s[b:]

# Check complete file before writing
compile(s, "main.py", "exec")

backup = Path("main.py.before_feed_block_filter_" + str(int(time.time())))
backup.write_text(p.read_text())
p.write_text(s)
py_compile.compile("main.py", doraise=True)

print("SUCCESS: all four feed filters applied.")
print("Backup:", backup)
