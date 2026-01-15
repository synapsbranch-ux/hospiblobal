"""
HOSPIGLOBAL - Airwallex Payment Provider
=========================================
Multi-currency payments via Airwallex API.

Features:
    - Multi-currency accounts
    - Global payments
    - Payment intents (card payments)
    - FX conversion

API Docs: https://www.airwallex.com/docs/api
"""

import logging
import httpx
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from uuid import uuid4

from app.core.config import settings
from app.module.billing.models import Invoice, Payment

logger = logging.getLogger(__name__)

# Airwallex API URLs
AIRWALLEX_API_BASE = "https://api.airwallex.com"
AIRWALLEX_DEMO_BASE = "https://api-demo.airwallex.com"


class AirwallexProvider:
    """
    Airwallex API provider.
    
    Excellent for multi-currency payments, especially in
    Asia-Pacific region. Supports HTG, USD, EUR, CAD, etc.
    """
    
    def __init__(self):
        self.client_id = settings.AIRWALLEX_CLIENT_ID
        self.api_key = settings.AIRWALLEX_API_KEY
        self.base_url = AIRWALLEX_DEMO_BASE if settings.is_development else AIRWALLEX_API_BASE
        self._access_token = None
        self._token_expires_at = None
        
        if self.client_id and self.api_key:
            logger.info("✅ Airwallex initialized")
        else:
            logger.warning("⚠️ Airwallex not configured")
    
    @property
    def is_configured(self) -> bool:
        """Check if Airwallex is properly configured."""
        return bool(self.client_id and self.api_key)
    
    async def _get_access_token(self) -> str:
        """Get API access token."""
        if self._access_token and self._token_expires_at:
            if datetime.utcnow() < self._token_expires_at:
                return self._access_token
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/api/v1/authentication/login",
                headers={
                    "x-client-id": self.client_id,
                    "x-api-key": self.api_key,
                    "Content-Type": "application/json"
                }
            )
            response.raise_for_status()
            
            data = response.json()
            self._access_token = data["token"]
            # Token valid for 30 minutes
            self._token_expires_at = datetime.utcnow() + timedelta(minutes=25)
            
            return self._access_token
    
    def _headers(self, token: str) -> Dict[str, str]:
        """Get API headers."""
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
    
    async def get_balances(self) -> List[Dict[str, Any]]:
        """Get all wallet balances."""
        if not self.is_configured:
            raise ValueError("Airwallex not configured")
        
        token = await self._get_access_token()
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}/api/v1/balances/current",
                headers=self._headers(token)
            )
            response.raise_for_status()
            return response.json().get("items", [])
    
    async def create_beneficiary(
        self,
        name: str,
        bank_country_code: str,
        bank_name: str,
        account_number: str,
        account_currency: str,
        bank_details: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """
        Create a beneficiary (payment recipient).
        
        Returns:
            Beneficiary details
        """
        if not self.is_configured:
            raise ValueError("Airwallex not configured")
        
        token = await self._get_access_token()
        
        payload = {
            "beneficiary": {
                "bank_details": {
                    "bank_country_code": bank_country_code,
                    "bank_name": bank_name,
                    "account_number": account_number,
                    "account_currency": account_currency,
                    **(bank_details or {})
                },
                "entity_type": "COMPANY",
                "company_name": name
            },
            "payment_methods": ["LOCAL"]
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/api/v1/beneficiaries/create",
                headers=self._headers(token),
                json=payload
            )
            response.raise_for_status()
            
            result = response.json()
            logger.info(f"👤 Airwallex beneficiary created: {result.get('id')}")
            return result
    
    async def create_payment(
        self,
        beneficiary_id: str,
        amount: float,
        currency: str,
        source_currency: str = "USD",
        reference: str = "",
        reason: str = "payment"
    ) -> Dict[str, Any]:
        """
        Create a payment to a beneficiary.
        
        Returns:
            Payment details
        """
        if not self.is_configured:
            raise ValueError("Airwallex not configured")
        
        token = await self._get_access_token()
        
        payload = {
            "beneficiary_id": beneficiary_id,
            "payment_amount": amount,
            "payment_currency": currency,
            "source_currency": source_currency,
            "payment_method": "LOCAL",
            "reference": reference or f"HOSP-{uuid4().hex[:8].upper()}",
            "reason": reason,
            "request_id": str(uuid4())
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/api/v1/payments/create",
                headers=self._headers(token),
                json=payload
            )
            response.raise_for_status()
            
            result = response.json()
            logger.info(f"💸 Airwallex payment created: {result.get('id')}")
            return result
    
    async def get_payment(self, payment_id: str) -> Dict[str, Any]:
        """Get payment details."""
        if not self.is_configured:
            raise ValueError("Airwallex not configured")
        
        token = await self._get_access_token()
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}/api/v1/payments/{payment_id}",
                headers=self._headers(token)
            )
            response.raise_for_status()
            return response.json()
    
    async def create_payment_intent(
        self,
        amount: float,
        currency: str,
        merchant_order_id: str,
        return_url: str
    ) -> Dict[str, Any]:
        """
        Create a Payment Intent for card payments.
        
        Similar to Stripe Payment Intents.
        
        Returns:
            {
                "id": "int_xxx",
                "client_secret": "xxx",
                "next_action": {...}
            }
        """
        if not self.is_configured:
            raise ValueError("Airwallex not configured")
        
        token = await self._get_access_token()
        
        payload = {
            "amount": amount,
            "currency": currency,
            "merchant_order_id": merchant_order_id,
            "request_id": str(uuid4()),
            "return_url": return_url
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/api/v1/pa/payment_intents/create",
                headers=self._headers(token),
                json=payload
            )
            response.raise_for_status()
            
            result = response.json()
            logger.info(f"💳 Airwallex payment intent created: {result.get('id')}")
            return result
    
    async def confirm_payment_intent(
        self,
        intent_id: str,
        payment_method: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Confirm a payment intent with payment method details."""
        if not self.is_configured:
            raise ValueError("Airwallex not configured")
        
        token = await self._get_access_token()
        
        payload = {
            "request_id": str(uuid4()),
            "payment_method": payment_method
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/api/v1/pa/payment_intents/{intent_id}/confirm",
                headers=self._headers(token),
                json=payload
            )
            response.raise_for_status()
            return response.json()
    
    async def get_fx_quote(
        self,
        sell_currency: str,
        buy_currency: str,
        sell_amount: Optional[float] = None,
        buy_amount: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Get FX conversion quote.
        
        Returns:
            Quote with exchange rate
        """
        if not self.is_configured:
            raise ValueError("Airwallex not configured")
        
        token = await self._get_access_token()
        
        payload = {
            "sell_currency": sell_currency,
            "buy_currency": buy_currency,
            "request_id": str(uuid4())
        }
        
        if sell_amount:
            payload["sell_amount"] = sell_amount
        elif buy_amount:
            payload["buy_amount"] = buy_amount
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/api/v1/fx/quotes/create",
                headers=self._headers(token),
                json=payload
            )
            response.raise_for_status()
            return response.json()
    
    async def process_invoice_payment(
        self,
        invoice: Invoice,
        return_url: str
    ) -> Dict[str, Any]:
        """
        Process invoice payment via Airwallex.
        
        Creates a payment intent for card payment.
        """
        amount = invoice.total_cents / 100
        
        result = await self.create_payment_intent(
            amount=amount,
            currency=invoice.currency,
            merchant_order_id=invoice.invoice_number,
            return_url=return_url
        )
        
        return {
            "intent_id": result.get("id"),
            "client_secret": result.get("client_secret"),
            "status": "requires_payment_method"
        }


# Singleton instance
airwallex_provider = AirwallexProvider()
