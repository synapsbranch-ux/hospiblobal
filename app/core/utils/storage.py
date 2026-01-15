"""
HOSPIGLOBAL - Storage Engine (Segregated S3)
=============================================
Secure file storage with mandatory tenant isolation.
All files are stored under {tenant_id}/{doc_type}/ prefix.

Usage:
    from app.core.storage import StorageService
    
    storage = StorageService(tenant_id="123")
    url = await storage.upload("documents", file, "patient_001.pdf")
    download_url = await storage.get_presigned_url("documents/patient_001.pdf")
"""

import logging
import mimetypes
from typing import Optional, BinaryIO
from datetime import datetime
from uuid import uuid4

import boto3
from botocore.exceptions import ClientError

from app.core.config import settings

logger = logging.getLogger(__name__)


class StorageService:
    """
    Tenant-isolated S3 storage service.
    
    All operations enforce tenant prefix to prevent cross-tenant access.
    """
    
    def __init__(self, tenant_id: str):
        """
        Initialize storage for a specific tenant.
        
        Args:
            tenant_id: The tenant UUID (used as S3 prefix)
        """
        self.tenant_id = tenant_id
        self.bucket = getattr(settings, 'S3_BUCKET', 'hospiglobal-storage')
        self.region = getattr(settings, 'AWS_REGION', 'us-east-1')
        
        self._client = boto3.client(
            's3',
            region_name=self.region
        )
    
    def _build_key(self, doc_type: str, filename: str) -> str:
        """
        Build S3 key with mandatory tenant prefix.
        
        Structure: {tenant_id}/{doc_type}/{filename}
        Example: a1b2c3/radiology/scan_001.dcm
        """
        safe_filename = filename.replace('..', '').lstrip('/')
        return f"{self.tenant_id}/{doc_type}/{safe_filename}"
    
    async def upload(
        self,
        doc_type: str,
        file: BinaryIO,
        filename: Optional[str] = None,
        content_type: Optional[str] = None
    ) -> str:
        """
        Upload a file to tenant-isolated storage.
        
        Args:
            doc_type: Category (e.g., "radiology", "invoices", "documents")
            file: File-like object to upload
            filename: Original filename (auto-generated if not provided)
            content_type: MIME type (auto-detected if not provided)
            
        Returns:
            S3 key of uploaded file
        """
        # Generate unique filename if not provided
        if not filename:
            ext = ".bin"
            filename = f"{uuid4().hex}{ext}"
        
        key = self._build_key(doc_type, filename)
        
        # Detect content type
        if not content_type:
            content_type, _ = mimetypes.guess_type(filename)
            content_type = content_type or 'application/octet-stream'
        
        try:
            self._client.upload_fileobj(
                file,
                self.bucket,
                key,
                ExtraArgs={
                    'ContentType': content_type,
                    'ServerSideEncryption': 'AES256',
                    'Metadata': {
                        'tenant_id': self.tenant_id,
                        'uploaded_at': datetime.utcnow().isoformat()
                    }
                }
            )
            logger.info(f"✅ Uploaded {key} to S3")
            return key
            
        except ClientError as e:
            logger.error(f"❌ S3 upload failed: {e}")
            raise
    
    async def download(self, key: str) -> bytes:
        """
        Download a file from storage.
        
        Args:
            key: Full S3 key (must start with tenant prefix)
            
        Returns:
            File contents as bytes
        """
        # Security: Verify tenant prefix
        if not key.startswith(f"{self.tenant_id}/"):
            raise PermissionError(f"Access denied: Key {key} does not belong to tenant {self.tenant_id}")
        
        try:
            response = self._client.get_object(Bucket=self.bucket, Key=key)
            return response['Body'].read()
        except ClientError as e:
            logger.error(f"❌ S3 download failed: {e}")
            raise
    
    async def get_presigned_url(
        self,
        key: str,
        expiration: int = 3600,
        for_upload: bool = False
    ) -> str:
        """
        Generate a presigned URL for secure access.
        
        Args:
            key: S3 key (will be prefixed with tenant if relative)
            expiration: URL validity in seconds (default: 1 hour)
            for_upload: If True, generate upload URL; else download URL
            
        Returns:
            Presigned URL string
        """
        # Ensure tenant prefix
        if not key.startswith(f"{self.tenant_id}/"):
            key = f"{self.tenant_id}/{key}"
        
        method = 'put_object' if for_upload else 'get_object'
        
        try:
            url = self._client.generate_presigned_url(
                ClientMethod=method,
                Params={'Bucket': self.bucket, 'Key': key},
                ExpiresIn=expiration
            )
            return url
        except ClientError as e:
            logger.error(f"❌ Presigned URL generation failed: {e}")
            raise
    
    async def delete(self, key: str) -> bool:
        """
        Delete a file from storage.
        
        Args:
            key: Full S3 key (must start with tenant prefix)
            
        Returns:
            True if deleted
        """
        if not key.startswith(f"{self.tenant_id}/"):
            raise PermissionError(f"Access denied: Cannot delete {key}")
        
        try:
            self._client.delete_object(Bucket=self.bucket, Key=key)
            logger.info(f"Deleted {key}")
            return True
        except ClientError as e:
            logger.error(f"❌ S3 delete failed: {e}")
            return False
    
    async def list_files(self, doc_type: str, prefix: str = "") -> list:
        """
        List files in a document category.
        
        Args:
            doc_type: Category (e.g., "documents")
            prefix: Additional prefix filter
            
        Returns:
            List of file keys
        """
        full_prefix = f"{self.tenant_id}/{doc_type}/{prefix}"
        
        try:
            response = self._client.list_objects_v2(
                Bucket=self.bucket,
                Prefix=full_prefix
            )
            
            files = []
            for obj in response.get('Contents', []):
                files.append({
                    'key': obj['Key'],
                    'size': obj['Size'],
                    'last_modified': obj['LastModified'].isoformat()
                })
            
            return files
            
        except ClientError as e:
            logger.error(f"❌ S3 list failed: {e}")
            return []
