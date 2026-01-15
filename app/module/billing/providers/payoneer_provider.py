"""
HOSPIGLOBAL - Payoneer Payment Provider
========================================
B2B payments via Payoneer API.

Features:
    - Request payments from clients
    - Track payment status
    - Mass payouts to vendors

API Docs: https://developer.payoneer.com/
"""

import logging
import httpx
from datetime import datetime
from typing import Optional, Dict, Any
import base64

from app.core.config import settings
from app.module.billing.models import Invoice, Payment

logger = logging.getLogger(__name__)

# Payoneer API URLs
PAYONEER_API_BASE = "https://api.payoneer.com"
PAYONEER_SANDBOX_BASE = "https://api.sandbox.payoneer.com"


class PayoneerProvider:
    """
    Payoneer API provider.
    
    Used for B2B payments, especially popular with international
    freelancers and businesses.
    """
    
    def __init__(self):
        self.partner_id = settings.PAYONEER_PARTNER_ID
        self.username = settings.PAYONEER_USERNAME
        self.password = settings.PAYONEER_PASSWORD
        self.base_url = PAYONEER_SANDBOX_BASE if settings.is_development else PAYONEER_API_BASE
        self._access_token = None
        self._token_expires_at = None
        
        if self.partner_id and self.username:
            logger.info("✅ Payoneer initialized")
        else:
            logger.warning("⚠️ Payoneer not configured")
    
    @property
    def is_configured(self) -> bool:
        """Check if Payoneer is properly configured."""
        return bool(self.partner_id and self.username and self.password)
    
    async def _get_access_token(self) -> str:
        """Get OAuth access token."""
        if self._access_token and self._token_expires_at:
            if datetime.utcnow() < self._token_expires_at:
                return self._access_token
        
        # Get new token
        credentials = base64.b64encode(
            f"{self.username}:{self.password}".encode()
        ).decode()
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v4/auth/token",
                headers={
                    "Authorization": f"Basic {credentials}",
                    "Content-Type": "application/x-www-form-urlencoded"
                },
                data={"grant_type": "client_credentials"}
            )
            response.raise_for_status()
            
            data = response.json()
            self._access_token = data["access_token"]
            # Token typically valid for 1 hour
            from datetime import timedelta
            self._token_expires_at = datetime.utcnow() + timedelta(seconds=data.get("expires_in", 3600) - 60)
            
            return self._access_token
    
    def _headers(self, token: str) -> Dict[str, str]:
        """Get API headers."""
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
    
    async def create_payee(
        self,
        email: str,
        first_name: str,
        last_name: str,
        company_name: Optional[str] = None,
        country_code: str = "US"
    ) -> Dict[str, Any]:
        """
        Create a payee (recipient) in Payoneer.
        
        Returns:
            Payee details with registration link
        """
        if not self.is_configured:
            raise ValueError("Payoneer not configured")
        
        token = await self._get_access_token()
        
        payload = {
            "payeeId": f"HOSP-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
            "payeeDetails": {
                "email": email,
                "firstName": first_name,
                "lastName": last_name,
                "companyName": company_name,
                "country": country_code
            }
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v4/programs/{self.partner_id}/payees",
                headers=self._headers(token),
                json=payload
            )
            response.raise_for_status()
            
            result = response.json()
            logger.info(f"👤 Payoneer payee created: {result.get('payeeId')}")
            return result
    
    async def get_payee_status(self, payee_id: str) -> Dict[str, Any]:
        """Get payee registration status."""
        if not self.is_configured:
            raise ValueError("Payoneer not configured")
        
        token = await self._get_access_token()
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}/v4/programs/{self.partner_id}/payees/{payee_id}",
                headers=self._headers(token)
            )
            response.raise_for_status()
            return response.json()
    
    async def create_payment(
        self,
        payee_id: str,
        amount: float,
        currency: str = "USD",
        description: str = "",
        client_reference_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create a payment to a payee.
        
        Args:
            payee_id: Payoneer payee ID
            amount: Payment amount
            currency: Currency code
            description: Payment description
            client_reference_id: Your internal reference
        
        Returns:
            Payment details
        """
        if not self.is_configured:
            raise ValueError("Payoneer not configured")
        
        token = await self._get_access_token()
        
        payload = {
            "payeeId": payee_id,
            "amount": amount,
            "currency": currency,
            "description": description,
            "clientReferenceId": client_reference_id or f"HOSP-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v4/programs/{self.partner_id}/payments",
                headers=self._headers(token),
                json=payload
            )
            response.raise_for_status()
            
            result = response.json()
            logger.info(f"💸 Payoneer payment created: {result.get('paymentId')}")
            return result
    
    async def get_payment_status(self, payment_id: str) -> Dict[str, Any]:
        """Get payment status."""
        if not self.is_configured:
            raise ValueError("Payoneer not configured")
        
        token = await self._get_access_token()
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}/v4/programs/{self.partner_id}/payments/{payment_id}",
                headers=self._headers(token)
            )
            response.raise_for_status()
            return response.json()
    
    async def create_payment_request(
        self,
        payer_email: str,
        amount: float,
        currency: str = "USD",
        description: str = "",
        invoice_number: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create a payment request (invoice-like).
        
        Sends an email to the payer with payment instructions.
        
        Returns:
            Payment request details
        """
        if not self.is_configured:
            raise ValueError("Payoneer not configured")
        
        token = await self._get_access_token()
        
        payload = {
            "payerDetails": {
                "email": payer_email
            },
            "amount": amount,
            "currency": currency,
            "description": description,
            "externalReference": invoice_number or f"INV-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v4/programs/{self.partner_id}/payment-requests",
                headers=self._headers(token),
                json=payload
            )
            response.raise_for_status()
            
            result = response.json()
            logger.info(f"📧 Payoneer payment request created: {result.get('requestId')}")
            return result
    
    async def process_invoice_payment(
        self,
        invoice: Invoice,
        payer_email: str
    ) -> Dict[str, Any]:
        """
        Process invoice payment via Payoneer.
        
        Creates a payment request that sends an email to the payer.
        """
        amount = invoice.total_cents / 100
        
        result = await self.create_payment_request(
            payer_email=payer_email,
            amount=amount,
            currency=invoice.currency,
            description=f"HOSPIGLOBAL Invoice {invoice.invoice_number}",
            invoice_number=invoice.invoice_number
        )
        
        return {
            "request_id": result.get("requestId"),
            "payment_link": result.get("paymentLink"),
            "status": "pending"
        }


# Singleton instance
payoneer_provider = PayoneerProvider()
