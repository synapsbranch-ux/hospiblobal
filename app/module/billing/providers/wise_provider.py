"""
HOSPIGLOBAL - Wise Payment Provider
====================================
International transfers via Wise (formerly TransferWise) Business API.

Features:
    - Create recipients (bank accounts)
    - Get quotes for transfers
    - Execute transfers
    - Track transfer status

API Docs: https://docs.wise.com/api-docs/api-reference
"""

import logging
import httpx
from datetime import datetime
from typing import Optional, Dict, Any, List
from uuid import UUID

from app.core.config import settings
from app.module.billing.models import Invoice, Payment, PaymentStatus, PaymentMethodType
from app.module.admin.models import Tenant

logger = logging.getLogger(__name__)

# Wise API base URLs
WISE_API_BASE = "https://api.transferwise.com"
WISE_SANDBOX_BASE = "https://api.sandbox.transferwise.tech"


class WiseProvider:
    """
    Wise Business API provider.
    
    Used for international bank transfers with low fees.
    Ideal for B2B payments to clients in different countries.
    """
    
    def __init__(self):
        self.api_key = settings.WISE_API_KEY
        self.profile_id = settings.WISE_PROFILE_ID
        self.base_url = WISE_SANDBOX_BASE if settings.is_development else WISE_API_BASE
        
        if self.api_key:
            logger.info("✅ Wise initialized")
        else:
            logger.warning("⚠️ Wise not configured - WISE_API_KEY missing")
    
    @property
    def is_configured(self) -> bool:
        """Check if Wise is properly configured."""
        return bool(self.api_key and self.profile_id)
    
    def _headers(self) -> Dict[str, str]:
        """Get API headers."""
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
    
    async def get_profile(self) -> Dict[str, Any]:
        """Get Wise business profile info."""
        if not self.is_configured:
            raise ValueError("Wise not configured")
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}/v1/profiles",
                headers=self._headers()
            )
            response.raise_for_status()
            
            profiles = response.json()
            # Return business profile
            for profile in profiles:
                if profile.get("type") == "business":
                    return profile
            
            return profiles[0] if profiles else {}
    
    async def create_quote(
        self,
        source_currency: str,
        target_currency: str,
        source_amount: Optional[float] = None,
        target_amount: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Create a quote for a transfer.
        
        Args:
            source_currency: Source currency code (e.g., "USD")
            target_currency: Target currency code (e.g., "EUR")
            source_amount: Amount in source currency (mutually exclusive with target_amount)
            target_amount: Amount in target currency (mutually exclusive with source_amount)
        
        Returns:
            Quote details including exchange rate and fees
        """
        if not self.is_configured:
            raise ValueError("Wise not configured")
        
        payload = {
            "profile": self.profile_id,
            "sourceCurrency": source_currency,
            "targetCurrency": target_currency,
        }
        
        if source_amount:
            payload["sourceAmount"] = source_amount
        elif target_amount:
            payload["targetAmount"] = target_amount
        else:
            raise ValueError("Either source_amount or target_amount required")
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v3/profiles/{self.profile_id}/quotes",
                headers=self._headers(),
                json=payload
            )
            response.raise_for_status()
            
            quote = response.json()
            logger.info(f"💱 Wise quote created: {quote.get('id')}")
            return quote
    
    async def create_recipient(
        self,
        name: str,
        currency: str,
        account_holder_name: str,
        account_type: str = "iban",  # iban, swift_code, routing_number, etc.
        account_details: Dict[str, str] = None
    ) -> Dict[str, Any]:
        """
        Create a recipient (bank account) for transfers.
        
        Args:
            name: Recipient display name
            currency: Target currency
            account_holder_name: Name on the bank account
            account_type: Type of account (iban, swift_code, etc.)
            account_details: Bank-specific details (IBAN, routing number, etc.)
        
        Returns:
            Recipient details
        """
        if not self.is_configured:
            raise ValueError("Wise not configured")
        
        payload = {
            "profile": self.profile_id,
            "accountHolderName": account_holder_name,
            "currency": currency,
            "type": account_type,
            "details": account_details or {}
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v1/accounts",
                headers=self._headers(),
                json=payload
            )
            response.raise_for_status()
            
            recipient = response.json()
            logger.info(f"👤 Wise recipient created: {recipient.get('id')}")
            return recipient
    
    async def create_transfer(
        self,
        quote_id: str,
        recipient_id: str,
        reference: str = ""
    ) -> Dict[str, Any]:
        """
        Create a transfer.
        
        Args:
            quote_id: Quote ID from create_quote
            recipient_id: Recipient ID from create_recipient
            reference: Payment reference (visible to recipient)
        
        Returns:
            Transfer details
        """
        if not self.is_configured:
            raise ValueError("Wise not configured")
        
        payload = {
            "targetAccount": recipient_id,
            "quoteUuid": quote_id,
            "customerTransactionId": f"HOSP-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
            "details": {
                "reference": reference or "HOSPIGLOBAL Payment"
            }
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v1/transfers",
                headers=self._headers(),
                json=payload
            )
            response.raise_for_status()
            
            transfer = response.json()
            logger.info(f"💸 Wise transfer created: {transfer.get('id')}")
            return transfer
    
    async def fund_transfer(self, transfer_id: str) -> Dict[str, Any]:
        """
        Fund a transfer (execute payment from Wise balance).
        
        Args:
            transfer_id: Transfer ID from create_transfer
        
        Returns:
            Funding details
        """
        if not self.is_configured:
            raise ValueError("Wise not configured")
        
        payload = {
            "type": "BALANCE"
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v3/profiles/{self.profile_id}/transfers/{transfer_id}/payments",
                headers=self._headers(),
                json=payload
            )
            response.raise_for_status()
            
            result = response.json()
            logger.info(f"✅ Wise transfer funded: {transfer_id}")
            return result
    
    async def get_transfer_status(self, transfer_id: str) -> Dict[str, Any]:
        """Get transfer status."""
        if not self.is_configured:
            raise ValueError("Wise not configured")
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}/v1/transfers/{transfer_id}",
                headers=self._headers()
            )
            response.raise_for_status()
            return response.json()
    
    async def get_balance(self, currency: str = "USD") -> Dict[str, Any]:
        """Get Wise balance for a currency."""
        if not self.is_configured:
            raise ValueError("Wise not configured")
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}/v4/profiles/{self.profile_id}/balances?types=STANDARD",
                headers=self._headers()
            )
            response.raise_for_status()
            
            balances = response.json()
            for balance in balances:
                if balance.get("currency") == currency:
                    return balance
            
            return {}
    
    async def process_invoice_payment(
        self,
        invoice: Invoice,
        recipient_id: str
    ) -> Dict[str, Any]:
        """
        Process full payment flow for an invoice.
        
        1. Create quote
        2. Create transfer
        3. Fund transfer
        
        Returns:
            Transfer result
        """
        # Convert cents to dollars
        amount = invoice.total_cents / 100
        
        # Create quote
        quote = await self.create_quote(
            source_currency="USD",
            target_currency=invoice.currency,
            source_amount=amount
        )
        
        # Create transfer
        transfer = await self.create_transfer(
            quote_id=quote["id"],
            recipient_id=recipient_id,
            reference=f"Invoice {invoice.invoice_number}"
        )
        
        # Fund transfer
        result = await self.fund_transfer(transfer["id"])
        
        return {
            "quote": quote,
            "transfer": transfer,
            "funding": result,
            "status": "initiated"
        }


# Singleton instance
wise_provider = WiseProvider()
