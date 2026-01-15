"""
HOSPIGLOBAL - External Integrations
====================================
AI Adapter and Webhook Sender for external system communication.

AI Adapter: LLM-agnostic interface (OpenAI, AWS Bedrock)
Webhook Sender: Outgoing HTTP notifications to client systems

Usage:
    from app.core.external import ai_complete, send_webhook
    
    response = await ai_complete("Summarize this medical note...")
    await send_webhook(url, event_type, payload)
"""

import logging
import json
from typing import Dict, Any, Optional, List
from datetime import datetime

import httpx
import boto3
from botocore.exceptions import ClientError

from app.core.config import settings

logger = logging.getLogger(__name__)


# =============================================================================
# AI ADAPTER (LLM Agnostic)
# =============================================================================

class AIProvider:
    """Base AI provider interface."""
    
    async def complete(self, prompt: str, **kwargs) -> str:
        raise NotImplementedError


class BedrockProvider(AIProvider):
    """AWS Bedrock AI provider - Supports Claude and Meta Llama."""
    
    def __init__(self):
        self.client = boto3.client(
            'bedrock-runtime',
            region_name=getattr(settings, 'AWS_REGION', 'us-east-1')
        )
        self.model_id = getattr(settings, 'BEDROCK_MODEL_ID', 'meta.llama3-3-70b-instruct-v1:0')
    
    async def complete(
        self,
        prompt: str,
        max_tokens: int = 1000,
        temperature: float = 0.7,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> str:
        """
        Generate completion using AWS Bedrock.
        Automatically detects model type and uses correct API format.
        """
        # Detect model provider
        is_llama = self.model_id.startswith('meta.')
        is_claude = self.model_id.startswith('anthropic.')
        
        try:
            if is_llama:
                return await self._invoke_llama(prompt, max_tokens, temperature, system_prompt)
            elif is_claude:
                return await self._invoke_claude(prompt, max_tokens, temperature, system_prompt)
            else:
                # Fallback to Converse API (works with most models)
                return await self._invoke_converse(prompt, max_tokens, temperature, system_prompt)
                
        except ClientError as e:
            logger.error(f"Bedrock completion failed: {e}")
            raise
    
    async def _invoke_llama(self, prompt: str, max_tokens: int, temperature: float, system_prompt: Optional[str]) -> str:
        """Invoke Meta Llama model."""
        # Llama uses a different prompt format
        full_prompt = prompt
        if system_prompt:
            full_prompt = f"<|begin_of_text|><|start_header_id|>system<|end_header_id|>\n{system_prompt}<|eot_id|><|start_header_id|>user<|end_header_id|>\n{prompt}<|eot_id|><|start_header_id|>assistant<|end_header_id|>"
        
        body = {
            "prompt": full_prompt,
            "max_gen_len": max_tokens,
            "temperature": temperature,
        }
        
        response = self.client.invoke_model(
            modelId=self.model_id,
            body=json.dumps(body)
        )
        
        result = json.loads(response['body'].read())
        return result.get('generation', '')
    
    async def _invoke_claude(self, prompt: str, max_tokens: int, temperature: float, system_prompt: Optional[str]) -> str:
        """Invoke Anthropic Claude model."""
        messages = [{"role": "user", "content": prompt}]
        
        body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": messages
        }
        
        if system_prompt:
            body["system"] = system_prompt
        
        response = self.client.invoke_model(
            modelId=self.model_id,
            body=json.dumps(body)
        )
        
        result = json.loads(response['body'].read())
        return result['content'][0]['text']
    
    async def _invoke_converse(self, prompt: str, max_tokens: int, temperature: float, system_prompt: Optional[str]) -> str:
        """Use Bedrock Converse API (universal)."""
        messages = [{"role": "user", "content": [{"text": prompt}]}]
        
        system_config = []
        if system_prompt:
            system_config = [{"text": system_prompt}]
        
        response = self.client.converse(
            modelId=self.model_id,
            messages=messages,
            system=system_config,
            inferenceConfig={"maxTokens": max_tokens, "temperature": temperature}
        )
        
        return response['output']['message']['content'][0]['text']


class OpenAIProvider(AIProvider):
    """OpenAI API provider."""
    
    def __init__(self):
        import openai
        self.client = openai.AsyncOpenAI(
            api_key=getattr(settings, 'OPENAI_API_KEY', None)
        )
        self.model = getattr(settings, 'OPENAI_MODEL', 'gpt-4o-mini')
    
    async def complete(
        self,
        prompt: str,
        max_tokens: int = 1000,
        temperature: float = 0.7,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> str:
        """
        Generate completion using OpenAI.
        """
        messages = []
        
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        messages.append({"role": "user", "content": prompt})
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            logger.error(f"OpenAI completion failed: {e}")
            raise


# Provider registry
AI_PROVIDERS = {
    "bedrock": BedrockProvider,
    "openai": OpenAIProvider,
}


def get_ai_provider() -> AIProvider:
    """Get configured AI provider."""
    provider_name = getattr(settings, 'AI_PROVIDER', 'bedrock')
    provider_class = AI_PROVIDERS.get(provider_name, BedrockProvider)
    return provider_class()


async def ai_complete(
    prompt: str,
    system_prompt: Optional[str] = None,
    max_tokens: int = 1000,
    temperature: float = 0.7,
    **kwargs
) -> str:
    """
    Generate AI completion using configured provider.
    
    Args:
        prompt: User prompt
        system_prompt: System context (optional)
        max_tokens: Max response tokens
        temperature: Creativity (0-1)
        
    Returns:
        AI response text
    """
    provider = get_ai_provider()
    return await provider.complete(
        prompt,
        system_prompt=system_prompt,
        max_tokens=max_tokens,
        temperature=temperature,
        **kwargs
    )


async def ai_medical_scribe(consultation_notes: str) -> Dict[str, Any]:
    """
    AI-powered medical scribe: structure raw consultation notes.
    
    Args:
        consultation_notes: Raw doctor notes
        
    Returns:
        Structured JSON with chief_complaint, symptoms, diagnosis, plan
    """
    system = """You are a medical documentation assistant. 
    Extract and structure the following information from consultation notes:
    - Chief Complaint
    - Symptoms
    - Physical Examination
    - Diagnosis
    - Treatment Plan
    
    Return as JSON."""
    
    response = await ai_complete(
        consultation_notes,
        system_prompt=system,
        temperature=0.3  # Lower for consistency
    )
    
    try:
        return json.loads(response)
    except json.JSONDecodeError:
        return {"raw_response": response}


# =============================================================================
# WEBHOOK SENDER
# =============================================================================

class WebhookResult:
    """Result of a webhook call."""
    
    def __init__(self, success: bool, status_code: int = 0, response: str = "", error: str = ""):
        self.success = success
        self.status_code = status_code
        self.response = response
        self.error = error


async def send_webhook(
    url: str,
    event_type: str,
    payload: Dict[str, Any],
    secret: Optional[str] = None,
    timeout: int = 30,
    retries: int = 3
) -> WebhookResult:
    """
    Send webhook notification to external system.
    
    Args:
        url: Target webhook URL
        event_type: Event identifier (e.g., "patient.created")
        payload: Event data
        secret: HMAC secret for signature (optional)
        timeout: Request timeout in seconds
        retries: Number of retry attempts
        
    Returns:
        WebhookResult with success status
    """
    # Build webhook body
    body = {
        "event": event_type,
        "timestamp": datetime.utcnow().isoformat(),
        "data": payload
    }
    
    headers = {
        "Content-Type": "application/json",
        "X-Webhook-Event": event_type,
        "User-Agent": "HospiGlobal-Webhook/1.0"
    }
    
    # Add HMAC signature if secret provided
    if secret:
        import hmac
        import hashlib
        signature = hmac.new(
            secret.encode(),
            json.dumps(body).encode(),
            hashlib.sha256
        ).hexdigest()
        headers["X-Webhook-Signature"] = f"sha256={signature}"
    
    # Send with retries
    async with httpx.AsyncClient(timeout=timeout) as client:
        last_error = ""
        
        for attempt in range(retries):
            try:
                response = await client.post(url, json=body, headers=headers)
                
                if response.status_code < 400:
                    logger.info(f"✅ Webhook sent: {event_type} -> {url}")
                    return WebhookResult(
                        success=True,
                        status_code=response.status_code,
                        response=response.text[:500]
                    )
                else:
                    last_error = f"HTTP {response.status_code}: {response.text[:200]}"
                    logger.warning(f"Webhook failed (attempt {attempt + 1}): {last_error}")
                    
            except Exception as e:
                last_error = str(e)
                logger.warning(f"Webhook error (attempt {attempt + 1}): {e}")
        
        logger.error(f"❌ Webhook failed after {retries} attempts: {url}")
        return WebhookResult(success=False, error=last_error)


async def send_webhook_batch(
    webhooks: List[Dict[str, Any]],
    event_type: str,
    payload: Dict[str, Any]
) -> List[WebhookResult]:
    """
    Send same event to multiple webhooks.
    
    Args:
        webhooks: List of webhook configs [{"url": "...", "secret": "..."}]
        event_type: Event type
        payload: Event data
        
    Returns:
        List of results
    """
    import asyncio
    
    tasks = [
        send_webhook(
            wh["url"],
            event_type,
            payload,
            secret=wh.get("secret")
        )
        for wh in webhooks
    ]
    
    return await asyncio.gather(*tasks)
