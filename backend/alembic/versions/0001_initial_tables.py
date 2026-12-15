"""initial tables"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def created_at() -> sa.Column:
    return sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False)


def user_id() -> list:
    return [sa.Column('user_id', sa.Integer(), nullable=False),
            sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE')]


def upgrade() -> None:
    op.create_table(
        'users',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('email', sa.String(254), nullable=False, unique=True),
        sa.Column('name', sa.String(80), nullable=False),
        sa.Column('password_hash', sa.String(100), nullable=False),
        sa.Column('timezone', sa.String(64), nullable=False),
        sa.Column('default_leads', sa.ARRAY(sa.Integer()), nullable=False),
        sa.Column('summary_enabled', sa.Boolean(), nullable=False),
        sa.Column('summary_hour', sa.SmallInteger(), nullable=False),
        created_at(),
        sa.CheckConstraint('email = lower(email)', name='ck_users_email_lower'),
        sa.CheckConstraint('summary_hour BETWEEN 0 AND 23', name='ck_users_summary_hour'),
    )
    op.create_table(
        'daily_summaries',
        sa.Column('id', sa.Integer(), primary_key=True),
        *user_id(),
        sa.Column('day', sa.Date(), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('provider', sa.String(20), nullable=False),
        created_at(),
        sa.UniqueConstraint('user_id', 'day', name='uq_summary_user_day'),
    )
    op.create_table(
        'login_attempts',
        sa.Column('id', sa.Integer(), primary_key=True),
        *user_id(),
        sa.Column('success', sa.Boolean(), nullable=False),
        created_at(),
    )
    op.create_index('ix_login_attempts_user_created', 'login_attempts', ['user_id', 'created_at'])
    op.create_table(
        'push_subscriptions',
        sa.Column('id', sa.Integer(), primary_key=True),
        *user_id(),
        sa.Column('endpoint', sa.Text(), nullable=False, unique=True),
        sa.Column('p256dh', sa.String(200), nullable=False),
        sa.Column('auth', sa.String(100), nullable=False),
        created_at(),
    )
    op.create_index('ix_push_subscriptions_user_id', 'push_subscriptions', ['user_id'])
    op.create_table(
        'screenshots',
        sa.Column('id', sa.Integer(), primary_key=True),
        *user_id(),
        sa.Column('file_path', sa.String(255), nullable=False, unique=True),
        sa.Column('original_name', sa.String(255), nullable=False),
        sa.Column('mime', sa.String(20), nullable=False),
        sa.Column('size_bytes', sa.BigInteger(), nullable=False),
        sa.Column('sha256', sa.String(64), nullable=False),
        sa.Column('status', sa.String(12), nullable=False),
        sa.Column('provider', sa.String(20)),
        sa.Column('raw_ai', postgresql.JSONB()),
        sa.Column('error', sa.Text()),
        created_at(),
        sa.CheckConstraint("mime IN ('image/png', 'image/jpeg')", name='ck_screenshots_mime'),
        sa.CheckConstraint("status IN ('queued', 'processing', 'ready', 'failed')", name='ck_screenshots_status'),
        sa.UniqueConstraint('user_id', 'sha256', name='uq_screenshots_user_image'),
    )
    op.create_index('ix_screenshots_user_created', 'screenshots', ['user_id', 'created_at'])
    op.create_table(
        'items',
        sa.Column('id', sa.Integer(), primary_key=True),
        *user_id(),
        sa.Column('screenshot_id', sa.Integer(), sa.ForeignKey('screenshots.id', ondelete='CASCADE')),
        sa.Column('exam_id', sa.Integer(), sa.ForeignKey('items.id', ondelete='CASCADE')),
        sa.Column('category', sa.String(10), nullable=False),
        sa.Column('urgency', sa.String(6), nullable=False),
        sa.Column('status', sa.String(10), nullable=False),
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('location', sa.String(200), nullable=False),
        sa.Column('date', sa.Date()),
        sa.Column('start_time', sa.Time()),
        sa.Column('end_time', sa.Time()),
        sa.Column('starts_at', sa.DateTime(timezone=True)),
        sa.Column('suggested_date', sa.Date()),
        sa.Column('suggestion_reason', sa.Text(), nullable=False),
        created_at(),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("category IN ('event', 'task', 'exam', 'deadline', 'other', 'study')",
                           name='ck_items_category'),
        sa.CheckConstraint("urgency IN ('low', 'medium', 'high')", name='ck_items_urgency'),
        sa.CheckConstraint("status IN ('draft', 'inbox', 'scheduled', 'done', 'rejected')", name='ck_items_status'),
        sa.CheckConstraint('length(trim(title)) > 0', name='ck_items_title'),
        sa.CheckConstraint("status <> 'scheduled' OR date IS NOT NULL", name='ck_items_scheduled_date'),
        sa.CheckConstraint('start_time IS NULL OR date IS NOT NULL', name='ck_items_time_needs_date'),
        sa.CheckConstraint('end_time IS NULL OR (start_time IS NOT NULL AND end_time > start_time)',
                           name='ck_items_end_after_start'),
    )
    op.create_index('ix_items_exam_id', 'items', ['exam_id'])
    op.create_index('ix_items_screenshot_id', 'items', ['screenshot_id'])
    op.create_index('ix_items_user_status_date', 'items', ['user_id', 'status', 'date'])
    op.create_table(
        'reminders',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('item_id', sa.Integer(), sa.ForeignKey('items.id', ondelete='CASCADE'), nullable=False),
        sa.Column('kind', sa.String(6), nullable=False),
        sa.Column('lead_minutes', sa.Integer()),
        sa.Column('due_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('status', sa.String(8), nullable=False),
        sa.Column('sent_at', sa.DateTime(timezone=True)),
        sa.CheckConstraint("kind IN ('lead', 'snooze')", name='ck_reminders_kind'),
        sa.CheckConstraint("status IN ('pending', 'sent', 'skipped')", name='ck_reminders_status'),
    )
    op.create_index('ix_reminders_item_id', 'reminders', ['item_id'])
    op.create_index('ix_reminders_due', 'reminders', ['due_at'], postgresql_where=sa.text("status = 'pending'"))
    op.create_table(
        'notifications',
        sa.Column('id', sa.Integer(), primary_key=True),
        *user_id(),
        sa.Column('item_id', sa.Integer(), sa.ForeignKey('items.id', ondelete='CASCADE')),
        sa.Column('reminder_id', sa.Integer(), sa.ForeignKey('reminders.id', ondelete='SET NULL'), unique=True),
        sa.Column('kind', sa.String(10), nullable=False),
        sa.Column('title', sa.String(250), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('read_at', sa.DateTime(timezone=True)),
        created_at(),
    )
    op.create_index('ix_notifications_user_created', 'notifications', ['user_id', 'created_at'])


def downgrade() -> None:
    for table in ('notifications', 'reminders', 'items', 'screenshots', 'push_subscriptions',
                  'login_attempts', 'daily_summaries', 'users'):
        op.drop_table(table)
