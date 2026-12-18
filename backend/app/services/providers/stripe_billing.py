from typing import Any, Dict
import stripe

from app.core.config import get_settings
from app.core.exceptions import ProviderConfigurationError


class StripeBillingClient:
    """Real Stripe Checkout & Webhook verification integration."""

    def _configure(self) -> None:
        key = get_settings().STRIPE_SECRET_KEY
        if not key:
            raise ProviderConfigurationError(
                "stripe",
                "Stripe secret key is not configured.",
                "Set STRIPE_SECRET_KEY and STRIPE_WEBHOOK_SECRET in environment variables.",
            )
        stripe.api_key = key

    def create_checkout_session(
        self,
        *,
        tenant_id: str,
        plan_id: str,
        stripe_price_id: str,
        customer_email: str,
        success_url: str,
        cancel_url: str,
    ) -> Dict[str, Any]:
        self._configure()
        if not stripe_price_id:
            raise ProviderConfigurationError(
                "stripe",
                "Selected subscription plan does not have a Stripe Price ID configured.",
                "Super Admin must set stripe_price_id on the plan in Admin -> Plan Configuration.",
            )
        session = stripe.checkout.Session.create(
            mode="subscription",
            customer_email=customer_email,
            line_items=[{"price": stripe_price_id, "quantity": 1}],
            success_url=success_url,
            cancel_url=cancel_url,
            metadata={"tenant_id": tenant_id, "plan_id": plan_id},
        )
        return {"checkout_session_id": session.id, "checkout_url": session.url}

    def verify_webhook_event(self, payload: bytes, sig_header: str) -> Dict[str, Any]:
        self._configure()
        secret = get_settings().STRIPE_WEBHOOK_SECRET
        if not secret:
            raise ProviderConfigurationError("stripe", "STRIPE_WEBHOOK_SECRET is not configured.")
        event = stripe.Webhook.construct_event(payload=payload, sig_header=sig_header, secret=secret)
        return dict(event)


stripe_client = StripeBillingClient()
