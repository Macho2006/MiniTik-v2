from pathlib import Path
from datetime import datetime
import shutil
import re
import sys

ROOT = Path.cwd()
MAIN = ROOT / "main.py"
TEMPLATE = ROOT / "templates" / "comments.html"

if not MAIN.exists() or not TEMPLATE.exists():
    sys.exit("ERROR: main.py or templates/comments.html was not found.")

main = MAIN.read_text()
old_template = TEMPLATE.read_text()

backup_dir = ROOT / "backups" / (
    "batch9a_comment_reactions_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup_dir.mkdir(parents=True, exist_ok=True)

shutil.copy2(MAIN, backup_dir / "main.py")
shutil.copy2(TEMPLATE, backup_dir / "comments.html")

def require_once(source, old, new, description):
    count = source.count(old)
    if count != 1:
        raise RuntimeError(
            f"{description}: expected one matching section, found {count}."
        )
    return source.replace(old, new, 1)

try:
    # ---------------------------------------------------------
    # 1. DATABASE TABLES
    # ---------------------------------------------------------
    schema_anchor = "    # Performance indexes for frequently used app actions"

    schema = r'''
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

'''

    main = require_once(
        main, schema_anchor, schema + schema_anchor,
        "Comment interaction database tables"
    )

    # ---------------------------------------------------------
    # 2. COMMENT POST ROUTE, COMMENT PAGE AND NEW AJAX ROUTES
    # ---------------------------------------------------------
    route_start = main.find(
        "@app.route('/comment/<int:video_id>', methods=['POST'])"
    )

    if route_start < 0:
        raise RuntimeError("Could not locate the existing comment route.")

    page_marker = "@app.route('/comments_page/<int:video_id>')"
    page_start = main.find(page_marker, route_start)

    if page_start < 0:
        raise RuntimeError("Could not locate the comments page route.")

    page_end_marker = "# ===== END NEW ====="
    page_end = main.find(page_end_marker, page_start)

    if page_end < 0:
        raise RuntimeError("Could not locate the end of the comments page section.")

    page_end += len(page_end_marker)

    new_routes = r'''@app.route('/comment/<int:video_id>', methods=['POST'])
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

    if not text:
        return jsonify({
            'status': 'error',
            'message': 'Comment cannot be empty'
        }), 400

    if len(text) > 1000:
        return jsonify({
            'status': 'error',
            'message': 'Comment is too long.'
        }), 400

    timestamp = time.time()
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

        c.execute("""
            INSERT INTO comments
                (video_id, username, comment, timestamp)
            VALUES (%s, %s, %s, %s)
            RETURNING id
        """, (
            video_id,
            current_user.username,
            text,
            timestamp
        ))

        comment_id = c.fetchone()['id']
        owner = owner_row['username']

        conn.commit()
        conn.close()

        if owner:
            create_notification(
                owner,
                current_user.username,
                'comment',
                video_id,
                f'{current_user.username} commented on your video'
            )

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({
                'status': 'success',
                'id': comment_id,
                'username': current_user.username,
                'comment': text,
                'timestamp': timestamp
            })

        return redirect(request.referrer or '/')

    except Exception:
        conn.rollback()
        conn.close()
        raise


@app.route('/comments_page/<int:video_id>')
@login_required
def comments_page(video_id):
    conn = get_db()
    c = conn.cursor()

    try:
        c.execute("""
            SELECT *
            FROM comments
            WHERE video_id=%s
            ORDER BY timestamp DESC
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
            comment_replies=comment_replies
        )

    except Exception:
        conn.close()
        raise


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

# ===== END BATCH 9A COMMENT ROUTES ====='''

    main = main[:route_start] + new_routes + main[page_end:]

    # ---------------------------------------------------------
    # 3. COMPLETE COMMENTS PAGE TEMPLATE
    # ---------------------------------------------------------
    new_template = r'''{% extends "base.html" %}
{% block content %}

<style>
.comment-page {
    max-width: 680px;
    margin: 0 auto;
    padding: 20px 15px 100px;
    color: #f5f5fa;
}
.comment-heading {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 18px;
}
.comment-heading h2 {
    margin: 0;
    font-size: 22px;
}
.comment-total {
    color: #a99bff;
    font-size: 14px;
}
.comment-video {
    width: 100%;
    max-height: 440px;
    object-fit: contain;
    background: #080810;
    border-radius: 16px;
}
.comment-caption {
    color: #d5d3df;
    line-height: 1.6;
    margin: 15px 0 20px;
}
.comment-compose {
    display: flex;
    gap: 9px;
    margin: 20px 0;
}
.comment-compose input,
.reply-form input {
    min-width: 0;
    flex: 1;
    background: #171622;
    border: 1px solid #302c42;
    border-radius: 12px;
    color: white;
    padding: 12px;
    outline: none;
}
.comment-compose input:focus,
.reply-form input:focus {
    border-color: #8870ff;
}
.comment-compose button,
.reply-form button {
    background: #8065f5;
    color: white;
    border: 0;
    border-radius: 11px;
    padding: 0 17px;
    font-weight: 700;
}
.comment-compose button:disabled,
.reply-form button:disabled,
.comment-like:disabled {
    opacity: .55;
}
.comment-status {
    min-height: 18px;
    color: #aaa4bd;
    font-size: 12px;
}
.comment-card {
    background: linear-gradient(145deg, #171622, #111019);
    border: 1px solid #292638;
    border-radius: 15px;
    padding: 14px;
    margin: 12px 0;
}
.comment-author {
    font-weight: 700;
    color: #f4f0ff;
}
.comment-time {
    color: #858195;
    font-size: 11px;
    margin-left: 8px;
}
.comment-message {
    color: #e0deea;
    line-height: 1.55;
    overflow-wrap: anywhere;
    margin: 10px 0;
}
.comment-actions {
    display: flex;
    align-items: center;
    gap: 17px;
    flex-wrap: wrap;
}
.comment-like,
.comment-reply-toggle,
.comment-report {
    background: transparent;
    border: 0;
    color: #aaa5bd;
    font-size: 12px;
    text-decoration: none;
    cursor: pointer;
    padding: 5px 0;
}
.comment-like.liked {
    color: #a88dff;
    font-weight: 700;
}
.comment-reply-toggle {
    color: #a99bff;
}
.comment-report {
    color: #aaa5bd;
}
.reply-form {
    display: none;
    gap: 8px;
    margin-top: 12px;
}
.reply-form.visible {
    display: flex;
}
.reply-list {
    margin: 12px 0 0 13px;
    padding-left: 13px;
    border-left: 2px solid #39304e;
}
.reply-item {
    background: #1d1b29;
    border-radius: 10px;
    padding: 10px;
    margin: 8px 0;
}
.reply-message {
    color: #d8d5e5;
    margin: 6px 0 0;
    font-size: 13px;
    overflow-wrap: anywhere;
}
.reply-status {
    color: #aaa4bd;
    font-size: 11px;
    margin-top: 7px;
}
@media(max-width:480px) {
    .comment-page { padding: 15px 12px 90px; }
    .comment-compose button { padding: 0 13px; }
}
</style>

<div class="comment-page">

    <div class="comment-heading">
        <h2>Conversation</h2>
        <span class="comment-total">
            <span id="comment-count">{{ comments|length }}</span> comments
        </span>
    </div>

    {% if video['type'] == 'image' %}
        <img class="comment-video" src="{{ video['video'] }}" alt="Post">
    {% else %}
        <video
            class="comment-video"
            src="{{ video['video'] }}"
            poster="{{ video['cover'] or '' }}"
            controls
            playsinline
            preload="metadata">
        </video>
    {% endif %}

    <p class="comment-caption">
        <b>@{{ video['username'] }}</b>: {{ video['caption'] }}
    </p>

    <form
        id="comment-form"
        class="comment-compose"
        method="POST"
        action="/comment/{{ video['id'] }}">

        <input
            type="hidden"
            name="csrf_token"
            value="{{ csrf_token() }}">

        <input
            name="comment"
            id="comment-input"
            maxlength="1000"
            placeholder="Share your thoughts..."
            required>

        <button type="submit" id="comment-submit">Post</button>
    </form>

    <p id="comment-status" class="comment-status" role="status"></p>

    <div id="comments-list">

        {% for c in comments %}
            {% set reaction = comment_reactions.get(c['id'], {}) %}
            {% set replies = comment_replies.get(c['id'], []) %}

            <article class="comment-card" data-comment-id="{{ c['id'] }}">

                <div>
                    <span class="comment-author">@{{ c['username'] }}</span>
                    <span class="comment-time">
                        {{ c['timestamp']|datetimeformat }}
                    </span>
                </div>

                <p class="comment-message">{{ c['comment'] }}</p>

                <div class="comment-actions">

                    <button
                        type="button"
                        class="comment-like {% if reaction.get('liked', false) %}liked{% endif %}"
                        data-comment-id="{{ c['id'] }}"
                        data-liked="{{ 'true' if reaction.get('liked', false) else 'false' }}">
                        <span class="like-symbol">
                            {{ '♥' if reaction.get('liked', false) else '♡' }}
                        </span>
                        <span class="like-count">
                            {{ reaction.get('count', 0) }}
                        </span>
                        Like
                    </button>

                    <button
                        type="button"
                        class="comment-reply-toggle">
                        Reply
                    </button>

                    {% if c['username'] != current_user.username %}
                        <a
                            class="comment-report"
                            href="{{ url_for('report_comment', comment_id=c['id']) }}">
                            Report
                        </a>
                    {% endif %}

                </div>

                <form
                    class="reply-form"
                    data-comment-id="{{ c['id'] }}">

                    <input
                        type="hidden"
                        name="csrf_token"
                        value="{{ csrf_token() }}">

                    <input
                        name="reply"
                        maxlength="500"
                        placeholder="Write a reply..."
                        required>

                    <button type="submit">Send</button>
                </form>

                <div class="reply-status" aria-live="polite"></div>

                <div class="reply-list">
                    {% for r in replies %}
                        <div class="reply-item">
                            <span class="comment-author">@{{ r['username'] }}</span>
                            <span class="comment-time">
                                {{ r['timestamp']|datetimeformat }}
                            </span>
                            <p class="reply-message">{{ r['reply'] }}</p>
                        </div>
                    {% endfor %}
                </div>

            </article>

        {% else %}
            <p id="no-comments" style="color:#888;text-align:center;padding:25px">
                No comments yet. Start the conversation!
            </p>
        {% endfor %}

    </div>
</div>

<script>
(function () {
    const csrfToken =
        document.querySelector('meta[name="csrf-token"]')?.content || '';

    const list = document.getElementById('comments-list');
    const commentForm = document.getElementById('comment-form');
    const commentInput = document.getElementById('comment-input');
    const commentButton = document.getElementById('comment-submit');
    const commentStatus = document.getElementById('comment-status');
    const commentCount = document.getElementById('comment-count');

    function makeReplyElement(data) {
        const item = document.createElement('div');
        item.className = 'reply-item';

        const author = document.createElement('span');
        author.className = 'comment-author';
        author.textContent = '@' + data.username;

        const message = document.createElement('p');
        message.className = 'reply-message';
        message.textContent = data.reply;

        item.append(author, message);
        return item;
    }

    function makeCommentElement(data) {
        const card = document.createElement('article');
        card.className = 'comment-card';
        card.dataset.commentId = data.id;

        const author = document.createElement('span');
        author.className = 'comment-author';
        author.textContent = '@' + data.username;

        const time = document.createElement('span');
        time.className = 'comment-time';
        time.textContent = new Date(
            data.timestamp * 1000
        ).toLocaleString();

        const heading = document.createElement('div');
        heading.append(author, time);

        const message = document.createElement('p');
        message.className = 'comment-message';
        message.textContent = data.comment;

        const actions = document.createElement('div');
        actions.className = 'comment-actions';

        const like = document.createElement('button');
        like.type = 'button';
        like.className = 'comment-like';
        like.dataset.commentId = data.id;
        like.dataset.liked = 'false';

        const symbol = document.createElement('span');
        symbol.className = 'like-symbol';
        symbol.textContent = '♡';

        const total = document.createElement('span');
        total.className = 'like-count';
        total.textContent = '0';

        like.append(symbol, total, document.createTextNode(' Like'));

        const replyToggle = document.createElement('button');
        replyToggle.type = 'button';
        replyToggle.className = 'comment-reply-toggle';
        replyToggle.textContent = 'Reply';

        const report = document.createElement('a');
        report.className = 'comment-report';
        report.href = '/report/comment/' + data.id;
        report.textContent = 'Report';

        actions.append(like, replyToggle, report);

        const replyForm = document.createElement('form');
        replyForm.className = 'reply-form';
        replyForm.dataset.commentId = data.id;

        const hidden = document.createElement('input');
        hidden.type = 'hidden';
        hidden.name = 'csrf_token';
        hidden.value = csrfToken;

        const replyInput = document.createElement('input');
        replyInput.name = 'reply';
        replyInput.maxLength = 500;
        replyInput.placeholder = 'Write a reply...';
        replyInput.required = true;

        const send = document.createElement('button');
        send.type = 'submit';
        send.textContent = 'Send';

        replyForm.append(hidden, replyInput, send);

        const status = document.createElement('div');
        status.className = 'reply-status';

        const replies = document.createElement('div');
        replies.className = 'reply-list';

        card.append(
            heading,
            message,
            actions,
            replyForm,
            status,
            replies
        );

        return card;
    }

    // Post a new top-level comment.
    commentForm.addEventListener('submit', async function (event) {
        event.preventDefault();

        const text = commentInput.value.trim();
        if (!text) return;

        commentButton.disabled = true;
        commentStatus.textContent = 'Posting...';

        try {
            const response = await fetch(commentForm.action, {
                method: 'POST',
                body: new FormData(commentForm),
                headers: {
                    'X-Requested-With': 'XMLHttpRequest',
                    'X-CSRFToken': csrfToken
                }
            });

            const data = await response.json();

            if (!response.ok || data.status !== 'success') {
                throw new Error(data.message || 'Could not post comment.');
            }

            document.getElementById('no-comments')?.remove();

            list.prepend(makeCommentElement(data));

            commentCount.textContent =
                Number(commentCount.textContent) + 1;

            commentInput.value = '';
            commentStatus.textContent = 'Comment posted!';

        } catch (error) {
            commentStatus.textContent = error.message;
        } finally {
            commentButton.disabled = false;
        }
    });

    // Event delegation handles both existing and newly added comments.
    list.addEventListener('click', async function (event) {
        const replyToggle = event.target.closest('.comment-reply-toggle');

        if (replyToggle) {
            const card = replyToggle.closest('.comment-card');
            const form = card.querySelector('.reply-form');

            form.classList.toggle('visible');

            if (form.classList.contains('visible')) {
                form.querySelector('input[name="reply"]').focus();
            }
            return;
        }

        const likeButton = event.target.closest('.comment-like');

        if (!likeButton) return;

        if (likeButton.disabled) return;

        const card = likeButton.closest('.comment-card');
        const commentId = likeButton.dataset.commentId;

        const previousLiked = likeButton.dataset.liked === 'true';
        const countElement = likeButton.querySelector('.like-count');
        const symbol = likeButton.querySelector('.like-symbol');

        const previousCount = Number(countElement.textContent);

        // Optimistic update for a fast response.
        const nextLiked = !previousLiked;

        likeButton.dataset.liked = String(nextLiked);
        likeButton.classList.toggle('liked', nextLiked);
        symbol.textContent = nextLiked ? '♥' : '♡';
        countElement.textContent = Math.max(
            0,
            previousCount + (nextLiked ? 1 : -1)
        );

        likeButton.disabled = true;

        try {
            const response = await fetch(
                '/comment/' + commentId + '/like',
                {
                    method: 'POST',
                    headers: {
                        'X-CSRFToken': csrfToken,
                        'X-Requested-With': 'XMLHttpRequest'
                    }
                }
            );

            const data = await response.json();

            if (!response.ok || data.status !== 'success') {
                throw new Error(data.message || 'Reaction failed.');
            }

            likeButton.dataset.liked = String(data.liked);
            likeButton.classList.toggle('liked', data.liked);
            symbol.textContent = data.liked ? '♥' : '♡';
            countElement.textContent = data.count;

        } catch (error) {
            likeButton.dataset.liked = String(previousLiked);
            likeButton.classList.toggle('liked', previousLiked);
            symbol.textContent = previousLiked ? '♥' : '♡';
            countElement.textContent = previousCount;
        } finally {
            likeButton.disabled = false;
        }
    });

    // Submit replies without reloading the page.
    list.addEventListener('submit', async function (event) {
        const form = event.target.closest('.reply-form');
        if (!form) return;

        event.preventDefault();

        const input = form.querySelector('input[name="reply"]');
        const button = form.querySelector('button');
        const card = form.closest('.comment-card');
        const status = card.querySelector('.reply-status');
        const replyList = card.querySelector('.reply-list');

        const text = input.value.trim();
        if (!text) return;

        button.disabled = true;
        status.textContent = 'Sending...';

        try {
            const response = await fetch(
                '/comment/' + form.dataset.commentId + '/reply',
                {
                    method: 'POST',
                    body: new FormData(form),
                    headers: {
                        'X-CSRFToken': csrfToken,
                        'X-Requested-With': 'XMLHttpRequest'
                    }
                }
            );

            const data = await response.json();

            if (!response.ok || data.status !== 'success') {
                throw new Error(data.message || 'Could not send reply.');
            }

            replyList.append(makeReplyElement(data));
            input.value = '';
            status.textContent = 'Reply sent!';

        } catch (error) {
            status.textContent = error.message;
        } finally {
            button.disabled = false;
        }
    });
})();
</script>

{% endblock %}
'''

    TEMPLATE.write_text(new_template)

    # ---------------------------------------------------------
    # 4. SAVE MAIN FILE AND VERIFY PYTHON SYNTAX
    # ---------------------------------------------------------
    MAIN.write_text(main)

    import py_compile
    py_compile.compile(str(MAIN), doraise=True)

    # Verify key routes and database tables are present.
    checks = {
        "comment_likes table": "CREATE TABLE IF NOT EXISTS comment_likes",
        "comment_replies table": "CREATE TABLE IF NOT EXISTS comment_replies",
        "comment reaction route": "def comment_like(comment_id):",
        "comment reply route": "def comment_reply(comment_id):",
        "comment page route": "def comments_page(video_id):",
        "CSRF validation": "validate_csrf(request.form.get('csrf_token', ''))",
    }

    for label, marker in checks.items():
        if marker not in main:
            raise RuntimeError("Verification failed: " + label)

    template_checks = [
        "comment-like",
        "reply-form",
        "comment-reply-toggle",
        "report_comment",
        "X-CSRFToken"
    ]

    for marker in template_checks:
        if marker not in new_template:
            raise RuntimeError("Template verification failed: " + marker)

    print()
    print("==============================================")
    print("MINITIK BATCH 9A PATCH APPLIED SUCCESSFULLY")
    print("==============================================")
    print("Backup:", backup_dir)
    print()
    print("Verified:")
    print("- Separate comment reaction table")
    print("- Separate comment replies table")
    print("- Comment like/unlike AJAX route")
    print("- Comment reply AJAX route")
    print("- CSRF validation")
    print("- Existing comment reporting link")
    print("- Existing comment posting workflow")
    print("- Python syntax")
    print()
    print("Database tables will be created by init_db()")
    print("when the application starts.")
    print("==============================================")

except Exception as error:
    shutil.copy2(backup_dir / "main.py", MAIN)
    shutil.copy2(backup_dir / "comments.html", TEMPLATE)
    print()
    print("PATCH FAILED:", error)
    print("Original files restored from:", backup_dir)
    sys.exit(1)
