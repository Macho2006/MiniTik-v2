from flask import Flask, render_template, request, redirect, session, url_for, flash, jsonify, make_response
import os
import time
import threading
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import psycopg2
from psycopg2.extras import RealDictCursor
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
import cloudinary, cloudinary.uploader
from datetime import datetime, timedelta # FIXED: added timedelta
from werkzeug.middleware.proxy_fix import ProxyFix
from functools import wraps
from flask_wtf.csrf import CSRFProtect, validate_csrf
from flask import abort, flash, redirect, url_for

# MINITIK_ENV_AUTOLOADER
from pathlib import Path as _Path

_minitik_env_file = _Path.home() / ".minitik_env"

if _minitik_env_file.is_file():
    for _line in _minitik_env_file.read_text().splitlines():
        _line = _line.strip()

        if not _line or _line.startswith("#") or "=" not in _line:
            continue

        _key, _, _value = _line.partition("=")
        _key = _key.strip()
        _value = _value.strip()

        if _key:
            os.environ.setdefault(_key, _value)

# END MINITIK_ENV_AUTOLOADER

def verified_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('login'))
        if not current_user.verified:  # if your column is "verified" change to current_user.verified
            flash('You must be verified to access monetization features', 'error')
            return redirect(url_for('profile', username=current_user.username))
        return f(*args, **kwargs)
    return decorated_function

app = Flask(__name__)

# Protect database initialization from simultaneous requests.
_db_init_lock = threading.Lock()

@app.template_filter("hashtag_links")
def hashtag_links(caption):
    import re
    from markupsafe import Markup, escape

    text = str(caption or "")
    pattern = re.compile(r"(?<![\w])#([\w]+)", re.UNICODE)

    parts = []
    last = 0

    for match in pattern.finditer(text):
        parts.append(str(escape(text[last:match.start()])))
        tag = match.group(1)
        url_tag = tag.lower()
        parts.append(
            f'<a href="/hashtag/{url_tag}" '
            f'style="color:#ff0050">#{escape(tag)}</a>'
        )
        last = match.end()

    parts.append(str(escape(text[last:])))
    return Markup("".join(parts))
csrf = CSRFProtect()  # Initialized later after existing forms receive tokens
app.config['SESSION_PERMANENT'] = True
SECRET_KEY = os.environ.get('SECRET_KEY')

if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY environment variable is required")

app.config['SECRET_KEY'] = SECRET_KEY

# CSRF preparation: generate tokens without enforcing them yet
app.config['WTF_CSRF_CHECK_DEFAULT'] = True
csrf.init_app(app)
app.config['PREFERRED_URL_SCHEME'] = 'https' # FIX 1: Force https urls on Render
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1) # FIX 2: Added x_prefix=1
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024

# ===== FINAL COOKIE FIX FOR RENDER V5 =====
is_prod = os.environ.get('RENDER') == 'true'

app.config['REMEMBER_COOKIE_DURATION'] = timedelta(days=30)
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_DOMAIN'] = None

if is_prod:
    app.config['REMEMBER_COOKIE_NAME'] = 'minitik_remember_v3' # BUMPED TO V3
    app.config['SESSION_COOKIE_NAME'] = 'minitik_session_v3' # BUMPED TO V3
    app.config['REMEMBER_COOKIE_SAMESITE'] = 'None'
    app.config['REMEMBER_COOKIE_SECURE'] = True
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    app.config['SESSION_COOKIE_SECURE'] = True
    app.config['SESSION_COOKIE_DOMAIN'] = None
else:
    app.config['REMEMBER_COOKIE_NAME'] = 'minitik_remember_v3' # BUMPED TO V3
    app.config['SESSION_COOKIE_NAME'] = 'minitik_session_v3' # BUMPED TO V3
    app.config['REMEMBER_COOKIE_SAMESITE'] = 'Lax'
    app.config['REMEMBER_COOKIE_SECURE'] = False
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    app.config['SESSION_COOKIE_SECURE'] = False
# ===== END FIX =====
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# ===== NEW: FIX API 302 REDIRECT TO 401 JSON =====
@login_manager.unauthorized_handler
def unauthorized():
    # If it's an API call, return JSON 401 instead of redirecting
    if request.path.startswith('/api/'):
        return jsonify({'error': 'Unauthorized', 'count': 0}), 401
    return redirect(url_for('login'))
# ===== END NEW =====

cloudinary.config(
  cloud_name = os.environ.get('CLOUD_NAME'),
  api_key = os.environ.get('CLOUD_API_KEY'),
  api_secret = os.environ.get('CLOUD_API_SECRET')
)

DATABASE_URL = os.environ.get('DATABASE_URL', '')
if DATABASE_URL and 'sslmode' not in DATABASE_URL:
    DATABASE_URL += '?sslmode=require'

ADMIN_USERNAME = "MachoDev"
ALLOWED_EXT = {'mp4', 'mov', 'avi', 'webm', 'jpg', 'jpeg', 'png', 'gif'}
FILTERS = ['None', 'Grayscale', 'Sepia', 'Blur', 'Bright']
from werkzeug.security import generate_password_hash

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXT


def _upload_minitik_chat_media(upload, folder):
    if not upload or not upload.filename:
        return None

    filename = secure_filename(upload.filename)
    if not filename or not allowed_file(filename):
        raise ValueError("Choose a supported photo or video file.")

    extension = filename.rsplit(".", 1)[1].lower()
    image_extensions = {"jpg", "jpeg", "png", "gif"}
    video_extensions = {"mp4", "mov", "avi", "webm"}

    if extension in image_extensions:
        media_type = "image"
    elif extension in video_extensions:
        media_type = "video"
    else:
        raise ValueError("Unsupported media format.")

    upload.stream.seek(0, 2)
    file_size = upload.stream.tell()
    upload.stream.seek(0)

    if file_size <= 0:
        raise ValueError("The selected file is empty.")

    if file_size > 20 * 1024 * 1024:
        raise ValueError("Media files must be 20 MB or smaller.")

    mimetype = (upload.mimetype or "").lower()
    if mimetype and mimetype != "application/octet-stream":
        if not mimetype.startswith(media_type + "/"):
            raise ValueError("File type does not match its extension.")

    result = cloudinary.uploader.upload(
        upload,
        folder=folder,
        resource_type=media_type,
        quality="auto",
        fetch_format="auto"
    )

    media_url = result.get("secure_url", "")
    if not media_url.startswith("https://res.cloudinary.com/"):
        raise ValueError("Media upload could not be verified.")

    return {
        "media_url": media_url,
        "media_type": media_type
    }


def clean_username(name): # NEW: stops " User" vs "User" bug
    return name.strip()
class User(UserMixin):
    def __init__(
        self,
        id,
        username,
        email=None,
        password=None,
        is_admin=False,
        profile_pic=None,
        verified=False,
        pro_mode=False
    ):
        self.id = id
        self.username = username
        self.email = email
        self.password = password
        self.is_admin = bool(is_admin)
        self.profile_pic = profile_pic
        self.verified = bool(verified)
        self.pro_mode = bool(pro_mode)


@login_manager.user_loader
def load_user(user_id):
    conn = None
    try:
        conn = get_db()
        c = conn.cursor()

        c.execute("""
            SELECT id, username, email, password_hash,
                   is_admin, profile_pic, verified, pro_mode
            FROM users
            WHERE id = %s
        """, (user_id,))

        user = c.fetchone()

        if user:
            return User(
                id=user['id'],
                username=user['username'],
                email=user['email'],
                password=user['password_hash'],
                is_admin=user['is_admin'],
                profile_pic=user['profile_pic'],
                verified=user['verified'],
                pro_mode=user['pro_mode']
            )

    except Exception as e:
        print("User loading error:", e)

    finally:
        if conn:
            conn.close()

    return None
@app.template_filter('datetimeformat')
def datetimeformat(value):
    try:
        return datetime.fromtimestamp(int(value)).strftime('%b %d, %I:%M %p')
    except:
        return value

def get_db():
    if not DATABASE_URL:
        raise Exception("DATABASE_URL not set")

    connect_options = {
        "cursor_factory": RealDictCursor
    }

    # Termux may use a fixed IP when local DNS resolution fails.
    # Render should resolve the Supabase hostname normally.
    if os.environ.get("RENDER", "").lower() != "true":
        local_hostaddr = os.environ.get(
            "MINITIK_DB_HOSTADDR",
            "18.202.64.2"
        )
        if local_hostaddr:
            connect_options["hostaddr"] = local_hostaddr

    conn = psycopg2.connect(
        DATABASE_URL,
        **connect_options
    )
    return conn


def save_video_hashtags(c, video_id, caption):
    """Extract hashtags from a video caption and link them to the video."""
    import re

    tags = set(re.findall(r"(?<![\w])#([\w]+)", caption or "", re.UNICODE))

    for tag in tags:
        tag = tag.lower()

        c.execute("""
            INSERT INTO hashtags (tag)
            VALUES (%s)
            ON CONFLICT (tag) DO NOTHING
        """, (tag,))

        c.execute("SELECT id FROM hashtags WHERE tag=%s", (tag,))
        hashtag = c.fetchone()

        if hashtag:
            c.execute("""
                INSERT INTO post_hashtags
                    (hashtag_id, content_type, content_id)
                VALUES (%s, 'video', %s)
                ON CONFLICT (hashtag_id, content_type, content_id)
                DO NOTHING
            """, (hashtag["id"], video_id))

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY DEFAULT gen_random_uuid()::text, username TEXT UNIQUE, display_name TEXT, password_hash TEXT, email TEXT UNIQUE, dob TEXT, region TEXT, bio TEXT DEFAULT '', profile_pic TEXT DEFAULT 'https://res.cloudinary.com/demo/image/upload/v131415/default_avatar.png', is_banned BOOLEAN DEFAULT FALSE, verified INTEGER DEFAULT 0, pro_mode INTEGER DEFAULT 0, followers INTEGER DEFAULT 0, total_likes INTEGER DEFAULT 0, is_admin BOOLEAN DEFAULT FALSE)''')
    c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS display_name TEXT")
    c.execute('''CREATE TABLE IF NOT EXISTS messages(id SERIAL PRIMARY KEY, sender TEXT, receiver TEXT, message TEXT, timestamp REAL, read INTEGER DEFAULT 0)''')

    c.execute("ALTER TABLE messages ADD COLUMN IF NOT EXISTS media_url TEXT DEFAULT ''")
    c.execute("ALTER TABLE messages ADD COLUMN IF NOT EXISTS media_type TEXT DEFAULT ''")
    
    # MiniTik Batch 10B: ensure video cover storage exists.
    c.execute('''CREATE TABLE IF NOT EXISTS videos(id SERIAL PRIMARY KEY, username TEXT, video TEXT, caption TEXT, likes INTEGER DEFAULT 0, timestamp REAL, type TEXT DEFAULT 'video', filter TEXT DEFAULT 'None', cover TEXT DEFAULT '')''')
    c.execute("ALTER TABLE videos ADD COLUMN IF NOT EXISTS cover TEXT DEFAULT ''")
    c.execute('''CREATE TABLE IF NOT EXISTS likes(video_id INTEGER, username TEXT, PRIMARY KEY(video_id, username))''')
    c.execute('''CREATE TABLE IF NOT EXISTS following(follower TEXT, following TEXT, PRIMARY KEY(follower, following))''')
    c.execute('''CREATE TABLE IF NOT EXISTS comments(id SERIAL PRIMARY KEY, video_id INTEGER, username TEXT, comment TEXT, timestamp REAL)''')

    c.execute("ALTER TABLE comments ADD COLUMN IF NOT EXISTS media_url TEXT DEFAULT ''")
    c.execute("ALTER TABLE comments ADD COLUMN IF NOT EXISTS media_type TEXT DEFAULT ''")
    c.execute('''CREATE TABLE IF NOT EXISTS notifications(id SERIAL PRIMARY KEY, username TEXT, actor TEXT, type TEXT, target_id INTEGER, message TEXT, is_read INTEGER DEFAULT 0, timestamp REAL)''')
    c.execute('''CREATE TABLE IF NOT EXISTS stories(id SERIAL PRIMARY KEY, username TEXT, video TEXT, timestamp REAL, type TEXT DEFAULT 'image')''')
    c.execute("ALTER TABLE stories ADD COLUMN IF NOT EXISTS type TEXT DEFAULT 'image'")
    c.execute('''CREATE TABLE IF NOT EXISTS pages(id SERIAL PRIMARY KEY, owner TEXT, page_name TEXT, followers INTEGER DEFAULT 0)''')
    c.execute('''CREATE TABLE IF NOT EXISTS support_tickets(id SERIAL PRIMARY KEY, username TEXT, issue TEXT, timestamp REAL, status TEXT DEFAULT 'Open')''')
    c.execute('''CREATE TABLE IF NOT EXISTS friends(user1 TEXT, user2 TEXT, PRIMARY KEY(user1, user2))''')

    # ===== NEW: CREATOR FUND TABLES =====
    c.execute('''CREATE TABLE IF NOT EXISTS creator_earnings(
        id SERIAL PRIMARY KEY,
        username TEXT,
        video_id INTEGER,
        views INTEGER DEFAULT 0,
        rpm REAL DEFAULT 0.02,
        earnings REAL DEFAULT 0,
        month TEXT,
        timestamp REAL,
        UNIQUE(username, video_id, month)
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS video_views(
        id SERIAL PRIMARY KEY,
        video_id INTEGER,
        viewer_ip TEXT,
        timestamp REAL
    )''')
    # ===== END NEW =====
        # ===== MONETIZATION TABLES =====
    c.execute('''CREATE TABLE IF NOT EXISTS coins(
        id SERIAL PRIMARY KEY,
        username TEXT UNIQUE,
        balance INTEGER DEFAULT 0
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS transactions(
        id SERIAL PRIMARY KEY,
        username TEXT,
        type TEXT, -- 'buy_coins', 'gift_sent', 'withdraw'
        amount REAL,
        currency TEXT, -- 'NGN', 'USD', 'USDT'
        gateway TEXT, -- 'demo', 'paystack', 'stripe'
        reference TEXT,
        status TEXT DEFAULT 'pending',
        timestamp REAL
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS withdrawals(
        id SERIAL PRIMARY KEY,
        username TEXT,
        amount_usd REAL,
        method TEXT, -- 'bank', 'usdt'
        bank_details TEXT,
        usdt_wallet TEXT,
        status TEXT DEFAULT 'pending',
        timestamp REAL
    )''')
    # ===== END MONETIZATION =====

    # MiniTik built-in sound library
    c.execute('''CREATE TABLE IF NOT EXISTS sound_library(
        id SERIAL PRIMARY KEY,
        title TEXT NOT NULL,
        artist TEXT DEFAULT '',
        category TEXT NOT NULL,
        audio_url TEXT NOT NULL,
        cover_url TEXT DEFAULT '',
        duration REAL DEFAULT 0,
        is_active BOOLEAN DEFAULT TRUE,
        added_by TEXT DEFAULT '',
        created_at REAL
    )''')


    # ===== MINITIK BATCH 9A COMMENT INTERACTIONS =====
    c.execute("""
        CREATE TABLE IF NOT EXISTS comment_likes (
            comment_id INTEGER NOT NULL
                REFERENCES comments(id) ON DELETE CASCADE,
            user_id TEXT NOT NULL
                REFERENCES users(id) ON DELETE CASCADE,
            created_at REAL NOT NULL,
            PRIMARY KEY (comment_id, user_id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS comment_replies (
            id SERIAL PRIMARY KEY,
            comment_id INTEGER NOT NULL
                REFERENCES comments(id) ON DELETE CASCADE,
            user_id TEXT NOT NULL
                REFERENCES users(id) ON DELETE CASCADE,
            username TEXT NOT NULL,
            reply VARCHAR(500) NOT NULL,
            timestamp REAL NOT NULL
        )
    """)

    c.execute("""
        CREATE INDEX IF NOT EXISTS idx_comment_likes_comment
        ON comment_likes(comment_id)
    """)

    c.execute("""
        CREATE INDEX IF NOT EXISTS idx_comment_replies_comment
        ON comment_replies(comment_id, timestamp ASC)
    """)
    # ===== END BATCH 9A COMMENT INTERACTIONS =====

    # ===== MINITIK BATCH 9C PINNED COMMENTS =====
    c.execute("""
        CREATE TABLE IF NOT EXISTS pinned_comments (
            video_id INTEGER PRIMARY KEY
                REFERENCES videos(id) ON DELETE CASCADE,
            comment_id INTEGER NOT NULL UNIQUE
                REFERENCES comments(id) ON DELETE CASCADE,
            pinned_by TEXT NOT NULL,
            pinned_at REAL NOT NULL
        )
    """)

    c.execute("""
        CREATE INDEX IF NOT EXISTS idx_pinned_comments_comment
        ON pinned_comments(comment_id)
    """)
    # ===== END MINITIK BATCH 9C PINNED COMMENTS =====

    # Performance indexes for frequently used app actions
    c.execute("CREATE INDEX IF NOT EXISTS idx_comments_video_id ON comments(video_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_notifications_unread ON notifications(username, is_read)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_following_following ON following(following)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_videos_timestamp ON videos(timestamp DESC)")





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

    conn.commit()
    conn.close()

    # Apply additional MiniTik feature tables after base tables exist.
    migration_file = _Path(__file__).with_name("nova_tables.sql")
    if not migration_file.is_file():
        raise FileNotFoundError(
            f"Required database migration is missing: {migration_file}"
        )

    migration_sql = migration_file.read_text(encoding="utf-8")
    migration_conn = get_db()

    try:
        migration_cursor = migration_conn.cursor()
        migration_cursor.execute(migration_sql)
        migration_conn.commit()
        migration_cursor.close()
    except Exception:
        migration_conn.rollback()
        raise
    finally:
        migration_conn.close()

def delete_old_stories():
    conn = get_db(); c = conn.cursor()
    twenty_four_hours_ago = time.time() - (24 * 60 * 60)
    c.execute("DELETE FROM stories WHERE timestamp < %s", (twenty_four_hours_ago,))
    conn.commit(); conn.close()

@app.before_request
def startup():
    if getattr(app, 'db_initialized', False):
        return

    with _db_init_lock:
        # Check again after acquiring the lock.
        if getattr(app, 'db_initialized', False):
            return

        init_db()
        delete_old_stories()
        app.db_initialized = True

def create_notification(username, actor, type, target_id, message):
    if username == actor: return
    conn = get_db(); c = conn.cursor()
    c.execute("INSERT INTO notifications (username, actor, type, target_id, message, timestamp) VALUES (%s,%s,%s,%s,%s,%s)",
              (username, actor, type, target_id, message, time.time()))
    conn.commit(); conn.close()


def users_block_each_other(c, username_a, username_b):
    c.execute("""
        SELECT EXISTS (
            SELECT 1
            FROM blocks b
            JOIN users blocker ON blocker.id = b.blocker_id
            JOIN users blocked ON blocked.id = b.blocked_id
            WHERE
                (blocker.username=%s AND blocked.username=%s)
                OR
                (blocker.username=%s AND blocked.username=%s)
        ) AS blocked
    """, (username_a, username_b, username_b, username_a))
    return c.fetchone()['blocked']


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = clean_username(request.form['username'])
        email = request.form['email'].strip().lower()
        password = request.form['password']
        dob = request.form['dob']
        region = request.form['region']

        if not username or not password or not email:
            flash('Please complete all required fields.')
            return redirect('/signup')

        conn = None
        try:
            conn = get_db()
            c = conn.cursor()
            c.execute(
                """INSERT INTO users
                (username, password_hash, email, dob, region)
                VALUES (%s, %s, %s, %s, %s)""",
                (username, generate_password_hash(password),
                 email, dob, region)
            )
            conn.commit()
            flash('Account created! Please login.', 'success')
            return redirect('/login')

        except Exception as e:
            if conn:
                conn.rollback()
            print("Signup error:", e)
            flash('Registration failed. Please check your details.')

        finally:
            if conn:
                conn.close()

    return render_template('signup.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = clean_username(request.form['username'])
        conn = None

        try:
            conn = get_db()
            c = conn.cursor()

            c.execute(
                "SELECT * FROM users WHERE username=%s",
                (username,)
            )
            user = c.fetchone()

            if user and check_password_hash(
                user['password_hash'],
                request.form['password']
            ):
                if user['is_banned']:
                    flash('You are banned')
                    return redirect('/login')

                user_obj = User(
                    id=user['id'],
                    username=user['username'],
                    email=user['email'],
                    password=user['password_hash'],
                    is_admin=user['is_admin'],
                    profile_pic=user['profile_pic'],
                    verified=user['verified'],
                    pro_mode=user['pro_mode']
                )

                login_user(
                    user_obj,
                    remember=True,
                    duration=timedelta(days=30)
                )

                flash(f'Welcome back {user["username"]}!')
                return redirect('/')

            flash('Invalid login')

        except Exception as e:
            print("Login error:", e)
            flash('Login temporarily unavailable')

        finally:
            if conn:
                conn.close()

    return render_template('login.html')
# ===== END FIXED LOGIN =====

@app.route('/logout', methods=['POST'])
@login_required
def logout():
    logout_user()
    return redirect('/login')

# ===== NEW: DEBUG ROUTE =====
@app.route('/whoami')
@login_required
def whoami():
    return f"Logged in as: {current_user.username} | ID: {current_user.id} | Session: {session.get('user_id')}"
# ===== END DEBUG ROUTE =====

@app.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    if request.method == 'POST':
        action = request.form.get('action')
        conn = get_db(); c = conn.cursor()

        # FORM 1: UPLOAD PFP
        if action == 'upload_pfp':
            file = request.files.get('profile_pic')
            if file and allowed_file(file.filename):
                upload_result = cloudinary.uploader.upload(file, folder="minitik_pfps")
                pic_url = upload_result['secure_url']
                c.execute("UPDATE users SET profile_pic=%s WHERE username=%s", (pic_url, current_user.username))
                conn.commit(); conn.close()
                flash('Profile picture updated!')
                return redirect('/settings')
            else:
                flash('Invalid file type')

        # FORM 2: UPDATE USERNAME + BIO - NEW
        elif action == 'update_info':
            new_username = clean_username(request.form.get('username'))
            new_bio = request.form.get('bio', '')

            # Check if username is taken
            c.execute("SELECT 1 FROM users WHERE username=%s AND username!=%s", (new_username, current_user.username))
            if c.fetchone():
                flash('Username already taken')
            else:
                c.execute("UPDATE users SET username=%s, bio=%s WHERE username=%s", (new_username, new_bio, current_user.username))
                conn.commit()
                flash('Profile updated!')
                # Need to logout and login again for username change to reflect
                logout_user()
                return redirect('/login')

        conn.close()
        return redirect('/settings')

    # Add bio to current_user so template can use it
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT bio FROM users WHERE username=%s", (current_user.username,))
    user_data = c.fetchone()
    conn.close()
    current_user.bio = user_data['bio'] if user_data else ''

    return render_template('settings.html')
@app.route('/')
@app.route('/foryou')
@login_required
def index():
    conn = get_db(); c = conn.cursor()
    c.execute("""
        SELECT v.*, u.profile_pic, u.verified,
        (SELECT COUNT(*) FROM comments WHERE video_id=v.id) as comment_count
        FROM videos v JOIN users u ON v.username=u.username WHERE TRUE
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
        ORDER BY timestamp DESC
    """, (str(current_user.id), str(current_user.id)))
    videos = c.fetchall()

    # NEW: GET VIDEOS YOU ALREADY LIKED
    c.execute("SELECT video_id FROM likes WHERE username=%s", (current_user.username,))
    liked_video_ids = [r['video_id'] for r in c.fetchall()]

    c.execute(
        "SELECT content_id FROM saved_posts WHERE user_id=%s AND content_type='video'",
        (str(current_user.id),)
    )
    saved_video_ids = [r['content_id'] for r in c.fetchall()]

    twenty_four_hours_ago = time.time() - (24 * 60 * 60)
    c.execute("SELECT DISTINCT ON (s.username) s.*, u.profile_pic FROM stories s JOIN users u ON s.username=u.username WHERE s.timestamp > %s ORDER BY s.username, s.timestamp DESC", (twenty_four_hours_ago,))
    stories = c.fetchall()
    c.execute("SELECT following FROM following WHERE follower=%s", (current_user.username,))
    following = [r['following'] for r in c.fetchall()]
    conn.close()
    return render_template('index.html', videos=videos, stories=stories, following=following, liked_video_ids=liked_video_ids, saved_video_ids=saved_video_ids, tab='foryou')

@app.route('/hashtag/<tag>')
@login_required
def hashtag_page(tag):
    import re

    tag = tag.lower()

    if not re.fullmatch(r"[a-z0-9_]+", tag):
        return "Invalid hashtag", 400

    conn = get_db()
    c = conn.cursor()

    c.execute("""
        SELECT v.*, u.profile_pic, u.verified,
        (SELECT COUNT(*) FROM comments WHERE video_id=v.id) AS comment_count
        FROM videos v
        JOIN post_hashtags ph
            ON ph.content_id=v.id AND ph.content_type='video'
        JOIN hashtags h ON h.id=ph.hashtag_id
        JOIN users u ON u.username=v.username
        WHERE h.tag=%s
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
        ORDER BY v.timestamp DESC
    """, (tag, str(current_user.id), str(current_user.id)))

    videos = c.fetchall()

    c.execute(
        "SELECT video_id FROM likes WHERE username=%s",
        (current_user.username,)
    )
    liked_video_ids = [r['video_id'] for r in c.fetchall()]

    c.execute("""
        SELECT content_id FROM saved_posts
        WHERE user_id=%s AND content_type='video'
    """, (str(current_user.id),))
    saved_video_ids = [r['content_id'] for r in c.fetchall()]

    c.execute(
        "SELECT following FROM following WHERE follower=%s",
        (current_user.username,)
    )
    following = [r['following'] for r in c.fetchall()]

    conn.close()

    return render_template(
        'index.html',
        videos=videos,
        following=following,
        liked_video_ids=liked_video_ids,
        saved_video_ids=saved_video_ids,
        tab='hashtag',
        hashtag=tag
    )


@app.route('/following')
@login_required
def following_feed(): # Renamed to avoid conflict with /following users list
    conn = get_db(); c = conn.cursor()
    c.execute("""
        SELECT v.*, u.profile_pic, u.verified,
        (SELECT COUNT(*) FROM comments WHERE video_id=v.id) as comment_count
        FROM videos v JOIN users u ON v.username=u.username
        WHERE v.username IN (SELECT following FROM following WHERE follower=%s)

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
        ORDER BY timestamp DESC
    """, (current_user.username, str(current_user.id), str(current_user.id)))
    videos = c.fetchall()
    # NEW: GET VIDEOS YOU ALREADY LIKED
    c.execute("SELECT video_id FROM likes WHERE username=%s", (current_user.username,))
    liked_video_ids = [r['video_id'] for r in c.fetchall()]

    c.execute(
        "SELECT content_id FROM saved_posts WHERE user_id=%s AND content_type='video'",
        (str(current_user.id),)
    )
    saved_video_ids = [r['content_id'] for r in c.fetchall()]
    # NEW: GET FOLLOWING LIST FOR BUTTON STATE
    c.execute("SELECT following FROM following WHERE follower=%s", (current_user.username,))
    following = [r['following'] for r in c.fetchall()]
    conn.close()
    return render_template('index.html', videos=videos, following=following, liked_video_ids=liked_video_ids, saved_video_ids=saved_video_ids, tab='following')


@app.route('/trending')
def trending():
    sort = (request.args.get('sort') or 'popular').strip().lower()

    # Only these predefined SQL order clauses are permitted.
    sort_options = {
        'popular': 'v.likes DESC, v.timestamp DESC',
        'recent': 'v.timestamp DESC NULLS LAST, v.id DESC',
        'discussed': 'comment_count DESC, v.likes DESC, v.timestamp DESC'
    }

    if sort not in sort_options:
        sort = 'popular'

    current_id = (
        str(current_user.id)
        if current_user.is_authenticated else None
    )

    current_username = (
        current_user.username
        if current_user.is_authenticated else ''
    )

    conn = None

    try:
        conn = get_db()
        c = conn.cursor()

        # Trending videos retain the existing two-way block protection.
        c.execute("""
            SELECT
                v.*,
                u.profile_pic,
                u.verified,
                (
                    SELECT COUNT(*)
                    FROM comments
                    WHERE video_id = v.id
                ) AS comment_count
            FROM videos v
            JOIN users u ON u.username = v.username
            WHERE NOT EXISTS (
                SELECT 1
                FROM blocks b
                JOIN users bu ON bu.id = b.blocked_id
                WHERE b.blocker_id = %s
                  AND bu.username = v.username
            )
            AND NOT EXISTS (
                SELECT 1
                FROM blocks b
                JOIN users bu ON bu.id = b.blocker_id
                WHERE b.blocked_id = %s
                  AND bu.username = v.username
            )
            ORDER BY
        """ + sort_options[sort] + """
            LIMIT 20
        """, (current_id, current_id))

        videos = c.fetchall()

        # Popular hashtags, excluding content from blocked accounts.
        c.execute("""
            SELECT
                h.tag,
                COUNT(DISTINCT v.id) AS video_count
            FROM hashtags h
            JOIN post_hashtags ph
                ON ph.hashtag_id = h.id
            JOIN videos v
                ON v.id = ph.content_id
            JOIN users u
                ON u.username = v.username
            WHERE ph.content_type = 'video'
            AND NOT EXISTS (
                SELECT 1
                FROM blocks b
                JOIN users bu ON bu.id = b.blocked_id
                WHERE b.blocker_id = %s
                  AND bu.username = v.username
            )
            AND NOT EXISTS (
                SELECT 1
                FROM blocks b
                JOIN users bu ON bu.id = b.blocker_id
                WHERE b.blocked_id = %s
                  AND bu.username = v.username
            )
            GROUP BY h.tag
            ORDER BY video_count DESC, h.tag ASC
            LIMIT 8
        """, (current_id, current_id))

        popular_tags = c.fetchall()

        # Suggested creators exclude the current account and
        # accounts blocked in either direction.
        c.execute("""
            SELECT
                u.username,
                u.profile_pic,
                u.verified,
                u.bio,
                u.followers
            FROM users u
            WHERE u.username <> %s
            AND NOT EXISTS (
                SELECT 1
                FROM blocks b
                JOIN users bu ON bu.id = b.blocked_id
                WHERE b.blocker_id = %s
                  AND bu.username = u.username
            )
            AND NOT EXISTS (
                SELECT 1
                FROM blocks b
                JOIN users bu ON bu.id = b.blocker_id
                WHERE b.blocked_id = %s
                  AND bu.username = u.username
            )
            ORDER BY u.verified DESC, u.followers DESC, u.username ASC
            LIMIT 8
        """, (current_username, current_id, current_id))

        suggested_creators = c.fetchall()

        liked_video_ids = []
        following = []
        saved_video_ids = []

        if current_user.is_authenticated:
            c.execute(
                "SELECT video_id FROM likes WHERE username=%s",
                (current_username,)
            )
            liked_video_ids = [
                r['video_id'] for r in c.fetchall()
            ]

            c.execute(
                "SELECT following FROM following WHERE follower=%s",
                (current_username,)
            )
            following = [
                r['following'] for r in c.fetchall()
            ]

            c.execute("""
                SELECT content_id
                FROM saved_posts
                WHERE user_id=%s AND content_type='video'
            """, (current_id,))
            saved_video_ids = [
                r['content_id'] for r in c.fetchall()
            ]

        return render_template(
            'index.html',
            videos=videos,
            following=following,
            liked_video_ids=liked_video_ids,
            saved_video_ids=saved_video_ids,
            popular_tags=popular_tags,
            suggested_creators=suggested_creators,
            trending_sort=sort,
            tab='trending'
        )

    finally:
        if conn:
            conn.close()


@app.route('/saved')
@login_required
def saved_posts_page():
    conn = get_db()
    c = conn.cursor()

    c.execute("""
        SELECT v.*, u.profile_pic, u.verified,
               sp.created_at AS saved_at,
               (SELECT COUNT(*) FROM comments WHERE video_id=v.id) AS comment_count
        FROM saved_posts sp
        JOIN videos v ON v.id=sp.content_id
        JOIN users u ON v.username=u.username
        WHERE sp.user_id=%s AND sp.content_type='video'
        ORDER BY sp.created_at DESC
    """, (str(current_user.id),))

    videos = c.fetchall()
    conn.close()

    return render_template('saved.html', videos=videos, tab='saved')

# ===== PROFILE ROUTES - FIXED FOR DASHBOARD =====
# FIX 1: /profile redirects to logged in user's profile
@app.route('/profile')
@login_required
def my_profile_redirect():
    return redirect(url_for('profile', username=current_user.username))

# FIX 2: /profile/ with slash also redirects
@app.route('/profile/')
@login_required
def my_profile_redirect_slash():
    return redirect(url_for('profile', username=current_user.username))

# THIS IS THE ONLY /profile/<username> ROUTE NOW - PUBLIC
@app.route('/profile/<username>')
def profile(username): # REMOVED @login_required SO OTHERS CAN VIEW
    # CLEAN URL: remove %20 %2C commas and spaces
    username = username.replace('%20', ' ').replace('%2C', '').replace(',', '').strip()
    
    conn = get_db(); c = conn.cursor()
    
    # Get user
    c.execute("SELECT * FROM users WHERE username=%s", (username,))
    user = c.fetchone()
    if not user:
        conn.close()
        return "User not found", 404

    # Get videos
    c.execute("SELECT * FROM videos WHERE username=%s ORDER BY id DESC", (username,))
    videos = c.fetchall()
    
    # Calculate total likes from all videos
    total_likes = sum([v['likes'] for v in videos]) if videos else 0
    user['total_likes'] = total_likes
    
    # Get following count
    c.execute("SELECT COUNT(*) as count FROM following WHERE follower=%s", (username,))
    following_count = c.fetchone()['count']
    
    # Get followers count - real count from DB
    c.execute("SELECT COUNT(*) as count FROM following WHERE following=%s", (username,))
    followers_count = c.fetchone()['count']
    user['followers'] = followers_count
    
    # Check if current user is logged in and following this profile
    current_username = current_user.username if current_user.is_authenticated else None
    is_following = False
    if current_username:
        c.execute("SELECT 1 FROM following WHERE follower=%s AND following=%s", (current_username, username))
        is_following = c.fetchone() is not None

    story_cutoff = time.time() - (24 * 60 * 60)
    viewer_id = str(current_user.id) if current_user.is_authenticated else None

    c.execute("""
        SELECT s.id,
               EXISTS (
                   SELECT 1
                   FROM story_views sv
                   WHERE sv.story_id = s.id
                   AND sv.viewer_id = %s
               ) AS viewed
        FROM stories s
        WHERE s.username = %s
        AND s.timestamp > %s
        ORDER BY s.timestamp DESC
    """, (viewer_id, username, story_cutoff))

    active_stories = c.fetchall()
    has_active_stories = bool(active_stories)
    latest_story_id = active_stories[0]['id'] if active_stories else None
    has_unviewed_stories = any(
        not bool(story['viewed']) for story in active_stories
    )

    # Check whether the current user has blocked this profile
    is_blocked_by_me = False
    if current_username and current_username != username:
        c.execute(
            "SELECT 1 FROM blocks WHERE blocker_id=%s AND blocked_id=%s",
            (str(current_user.id), str(user['id']))
        )
        is_blocked_by_me = c.fetchone() is not None
    
    conn.close()
    return render_template('profile.html', 
        user=user, 
        videos=videos, 
        is_following=is_following, 
        is_blocked_by_me=is_blocked_by_me,
        following_count=following_count, 
        current_user=current_username,
        has_active_stories=has_active_stories,
        latest_story_id=latest_story_id,
        has_unviewed_stories=has_unviewed_stories,
        # MINITIK PROFILE ADMIN BUTTON
        is_admin=bool(
            current_user.is_authenticated
            and current_user.is_admin
        )
    )
# ===== END PROFILE ROUTES =====

@app.route('/block/<username>', methods=['POST'])
@login_required
def toggle_block(username):
    if username == current_user.username:
        return redirect(f'/profile/{username}')

    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT id FROM users WHERE username=%s", (username,))
    target = c.fetchone()

    if not target:
        conn.close()
        return "User not found", 404

    blocker_id = str(current_user.id)
    blocked_id = str(target['id'])

    c.execute(
        "SELECT 1 FROM blocks WHERE blocker_id=%s AND blocked_id=%s",
        (blocker_id, blocked_id)
    )

    if c.fetchone():
        c.execute(
            "DELETE FROM blocks WHERE blocker_id=%s AND blocked_id=%s",
            (blocker_id, blocked_id)
        )
    else:
        c.execute(
            """INSERT INTO blocks (blocker_id, blocked_id)
               VALUES (%s, %s)
               ON CONFLICT (blocker_id, blocked_id) DO NOTHING""",
            (blocker_id, blocked_id)
        )

        c.execute(
            """DELETE FROM following
               WHERE (follower=%s AND following=%s)
                  OR (follower=%s AND following=%s)""",
            (current_user.username, username,
             username, current_user.username)
        )

        c.execute(
            """UPDATE users
               SET followers = (
                   SELECT COUNT(*) FROM following
                   WHERE following = users.username
               )
               WHERE username IN (%s, %s)""",
            (current_user.username, username)
        )

    conn.commit()
    conn.close()
    return redirect(f'/profile/{username}')


@app.route('/follow/<username>', methods=['POST'])
@login_required
def follow(username):
    conn = get_db(); c = conn.cursor()
    if users_block_each_other(c, current_user.username, username):
        conn.close()
        return "Following unavailable because one of these users has blocked the other.", 403
    c.execute("SELECT 1 FROM following WHERE follower=%s AND following=%s", (current_user.username, username)); exists = c.fetchone()
    if exists:
        c.execute("DELETE FROM following WHERE follower=%s AND following=%s", (current_user.username, username))
        c.execute("UPDATE users SET followers = followers - 1 WHERE username=%s", (username,))
    else:
        c.execute("INSERT INTO following VALUES (%s,%s)", (current_user.username, username))
        c.execute("UPDATE users SET followers = followers + 1 WHERE username=%s", (username,))
        create_notification(username, current_user.username, 'follow', 0, f'{current_user.username} started following you')
    conn.commit(); conn.close(); return redirect(f'/profile/{username}')

# ===== NEW: AJAX FOLLOW ROUTE FOR BUTTON ON POSTS =====
@app.route('/follow_ajax/<username>', methods=['POST'])
@login_required
def follow_ajax(username):
    conn = get_db(); c = conn.cursor()
    if users_block_each_other(c, current_user.username, username):
        conn.close()
        return jsonify({'status': 'blocked'}), 403
    c.execute("SELECT 1 FROM following WHERE follower=%s AND following=%s", (current_user.username, username)); exists = c.fetchone()
    if exists:
        c.execute("DELETE FROM following WHERE follower=%s AND following=%s", (current_user.username, username))
        c.execute("UPDATE users SET followers = followers - 1 WHERE username=%s", (username,))
        status = 'unfollowed'
    else:
        c.execute("INSERT INTO following VALUES (%s,%s)", (current_user.username, username))
        c.execute("UPDATE users SET followers = followers + 1 WHERE username=%s", (username,))
        create_notification(username, current_user.username, 'follow', 0, f'{current_user.username} started following you')
        status = 'followed'
    conn.commit(); conn.close();
    return jsonify({'status': status})
# ===== END NEW =====

# ===== MINITIK ASYNC POST UPLOAD =====
@app.route('/upload/progress')
@login_required
def upload_progress():
    return render_template('upload_progress.html')


@app.route('/api/upload_post_async', methods=['POST'])
@login_required
def upload_post_async():
    try:
        validate_csrf(
            request.headers.get('X-CSRFToken')
            or request.form.get('csrf_token', '')
        )
    except Exception:
        return jsonify({
            'success': False,
            'error': 'Security token expired. Please try uploading again.'
        }), 400

    upload_file = request.files.get('video')
    caption = request.form.get('caption', '')
    filter_choice = request.form.get('filter', 'None')

    if not upload_file or not upload_file.filename:
        return jsonify({
            'success': False,
            'error': 'Select a photo or video first.'
        }), 400

    if not allowed_file(upload_file.filename):
        return jsonify({
            'success': False,
            'error': 'Unsupported photo or video format.'
        }), 400

    safe_filename = secure_filename(upload_file.filename)
    extension = safe_filename.rsplit('.', 1)[-1].lower()
    video_extensions = {'mp4', 'mov', 'avi', 'webm'}
    resource_type = 'video' if extension in video_extensions else 'image'

    cover_file = request.files.get('cover')

    if cover_file and cover_file.filename:
        if resource_type != 'video' or cover_file.mimetype != 'image/jpeg':
            return jsonify({
                'success': False,
                'error': 'The video cover must be a JPEG image.'
            }), 400

    conn = None

    try:
        if resource_type == 'video':
            upload_result = cloudinary.uploader.upload_large(
                upload_file.stream,
                resource_type='video',
                folder='minitik_videos',
                quality='auto',
                fetch_format='auto',
                chunk_size=6 * 1024 * 1024
            )
        else:
            upload_result = cloudinary.uploader.upload(
                upload_file,
                resource_type='image',
                folder='minitik_videos',
                quality='auto',
                fetch_format='auto'
            )

        file_url = upload_result.get('secure_url')

        if not file_url:
            raise RuntimeError("Media storage did not return a file URL.")

        cover_url = None

        if cover_file and cover_file.filename:
            cover_result = cloudinary.uploader.upload(
                cover_file,
                resource_type='image',
                folder='minitik_covers'
            )

            cover_url = cover_result.get('secure_url')

            if not cover_url:
                raise RuntimeError("Cover storage did not return a file URL.")

        conn = get_db()
        c = conn.cursor()

        c.execute(
            """INSERT INTO videos
               (username, video, caption, timestamp, filter, type, cover)
               VALUES (%s, %s, %s, %s, %s, %s, %s)
               RETURNING id""",
            (
                current_user.username,
                file_url,
                caption,
                time.time(),
                filter_choice,
                resource_type,
                cover_url
            )
        )

        video_row = c.fetchone()
        save_video_hashtags(c, video_row['id'], caption)
        conn.commit()

        return jsonify({
            'success': True,
            'message': 'Your post has been published.',
            'post_id': str(video_row['id'])
        }), 200

    except Exception as e:
        if conn:
            try:
                conn.rollback()
            except Exception:
                pass

        print(
            f"MINITIK ASYNC POST UPLOAD ERROR: {type(e).__name__}: {e}",
            flush=True
        )

        return jsonify({
            'success': False,
            'error': 'Upload could not be completed. Please try again.'
        }), 500

    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass
# ===== END MINITIK ASYNC POST UPLOAD =====

# ===== MINITIK PWA ROOT SERVICE WORKER =====
@app.route('/.well-known/assetlinks.json', methods=['GET'])
def android_assetlinks():
    response = jsonify([
        {
            "relation": ["delegate_permission/common.handle_all_urls"],
            "target": {
                "namespace": "android_app",
                "package_name": "com.minitik.app",
                "sha256_cert_fingerprints": [
                    "76:11:58:03:8E:12:7B:F8:26:C6:AD:03:BD:F2:47:A7:24:FE:03:CD:64:02:AA:C9:DB:92:C1:C9:14:C5:5D:13"
                ]
            }
        }
    ])
    response.headers["Cache-Control"] = "public, max-age=300"
    return response


@app.route('/sw.js', methods=['GET'])
def minitik_service_worker():
    response = app.send_static_file('sw.js')
    response.headers['Service-Worker-Allowed'] = '/'
    response.headers['Cache-Control'] = 'no-cache'
    return response
# ===== END MINITIK PWA ROOT SERVICE WORKER =====

# ===== MINITIK PWA OFFLINE PAGE =====
@app.route('/offline', methods=['GET'])
def minitik_offline():
    return render_template('offline.html')
# ===== END MINITIK PWA OFFLINE PAGE =====

# ===== MINITIK LITE CREATE STUDIO =====
@app.route('/upload/lite', methods=['GET'])
@login_required
def upload_lite():
    return render_template('upload_lite.html')
# ===== END MINITIK LITE CREATE STUDIO =====

# ===== FIXED UPLOAD ROUTE =====
@app.route('/upload', methods=['GET', 'POST'])
@login_required
def upload():
    if request.method == 'POST':
        file = request.files.get('video')
        caption = request.form.get('caption', '')
        filter_choice = request.form.get('filter', 'None')

        if not file or not allowed_file(file.filename):
            flash('Invalid file type')
            return render_template('upload.html', filters=FILTERS)

        try:
            ext = file.filename.rsplit('.', 1)[1].lower()
            resource_type = "video" if ext in ['mp4', 'mov', 'avi', 'webm'] else "image"

            upload_result = cloudinary.uploader.upload(
                file,
                resource_type=resource_type,
                folder="minitik_videos",
                quality="auto", # auto compress for speed
                fetch_format="auto" # webp/mp4
            )
            file_url = upload_result['secure_url']

            cover_file = request.files.get('cover')
            cover_url = None

            if resource_type == "video" and cover_file and cover_file.filename:
                if cover_file.mimetype != "image/jpeg":
                    raise ValueError("Video cover must be a JPEG image.")

                cover_result = cloudinary.uploader.upload(
                    cover_file,
                    resource_type="image",
                    folder="minitik_covers"
                )
                cover_url = cover_result['secure_url']

            conn = get_db(); c = conn.cursor()
            c.execute("INSERT INTO videos (username, video, caption, timestamp, filter, type, cover) VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                      (current_user.username, file_url, caption, time.time(), filter_choice, resource_type, cover_url))
            video_row = c.fetchone()
            save_video_hashtags(c, video_row["id"], caption)
            conn.commit(); conn.close()
            flash('Posted!')
            return redirect('/')
        except Exception as e:
            print(f"MINITIK UPLOAD ERROR: {type(e).__name__}: {e}", flush=True)
            flash(f'Upload failed: {str(e)}')

    return render_template('upload.html', filters=FILTERS)
# ===== END FIXED UPLOAD =====

# ===== MINITIK STORY STUDIO =====
@app.route('/story/studio')
@login_required
def story_studio():
    return render_template('story_studio.html')
# ===== END MINITIK STORY STUDIO =====

@app.route('/story/studio/publish', methods=['POST'])
@login_required
def story_studio_publish():
    try:
        validate_csrf(request.headers.get('X-CSRFToken', ''))
    except Exception:
        return jsonify({
            'success': False,
            'error': 'Security token invalid. Refresh and try again.'
        }), 400

    file = request.files.get('story')

    if not file or not file.filename:
        return jsonify({
            'success': False,
            'error': 'Select a photo or video first.'
        }), 400

    if not allowed_file(file.filename):
        return jsonify({
            'success': False,
            'error': 'Unsupported story file type.'
        }), 400

    extension = file.filename.rsplit('.', 1)[1].lower()
    video_extensions = {'mp4', 'mov', 'avi', 'webm'}
    image_extensions = {'jpg', 'jpeg'}

    if extension in video_extensions:
        if file.mimetype and not file.mimetype.startswith('video/'):
            return jsonify({
                'success': False,
                'error': 'The selected file does not have a valid video type.'
            }), 400

        resource_type = 'video'
        story_type = 'video'

    elif extension in image_extensions:
        if file.mimetype != 'image/jpeg':
            return jsonify({
                'success': False,
                'error': 'Only exported JPEG photos are accepted.'
            }), 400

        resource_type = 'image'
        story_type = 'image'

    else:
        return jsonify({
            'success': False,
            'error': 'Unsupported story format.'
        }), 400

    try:
        result = cloudinary.uploader.upload(
            file,
            resource_type=resource_type,
            folder='minitik_stories',
            quality='auto',
            fetch_format='auto'
        )

        conn = get_db()
        try:
            c = conn.cursor()
            c.execute(
                "INSERT INTO stories (username, video, timestamp, type) "
                "VALUES (%s,%s,%s,%s)",
                (
                    current_user.username,
                    result['secure_url'],
                    time.time(),
                    story_type
                )
            )
            conn.commit()
        finally:
            conn.close()

        message = (
            'Video story published successfully!'
            if story_type == 'video'
            else 'Photo story published successfully!'
        )

        flash(message)

        return jsonify({
            'success': True,
            'message': message,
            'redirect': url_for(
                'profile',
                username=current_user.username
            )
        })

    except Exception as e:
        print(
            f"STORY STUDIO PUBLISH ERROR: {type(e).__name__}: {e}",
            flush=True
        )
        return jsonify({
            'success': False,
            'error': 'Publishing failed. Please try again.'
        }), 500


# ===== FIXED STORY UPLOAD ROUTE WITH ERROR HANDLING =====
@app.route('/story/upload', methods=['GET', 'POST'])
@login_required
def story_upload():
    if request.method == 'POST':
        file = request.files.get('story')
        if not file or not allowed_file(file.filename):
            flash('Invalid file type')
            return render_template('story_upload.html')
        try:
            ext = file.filename.rsplit('.', 1)[1].lower() # ADDED
            resource_type = "video" if ext in ['mp4', 'mov', 'avi', 'webm'] else "image" # ADDED

            upload_result = cloudinary.uploader.upload(
                file,
                resource_type=resource_type, # FIXED: was hardcoded "video"
                folder="minitik_stories",
                quality="auto", # ADDED FOR SPEED
                fetch_format="auto" # ADDED FOR SPEED
            )
            story_url = upload_result['secure_url']
            conn = get_db(); c = conn.cursor()
            c.execute(
                "INSERT INTO stories (username, video, timestamp, type) VALUES (%s,%s,%s,%s)",
                (current_user.username, story_url, time.time(), resource_type)
            )
            conn.commit(); conn.close()
            flash('Story updated successfully!')
            return redirect(url_for('profile', username=current_user.username))
        except Exception as e:
            flash(f'Story upload failed: {str(e)}') # NEW: show real error
            return render_template('story_upload.html')
    return render_template('story_upload.html')
# ===== END FIXED STORY UPLOAD =====

@app.route('/story/<int:story_id>')
@login_required
def view_story(story_id):
    conn = get_db()
    c = conn.cursor()

    try:
        cutoff = time.time() - (24 * 60 * 60)

        c.execute("""
            SELECT s.*, u.profile_pic
            FROM stories s
            JOIN users u ON s.username = u.username
            WHERE s.id = %s AND s.timestamp > %s
        """, (story_id, cutoff))

        story = c.fetchone()

        if not story:
            flash('This story is unavailable or has expired.')
            return redirect('/')

        c.execute("""
            INSERT INTO story_views (story_id, viewer_id)
            VALUES (%s, %s)
            ON CONFLICT (story_id, viewer_id) DO NOTHING
        """, (story_id, str(current_user.id)))

        conn.commit()
        c.execute("""
            SELECT id
            FROM stories
            WHERE id > %s AND timestamp > %s
            ORDER BY id ASC
            LIMIT 1
        """, (story_id, cutoff))
        next_story_row = c.fetchone()

        c.execute("""
            SELECT id
            FROM stories
            WHERE id < %s AND timestamp > %s
            ORDER BY id DESC
            LIMIT 1
        """, (story_id, cutoff))
        prev_story_row = c.fetchone()

        next_id = next_story_row['id'] if next_story_row else None
        prev_id = prev_story_row['id'] if prev_story_row else None

        return render_template(
            'view_story.html',
            story=story,
            next_id=next_id,
            prev_id=prev_id
        )

    finally:
        conn.close()


# ===== FIXED: AJAX LIKE ROUTE =====
@app.route('/like/<int:video_id>', methods=['POST'])
@login_required
def like(video_id):
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT 1 FROM likes WHERE video_id=%s AND username=%s", (video_id, current_user.username))
    liked = c.fetchone()

    if liked:
        c.execute("DELETE FROM likes WHERE video_id=%s AND username=%s", (video_id, current_user.username))
        c.execute("UPDATE videos SET likes = likes - 1 WHERE id=%s", (video_id,))
        status = 'unliked'
    else:
        c.execute("INSERT INTO likes VALUES (%s,%s)", (video_id, current_user.username))
        c.execute("UPDATE videos SET likes = likes + 1 WHERE id=%s", (video_id,))
        c.execute("SELECT username FROM videos WHERE id=%s", (video_id,))
        owner = c.fetchone()['username']
        create_notification(owner, current_user.username, 'like', video_id, f'{current_user.username} liked your video')
        status = 'liked'

    c.execute("SELECT likes FROM videos WHERE id=%s", (video_id,))
    new_count = c.fetchone()['likes']
    conn.commit(); conn.close()
    return jsonify({'status': status, 'likes': new_count})
# ===== END FIXED LIKE =====

@app.route('/save/<int:video_id>', methods=['POST'])
@login_required
def save_post(video_id):
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT 1 FROM videos WHERE id=%s", (video_id,))
    if not c.fetchone():
        conn.close()
        return jsonify({'status': 'error', 'message': 'Post not found'}), 404

    user_id = str(current_user.id)

    c.execute("""
        SELECT 1 FROM saved_posts
        WHERE user_id=%s AND content_type='video' AND content_id=%s
    """, (user_id, video_id))

    if c.fetchone():
        c.execute("""
            DELETE FROM saved_posts
            WHERE user_id=%s AND content_type='video' AND content_id=%s
        """, (user_id, video_id))
        status = 'unsaved'
    else:
        c.execute("""
            INSERT INTO saved_posts (user_id, content_type, content_id)
            VALUES (%s, 'video', %s)
            ON CONFLICT (user_id, content_type, content_id) DO NOTHING
        """, (user_id, video_id))
        status = 'saved'

    conn.commit()
    conn.close()
    return jsonify({'status': status})

@app.route('/comment/<int:video_id>', methods=['POST'])
@login_required
def comment(video_id):
    try:
        validate_csrf(request.form.get('csrf_token', ''))
    except Exception:
        return jsonify({
            'status': 'error',
            'message': 'Security token expired. Refresh the page and try again.'
        }), 400

    text = request.form.get('comment', '').strip()
    upload = request.files.get('media')

    if len(text) > 1000:
        return jsonify({
            'status': 'error',
            'message': 'Comment is too long.'
        }), 400

    if not text and (not upload or not upload.filename):
        return jsonify({
            'status': 'error',
            'message': 'Write a comment or attach a photo/video.'
        }), 400

    conn = get_db()
    c = conn.cursor()

    try:
        c.execute(
            "SELECT username FROM videos WHERE id=%s",
            (video_id,)
        )
        owner_row = c.fetchone()

        if not owner_row:
            conn.close()
            return jsonify({
                'status': 'error',
                'message': 'Video not found.'
            }), 404

        try:
            media = _upload_minitik_chat_media(
                upload, "minitik_comment_media"
            ) if upload and upload.filename else None
        except ValueError as error:
            conn.close()
            return jsonify({
                'status': 'error',
                'message': str(error)
            }), 400
        except Exception:
            conn.close()
            app.logger.exception("Comment media upload failed")
            return jsonify({
                'status': 'error',
                'message': 'Media upload failed. Please try again.'
            }), 500

        media_url = media["media_url"] if media else ""
        media_type = media["media_type"] if media else ""
        timestamp = time.time()

        c.execute("""
            INSERT INTO comments
                (video_id, username, comment, timestamp, media_url, media_type)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id
        """, (
            video_id,
            current_user.username,
            text,
            timestamp,
            media_url,
            media_type
        ))

        comment_id = c.fetchone()['id']
        owner = owner_row['username']

        conn.commit()
        conn.close()

    except Exception:
        conn.rollback()
        conn.close()
        raise

    if owner:
        try:
            create_notification(
                owner,
                current_user.username,
                'comment',
                video_id,
                f'{current_user.username} commented on your video'
            )
        except Exception:
            app.logger.exception(
                "Comment notification creation failed after comment was saved"
            )

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({
            'status': 'success',
            'id': comment_id,
            'username': current_user.username,
            'comment': text,
            'timestamp': timestamp,
            'media_url': media_url,
            'media_type': media_type
        })

    return redirect(request.referrer or '/')


@app.route('/comments_page/<int:video_id>')
@login_required
def comments_page(video_id):
    conn = get_db()
    c = conn.cursor()

    try:
        sort = request.args.get('sort', 'newest')
        if sort not in ('newest', 'oldest'):
            sort = 'newest'

        sort_order = 'ASC' if sort == 'oldest' else 'DESC'

        c.execute(f"""
            SELECT *
            FROM comments
            WHERE video_id=%s
            ORDER BY timestamp {sort_order}, id {sort_order}
        """, (video_id,))
        comments = c.fetchall()

        c.execute("""
            SELECT *
            FROM videos
            WHERE id=%s
        """, (video_id,))
        video = c.fetchone()

        if not video:
            conn.close()
            return "Video not found", 404

        c.execute("""
            SELECT comment_id
            FROM pinned_comments
            WHERE video_id=%s
        """, (video_id,))

        pinned_row = c.fetchone()
        pinned_comment_id = (
            pinned_row["comment_id"] if pinned_row else None
        )

        # Get reaction totals and current user's reaction state.
        c.execute("""
            SELECT
                cm.id AS comment_id,
                COUNT(cl.user_id) AS reaction_count,
                COALESCE(
                    BOOL_OR(cl.user_id=%s),
                    FALSE
                ) AS user_liked
            FROM comments cm
            LEFT JOIN comment_likes cl
                ON cl.comment_id=cm.id
            WHERE cm.video_id=%s
            GROUP BY cm.id
        """, (str(current_user.id), video_id))

        comment_reactions = {}

        for reaction in c.fetchall():
            comment_reactions[reaction['comment_id']] = {
                'count': reaction['reaction_count'],
                'liked': reaction['user_liked']
            }

        # Fetch all replies for this video's comments in one query.
        c.execute("""
            SELECT cr.*
            FROM comment_replies cr
            JOIN comments cm ON cm.id=cr.comment_id
            WHERE cm.video_id=%s
            ORDER BY cr.timestamp ASC
        """, (video_id,))

        comment_replies = {}

        for reply in c.fetchall():
            comment_replies.setdefault(
                reply['comment_id'], []
            ).append(reply)

        conn.close()

        return render_template(
            'comments.html',
            comments=comments,
            video=video,
            comment_reactions=comment_reactions,
            comment_replies=comment_replies,
            pinned_comment_id=pinned_comment_id,
            sort=sort
        )

    except Exception:
        conn.close()
        raise



# ===== MINITIK BATCH 9C COMMENT QUALITY ROUTES =====

@app.route('/comment/<int:comment_id>/edit', methods=['POST'])
@login_required
def edit_comment(comment_id):
    try:
        validate_csrf(
            request.headers.get('X-CSRFToken')
            or request.form.get('csrf_token', '')
        )
    except Exception:
        return jsonify({
            'status': 'error',
            'message': 'Security token expired. Refresh the page.'
        }), 400

    text = request.form.get('comment', '').strip()

    if not text:
        return jsonify({
            'status': 'error',
            'message': 'Comment cannot be empty.'
        }), 400

    if len(text) > 1000:
        return jsonify({
            'status': 'error',
            'message': 'Comments must be 1000 characters or fewer.'
        }), 400

    conn = get_db()
    c = conn.cursor()

    try:
        c.execute("""
            UPDATE comments
            SET comment=%s
            WHERE id=%s AND username=%s
            RETURNING id, video_id, comment
        """, (text, comment_id, current_user.username))

        updated = c.fetchone()

        if not updated:
            conn.rollback()
            conn.close()
            return jsonify({
                'status': 'error',
                'message': 'Comment not found or you cannot edit it.'
            }), 403

        conn.commit()
        conn.close()

        return jsonify({
            'status': 'success',
            'id': updated['id'],
            'comment': updated['comment']
        })

    except Exception:
        conn.rollback()
        conn.close()
        raise


@app.route('/comment/<int:comment_id>/delete', methods=['POST'])
@login_required
def delete_comment(comment_id):
    try:
        validate_csrf(
            request.headers.get('X-CSRFToken')
            or request.form.get('csrf_token', '')
        )
    except Exception:
        return jsonify({
            'status': 'error',
            'message': 'Security token expired. Refresh the page.'
        }), 400

    conn = get_db()
    c = conn.cursor()

    try:
        c.execute("""
            DELETE FROM comments
            WHERE id=%s AND username=%s
            RETURNING id, video_id
        """, (comment_id, current_user.username))

        deleted = c.fetchone()

        if not deleted:
            conn.rollback()
            conn.close()
            return jsonify({
                'status': 'error',
                'message': 'Comment not found or you cannot delete it.'
            }), 403

        conn.commit()
        conn.close()

        return jsonify({
            'status': 'success',
            'id': deleted['id'],
            'video_id': deleted['video_id'],
            'message': 'Comment deleted.'
        })

    except Exception:
        conn.rollback()
        conn.close()
        raise


@app.route('/comment/<int:comment_id>/pin', methods=['POST'])
@login_required
def pin_comment(comment_id):
    try:
        validate_csrf(
            request.headers.get('X-CSRFToken')
            or request.form.get('csrf_token', '')
        )
    except Exception:
        return jsonify({
            'status': 'error',
            'message': 'Security token expired. Refresh the page.'
        }), 400

    conn = get_db()
    c = conn.cursor()

    try:
        # Only the owner of the video's post may pin its comments.
        c.execute("""
            SELECT cm.id, cm.video_id, v.username AS video_owner
            FROM comments cm
            JOIN videos v ON v.id=cm.video_id
            WHERE cm.id=%s
        """, (comment_id,))

        row = c.fetchone()

        if not row:
            conn.close()
            return jsonify({
                'status': 'error',
                'message': 'Comment not found.'
            }), 404

        if row['video_owner'] != current_user.username:
            conn.close()
            return jsonify({
                'status': 'error',
                'message': 'Only the video owner can pin comments.'
            }), 403

        video_id = row['video_id']

        c.execute("""
            SELECT comment_id
            FROM pinned_comments
            WHERE video_id=%s
        """, (video_id,))

        existing = c.fetchone()

        if existing and existing['comment_id'] == comment_id:
            # Pressing the current pinned comment unpins it.
            c.execute("""
                DELETE FROM pinned_comments
                WHERE video_id=%s AND comment_id=%s
            """, (video_id, comment_id))

        else:
            # A video can have only one pinned comment.
            c.execute("""
                INSERT INTO pinned_comments
                    (video_id, comment_id, pinned_by, pinned_at)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (video_id)
                DO UPDATE SET
                    comment_id=EXCLUDED.comment_id,
                    pinned_by=EXCLUDED.pinned_by,
                    pinned_at=EXCLUDED.pinned_at
            """, (
                video_id,
                comment_id,
                current_user.username,
                time.time()
            ))

        c.execute("""
            SELECT comment_id
            FROM pinned_comments
            WHERE video_id=%s
        """, (video_id,))

        current_pin = c.fetchone()
        pinned_comment_id = (
            current_pin['comment_id'] if current_pin else None
        )

        conn.commit()
        conn.close()

        return jsonify({
            'status': 'success',
            'pinned_comment_id': pinned_comment_id,
            'pinned': pinned_comment_id == comment_id,
            'message': (
                'Comment pinned.'
                if pinned_comment_id == comment_id
                else 'Comment unpinned.'
            )
        })

    except Exception:
        conn.rollback()
        conn.close()
        raise

# ===== END MINITIK BATCH 9C COMMENT QUALITY ROUTES =====


@app.route('/comment/<int:comment_id>/like', methods=['POST'])
@login_required
def comment_like(comment_id):
    try:
        validate_csrf(
            request.headers.get('X-CSRFToken')
            or request.form.get('csrf_token', '')
        )
    except Exception:
        return jsonify({
            'status': 'error',
            'message': 'Security token expired. Refresh the page.'
        }), 400

    conn = get_db()
    c = conn.cursor()

    try:
        c.execute("""
            SELECT id, username
            FROM comments
            WHERE id=%s
        """, (comment_id,))
        comment_row = c.fetchone()

        if not comment_row:
            conn.close()
            return jsonify({
                'status': 'error',
                'message': 'Comment not found.'
            }), 404

        author = comment_row['username']

        if users_block_each_other(
            c, current_user.username, author
        ):
            conn.close()
            return jsonify({
                'status': 'error',
                'message': 'This interaction is unavailable.'
            }), 403

        user_id = str(current_user.id)

        c.execute("""
            DELETE FROM comment_likes
            WHERE comment_id=%s AND user_id=%s
        """, (comment_id, user_id))

        if c.rowcount:
            liked = False
            notify_author = False
        else:
            c.execute("""
                INSERT INTO comment_likes
                    (comment_id, user_id, created_at)
                VALUES (%s, %s, %s)
                ON CONFLICT (comment_id, user_id)
                DO NOTHING
            """, (comment_id, user_id, time.time()))

            liked = True
            notify_author = c.rowcount > 0

        c.execute("""
            SELECT COUNT(*) AS total
            FROM comment_likes
            WHERE comment_id=%s
        """, (comment_id,))

        total = c.fetchone()['total']

        conn.commit()
        conn.close()

        if notify_author:
            create_notification(
                author,
                current_user.username,
                'comment_like',
                comment_id,
                f'{current_user.username} liked your comment'
            )

        return jsonify({
            'status': 'success',
            'liked': liked,
            'count': total
        })

    except Exception:
        conn.rollback()
        conn.close()
        raise


@app.route('/comment/<int:comment_id>/reply', methods=['POST'])
@login_required
def comment_reply(comment_id):
    try:
        validate_csrf(
            request.headers.get('X-CSRFToken')
            or request.form.get('csrf_token', '')
        )
    except Exception:
        return jsonify({
            'status': 'error',
            'message': 'Security token expired. Refresh the page.'
        }), 400

    reply_text = request.form.get('reply', '').strip()

    if not reply_text:
        return jsonify({
            'status': 'error',
            'message': 'Please enter a reply.'
        }), 400

    if len(reply_text) > 500:
        return jsonify({
            'status': 'error',
            'message': 'Replies must be 500 characters or fewer.'
        }), 400

    conn = get_db()
    c = conn.cursor()

    try:
        c.execute("""
            SELECT id, username
            FROM comments
            WHERE id=%s
        """, (comment_id,))
        comment_row = c.fetchone()

        if not comment_row:
            conn.close()
            return jsonify({
                'status': 'error',
                'message': 'Comment not found.'
            }), 404

        author = comment_row['username']

        if users_block_each_other(
            c, current_user.username, author
        ):
            conn.close()
            return jsonify({
                'status': 'error',
                'message': 'This interaction is unavailable.'
            }), 403

        timestamp = time.time()

        c.execute("""
            INSERT INTO comment_replies
                (comment_id, user_id, username, reply, timestamp)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id
        """, (
            comment_id,
            str(current_user.id),
            current_user.username,
            reply_text,
            timestamp
        ))

        reply_id = c.fetchone()['id']

        conn.commit()
        conn.close()

        create_notification(
            author,
            current_user.username,
            'comment_reply',
            comment_id,
            f'{current_user.username} replied to your comment'
        )

        return jsonify({
            'status': 'success',
            'id': reply_id,
            'username': current_user.username,
            'reply': reply_text,
            'timestamp': timestamp
        })

    except Exception:
        conn.rollback()
        conn.close()
        raise

# ===== END BATCH 9A COMMENT ROUTES =====


# ===== END NEW =====

@app.route('/search')
@login_required
def search():
    import re
    q = (request.args.get('q') or '').strip()[:80]

    users = []
    videos = []
    matching_tags = []
    popular_tags = []

    conn = None

    try:
        conn = get_db()
        c = conn.cursor()

        if q:
            pattern = f"%{q}%"

            # Search people, excluding accounts blocked either way.
            c.execute("""
                SELECT
                    u.username,
                    u.profile_pic,
                    u.verified,
                    u.bio
                FROM users u
                WHERE u.username ILIKE %s
                AND u.username <> %s
                AND NOT EXISTS (
                    SELECT 1
                    FROM blocks b
                    JOIN users blocked_user
                        ON blocked_user.id = b.blocked_id
                    WHERE b.blocker_id = %s
                    AND blocked_user.username = u.username
                )
                AND NOT EXISTS (
                    SELECT 1
                    FROM blocks b
                    JOIN users blocker_user
                        ON blocker_user.id = b.blocker_id
                    WHERE b.blocked_id = %s
                    AND blocker_user.username = u.username
                )
                ORDER BY u.verified DESC, u.followers DESC
                LIMIT 12
            """, (
                pattern,
                current_user.username,
                str(current_user.id),
                str(current_user.id)
            ))

            users = c.fetchall()

            # Search video captions and creator usernames.
            c.execute("""
                SELECT
                    v.id,
                    v.username,
                    v.video,
                    v.cover,
                    v.caption,
                    v.likes,
                    v.timestamp,
                    v.type,
                    u.profile_pic,
                    u.verified
                FROM videos v
                JOIN users u ON u.username = v.username
                WHERE (
                    v.caption ILIKE %s
                    OR v.username ILIKE %s
                )
                AND NOT EXISTS (
                    SELECT 1
                    FROM blocks b
                    JOIN users blocked_user
                        ON blocked_user.id = b.blocked_id
                    WHERE b.blocker_id = %s
                    AND blocked_user.username = v.username
                )
                AND NOT EXISTS (
                    SELECT 1
                    FROM blocks b
                    JOIN users blocker_user
                        ON blocker_user.id = b.blocker_id
                    WHERE b.blocked_id = %s
                    AND blocker_user.username = v.username
                )
                ORDER BY v.likes DESC, v.timestamp DESC
                LIMIT 20
            """, (
                pattern,
                pattern,
                str(current_user.id),
                str(current_user.id)
            ))

            videos = c.fetchall()

            # Search hashtags, including searches beginning with #.
            tag_query = q.lstrip("#").strip().lower()

            if tag_query and re.fullmatch(r"[a-z0-9_]+", tag_query):
                c.execute("""
                    SELECT
                        h.tag,
                        COUNT(DISTINCT ph.content_id) AS video_count
                    FROM hashtags h
                    JOIN post_hashtags ph
                        ON ph.hashtag_id = h.id
                    JOIN videos v
                        ON v.id = ph.content_id
                    WHERE ph.content_type = 'video'
                    AND h.tag ILIKE %s
                    AND NOT EXISTS (
                        SELECT 1
                        FROM blocks b
                        JOIN users blocked_user
                            ON blocked_user.id = b.blocked_id
                        WHERE b.blocker_id = %s
                        AND blocked_user.username = v.username
                    )
                    AND NOT EXISTS (
                        SELECT 1
                        FROM blocks b
                        JOIN users blocker_user
                            ON blocker_user.id = b.blocker_id
                        WHERE b.blocked_id = %s
                        AND blocker_user.username = v.username
                    )
                    GROUP BY h.tag
                    ORDER BY video_count DESC, h.tag ASC
                    LIMIT 12
                """, (
                    f"%{tag_query}%",
                    str(current_user.id),
                    str(current_user.id)
                ))

                matching_tags = c.fetchall()

        # Popular hashtags for the discovery section.
        c.execute("""
            SELECT
                h.tag,
                COUNT(DISTINCT ph.content_id) AS video_count
            FROM hashtags h
            JOIN post_hashtags ph
                ON ph.hashtag_id = h.id
            JOIN videos v
                ON v.id = ph.content_id
            WHERE ph.content_type = 'video'
            GROUP BY h.tag
            ORDER BY video_count DESC, h.tag ASC
            LIMIT 12
        """)

        popular_tags = c.fetchall()

        return render_template(
            'search.html',
            q=q,
            users=users,
            videos=videos,
            matching_tags=matching_tags,
            popular_tags=popular_tags,
            tab='search'
        )

    except Exception:
        if conn:
            conn.rollback()
        raise

    finally:
        if conn:
            conn.close()


@app.route('/dm_inbox')
@login_required
def dm_inbox():
    conn = get_db(); c = conn.cursor()
    c.execute("""
        SELECT DISTINCT ON (friend)
        CASE WHEN sender=%s THEN receiver ELSE sender END as friend,
        message, timestamp
        FROM messages WHERE sender=%s OR receiver=%s
        ORDER BY friend, timestamp DESC
    """, (current_user.username, current_user.username, current_user.username))
    chats = c.fetchall()
    chats = [chat for chat in chats
             if not users_block_each_other(c, current_user.username, chat['friend'])]
    conn.close()
    return render_template('dm_inbox.html', chats=chats)

# ===== NEW: COMBINED INBOX + NOTIFICATIONS ROUTE =====
@app.route('/inbox')
@login_required
def inbox():
    conn = get_db(); c = conn.cursor()

    # GET CHATS
    c.execute("""
        SELECT DISTINCT ON (friend)
        CASE WHEN sender=%s THEN receiver ELSE sender END as friend,
        message, timestamp
        FROM messages WHERE sender=%s OR receiver=%s
        ORDER BY friend, timestamp DESC
    """, (current_user.username, current_user.username, current_user.username))
    chats = c.fetchall()
    chats = [chat for chat in chats
             if not users_block_each_other(c, current_user.username, chat['friend'])]

    # GET NOTIFICATIONS
    c.execute("""
        SELECT n.*,
               u.profile_pic,
               CASE
                   WHEN n.type = 'follow' THEN '/profile/' || n.actor
                   WHEN n.type IN ('like', 'comment')
                       THEN '/video/' || n.target_id::text
                   WHEN n.type = 'message' THEN '/dm/' || n.actor
                   WHEN n.type IN ('comment_like', 'comment_reply')
                       THEN '/comments_page/' || COALESCE(
                           (
                               SELECT cm.video_id::text
                               FROM comments cm
                               WHERE cm.id = n.target_id
                               LIMIT 1
                           ),
                           ''
                       )
                   ELSE '#'
               END AS link
        FROM notifications n
        LEFT JOIN users u ON u.username = n.actor
        WHERE n.username = %s
        ORDER BY n.timestamp DESC
        LIMIT 50
    """, (current_user.username,))
    notifications = c.fetchall()

    conn.commit(); conn.close()
    return render_template('inbox.html', chats=chats, notifications=notifications, tab='inbox')
# ===== END NEW =====

@app.route('/dm/<username>', methods=['GET', 'POST'])
@login_required
def dm_chat(username):
    username = clean_username(username) # FIXED

    check_conn = get_db()
    check_cursor = check_conn.cursor()
    blocked = users_block_each_other(check_cursor, current_user.username, username)
    check_conn.close()

    if blocked:
        return "Messaging unavailable because one of these users has blocked the other.", 403

    if request.method == 'POST':
        msg = request.form['message']
        if msg.strip():
            conn = get_db(); c = conn.cursor()
            c.execute("INSERT INTO messages (sender, receiver, message, timestamp) VALUES (%s,%s,%s,%s)",
                      (current_user.username, username, msg, time.time()))
            create_notification(username, current_user.username, 'message', 0, f'{current_user.username} sent you a message')
            conn.commit(); conn.close()
        return redirect(f'/dm/{username}')

    conn = get_db(); c = conn.cursor()
    c.execute("SELECT * FROM messages WHERE (sender=%s AND receiver=%s) OR (sender=%s AND receiver=%s) ORDER BY timestamp",
              (current_user.username, username, username, current_user.username))
    messages = c.fetchall()
    conn.close()
    return render_template('dm_chat.html', messages=messages, friend=username)

@app.route('/friends')
@login_required
def friends():
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT user2 as friend FROM friends WHERE user1=%s UNION SELECT user1 as friend FROM friends WHERE user2=%s",
              (current_user.username, current_user.username))
    friends = c.fetchall()
    conn.close()
    return render_template('friends.html', friends=friends)

@app.route('/following_list') # FIXED: Renamed from /following to avoid conflict
@login_required
def following_list(): # FIXED: Function name was 'following'
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT u.* FROM users u JOIN following f ON u.username=f.following WHERE f.follower=%s", (current_user.username,))
    following = c.fetchall()
    conn.close()
    return render_template('following.html', users=following)

@app.route('/notifications')
@login_required
def notifications():
    conn = get_db(); c = conn.cursor()
    c.execute("""
        SELECT n.*,
               u.profile_pic,
               CASE
                   WHEN n.type = 'follow' THEN '/profile/' || n.actor
                   WHEN n.type IN ('like', 'comment')
                       THEN '/video/' || n.target_id::text
                   WHEN n.type = 'message' THEN '/dm/' || n.actor
                   WHEN n.type IN ('comment_like', 'comment_reply')
                       THEN '/comments_page/' || COALESCE(
                           (
                               SELECT cm.video_id::text
                               FROM comments cm
                               WHERE cm.id = n.target_id
                               LIMIT 1
                           ),
                           ''
                       )
                   ELSE '#'
               END AS link
        FROM notifications n
        LEFT JOIN users u ON u.username = n.actor
        WHERE n.username = %s
        ORDER BY n.timestamp DESC
        LIMIT 50
    """, (current_user.username,))
    notifs = c.fetchall()
    conn.close()
    return render_template('notifications.html', notifications=notifs, tab='notif') # ADDED tab


@app.route('/notifications/mark-read', methods=['POST'])
@login_required
def mark_notifications_read():
    conn = get_db(); c = conn.cursor()
    c.execute("UPDATE notifications SET is_read=1 WHERE username=%s", (current_user.username,))
    conn.commit(); conn.close()
    return redirect('/notifications')

@app.route('/api/notifications/mark-read', methods=['POST'])
@login_required
def api_mark_notifications_read():
    conn = get_db()
    c = conn.cursor()
    c.execute(
        "UPDATE notifications SET is_read=1 WHERE username=%s",
        (current_user.username,)
    )
    conn.commit()
    conn.close()
    return jsonify({'status': 'success', 'count': 0})


@app.route('/admin')
@login_required
def admin():
    if not current_user.is_admin:
        return "Access Denied", 403
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT * FROM users ORDER BY id DESC")
    users = c.fetchall()
    c.execute("SELECT * FROM videos ORDER BY id DESC LIMIT 50")
    videos = c.fetchall()
    c.execute("SELECT * FROM support_tickets ORDER BY timestamp DESC")
    tickets = c.fetchall()
    # ===== MINITIK BATCH 6C LIVE REPORTS =====
    c.execute("""
        SELECT id, live_id, reporter_username, owner_username,
               reason, details, status, created_at
        FROM live_reports
        WHERE status = 'open'
        ORDER BY created_at DESC
        LIMIT 100
    """)
    live_reports = c.fetchall()

    # ===== MINITIK BATCH 8A GENERAL REPORTS =====
    c.execute("""
        SELECT
            r.id,
            r.reporter_id,
            u.username AS reporter_username,
            r.target_type,
            r.target_id,
            r.reason,
            r.details,
            r.status,
            r.created_at
        FROM reports r
        LEFT JOIN users u ON u.id = r.reporter_id
        WHERE r.status IN ('pending', 'reviewing')
        ORDER BY r.created_at DESC
        LIMIT 100
    """)
    general_reports = c.fetchall()

    c.execute("""
        SELECT
            m.id,
            m.target_type,
            m.target_id,
            m.action_type,
            m.reason,
            m.created_at,
            u.username AS admin_username
        FROM moderation_actions m
        LEFT JOIN users u ON u.id = m.actor_id
        ORDER BY m.created_at DESC
        LIMIT 30
    """)
    moderation_history = c.fetchall()
    # ===== END MINITIK BATCH 8A GENERAL REPORTS =====
    # ===== END MINITIK BATCH 6C LIVE REPORTS =====

    c.execute("SELECT * FROM sound_library ORDER BY created_at DESC, id DESC")
    sounds = c.fetchall()

    # ===== MINITIK BATCH 7 ADMIN OVERVIEW =====
    c.execute("""
        SELECT
            (SELECT COUNT(*) FROM users) AS total_users,
            (SELECT COUNT(*) FROM videos) AS total_videos,
            (SELECT COUNT(*) FROM support_tickets) AS total_tickets,
            (SELECT COUNT(*) FROM live_reports
                WHERE status = 'open') AS open_live_reports,
            (SELECT COUNT(*) FROM live_sessions) AS total_live_sessions
    """)
    dashboard_stats = c.fetchone()
    # ===== END MINITIK BATCH 7 ADMIN OVERVIEW =====

    conn.close()
    return render_template(
        'admin.html',
        users=users,
        videos=videos,
        tickets=tickets,
        sounds=sounds,
        live_reports=live_reports,
        dashboard_stats=dashboard_stats,
        general_reports=general_reports,
        moderation_history=moderation_history
    )



# ===== MINITIK BATCH 8A REPORT ACTIONS =====
@app.route('/admin/reports/<int:report_id>/action', methods=['POST'])
@login_required
def admin_general_report_action(report_id):
    if not current_user.is_admin:
        return "Access Denied", 403

    conn = None
    try:
        validate_csrf(request.form.get('csrf_token', ''))

        action = request.form.get('action', '').strip()
        allowed_actions = {
            'review': ('reviewing', 'report_reviewed'),
            'resolve': ('resolved', 'report_resolved'),
            'dismiss': ('dismissed', 'report_dismissed')
        }

        if action not in allowed_actions:
            flash("Invalid report action.")
            return redirect('/admin')

        new_status, log_action = allowed_actions[action]

        conn = get_db()
        c = conn.cursor()

        c.execute("""
            UPDATE reports
            SET status = %s
            WHERE id = %s
              AND status IN ('pending', 'reviewing')
            RETURNING target_type, target_id, reason
        """, (new_status, report_id))

        report = c.fetchone()

        if not report:
            conn.rollback()
            flash("Report not found or already handled.")
            return redirect('/admin')

        c.execute("""
            INSERT INTO moderation_actions (
                actor_id,
                target_type,
                target_id,
                action_type,
                reason
            )
            VALUES (%s, %s, %s, %s, %s)
        """, (
            current_user.id,
            report["target_type"],
            report["target_id"],
            log_action,
            report["reason"]
        ))

        conn.commit()
        flash("Report updated successfully.")

    except Exception as e:
        if conn:
            conn.rollback()
        print("Batch 8A report action error:", type(e).__name__)
        flash("Could not update the report. Please try again.")

    finally:
        if conn:
            conn.close()

    return redirect('/admin')
# ===== END MINITIK BATCH 8A REPORT ACTIONS =====

# ===== MINITIK SOUND LIBRARY =====
@app.route('/admin/sounds/add', methods=['POST'])
@login_required
def admin_add_sound():
    if not current_user.is_admin:
        return "Access Denied", 403

    try:
        validate_csrf(request.form.get('csrf_token', ''))

        title = request.form.get('title', '').strip()
        artist = request.form.get('artist', '').strip()
        category = request.form.get('category', '').strip()
        audio_file = request.files.get('audio')
        cover_file = request.files.get('cover')

        allowed_audio = {'mp3', 'wav', 'ogg', 'm4a', 'aac', 'webm'}

        if not title or not category:
            raise ValueError("Sound title and category are required.")

        if not audio_file or not audio_file.filename:
            raise ValueError("Choose an audio file.")

        if '.' not in audio_file.filename:
            raise ValueError("Audio file must have a valid extension.")

        extension = audio_file.filename.rsplit('.', 1)[1].lower()
        if extension not in allowed_audio:
            raise ValueError("Supported audio: MP3, WAV, OGG, M4A, AAC or WEBM.")

        upload_result = cloudinary.uploader.upload(
            audio_file,
            resource_type="video",
            folder="minitik_sounds",
            use_filename=True,
            unique_filename=True
        )
        audio_url = upload_result.get('secure_url')
        if not audio_url:
            raise ValueError("Cloudinary did not return an audio URL.")

        cover_url = ''
        if cover_file and cover_file.filename:
            cover_result = cloudinary.uploader.upload(
                cover_file,
                resource_type="image",
                folder="minitik_sound_covers"
            )
            cover_url = cover_result.get('secure_url', '')

        duration = upload_result.get('duration') or 0

        conn = get_db()
        c = conn.cursor()
        c.execute("""
            INSERT INTO sound_library
            (title, artist, category, audio_url, cover_url,
             duration, is_active, added_by, created_at)
            VALUES (%s,%s,%s,%s,%s,%s,TRUE,%s,%s)
        """, (
            title, artist, category, audio_url, cover_url,
            duration, current_user.username, time.time()
        ))
        conn.commit()
        conn.close()

        flash("Sound added to the MiniTik library.")
    except Exception as e:
        try:
            conn.rollback()
            conn.close()
        except Exception:
            pass
        print(
            f"MINITIK SOUND UPLOAD ERROR: {type(e).__name__}: {e}",
            flush=True
        )
        flash(f"Sound upload failed: {e}")

    return redirect('/admin')


@app.route('/admin/sounds/<int:sound_id>/toggle', methods=['POST'])
@login_required
def admin_toggle_sound(sound_id):
    if not current_user.is_admin:
        return "Access Denied", 403

    try:
        validate_csrf(request.form.get('csrf_token', ''))
        conn = get_db()
        c = conn.cursor()
        c.execute("""
            UPDATE sound_library
            SET is_active = NOT is_active
            WHERE id = %s
        """, (sound_id,))
        conn.commit()
        conn.close()
        flash("Sound visibility updated.")
    except Exception as e:
        try:
            conn.rollback()
            conn.close()
        except Exception:
            pass
        flash(f"Could not update sound: {e}")

    return redirect('/admin')


@app.route('/api/sounds')
@login_required
def api_sound_library():
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        SELECT id, title, artist, category, audio_url,
               cover_url, duration
        FROM sound_library
        WHERE is_active = TRUE
        ORDER BY created_at DESC, id DESC
    """)
    sounds = c.fetchall()
    conn.close()
    return jsonify({"sounds": sounds})


# ===== END MINITIK SOUND LIBRARY =====

@app.route('/admin/ban/<username>', methods=['POST'])
@login_required
def ban_user(username):
    if not current_user.is_admin: return "Access Denied", 403
    conn = get_db(); c = conn.cursor()
    c.execute("UPDATE users SET is_banned=TRUE WHERE username=%s", (username,))
    conn.commit(); conn.close()
    return redirect('/admin')

@app.route('/admin/verify/<username>', methods=['POST'])
@login_required
def verify_user(username):
    if not current_user.is_admin: return "Access Denied", 403
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT verified FROM users WHERE username=%s", (username,))
    current = c.fetchone()['verified']
    new_status = 0 if current else 1
    c.execute("UPDATE users SET verified=%s WHERE username=%s", (new_status, username))
    conn.commit(); conn.close()
    flash(f'{"Verified" if new_status else "Unverified"} {username}')
    return redirect('/admin')

@app.route('/admin/delete_video/<int:video_id>', methods=['POST'])
@login_required
def delete_video(video_id):
    if not current_user.is_admin: return "Access Denied", 403
    conn = get_db(); c = conn.cursor()
    c.execute("DELETE FROM videos WHERE id=%s", (video_id,))
    conn.commit(); conn.close()
    return redirect('/admin')


# ===== MINITIK BATCH 6C LIVE REPORTS =====

@app.route('/admin/live-reports/<int:report_id>/action', methods=['POST'])
@login_required
def admin_live_report_action(report_id):
    if not current_user.is_admin:
        return "Access Denied", 403

    conn = None

    try:
        validate_csrf(request.form.get('csrf_token', ''))

        action = request.form.get('action', '').strip()

        status_map = {
            "review": "reviewed",
            "dismiss": "dismissed"
        }

        new_status = status_map.get(action)

        if not new_status:
            flash("Invalid report action.", "error")
            return redirect('/admin')

        conn = get_db()
        c = conn.cursor()

        c.execute("""
            UPDATE live_reports
            SET status = %s,
                reviewed_by = %s,
                reviewed_at = %s
            WHERE id = %s
              AND status = 'open'
            RETURNING id
        """, (
            new_status,
            current_user.username,
            time.time(),
            report_id
        ))

        updated = c.fetchone()
        conn.commit()

        if updated:
            flash(
                "Live report marked as " + new_status + ".",
                "success"
            )
        else:
            flash("Report not found or already processed.", "info")

    except Exception as e:
        if conn:
            conn.rollback()

        print("Live report moderation error:", type(e).__name__)
        flash("Unable to update this report.", "error")

    finally:
        if conn:
            conn.close()

    return redirect('/admin')

# ===== END MINITIK BATCH 6C LIVE REPORTS =====

@app.route('/support', methods=['GET', 'POST'])
@login_required
def support():
    if request.method == 'POST':
        issue = request.form['issue']
        conn = get_db(); c = conn.cursor()
        c.execute("INSERT INTO support_tickets (username, issue, timestamp) VALUES (%s,%s,%s)",
                  (current_user.username, issue, time.time()))
        conn.commit(); conn.close()
        flash('Ticket submitted!')
        return redirect('/support')
    return render_template('support.html')

# ===== NEW: REAL TIME CHAT API ROUTES =====
@app.route('/dm_send/<username>', methods=['POST'])
@login_required
def dm_send(username):
    username = clean_username(username)
    msg = request.form.get('message', '').strip()
    upload = request.files.get('media')

    if len(msg) > 2000:
        return jsonify({
            'status': 'error',
            'message': 'Message is too long.'
        }), 400

    if not msg and (not upload or not upload.filename):
        return jsonify({
            'status': 'error',
            'message': 'Write a message or attach a photo/video.'
        }), 400

    try:
        validate_csrf(request.form.get('csrf_token', ''))
    except Exception:
        return jsonify({
            'status': 'error',
            'message': 'Security token expired. Refresh the page and try again.'
        }), 400

    conn = get_db()
    c = conn.cursor()

    c.execute(
        "SELECT 1 FROM users WHERE username=%s",
        (username,)
    )
    recipient_exists = c.fetchone()

    if not recipient_exists:
        conn.close()
        return jsonify({
            'status': 'error',
            'message': 'This user account could not be found.'
        }), 404

    if users_block_each_other(c, current_user.username, username):
        conn.close()
        return jsonify({'status': 'blocked'}), 403

    conn.close()

    try:
        media = _upload_minitik_chat_media(
            upload, "minitik_dm_media"
        ) if upload and upload.filename else None
    except ValueError as error:
        return jsonify({'status': 'error', 'message': str(error)}), 400
    except Exception:
        app.logger.exception("DM media upload failed")
        return jsonify({
            'status': 'error',
            'message': 'Media upload failed. Please try again.'
        }), 500

    media_url = media["media_url"] if media else ""
    media_type = media["media_type"] if media else ""

    conn = get_db()
    c = conn.cursor()

    try:
        if users_block_each_other(c, current_user.username, username):
            conn.close()
            return jsonify({'status': 'blocked'}), 403

        c.execute("""
            INSERT INTO messages
                (sender, receiver, message, timestamp, media_url, media_type)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id
        """, (
            current_user.username,
            username,
            msg,
            time.time(),
            media_url,
            media_type
        ))

        message_id = c.fetchone()['id']

        conn.commit()
        conn.close()

        try:
            create_notification(
                username,
                current_user.username,
                'message',
                0,
                f'{current_user.username} sent you a message'
            )
        except Exception:
            app.logger.exception(
                "DM notification creation failed after message was saved"
            )

        return jsonify({
            'status': 'ok',
            'id': message_id,
            'media_url': media_url,
            'media_type': media_type
        })

    except Exception:
        conn.rollback()
        conn.close()
        raise


@app.route('/dm_get/<username>')
@login_required
def dm_get(username):
    username = clean_username(username)
    last_id = request.args.get('last_id', 0, type=int)
    conn = get_db(); c = conn.cursor()
    if users_block_each_other(c, current_user.username, username):
        conn.close()
        return jsonify({'status': 'blocked', 'messages': []}), 403
    c.execute("SELECT * FROM messages WHERE ((sender=%s AND receiver=%s) OR (sender=%s AND receiver=%s)) AND id > %s ORDER BY timestamp",
              (current_user.username, username, username, current_user.username, last_id))
    messages = c.fetchall()
    conn.close()
    return jsonify(messages)
# ===== END REAL TIME CHAT API =====

# ===== NEW: REAL TIME NOTIFICATIONS API =====
@app.route('/api/notifications_count')
@login_required
def notifications_count():
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT COUNT(*) as count FROM notifications WHERE username=%s AND is_read=0", (current_user.username,))
    count = c.fetchone()['count']
    conn.close()
    return jsonify({'count': count})

@app.route('/api/notifications')
@login_required
def api_notifications():
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT * FROM notifications WHERE username=%s ORDER BY timestamp DESC LIMIT 10", (current_user.username,))
    notifs = c.fetchall()
    conn.close()
    return jsonify(notifs)
# ===== END REAL TIME NOTIFICATIONS API =====

# ===== NEW: REAL TIME FEED API =====
@app.route('/api/feed')
@login_required
def api_feed():
    tab = request.args.get('tab', 'foryou')
    last_id = request.args.get('last_id', 0, type=int)
    conn = get_db(); c = conn.cursor()

    if tab == 'following':
        c.execute("""
            SELECT v.*, u.profile_pic, u.verified,
            (SELECT COUNT(*) FROM comments WHERE video_id=v.id) as comment_count
            FROM videos v JOIN users u ON v.username=u.username
            WHERE v.username IN (SELECT following FROM following WHERE follower=%s) AND v.id > %s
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

            ORDER BY timestamp DESC LIMIT 10
        """, (current_user.username, last_id, str(current_user.id), str(current_user.id)))
    elif tab == 'trending':
        c.execute("""
            SELECT v.*, u.profile_pic, u.verified,
            (SELECT COUNT(*) FROM comments WHERE video_id=v.id) as comment_count
            FROM videos v JOIN users u ON v.username=u.username WHERE v.id > %s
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

            ORDER BY likes DESC LIMIT 10
        """, (last_id, str(current_user.id), str(current_user.id)))
    else: # foryou
        c.execute("""
            SELECT v.*, u.profile_pic, u.verified,
            (SELECT COUNT(*) FROM comments WHERE video_id=v.id) as comment_count
            FROM videos v JOIN users u ON v.username=u.username WHERE v.id > %s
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

            ORDER BY timestamp DESC LIMIT 10
        """, (last_id, str(current_user.id), str(current_user.id)))
    videos = c.fetchall()
    conn.close()
    return jsonify(videos)
# ===== END REAL TIME FEED API =====



# ===== MINITIK BATCH 8C PROFILE REPORT ROUTE =====
@app.route('/report/user/<username>', methods=['GET', 'POST'])
@login_required
def report_profile(username):
    conn = None

    try:
        conn = get_db()
        c = conn.cursor()

        c.execute("""
            SELECT id, username
            FROM users
            WHERE username = %s
        """, (username,))

        target = c.fetchone()

        if not target:
            abort(404)

        if str(target["id"]) == str(current_user.id):
            flash("You cannot report your own profile.")
            return redirect(url_for(
                "profile",
                username=username
            ))

        if request.method == "POST":
            try:
                validate_csrf(
                    request.form.get("csrf_token", "")
                )
            except Exception:
                abort(400)

            allowed_reasons = {
                "spam",
                "harassment",
                "impersonation",
                "inappropriate content",
                "fake account",
                "other",
            }

            reason = request.form.get(
                "reason", ""
            ).strip().lower()

            details = request.form.get(
                "details", ""
            ).strip()

            if reason not in allowed_reasons:
                flash("Please select a valid report reason.")
                return render_template(
                    "report_profile.html",
                    target=target
                )

            if len(details) > 500:
                flash(
                    "Additional details must be 500 characters or fewer."
                )
                return render_template(
                    "report_profile.html",
                    target=target
                )

            # Prevent duplicate reports by the same account.
            c.execute("""
                SELECT id
                FROM reports
                WHERE reporter_id = %s
                  AND target_type = 'user'
                  AND target_id = %s
                LIMIT 1
            """, (
                str(current_user.id),
                str(target["id"])
            ))

            if c.fetchone():
                flash("You have already reported this profile.")
                return redirect(url_for(
                    "profile",
                    username=username
                ))

            c.execute("""
                INSERT INTO reports (
                    reporter_id,
                    target_type,
                    target_id,
                    reason,
                    details,
                    status
                )
                VALUES (%s, 'user', %s, %s, %s, 'pending')
            """, (
                str(current_user.id),
                str(target["id"]),
                reason,
                details or None
            ))

            conn.commit()

            flash("Your profile report has been submitted for review.")

            return redirect(url_for(
                "profile",
                username=username
            ))

        return render_template(
            "report_profile.html",
            target=target
        )

    except Exception:
        if conn:
            conn.rollback()
        raise

    finally:
        if conn:
            conn.close()

# ===== END MINITIK BATCH 8C PROFILE REPORT ROUTE =====

# ===== MINITIK BATCH 8B VIDEO REPORT ROUTE =====
@app.route('/report/video/<int:video_id>', methods=['GET', 'POST'])
@login_required
def report_video(video_id):
    conn = None

    try:
        conn = get_db()
        c = conn.cursor()

        c.execute("""
            SELECT id, username, caption
            FROM videos
            WHERE id = %s
        """, (video_id,))

        video = c.fetchone()

        if not video:
            abort(404)

        if video["username"] == current_user.username:
            flash("You cannot report your own video.")
            return redirect(url_for("single_video", video_id=video_id))

        if request.method == "POST":
            try:
                validate_csrf(request.form.get("csrf_token", ""))
            except Exception:
                abort(400)

            allowed_reasons = {
                "spam",
                "harassment",
                "inappropriate content",
                "impersonation",
                "other",
            }

            reason = request.form.get("reason", "").strip().lower()
            details = request.form.get("details", "").strip()

            if reason not in allowed_reasons:
                flash("Please select a valid report reason.")
                return render_template(
                    "report_content.html",
                    video=video
                )

            if len(details) > 500:
                flash("Additional details must be 500 characters or fewer.")
                return render_template(
                    "report_content.html",
                    video=video
                )

            # One report per account for this video.
            c.execute("""
                SELECT id
                FROM reports
                WHERE reporter_id = %s
                  AND target_type = 'video'
                  AND target_id = %s
                LIMIT 1
            """, (str(current_user.id), str(video_id)))

            if c.fetchone():
                flash("You have already reported this video.")
                return redirect(url_for(
                    "single_video",
                    video_id=video_id
                ))

            c.execute("""
                INSERT INTO reports (
                    reporter_id,
                    target_type,
                    target_id,
                    reason,
                    details,
                    status
                )
                VALUES (%s, 'video', %s, %s, %s, 'pending')
            """, (
                str(current_user.id),
                str(video_id),
                reason,
                details or None,
            ))

            conn.commit()

            flash("Your report has been submitted for review.")
            return redirect(url_for(
                "single_video",
                video_id=video_id
            ))

        return render_template(
            "report_content.html",
            video=video
        )

    except Exception:
        if conn:
            conn.rollback()
        raise

    finally:
        if conn:
            conn.close()

# ===== END MINITIK BATCH 8B VIDEO REPORT ROUTE =====


# ===== MINITIK BATCH 8D COMMENT REPORT ROUTE =====
@app.route('/report/comment/<int:comment_id>', methods=['GET', 'POST'])
@login_required
def report_comment(comment_id):
    conn = None

    try:
        conn = get_db()
        c = conn.cursor()

        c.execute("""
            SELECT id, video_id, username, comment
            FROM comments
            WHERE id = %s
        """, (comment_id,))

        comment = c.fetchone()

        if not comment:
            abort(404)

        if comment["username"] == current_user.username:
            flash("You cannot report your own comment.")
            return redirect(url_for(
                "comments_page",
                video_id=comment["video_id"]
            ))

        allowed_reasons = {
            "spam",
            "harassment",
            "inappropriate content",
            "impersonation",
            "other",
        }

        if request.method == "POST":
            try:
                validate_csrf(request.form.get("csrf_token", ""))
            except Exception:
                abort(400)

            reason = request.form.get("reason", "").strip().lower()
            details = request.form.get("details", "").strip()

            if reason not in allowed_reasons:
                return render_template(
                    "report_comment.html",
                    comment=comment,
                    report_error="Please select a valid report reason.",
                    selected_reason=reason,
                    report_details=details
                )

            if len(details) > 500:
                return render_template(
                    "report_comment.html",
                    comment=comment,
                    report_error="Additional details must be 500 characters or fewer.",
                    selected_reason=reason,
                    report_details=details[:500]
                )

            c.execute("""
                SELECT id
                FROM reports
                WHERE reporter_id = %s
                  AND target_type = 'comment'
                  AND target_id = %s
                LIMIT 1
            """, (
                str(current_user.id),
                str(comment_id)
            ))

            if c.fetchone():
                return render_template(
                    "report_comment.html",
                    comment=comment,
                    already_reported=True
                )

            c.execute("""
                INSERT INTO reports (
                    reporter_id,
                    target_type,
                    target_id,
                    reason,
                    details,
                    status
                )
                VALUES (%s, 'comment', %s, %s, %s, 'pending')
            """, (
                str(current_user.id),
                str(comment_id),
                reason,
                details or None,
            ))

            conn.commit()

            return render_template(
                "report_comment.html",
                comment=comment,
                report_success=True
            )

        c.execute("""
            SELECT id
            FROM reports
            WHERE reporter_id = %s
              AND target_type = 'comment'
              AND target_id = %s
            LIMIT 1
        """, (
            str(current_user.id),
            str(comment_id)
        ))

        already_reported = bool(c.fetchone())

        return render_template(
            "report_comment.html",
            comment=comment,
            already_reported=already_reported
        )

    except Exception:
        if conn:
            conn.rollback()
        raise

    finally:
        if conn:
            conn.close()

# ===== END MINITIK BATCH 8D COMMENT REPORT ROUTE =====

@app.route('/video/<int:video_id>')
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


@app.route('/monetization')
@verified_required
def monetization():
    conn = get_db()
    c = conn.cursor()
    month = datetime.now().strftime('%Y-%m')

    c.execute("""
        SELECT COALESCE(SUM(earnings), 0) AS lifetime_earnings,
               COALESCE(SUM(views), 0) AS eligible_views
        FROM creator_earnings WHERE username=%s
    """, (current_user.username,))
    lifetime = c.fetchone()
    lifetime_earnings = round(float(lifetime['lifetime_earnings'] or 0), 2)
    eligible_views = int(lifetime['eligible_views'] or 0)

    c.execute("""
        SELECT COALESCE(SUM(earnings), 0) AS earnings
        FROM creator_earnings
        WHERE username=%s AND month=%s
    """, (current_user.username, month))
    monthly = c.fetchone()
    total_earnings = round(float(monthly['earnings'] or 0), 2)

    c.execute("""
        SELECT
          COALESCE(SUM(CASE WHEN LOWER(status)='pending'
                            THEN amount_usd ELSE 0 END), 0) AS pending_total,
          COALESCE(SUM(CASE WHEN LOWER(status)='approved'
                            THEN amount_usd ELSE 0 END), 0) AS approved_total,
          COUNT(*) FILTER (WHERE LOWER(status)='pending') AS pending_count
        FROM withdrawals WHERE username=%s
    """, (current_user.username,))
    payout = c.fetchone()

    pending_withdrawals = round(float(payout['pending_total'] or 0), 2)
    approved_withdrawals = round(float(payout['approved_total'] or 0), 2)
    pending_count = int(payout['pending_count'] or 0)

    available_to_withdraw = round(max(
        0, lifetime_earnings - pending_withdrawals - approved_withdrawals
    ), 2)

    c.execute("SELECT balance FROM coins WHERE username=%s",
              (current_user.username,))
    coin_row = c.fetchone()
    balance = int(coin_row['balance'] or 0) if coin_row else 0

    c.execute("""
        SELECT * FROM withdrawals
        WHERE username=%s ORDER BY timestamp DESC LIMIT 10
    """, (current_user.username,))
    withdrawals = c.fetchall()

    conn.close()

    return render_template(
        'monetization.html',
        total_earnings=total_earnings,
        lifetime_earnings=lifetime_earnings,
        eligible_views=eligible_views,
        pending_withdrawals=pending_withdrawals,
        approved_withdrawals=approved_withdrawals,
        pending_count=pending_count,
        available_to_withdraw=available_to_withdraw,
        balance=balance,
        withdrawals=withdrawals
    )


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

# ===== COINS + WITHDRAW - DEMO MODE =====
@app.route('/coins')
@login_required
def coins():
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT balance FROM coins WHERE username=%s", (current_user.username,))
    coins = c.fetchone()
    balance = coins['balance'] if coins else 0
    conn.close()
    return render_template('coins.html', balance=balance)

@app.route('/buy_coins', methods=['POST'])
@login_required
def buy_coins():
    coins = int(request.form['coins'])
    
    # DEMO MODE: Just add coins directly
    conn = get_db(); c = conn.cursor()
    c.execute("INSERT INTO coins (username, balance) VALUES (%s,%s) ON CONFLICT (username) DO UPDATE SET balance = coins.balance + %s", 
              (current_user.username, coins, coins))
    c.execute("INSERT INTO transactions (username, type, amount, currency, gateway, status, timestamp) VALUES (%s,'buy_coins',%s,'NGN','demo','success',%s)",
              (current_user.username, coins, time.time()))
    conn.commit(); conn.close()
    flash(f'{coins} coins added! DEMO MODE - No real payment yet', 'success')
    return redirect('/coins')

@app.route('/withdraw', methods=['GET', 'POST'])
@verified_required
def withdraw():
    if request.method == 'GET':
        return redirect('/monetization')

    try:
        amount = float(request.form.get('amount', '').strip())
    except (TypeError, ValueError):
        flash('Enter a valid withdrawal amount.', 'error')
        return redirect('/monetization')

    method = (request.form.get('method') or '').strip().lower()
    bank = (request.form.get('bank') or '').strip()
    usdt = (request.form.get('usdt') or '').strip()

    if amount != amount or amount <= 0 or amount == float('inf'):
        flash('Enter a valid positive amount.', 'error')
        return redirect('/monetization')

    if amount < 10:
        flash('Minimum withdrawal is $10.', 'error')
        return redirect('/monetization')

    if method not in ('bank', 'usdt'):
        flash('Choose a valid withdrawal method.', 'error')
        return redirect('/monetization')

    if method == 'bank' and not bank:
        flash('Enter your bank details.', 'error')
        return redirect('/monetization')

    if method == 'usdt' and not usdt:
        flash('Enter your USDT wallet address.', 'error')
        return redirect('/monetization')

    conn = get_db()
    c = conn.cursor()

    c.execute("""
        SELECT COALESCE(SUM(earnings), 0) AS earnings
        FROM creator_earnings WHERE username=%s
    """, (current_user.username,))
    earnings = float(c.fetchone()['earnings'] or 0)

    c.execute("""
        SELECT COALESCE(SUM(amount_usd), 0) AS reserved
        FROM withdrawals
        WHERE username=%s
        AND LOWER(status) IN ('pending', 'approved')
    """, (current_user.username,))
    reserved = float(c.fetchone()['reserved'] or 0)

    available = max(0, earnings - reserved)

    if amount > available:
        conn.close()
        flash(
            f'Insufficient creator earnings. Available: ${available:.2f}.',
            'error'
        )
        return redirect('/monetization')

    c.execute("""
        INSERT INTO withdrawals
        (username, amount_usd, method, bank_details,
         usdt_wallet, status, timestamp)
        VALUES (%s, %s, %s, %s, %s, 'pending', %s)
    """, (
        current_user.username,
        amount,
        method,
        bank if method == 'bank' else None,
        usdt if method == 'usdt' else None,
        time.time()
    ))

    conn.commit()
    conn.close()

    flash(
        'Withdrawal request submitted for manual review. '
        'This is not an instant payment.',
        'success'
    )
    return redirect('/monetization')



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

# ===== END MONETIZATION ROUTES =====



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

# ===== END MINITIK BATCH 6A LIVE FOUNDATION =====


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
