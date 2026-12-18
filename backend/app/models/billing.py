from datetime import datetime
from typing import Optional
from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TenantScopedMixin, TimestampMixin, new_uuid


class SubscriptionPlan(Base, TimestampMixin):
    """Super Admin configurable plans — zero hardcoded pricing in business logic."""

    __tablename__ = "subscription_plans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)  # free_trial, basic, professional, enterprise
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    monthly_price_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    annual_price_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="usd", nullable=False)

    max_users: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    max_workspaces: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    max_niches: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    monthly_ai_credits: Mapped[int] = mapped_column(Integer, default=200, nullable=False)
    max_short_form_videos: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    max_long_form_videos: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    storage_limit_mb: Mapped[int] = mapped_column(Integer, default=2048, nullable=False)
    max_social_accounts: Mapped[int] = mapped_column(Integer, default=2, nullable=False)

    feature_flags: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    stripe_price_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Subscription(Base, TenantScopedMixin):
    __tablename__ = "subscriptions"
    __table_args__ = (
        Index("ix_subscriptions_tenant_status", "tenant_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    plan_id: Mapped[str] = mapped_column(String(36), ForeignKey("subscription_plans.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="trialing", nullable=False)  # trialing, active, past_due, canceled, expired
    billing_cycle: Mapped[str] = mapped_column(String(16), default="monthly", nullable=False)
    stripe_customer_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    stripe_subscription_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    current_period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    current_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    short_form_used_this_period: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    long_form_used_this_period: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class Payment(Base, TenantScopedMixin):
    __tablename__ = "payments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    subscription_id: Mapped[str] = mapped_column(String(36), ForeignKey("subscriptions.id", ondelete="CASCADE"), nullable=False)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="usd", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="succeeded", nullable=False)
    provider: Mapped[str] = mapped_column(String(32), default="stripe", nullable=False)
    external_payment_id: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    invoice_number: Mapped[str] = mapped_column(String(64), nullable=False)
    invoice_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class AICreditBalance(Base, TenantScopedMixin):
    __tablename__ = "ai_credit_balances"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    available_credits: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reserved_credits: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    lifetime_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class UsageTransaction(Base, TenantScopedMixin):
    __tablename__ = "usage_transactions"
    __table_args__ = (
        Index("ix_usage_tx_tenant_created", "tenant_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    credit_balance_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ai_credit_balances.id", ondelete="CASCADE"), nullable=False
    )
    tx_type: Mapped[str] = mapped_column(String(32), nullable=False)  # reserve, commit, release, monthly_reset, topup, admin_adjust
    credits_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    action_name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider_name: Mapped[str] = mapped_column(String(64), default="internal", nullable=False)
    reference_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
