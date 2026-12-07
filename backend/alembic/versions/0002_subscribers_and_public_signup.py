"""subscribers and public signup

Revision ID: 0002_subscribers_and_public_signup
Revises: 0001_initial
Create Date: 2026-12-07
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0002_subscribers_and_public_signup"
down_revision: Union[str, Sequence[str], None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "watchers",
        sa.Column("allow_public_signup", sa.Boolean(), nullable=False, server_default=sa.false()),
    )

    op.create_table(
        "subscribers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("phone", sa.String(length=32), nullable=False),
        sa.Column("email", sa.String(length=180), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_subscribers_phone", "subscribers", ["phone"], unique=True)

    op.create_table(
        "watcher_subscriptions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("watcher_id", sa.Integer(), nullable=False),
        sa.Column("subscriber_id", sa.Integer(), nullable=False),
        sa.Column("target_date", sa.Date(), nullable=True),
        sa.Column("preferred_posts", sa.Text(), nullable=True),
        sa.Column("last_notified_value", sa.String(length=64), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["subscriber_id"], ["subscribers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["watcher_id"], ["watchers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_watcher_subscriptions_watcher_id", "watcher_subscriptions", ["watcher_id"], unique=False)
    op.create_index("ix_watcher_subscriptions_subscriber_id", "watcher_subscriptions", ["subscriber_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_watcher_subscriptions_subscriber_id", table_name="watcher_subscriptions")
    op.drop_index("ix_watcher_subscriptions_watcher_id", table_name="watcher_subscriptions")
    op.drop_table("watcher_subscriptions")
    op.drop_index("ix_subscribers_phone", table_name="subscribers")
    op.drop_table("subscribers")
    op.drop_column("watchers", "allow_public_signup")
