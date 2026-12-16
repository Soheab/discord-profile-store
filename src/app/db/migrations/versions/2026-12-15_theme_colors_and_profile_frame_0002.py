"""Add theme_colors and profile_frame_sku_id to profiles and guild_profiles.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-15 12:30:00
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy import Integer
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add profile theme colours and profile frame SKU columns."""
    for table in ("profiles", "guild_profiles"):
        op.add_column(table, sa.Column("theme_colors", postgresql.ARRAY(Integer()), nullable=True))
        op.add_column(table, sa.Column("profile_frame_sku_id", sa.String(length=20), nullable=True))


def downgrade() -> None:
    """Drop profile theme colours and profile frame SKU columns."""
    for table in ("guild_profiles", "profiles"):
        op.drop_column(table, "profile_frame_sku_id")
        op.drop_column(table, "theme_colors")
