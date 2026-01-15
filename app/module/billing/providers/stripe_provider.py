"""
HOSPIGLOBAL - Stripe Payment Provider
======================================
Complete Stripe integration for:
    - One-time payments (Checkout Sessions)
    - Subscriptions (Recurring billing)
    - Customer management
    - Webhook handling

Stripe Products Architecture:
    - Each Plan in our DB corresponds to a Stripe Product
    - Each billing period is a Stripe Price
    - Each Tenant gets a Stripe Customer
"""

import logging
import hmac
import hashlib
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List, Tuple
from uuid import UUID

import stripe
from stripe import StripeError

# SignatureVerificationError is now at stripe.error in some versions
try:
    from stripe.error import SignatureVerificationError
except ImportError:
    SignatureVerificationError = stripe.error.SignatureVerificationError if hasattr(stripe, 'error') else Exception

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.core.config import settings
from app.module.billing.models import (
    Invoice, Payment, Subscription, PaymentMethod,
    InvoiceStatus, PaymentStatus, PaymentMethodType,
    SubscriptionStatus, BillingPeriod
)
from app.module.admin.models import Tenant, Plan

logger = logging.getLogger(__name__)


class StripeProvider:
    """
    Stripe payment provider.
    
    Handles all Stripe API interactions for payments and subscriptions.
    """
    
    def __init__(self):
        self.api_key = settings.STRIPE_SECRET_KEY
        self.webhook_secret = settings.STRIPE_WEBHOOK_SECRET
        self.publishable_key = settings.STRIPE_PUBLISHABLE_KEY
        
        if self.api_key:
            stripe.api_key = self.api_key
            logger.info("✅ Stripe initialized")
        else:
            logger.warning("⚠️ Stripe not configured - STRIPE_SECRET_KEY missing")
    
    @property
    def is_configured(self) -> bool:
        """Check if Stripe is properly configured."""
        return bool(self.api_key)
    
    def _ensure_configured(self):
        """Raise error if Stripe is not configured."""
        if not self.is_configured:
            raise ValueError("Stripe is not configured. Set STRIPE_SECRET_KEY.")
    
    # =========================================================================
    # CUSTOMER MANAGEMENT
    # =========================================================================
    
    async def get_or_create_customer(
        self,
        db: AsyncSession,
        tenant: Tenant
    ) -> str:
        """
        Get or create a Stripe Customer for a tenant.
        
        Returns:
            Stripe Customer ID (cus_xxx)
        """
        self._ensure_configured()
        
        # Check if tenant already has a Stripe customer
        # Stored in tenant.config_overrides["stripe_customer_id"]
        config = tenant.config_overrides or {}
        existing_customer_id = config.get("stripe_customer_id")
        
        if existing_customer_id:
            # Verify it still exists in Stripe
            try:
                customer = stripe.Customer.retrieve(existing_customer_id)
                if not customer.get("deleted"):
                    return existing_customer_id
            except StripeError:
                pass  # Customer doesn't exist, create new one
        
        # Get primary admin email
        from app.module.auth.models import User, UserRole
        admin = await db.scalar(
            select(User).where(
                User.tenant_id == tenant.id,
                User.role == UserRole.TENANT_ADMIN
            ).limit(1)
        )
        
        # Create new Stripe Customer
        customer = stripe.Customer.create(
            name=tenant.name,
            email=admin.email if admin else None,
            metadata={
                "tenant_id": str(tenant.id),
                "tenant_name": tenant.name
            }
        )
        
        # Store customer ID in tenant config
        config["stripe_customer_id"] = customer.id
        tenant.config_overrides = config
        await db.commit()
        
        logger.info(f"🆕 Stripe Customer created: {customer.id} for {tenant.name}")
        
        return customer.id
    
    # =========================================================================
    # ONE-TIME PAYMENTS (Checkout Sessions)
    # =========================================================================
    
    async def create_checkout_session(
        self,
        db: AsyncSession,
        invoice: Invoice,
        success_url: Optional[str] = None,
        cancel_url: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create a Stripe Checkout Session for invoice payment.
        
        Returns:
            {
                "session_id": "cs_xxx",
                "checkout_url": "https://checkout.stripe.com/...",
                "expires_at": datetime
            }
        """
        self._ensure_configured()
        
        # Get tenant and customer
        tenant = await db.get(Tenant, invoice.tenant_id)
        if not tenant:
            raise ValueError("Tenant not found")
        
        customer_id = await self.get_or_create_customer(db, tenant)
        
        # Build line items from invoice
        line_items = []
        for item in invoice.line_items:
            line_items.append({
                "price_data": {
                    "currency": invoice.currency.lower(),
                    "unit_amount": item.get("unit_price_cents", 0),
                    "product_data": {
                        "name": item.get("description", "Invoice Item"),
                    },
                },
                "quantity": item.get("quantity", 1),
            })
        
        # Default URLs
        base_url = settings.APP_URL
        success_url = success_url or f"{base_url}/billing/payment-success?session_id={{CHECKOUT_SESSION_ID}}"
        cancel_url = cancel_url or f"{base_url}/billing/invoices/{invoice.id}"
        
        # Create Checkout Session
        session = stripe.checkout.Session.create(
            customer=customer_id,
            payment_method_types=["card"],
            line_items=line_items,
            mode="payment",
            success_url=success_url,
            cancel_url=cancel_url,
            metadata={
                "invoice_id": str(invoice.id),
                "invoice_number": invoice.invoice_number,
                "tenant_id": str(invoice.tenant_id)
            },
            expires_at=int((datetime.utcnow() + timedelta(hours=24)).timestamp())
        )
        
        logger.info(f"💳 Checkout Session created: {session.id} for invoice {invoice.invoice_number}")
        
        return {
            "session_id": session.id,
            "checkout_url": session.url,
            "expires_at": datetime.fromtimestamp(session.expires_at)
        }
    
    async def create_payment_intent(
        self,
        db: AsyncSession,
        invoice: Invoice
    ) -> Dict[str, Any]:
        """
        Create a Stripe Payment Intent for custom payment flow.
        
        Use this for embedded payment forms (Stripe Elements).
        
        Returns:
            {
                "client_secret": "pi_xxx_secret_xxx",
                "payment_intent_id": "pi_xxx",
                "amount_cents": 4990,
                "currency": "usd"
            }
        """
        self._ensure_configured()
        
        tenant = await db.get(Tenant, invoice.tenant_id)
        customer_id = await self.get_or_create_customer(db, tenant)
        
        intent = stripe.PaymentIntent.create(
            amount=invoice.amount_due_cents,
            currency=invoice.currency.lower(),
            customer=customer_id,
            metadata={
                "invoice_id": str(invoice.id),
                "invoice_number": invoice.invoice_number
            }
        )
        
        return {
            "client_secret": intent.client_secret,
            "payment_intent_id": intent.id,
            "amount_cents": intent.amount,
            "currency": intent.currency
        }
    
    # =========================================================================
    # SUBSCRIPTIONS
    # =========================================================================
    
    async def get_or_create_price(
        self,
        plan: Plan,
        billing_period: BillingPeriod = BillingPeriod.MONTHLY
    ) -> str:
        """
        Get or create a Stripe Price for a plan.
        
        Returns:
            Stripe Price ID (price_xxx)
        """
        self._ensure_configured()
        
        # Check if price already exists in plan config
        quota_limits = plan.quota_limits or {}
        price_key = f"stripe_price_{billing_period.value}"
        existing_price_id = quota_limits.get(price_key)
        
        if existing_price_id:
            try:
                price = stripe.Price.retrieve(existing_price_id)
                if price.active:
                    return existing_price_id
            except StripeError:
                pass
        
        # Get or create Stripe Product
        product_id = quota_limits.get("stripe_product_id")
        
        if not product_id:
            product = stripe.Product.create(
                name=plan.name,
                description=plan.description or f"HOSPIGLOBAL {plan.name} Plan",
                metadata={"plan_id": plan.id}
            )
            product_id = product.id
            quota_limits["stripe_product_id"] = product_id
        
        # Map billing period to Stripe interval
        interval_map = {
            BillingPeriod.MONTHLY: ("month", 1),
            BillingPeriod.QUARTERLY: ("month", 3),
            BillingPeriod.YEARLY: ("year", 1),
        }
        interval, interval_count = interval_map.get(billing_period, ("month", 1))
        
        # Create Price
        price = stripe.Price.create(
            product=product_id,
            unit_amount=plan.price_cents,
            currency="usd",
            recurring={
                "interval": interval,
                "interval_count": interval_count
            },
            metadata={"plan_id": plan.id, "billing_period": billing_period.value}
        )
        
        # Store price ID in plan
        quota_limits[price_key] = price.id
        plan.quota_limits = quota_limits
        
        logger.info(f"🆕 Stripe Price created: {price.id} for plan {plan.name}")
        
        return price.id
    
    async def create_subscription(
        self,
        db: AsyncSession,
        tenant: Tenant,
        plan: Plan,
        billing_period: BillingPeriod = BillingPeriod.MONTHLY,
        trial_days: int = 0,
        payment_method_id: Optional[str] = None,
        coupon_code: Optional[str] = None
    ) -> Subscription:
        """
        Create a Stripe Subscription for a tenant.
        
        Returns:
            Subscription database object
        """
        self._ensure_configured()
        
        customer_id = await self.get_or_create_customer(db, tenant)
        price_id = await self.get_or_create_price(plan, billing_period)
        
        # If payment method provided, attach it
        if payment_method_id:
            stripe.PaymentMethod.attach(
                payment_method_id,
                customer=customer_id
            )
            stripe.Customer.modify(
                customer_id,
                invoice_settings={"default_payment_method": payment_method_id}
            )
        
        # Create Stripe Subscription
        sub_params = {
            "customer": customer_id,
            "items": [{"price": price_id}],
            "metadata": {
                "tenant_id": str(tenant.id),
                "plan_id": plan.id
            },
            "payment_behavior": "default_incomplete" if payment_method_id else "allow_incomplete",
            "expand": ["latest_invoice.payment_intent"]
        }
        
        if trial_days > 0:
            sub_params["trial_period_days"] = trial_days
            
        if coupon_code:
            sub_params["coupon"] = coupon_code
        
        stripe_sub = stripe.Subscription.create(**sub_params)
        
        # Map Stripe status to our status
        status_map = {
            "active": SubscriptionStatus.ACTIVE,
            "trialing": SubscriptionStatus.TRIALING,
            "past_due": SubscriptionStatus.PAST_DUE,
            "canceled": SubscriptionStatus.CANCELLED,
            "incomplete": SubscriptionStatus.INCOMPLETE,
            "incomplete_expired": SubscriptionStatus.CANCELLED,
            "unpaid": SubscriptionStatus.PAST_DUE,
            "paused": SubscriptionStatus.PAUSED,
        }
        
        # Create our Subscription record
        subscription = Subscription(
            tenant_id=tenant.id,
            plan_id=plan.id,
            stripe_subscription_id=stripe_sub.id,
            stripe_customer_id=customer_id,
            billing_period=billing_period,
            status=status_map.get(stripe_sub.status, SubscriptionStatus.INCOMPLETE),
            price_cents=plan.price_cents,
            currency="USD",
            current_period_start=datetime.fromtimestamp(stripe_sub.current_period_start).date(),
            current_period_end=datetime.fromtimestamp(stripe_sub.current_period_end).date(),
            trial_end=datetime.fromtimestamp(stripe_sub.trial_end).date() if stripe_sub.trial_end else None
        )
        
        db.add(subscription)
        await db.commit()
        await db.refresh(subscription)
        
        logger.info(f"🆕 Subscription created: {subscription.id} for tenant {tenant.name}")
        
        return subscription
    
    async def cancel_subscription(
        self,
        db: AsyncSession,
        subscription: Subscription,
        at_period_end: bool = True
    ) -> Subscription:
        """
        Cancel a Stripe Subscription.
        
        Args:
            at_period_end: If True, cancel at end of billing period. If False, cancel immediately.
        """
        self._ensure_configured()
        
        if not subscription.stripe_subscription_id:
            raise ValueError("Subscription has no Stripe ID")
        
        if at_period_end:
            stripe.Subscription.modify(
                subscription.stripe_subscription_id,
                cancel_at_period_end=True
            )
            subscription.cancel_at_period_end = True
        else:
            stripe.Subscription.cancel(subscription.stripe_subscription_id)
            subscription.status = SubscriptionStatus.CANCELLED
            subscription.cancelled_at = datetime.utcnow()
        
        subscription.updated_at = datetime.utcnow()
        await db.commit()
        await db.refresh(subscription)
        
        logger.info(f"🚫 Subscription cancelled: {subscription.id}")
        
        return subscription
    
    # =========================================================================
    # WEBHOOK HANDLING
    # =========================================================================
    
    def verify_webhook_signature(
        self,
        payload: bytes,
        signature: str
    ) -> Dict[str, Any]:
        """
        Verify Stripe webhook signature and return event data.
        
        Raises:
            SignatureVerificationError: If signature is invalid
        """
        if not self.webhook_secret:
            raise ValueError("Webhook secret not configured")
        
        event = stripe.Webhook.construct_event(
            payload, signature, self.webhook_secret
        )
        
        return event
    
    async def handle_webhook(
        self,
        db: AsyncSession,
        event: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Process a Stripe webhook event.
        
        Handles:
            - checkout.session.completed (one-time payment success)
            - invoice.paid (subscription payment success)
            - invoice.payment_failed (payment failure)
            - customer.subscription.updated (subscription changes)
            - customer.subscription.deleted (subscription cancelled)
        
        Returns:
            Processing result
        """
        event_type = event.get("type")
        data = event.get("data", {}).get("object", {})
        
        logger.info(f"📨 Stripe webhook: {event_type}")
        
        result = {"event_type": event_type, "processed": False}
        
        try:
            if event_type == "checkout.session.completed":
                result = await self._handle_checkout_completed(db, data)
                
            elif event_type == "invoice.paid":
                result = await self._handle_invoice_paid(db, data)
                
            elif event_type == "invoice.payment_failed":
                result = await self._handle_payment_failed(db, data)
                
            elif event_type == "customer.subscription.updated":
                result = await self._handle_subscription_updated(db, data)
                
            elif event_type == "customer.subscription.deleted":
                result = await self._handle_subscription_deleted(db, data)
                
            else:
                logger.debug(f"Unhandled event type: {event_type}")
                result = {"event_type": event_type, "processed": False, "reason": "unhandled_event"}
                
        except Exception as e:
            logger.error(f"Webhook processing error: {e}")
            result = {"event_type": event_type, "processed": False, "error": str(e)}
        
        return result
    
    async def _handle_checkout_completed(
        self,
        db: AsyncSession,
        session: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle successful Checkout Session."""
        invoice_id = session.get("metadata", {}).get("invoice_id")
        
        if not invoice_id:
            return {"processed": False, "reason": "no_invoice_id"}
        
        invoice = await db.get(Invoice, invoice_id)
        if not invoice:
            return {"processed": False, "reason": "invoice_not_found"}
        
        # Create payment record
        payment = Payment(
            invoice_id=invoice.id,
            tenant_id=invoice.tenant_id,
            amount_cents=session.get("amount_total", invoice.total_cents),
            currency=invoice.currency,
            method_type=PaymentMethodType.STRIPE,
            status=PaymentStatus.COMPLETED,
            provider_payment_id=session.get("payment_intent"),
            provider_response={"session_id": session.get("id")},
            completed_at=datetime.utcnow()
        )
        db.add(payment)
        
        # Update invoice
        invoice.paid_amount_cents = invoice.total_cents
        invoice.status = InvoiceStatus.PAID
        invoice.payment_method_type = PaymentMethodType.STRIPE
        invoice.paid_at = datetime.utcnow()
        
        await db.commit()
        
        logger.info(f"✅ Invoice {invoice.invoice_number} paid via Stripe Checkout")
        
        return {"processed": True, "invoice_id": str(invoice.id)}
    
    async def _handle_invoice_paid(
        self,
        db: AsyncSession,
        stripe_invoice: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle paid Stripe invoice (subscription payment)."""
        subscription_id = stripe_invoice.get("subscription")
        
        if not subscription_id:
            return {"processed": False, "reason": "no_subscription"}
        
        # Find our subscription
        subscription = await db.scalar(
            select(Subscription).where(
                Subscription.stripe_subscription_id == subscription_id
            )
        )
        
        if not subscription:
            return {"processed": False, "reason": "subscription_not_found"}
        
        # Update subscription status
        subscription.status = SubscriptionStatus.ACTIVE
        subscription.updated_at = datetime.utcnow()
        
        # === RENEWAL HANDLING: Create local invoice for history ===
        # Check if we already have an invoice for this payment
        # Stripe invoice ID is in stripe_invoice['id']
        stripe_inv_id = stripe_invoice.get("id")
        existing_invoice = await db.scalar(
            select(Invoice).where(
                Invoice.notes.like(f"%{stripe_inv_id}%")
            )
        )
        
        if not existing_invoice and stripe_inv_id:
             # Create a local invoice record for this renewal
            from app.module.billing.service import generate_invoice_number
            inv_number = await generate_invoice_number(db)
            
            amount_paid_cents = stripe_invoice.get("amount_paid", 0)
            currency = stripe_invoice.get("currency", "usd").upper()
            
            new_invoice = Invoice(
                tenant_id=subscription.tenant_id,
                invoice_number=inv_number,
                period_start=datetime.now(), # Approximate
                period_end=datetime.now() + timedelta(days=30),
                issue_date=datetime.now(),
                due_date=datetime.now(),
                status=InvoiceStatus.PAID,
                total_cents=amount_paid_cents,
                paid_amount_cents=amount_paid_cents,
                currency=currency,
                payment_method_type=PaymentMethodType.STRIPE,
                paid_at=datetime.utcnow(),
                notes=f"Auto-renewal via Stripe Invoice: {stripe_inv_id}"
            )
            db.add(new_invoice)
            logger.info(f"🔄 Renewal Invoice created: {inv_number}")

        await db.commit()
        
        logger.info(f"✅ Subscription {subscription.id} payment successful")
        
        return {"processed": True, "subscription_id": str(subscription.id)}
    
    async def _handle_payment_failed(
        self,
        db: AsyncSession,
        stripe_invoice: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle failed payment."""
        subscription_id = stripe_invoice.get("subscription")
        
        if subscription_id:
            subscription = await db.scalar(
                select(Subscription).where(
                    Subscription.stripe_subscription_id == subscription_id
                )
            )
            
            if subscription:
                subscription.status = SubscriptionStatus.PAST_DUE
                subscription.updated_at = datetime.utcnow()
                await db.commit()
                
                logger.warning(f"⚠️ Subscription {subscription.id} payment failed")
                
                return {"processed": True, "subscription_id": str(subscription.id)}
        
        return {"processed": False, "reason": "subscription_not_found"}
    
    async def _handle_subscription_updated(
        self,
        db: AsyncSession,
        stripe_sub: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle subscription update."""
        subscription = await db.scalar(
            select(Subscription).where(
                Subscription.stripe_subscription_id == stripe_sub.get("id")
            )
        )
        
        if not subscription:
            return {"processed": False, "reason": "subscription_not_found"}
        
        # Update status
        status_map = {
            "active": SubscriptionStatus.ACTIVE,
            "trialing": SubscriptionStatus.TRIALING,
            "past_due": SubscriptionStatus.PAST_DUE,
            "canceled": SubscriptionStatus.CANCELLED,
            "paused": SubscriptionStatus.PAUSED,
        }
        
        new_status = status_map.get(stripe_sub.get("status"))
        if new_status:
            subscription.status = new_status
        
        subscription.cancel_at_period_end = stripe_sub.get("cancel_at_period_end", False)
        subscription.current_period_start = datetime.fromtimestamp(
            stripe_sub.get("current_period_start", 0)
        ).date()
        subscription.current_period_end = datetime.fromtimestamp(
            stripe_sub.get("current_period_end", 0)
        ).date()
        subscription.updated_at = datetime.utcnow()
        
        await db.commit()
        
        logger.info(f"📝 Subscription {subscription.id} updated: {new_status}")
        
        return {"processed": True, "subscription_id": str(subscription.id)}
    
    async def _handle_subscription_deleted(
        self,
        db: AsyncSession,
        stripe_sub: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle subscription cancellation."""
        subscription = await db.scalar(
            select(Subscription).where(
                Subscription.stripe_subscription_id == stripe_sub.get("id")
            )
        )
        
        if not subscription:
            return {"processed": False, "reason": "subscription_not_found"}
        
        subscription.status = SubscriptionStatus.CANCELLED
        subscription.cancelled_at = datetime.utcnow()
        subscription.updated_at = datetime.utcnow()
        
        await db.commit()
        
        logger.info(f"🚫 Subscription {subscription.id} cancelled via webhook")
        
        return {"processed": True, "subscription_id": str(subscription.id)}


# Singleton instance
stripe_provider = StripeProvider()
