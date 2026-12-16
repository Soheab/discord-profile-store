"""Initial schema.

Revision ID: 0001
Revises:
Create Date: 2026-12-14 21:38:06
"""

import sqlalchemy as sa
from advanced_alchemy.types import DateTimeUTC
from alembic import op
from sqlalchemy import Integer, Text
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create every table."""
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("discord_id", sa.String(length=20), nullable=False),
        sa.Column("username", sa.String(length=32), nullable=False),
        sa.Column("global_name", sa.String(length=32), nullable=True),
        sa.Column("avatar_hash", sa.String(length=64), nullable=True),
        sa.Column("last_login_at", DateTimeUTC(timezone=True), nullable=True),
        sa.Column("created_at", DateTimeUTC(timezone=True), nullable=False),
        sa.Column("updated_at", DateTimeUTC(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("discord_id", name=op.f("uq_users_discord_id")),
    )
    op.create_table(
        "analytics_events",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("user_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=True),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("version", sa.SmallInteger(), nullable=False),
        sa.Column("properties", postgresql.JSONB(astext_type=Text()), nullable=False),
        sa.Column("occurred_at", DateTimeUTC(timezone=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_analytics_events_user_id_users"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_analytics_events")),
        sa.UniqueConstraint("idempotency_key", name=op.f("uq_analytics_events_idempotency_key")),
    )
    op.create_index("ix_analytics_events_name_time", "analytics_events", ["name", "occurred_at"], unique=False)
    op.create_index(op.f("ix_analytics_events_occurred_at"), "analytics_events", ["occurred_at"], unique=False)
    op.create_index(op.f("ix_analytics_events_user_id"), "analytics_events", ["user_id"], unique=False)
    op.create_table(
        "consents",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("user_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column(
            "category", sa.Enum("GOOGLE_ADS", name="consentcategory", native_enum=False, length=32), nullable=False
        ),
        sa.Column("granted", sa.Boolean(), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("created_at", DateTimeUTC(timezone=True), nullable=False),
        sa.Column("updated_at", DateTimeUTC(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_consents_user_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_consents")),
        sa.UniqueConstraint("user_id", "category", name=op.f("uq_consents_user_id")),
    )
    op.create_table(
        "discord_credentials",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("user_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("encrypted_token", sa.LargeBinary(), nullable=False),
        sa.Column("nonce", sa.LargeBinary(), nullable=False),
        sa.Column("key_version", sa.SmallInteger(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("UNKNOWN", "VALID", "INVALID", "UNDECRYPTABLE", name="tokenstatus", native_enum=False, length=16),
            nullable=False,
        ),
        sa.Column("validated_at", DateTimeUTC(timezone=True), nullable=True),
        sa.Column("created_at", DateTimeUTC(timezone=True), nullable=False),
        sa.Column("updated_at", DateTimeUTC(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_discord_credentials_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_discord_credentials")),
        sa.UniqueConstraint("user_id", name=op.f("uq_discord_credentials_user_id")),
    )
    op.create_table(
        "guild_profiles",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("user_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("guild_id", sa.String(length=20), nullable=False),
        sa.Column("nick", sa.String(length=32), nullable=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("is_applied", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("avatar", sa.LargeBinary(), nullable=True),
        sa.Column("banner", sa.LargeBinary(), nullable=True),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column("pronouns", sa.String(length=40), nullable=True),
        sa.Column("nameplate_sku_id", sa.String(length=20), nullable=True),
        sa.Column("nameplate_asset", sa.Text(), nullable=True),
        sa.Column("nameplate_label", sa.Text(), nullable=True),
        sa.Column("avatar_decoration_sku_id", sa.String(length=20), nullable=True),
        sa.Column("avatar_decoration_asset", sa.Text(), nullable=True),
        sa.Column("display_name_font_id", sa.Integer(), nullable=True),
        sa.Column("display_name_effect_id", sa.Integer(), nullable=True),
        sa.Column("display_name_colors", postgresql.ARRAY(Integer()), server_default="{}", nullable=False),
        sa.Column("created_at", DateTimeUTC(timezone=True), nullable=False),
        sa.Column("updated_at", DateTimeUTC(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_guild_profiles_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_guild_profiles")),
    )
    op.create_index("ix_guild_profiles_user_guild", "guild_profiles", ["user_id", "guild_id"], unique=False)
    op.create_index(
        "uq_guild_profiles_applied",
        "guild_profiles",
        ["user_id", "guild_id"],
        unique=True,
        postgresql_where=sa.text("is_applied"),
    )
    op.create_table(
        "legal_acceptances",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("user_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column(
            "document",
            sa.Enum("TERMS", "PRIVACY", "TOKEN_DISCLOSURE", name="legaldocument", native_enum=False, length=32),
            nullable=False,
        ),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("accepted_at", DateTimeUTC(timezone=True), nullable=False),
        sa.Column("created_at", DateTimeUTC(timezone=True), nullable=False),
        sa.Column("updated_at", DateTimeUTC(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_legal_acceptances_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_legal_acceptances")),
        sa.UniqueConstraint("user_id", "document", name=op.f("uq_legal_acceptances_user_id")),
    )
    op.create_table(
        "profiles",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("user_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("username", sa.String(length=32), nullable=False),
        sa.Column("global_name", sa.String(length=32), nullable=True),
        sa.Column("avatar_decoration", sa.LargeBinary(), nullable=True),
        sa.Column("accent_color", sa.String(length=7), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("tag_guild_id", sa.String(length=20), nullable=True),
        sa.Column("tag_text", sa.String(length=8), nullable=True),
        sa.Column("tag_badge_url", sa.Text(), nullable=True),
        sa.Column("nameplate_palette", sa.String(length=32), nullable=True),
        sa.Column("nameplate_expires_at", sa.BigInteger(), nullable=True),
        sa.Column("profile_effect_id", sa.String(length=20), nullable=True),
        sa.Column("typing_indicator_style", postgresql.JSONB(astext_type=Text()), nullable=True),
        sa.Column("badges", postgresql.JSONB(astext_type=Text()), nullable=False),
        sa.Column("badge_settings", postgresql.JSONB(astext_type=Text()), nullable=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("is_applied", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("avatar", sa.LargeBinary(), nullable=True),
        sa.Column("banner", sa.LargeBinary(), nullable=True),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column("pronouns", sa.String(length=40), nullable=True),
        sa.Column("nameplate_sku_id", sa.String(length=20), nullable=True),
        sa.Column("nameplate_asset", sa.Text(), nullable=True),
        sa.Column("nameplate_label", sa.Text(), nullable=True),
        sa.Column("avatar_decoration_sku_id", sa.String(length=20), nullable=True),
        sa.Column("avatar_decoration_asset", sa.Text(), nullable=True),
        sa.Column("display_name_font_id", sa.Integer(), nullable=True),
        sa.Column("display_name_effect_id", sa.Integer(), nullable=True),
        sa.Column("display_name_colors", postgresql.ARRAY(Integer()), server_default="{}", nullable=False),
        sa.Column("created_at", DateTimeUTC(timezone=True), nullable=False),
        sa.Column("updated_at", DateTimeUTC(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_profiles_user_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_profiles")),
    )
    op.create_index(op.f("ix_profiles_user_id"), "profiles", ["user_id"], unique=False)
    op.create_index("uq_profiles_applied", "profiles", ["user_id"], unique=True, postgresql_where=sa.text("is_applied"))
    op.create_table(
        "user_guilds",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("user_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("guild_id", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("icon_hash", sa.String(length=64), nullable=True),
        sa.Column("created_at", DateTimeUTC(timezone=True), nullable=False),
        sa.Column("updated_at", DateTimeUTC(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_user_guilds_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_guilds")),
        sa.UniqueConstraint("user_id", "guild_id", name=op.f("uq_user_guilds_user_id")),
    )
    op.create_table(
        "user_sessions",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("user_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", DateTimeUTC(timezone=True), nullable=False),
        sa.Column("last_used_at", DateTimeUTC(timezone=True), nullable=False),
        sa.Column("created_at", DateTimeUTC(timezone=True), nullable=False),
        sa.Column("updated_at", DateTimeUTC(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_user_sessions_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_sessions")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_user_sessions_token_hash")),
    )
    op.create_index(op.f("ix_user_sessions_expires_at"), "user_sessions", ["expires_at"], unique=False)
    op.create_index(op.f("ix_user_sessions_user_id"), "user_sessions", ["user_id"], unique=False)


def downgrade() -> None:
    """Drop every table."""
    op.drop_table("user_sessions")
    op.drop_table("user_guilds")
    op.drop_table("profiles")
    op.drop_table("legal_acceptances")
    op.drop_table("guild_profiles")
    op.drop_table("discord_credentials")
    op.drop_table("consents")
    op.drop_table("analytics_events")
    op.drop_table("users")
