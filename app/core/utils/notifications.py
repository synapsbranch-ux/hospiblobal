"""
HOSPIGLOBAL - Notification Hub (Omni-channel)
==============================================
Single interface to send notifications via Email, SMS, Push, or WebSocket.
Decides channel based on user preferences and availability.

Usage:
    from app.core.notifications import NotificationHub
    
    hub = NotificationHub()
    await hub.send(user_id, "appointment_reminder", {"date": "2024-01-15"})
"""

import logging
from typing import Dict, Any, Optional, List
from enum import Enum
from abc import ABC, abstractmethod

import boto3
from botocore.exceptions import ClientError

from app.core.config import settings

logger = logging.getLogger(__name__)


class NotificationChannel(str, Enum):
    """Available notification channels."""
    EMAIL = "email"
    SMS = "sms"
    PUSH = "push"
    WEBSOCKET = "websocket"


# =============================================================================
# CHANNEL PROVIDERS (Abstract)
# =============================================================================

class NotificationProvider(ABC):
    """Base class for notification providers."""
    
    @abstractmethod
    async def send(self, to: str, subject: str, body: str, **kwargs) -> bool:
        """Send notification through this channel."""
        pass


class EmailProvider(NotificationProvider):
    """Email notifications via AWS SES."""
    
    def __init__(self):
        self.client = boto3.client(
            'ses',
            region_name=getattr(settings, 'AWS_REGION', 'us-east-1')
        )
        self.sender = getattr(settings, 'EMAIL_FROM', 'noreply@hospiglobal.com')
    
    async def send(self, to: str, subject: str, body: str, html_body: Optional[str] = None, **kwargs) -> bool:
        """Send email via SES."""
        try:
            response = self.client.send_email(
                Source=self.sender,
                Destination={'ToAddresses': [to]},
                Message={
                    'Subject': {'Data': subject, 'Charset': 'UTF-8'},
                    'Body': {
                        'Text': {'Data': body, 'Charset': 'UTF-8'},
                        'Html': {'Data': html_body or body, 'Charset': 'UTF-8'}
                    }
                }
            )
            logger.info(f"✅ Email sent to {to}: {response['MessageId']}")
            return True
            
        except ClientError as e:
            logger.error(f"❌ Email failed to {to}: {e}")
            return False


class SMSProvider(NotificationProvider):
    """SMS notifications via AWS SNS."""
    
    def __init__(self):
        self.client = boto3.client(
            'sns',
            region_name=getattr(settings, 'AWS_REGION', 'us-east-1')
        )
    
    async def send(self, to: str, subject: str, body: str, **kwargs) -> bool:
        """Send SMS via SNS."""
        try:
            # Format phone number
            phone = to if to.startswith('+') else f"+{to}"
            
            response = self.client.publish(
                PhoneNumber=phone,
                Message=body[:160],  # SMS limit
                MessageAttributes={
                    'AWS.SNS.SMS.SMSType': {
                        'DataType': 'String',
                        'StringValue': 'Transactional'
                    }
                }
            )
            logger.info(f"✅ SMS sent to {to}: {response['MessageId']}")
            return True
            
        except ClientError as e:
            logger.error(f"❌ SMS failed to {to}: {e}")
            return False


# =============================================================================
# NOTIFICATION HUB
# =============================================================================

class NotificationHub:
    """
    Unified notification service.
    Routes messages to appropriate channels based on user preferences.
    """
    
    def __init__(self):
        self.providers = {
            NotificationChannel.EMAIL: EmailProvider(),
            NotificationChannel.SMS: SMSProvider(),
        }
    
    async def send(
        self,
        user_id: str,
        topic: str,
        data: Dict[str, Any],
        channels: Optional[List[NotificationChannel]] = None,
        force_channel: Optional[NotificationChannel] = None
    ) -> Dict[str, bool]:
        """
        Send notification to user.
        
        Args:
            user_id: Target user ID
            topic: Notification topic (for template lookup)
            data: Template variables
            channels: Channels to use (default: user preference)
            force_channel: Force specific channel
            
        Returns:
            Dict of channel -> success status
        """
        # Get user contact info and preferences
        # In production, fetch from DB
        user_info = await self._get_user_info(user_id)
        
        if not user_info:
            logger.error(f"User {user_id} not found for notification")
            return {}
        
        # Determine channels
        if force_channel:
            use_channels = [force_channel]
        elif channels:
            use_channels = channels
        else:
            use_channels = user_info.get('preferred_channels', [NotificationChannel.EMAIL])
        
        # Build message from template
        subject, body, html_body = await self._build_message(topic, data)
        
        # Send through each channel
        results = {}
        for channel in use_channels:
            if channel not in self.providers:
                continue
            
            provider = self.providers[channel]
            destination = user_info.get(channel.value)  # email, phone, etc.
            
            if not destination:
                logger.warning(f"No {channel.value} for user {user_id}")
                continue
            
            success = await provider.send(
                to=destination,
                subject=subject,
                body=body,
                html_body=html_body
            )
            results[channel.value] = success
        
        return results
    
    async def _get_user_info(self, user_id: str) -> Optional[Dict]:
        """
        Fetch user contact information.
        Override in production to query database.
        """
        # Placeholder - in production, query User table
        return {
            "email": f"user_{user_id}@example.com",
            "phone": None,
            "preferred_channels": [NotificationChannel.EMAIL]
        }
    
    async def _build_message(self, topic: str, data: Dict) -> tuple:
        """
        Build notification message from topic.
        Returns (subject, body, html_body)
        """
        # Template mapping
        templates = {
            "appointment_reminder": {
                "subject": "Reminder: Upcoming Appointment",
                "body": f"Your appointment is scheduled for {data.get('date', 'soon')}."
            },
            "lab_results_ready": {
                "subject": "Your Lab Results Are Ready",
                "body": "Your laboratory results are now available. Please log in to view them."
            },
            "password_reset": {
                "subject": "Password Reset Request",
                "body": f"Click here to reset your password: {data.get('link', '#')}"
            },
            "welcome": {
                "subject": "Welcome to HospiGlobal",
                "body": f"Welcome {data.get('name', '')}! Your account has been created."
            }
        }
        
        template = templates.get(topic, {
            "subject": f"Notification: {topic}",
            "body": str(data)
        })
        
        return template["subject"], template["body"], template.get("html_body")


# =============================================================================
# QUICK SEND FUNCTIONS
# =============================================================================

_hub: Optional[NotificationHub] = None


def get_notification_hub() -> NotificationHub:
    """Get singleton NotificationHub instance."""
    global _hub
    if _hub is None:
        _hub = NotificationHub()
    return _hub


async def send_email(to: str, subject: str, body: str, html_body: Optional[str] = None) -> bool:
    """Quick function to send email directly."""
    provider = EmailProvider()
    return await provider.send(to, subject, body, html_body=html_body)


async def send_sms(to: str, message: str) -> bool:
    """Quick function to send SMS directly."""
    provider = SMSProvider()
    return await provider.send(to, "", message)
