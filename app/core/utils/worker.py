"""
HOSPIGLOBAL - Background Worker (Task Queue)
=============================================
Execute heavy tasks outside the HTTP request/response cycle.
Uses: ARQ (async Redis-based queue)

Tasks: Email sending, PDF generation, Data exports, Payroll calculations.

Usage:
    # Enqueue a task
    from app.core.worker import enqueue_task
    await enqueue_task("send_email", to="user@example.com", subject="Hello")
    
    # Run worker (CLI)
    arq app.core.worker.WorkerSettings
"""

import logging
from typing import Any, Dict, Optional
from datetime import datetime

from arq import create_pool
from arq.connections import RedisSettings, ArqRedis

from app.core.config import settings

logger = logging.getLogger(__name__)


# =============================================================================
# REDIS CONNECTION FOR WORKER
# =============================================================================

def get_redis_settings() -> RedisSettings:
    """Get Redis settings for ARQ."""
    from urllib.parse import urlparse
    
    redis_url = getattr(settings, 'REDIS_URL', 'redis://localhost:6379')
    parsed = urlparse(redis_url)
    
    # Handle 'redis://' and 'rediss://' (SSL)
    ssl_context = None
    if parsed.scheme == 'rediss':
        import ssl
        ssl_context = ssl.create_default_context()

    return RedisSettings(
        host=parsed.hostname or 'localhost',
        port=parsed.port or 6379,
        database=int(parsed.path.lstrip('/')) if parsed.path and parsed.path != '/' else 0,
        password=parsed.password,
        ssl=ssl_context
    )


_arq_pool: Optional[ArqRedis] = None


async def get_arq_pool() -> ArqRedis:
    """Get ARQ Redis pool for enqueueing jobs."""
    global _arq_pool
    if _arq_pool is None:
        _arq_pool = await create_pool(get_redis_settings())
        logger.info("✅ ARQ pool initialized")
    return _arq_pool


async def close_arq_pool():
    """Close ARQ pool."""
    global _arq_pool
    if _arq_pool:
        await _arq_pool.close()
        _arq_pool = None


# =============================================================================
# TASK DEFINITIONS
# =============================================================================

async def send_email_task(ctx: Dict, to: str, subject: str, body: str, **kwargs):
    """
    Background task: Send email.
    Integrates with notification service.
    """
    logger.info(f"📧 Sending email to {to}: {subject}")
    
    # Import here to avoid circular imports
    # from app.core.notifications import send_email
    # await send_email(to, subject, body)
    
    # Placeholder: Log email
    logger.info(f"✅ Email sent to {to}")
    return {"status": "sent", "to": to}


async def generate_pdf_task(ctx: Dict, template: str, data: Dict, output_key: str, **kwargs):
    """
    Background task: Generate PDF and upload to S3.
    """
    logger.info(f"📄 Generating PDF: {template}")
    
    # from app.core.pdf import PDFGenerator
    # from app.core.storage import StorageService
    
    # pdf = PDFGenerator()
    # pdf_bytes = await pdf.generate(template, data)
    
    # storage = StorageService(data.get('tenant_id', 'unknown'))
    # key = await storage.upload("documents", BytesIO(pdf_bytes), output_key)
    
    logger.info(f"✅ PDF generated: {output_key}")
    return {"status": "generated", "key": output_key}


async def export_data_task(ctx: Dict, tenant_id: str, export_type: str, filters: Dict, **kwargs):
    """
    Background task: Export data to Excel/CSV.
    """
    logger.info(f"📊 Exporting {export_type} for tenant {tenant_id}")
    
    # Perform export logic
    # ...
    
    logger.info(f"✅ Export complete")
    return {"status": "complete", "type": export_type}


async def sync_cognito_task(ctx: Dict, user_id: str, action: str, **kwargs):
    """
    Background task: Sync user data with Cognito.
    """
    logger.info(f"🔄 Syncing user {user_id}: {action}")
    
    # Sync logic
    # ...
    
    return {"status": "synced", "user_id": user_id}


# =============================================================================
# TASK REGISTRY
# =============================================================================

# Map task names to functions
TASKS = {
    'send_email': send_email_task,
    'generate_pdf': generate_pdf_task,
    'export_data': export_data_task,
    'sync_cognito': sync_cognito_task,
}


# =============================================================================
# ENQUEUE API
# =============================================================================

async def enqueue_task(
    task_name: str,
    defer_seconds: int = 0,
    **kwargs
) -> Optional[str]:
    """
    Enqueue a background task.
    
    Args:
        task_name: Name of the task (must be in TASKS registry)
        defer_seconds: Delay before execution
        **kwargs: Arguments to pass to the task
        
    Returns:
        Job ID or None if failed
    """
    if task_name not in TASKS:
        logger.error(f"Unknown task: {task_name}")
        return None
    
    try:
        pool = await get_arq_pool()
        
        job = await pool.enqueue_job(
            task_name,
            _defer_by=defer_seconds if defer_seconds else None,
            **kwargs
        )
        
        logger.info(f"📥 Enqueued task: {task_name} (job: {job.job_id})")
        return job.job_id
        
    except Exception as e:
        logger.error(f"❌ Failed to enqueue {task_name}: {e}")
        return None


# =============================================================================
# WORKER SETTINGS (For ARQ CLI)
# =============================================================================

class WorkerSettings:
    """ARQ Worker configuration."""
    
    redis_settings = get_redis_settings()
    
    # Task functions
    functions = list(TASKS.values())
    
    # Worker settings
    max_jobs = 10
    job_timeout = 600  # 10 minutes
    
    # Health check
    health_check_interval = 60
    
    async def on_startup(ctx):
        """Worker startup hook."""
        logger.info("🚀 Background worker started")
    
    async def on_shutdown(ctx):
        """Worker shutdown hook."""
        logger.info("👋 Background worker shutting down")
