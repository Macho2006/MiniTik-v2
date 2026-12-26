BEGIN;

-- 1. SAVED POSTS AND VIDEOS
CREATE TABLE IF NOT EXISTS saved_posts (
    id BIGSERIAL PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content_type TEXT NOT NULL CHECK (content_type IN ('post','video')),
    content_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(user_id, content_type, content_id)
);

-- 2. FOLLOW REQUESTS
CREATE TABLE IF NOT EXISTS follow_requests (
    id BIGSERIAL PRIMARY KEY,
    requester_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    target_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending','accepted','rejected','cancelled')),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(requester_id, target_id),
    CHECK (requester_id <> target_id)
);

-- 3. BLOCKS
CREATE TABLE IF NOT EXISTS blocks (
    id BIGSERIAL PRIMARY KEY,
    blocker_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    blocked_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(blocker_id, blocked_id),
    CHECK (blocker_id <> blocked_id)
);

-- 4. MUTED USERS
CREATE TABLE IF NOT EXISTS mutes (
    id BIGSERIAL PRIMARY KEY,
    muter_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    muted_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(muter_id, muted_id),
    CHECK (muter_id <> muted_id)
);

-- 5. STORY VIEWS
CREATE TABLE IF NOT EXISTS story_views (
    id BIGSERIAL PRIMARY KEY,
    story_id INTEGER NOT NULL REFERENCES stories(id) ON DELETE CASCADE,
    viewer_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    viewed_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(story_id, viewer_id)
);

-- 6. STORY REPLIES
CREATE TABLE IF NOT EXISTS story_replies (
    id BIGSERIAL PRIMARY KEY,
    story_id INTEGER NOT NULL REFERENCES stories(id) ON DELETE CASCADE,
    sender_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    reply_text TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 7. HASHTAGS
CREATE TABLE IF NOT EXISTS hashtags (
    id BIGSERIAL PRIMARY KEY,
    tag TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 8. HASHTAG CONTENT RELATIONSHIPS
CREATE TABLE IF NOT EXISTS post_hashtags (
    id BIGSERIAL PRIMARY KEY,
    hashtag_id BIGINT NOT NULL REFERENCES hashtags(id) ON DELETE CASCADE,
    content_type TEXT NOT NULL CHECK (content_type IN ('post','video')),
    content_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(hashtag_id, content_type, content_id)
);

-- 9. USER MENTIONS
CREATE TABLE IF NOT EXISTS mentions (
    id BIGSERIAL PRIMARY KEY,
    mentioning_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    mentioned_user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content_type TEXT NOT NULL CHECK (content_type IN ('post','video','story','comment')),
    content_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 10. CONTENT SHARES
CREATE TABLE IF NOT EXISTS shares (
    id BIGSERIAL PRIMARY KEY,
    user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    content_type TEXT NOT NULL CHECK (content_type IN ('post','video')),
    content_id BIGINT NOT NULL,
    share_method TEXT DEFAULT 'link',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 11. REPORTS
CREATE TABLE IF NOT EXISTS reports (
    id BIGSERIAL PRIMARY KEY,
    reporter_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    target_type TEXT NOT NULL
        CHECK (target_type IN ('user','post','video','story','comment','message')),
    target_id TEXT NOT NULL,
    reason TEXT NOT NULL,
    details TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending','reviewing','resolved','dismissed')),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 12. APPEALS
CREATE TABLE IF NOT EXISTS appeals (
    id BIGSERIAL PRIMARY KEY,
    appellant_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    moderation_action_id BIGINT,
    reason TEXT NOT NULL,
    details TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending','reviewing','accepted','rejected')),
    reviewed_by TEXT REFERENCES users(id) ON DELETE SET NULL,
    reviewed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 13. MODERATION ACTIONS
CREATE TABLE IF NOT EXISTS moderation_actions (
    id BIGSERIAL PRIMARY KEY,
    actor_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    target_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    target_type TEXT NOT NULL,
    target_id TEXT,
    action_type TEXT NOT NULL,
    reason TEXT,
    expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Link appeals to moderation actions
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'appeals_moderation_action_fk'
    ) THEN
        ALTER TABLE appeals
        ADD CONSTRAINT appeals_moderation_action_fk
        FOREIGN KEY (moderation_action_id)
        REFERENCES moderation_actions(id)
        ON DELETE SET NULL;
    END IF;
END $$;

-- 14. CREATOR SUBSCRIPTIONS
CREATE TABLE IF NOT EXISTS subscriptions (
    id BIGSERIAL PRIMARY KEY,
    subscriber_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    creator_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending','active','cancelled','expired')),
    amount NUMERIC(12,2) NOT NULL CHECK (amount >= 0),
    currency TEXT NOT NULL DEFAULT 'USD',
    started_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    CHECK (subscriber_id <> creator_id)
);

-- 15. CREATOR TIPS
CREATE TABLE IF NOT EXISTS tips (
    id BIGSERIAL PRIMARY KEY,
    sender_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    creator_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    amount NUMERIC(12,2) NOT NULL CHECK (amount > 0),
    currency TEXT NOT NULL DEFAULT 'USD',
    payment_reference TEXT UNIQUE,
    payment_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (payment_status IN ('pending','successful','failed','refunded')),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    CHECK (sender_id IS NULL OR sender_id <> creator_id)
);

-- 16. ANALYTICS EVENTS
CREATE TABLE IF NOT EXISTS analytics_events (
    id BIGSERIAL PRIMARY KEY,
    user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    event_type TEXT NOT NULL,
    content_type TEXT,
    content_id BIGINT,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 17. FEATURE FLAGS
CREATE TABLE IF NOT EXISTS feature_flags (
    id BIGSERIAL PRIMARY KEY,
    flag_key TEXT NOT NULL UNIQUE,
    description TEXT,
    is_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    rollout_percentage INTEGER NOT NULL DEFAULT 0
        CHECK (rollout_percentage BETWEEN 0 AND 100),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- INDEXES
CREATE INDEX IF NOT EXISTS idx_saved_posts_user
ON saved_posts(user_id);

CREATE INDEX IF NOT EXISTS idx_follow_requests_target
ON follow_requests(target_id, status);

CREATE INDEX IF NOT EXISTS idx_blocks_blocker
ON blocks(blocker_id);

CREATE INDEX IF NOT EXISTS idx_mutes_muter
ON mutes(muter_id);

CREATE INDEX IF NOT EXISTS idx_story_views_story
ON story_views(story_id);

CREATE INDEX IF NOT EXISTS idx_story_replies_story
ON story_replies(story_id);

CREATE INDEX IF NOT EXISTS idx_post_hashtags_content
ON post_hashtags(content_type, content_id);

CREATE INDEX IF NOT EXISTS idx_mentions_mentioned
ON mentions(mentioned_user_id);

CREATE INDEX IF NOT EXISTS idx_shares_content
ON shares(content_type, content_id);

CREATE INDEX IF NOT EXISTS idx_reports_status
ON reports(status);

CREATE INDEX IF NOT EXISTS idx_appeals_status
ON appeals(status);

CREATE INDEX IF NOT EXISTS idx_moderation_target
ON moderation_actions(target_user_id);

CREATE INDEX IF NOT EXISTS idx_subscriptions_creator
ON subscriptions(creator_id, status);

CREATE INDEX IF NOT EXISTS idx_tips_creator
ON tips(creator_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_analytics_event
ON analytics_events(event_type, created_at DESC);

COMMIT;
