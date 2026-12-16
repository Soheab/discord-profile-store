"""Add accent_color and profile_effect_id to guild_profiles.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-15 12:35:00
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add accent colour and profile effect columns to per-server layouts."""
    op.add_column("guild_profiles", sa.Column("accent_color", sa.String(length=7), nullable=True))
    op.add_column("guild_profiles", sa.Column("profile_effect_id", sa.String(length=20), nullable=True))


def downgrade() -> None:
    """Drop accent colour and profile effect columns from per-server layouts."""
    op.drop_column("guild_profiles", "profile_effect_id")
    op.drop_column("guild_profiles", "accent_color")
