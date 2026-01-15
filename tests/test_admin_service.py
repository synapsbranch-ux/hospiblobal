"""
HOSPIGLOBAL - Admin Service Tests (PostgreSQL)
===============================================
Tests d'intégration pour la couche service du module Admin.

Ces tests valident la logique métier des opérations CRUD sur les Tenants,
en utilisant une vraie connexion PostgreSQL (base de test isolée).

Usage:
    pytest tests/test_admin_service.py -v
"""

import pytest
from uuid import UUID

from app.module.admin import service
from app.module.admin.models import TenantCreate, TenantUpdate


# =============================================================================
# TEST: TENANT CREATION
# =============================================================================

class TestCreateTenant:
    """Tests for tenant creation functionality."""
    
    @pytest.mark.asyncio
    async def test_create_tenant_success(self, db, sample_tenant_data):
        """
        Test successful tenant creation.
        
        GIVEN: Valid tenant data with name and domains
        WHEN: create_tenant() is called
        THEN: A tenant is created with a valid UUID
        """
        payload = TenantCreate(**sample_tenant_data)
        
        result = await service.create_tenant(db, payload)
        
        # Verify the result
        assert result is not None
        assert result.name == sample_tenant_data["name"]
        assert result.domains == [d.lower() for d in sample_tenant_data["domains"]]
        assert result.is_active is True
        assert result.created_at is not None
        
        # Verify ID is a valid UUID string
        assert result.id is not None
        UUID(result.id)  # Will raise if invalid
    
    @pytest.mark.asyncio
    async def test_create_tenant_defaults(self, db):
        """
        Test tenant creation with minimal data (defaults applied).
        """
        payload = TenantCreate(
            name="Minimal Hospital",
            domains=["minimal.local"]
        )
        
        result = await service.create_tenant(db, payload)
        
        assert result.plan_id is None  # No plan assigned by default
        assert result.is_active is True
    
    @pytest.mark.asyncio
    async def test_create_tenant_normalizes_domains(self, db):
        """
        Test that domains are normalized to lowercase.
        """
        payload = TenantCreate(
            name="Case Test Hospital",
            domains=["UPPERCASE.LOCAL", "MixedCase.MonSaaS.com"]
        )
        
        result = await service.create_tenant(db, payload)
        
        assert "uppercase.local" in result.domains
        assert "mixedcase.monsaas.com" in result.domains


# =============================================================================
# TEST: DUPLICATE DOMAIN REJECTION
# =============================================================================

class TestDuplicateDomainRejection:
    """Tests for domain uniqueness enforcement."""
    
    @pytest.mark.asyncio
    async def test_duplicate_domain_raises_error(self, db, sample_tenant_data):
        """
        Test that duplicate domains are rejected.
        """
        # Create first tenant
        first_payload = TenantCreate(**sample_tenant_data)
        await service.create_tenant(db, first_payload)
        
        # Try to create second tenant with overlapping domain
        duplicate_payload = TenantCreate(
            name="Hôpital Copie",
            domains=["clinique-alpha.local"]  # Same as first tenant
        )
        
        with pytest.raises(service.DomainAlreadyExistsError) as exc_info:
            await service.create_tenant(db, duplicate_payload)
        
        assert "clinique-alpha.local" in exc_info.value.domains
    
    @pytest.mark.asyncio
    async def test_partial_domain_overlap_rejected(self, db, sample_tenant_data):
        """
        Test that partial domain overlap is also rejected.
        """
        await service.create_tenant(db, TenantCreate(**sample_tenant_data))
        
        payload = TenantCreate(
            name="Overlap Test",
            domains=["new-domain.local", "alpha.monsaas.com"]  # alpha.monsaas.com exists
        )
        
        with pytest.raises(service.DomainAlreadyExistsError):
            await service.create_tenant(db, payload)
    
    @pytest.mark.asyncio
    async def test_different_domains_allowed(self, db, sample_tenant_data, sample_tenant_data_beta):
        """
        Test that different domains can coexist.
        """
        tenant_a = await service.create_tenant(db, TenantCreate(**sample_tenant_data))
        tenant_b = await service.create_tenant(db, TenantCreate(**sample_tenant_data_beta))
        
        assert tenant_a.id != tenant_b.id
        assert set(tenant_a.domains).isdisjoint(set(tenant_b.domains))


# =============================================================================
# TEST: TENANT RESOLUTION BY HOST
# =============================================================================

class TestGetTenantByHost:
    """
    Tests for the CRITICAL get_tenant_by_host() function.
    """
    
    @pytest.mark.asyncio
    async def test_resolve_tenant_by_primary_domain(self, db, sample_tenant_data):
        """
        Test resolution by the first domain in the list.
        """
        created = await service.create_tenant(db, TenantCreate(**sample_tenant_data))
        
        result = await service.get_tenant_by_host(db, "clinique-alpha.local")
        
        assert result is not None
        assert result["id"] == created.id
        assert result["name"] == sample_tenant_data["name"]
    
    @pytest.mark.asyncio
    async def test_resolve_tenant_by_secondary_domain(self, db, sample_tenant_data):
        """
        Test resolution by a secondary domain.
        """
        created = await service.create_tenant(db, TenantCreate(**sample_tenant_data))
        
        result = await service.get_tenant_by_host(db, "alpha.monsaas.com")
        
        assert result is not None
        assert result["id"] == created.id
    
    @pytest.mark.asyncio
    async def test_resolve_unknown_host_returns_none(self, db, sample_tenant_data):
        """
        Test that unknown hosts return None.
        """
        await service.create_tenant(db, TenantCreate(**sample_tenant_data))
        
        result = await service.get_tenant_by_host(db, "unknown.hacker.com")
        
        assert result is None
    
    @pytest.mark.asyncio
    async def test_inactive_tenant_not_resolved(self, db, sample_tenant_data):
        """
        Test that inactive tenants are not resolved.
        """
        created = await service.create_tenant(db, TenantCreate(**sample_tenant_data))
        
        # Deactivate the tenant
        await service.deactivate_tenant(db, created.id)
        
        result = await service.get_tenant_by_host(db, "clinique-alpha.local")
        
        assert result is None
    
    @pytest.mark.asyncio
    async def test_case_insensitive_resolution(self, db, sample_tenant_data):
        """
        Test that host resolution is case-insensitive.
        """
        await service.create_tenant(db, TenantCreate(**sample_tenant_data))
        
        result = await service.get_tenant_by_host(db, "CLINIQUE-ALPHA.LOCAL")
        
        assert result is not None


# =============================================================================
# TEST: TENANT OPERATIONS
# =============================================================================

class TestTenantOperations:
    """Tests for additional tenant operations."""
    
    @pytest.mark.asyncio
    async def test_get_tenant_by_id(self, db, sample_tenant_data):
        """Test fetching a tenant by its UUID."""
        created = await service.create_tenant(db, TenantCreate(**sample_tenant_data))
        
        result = await service.get_tenant_by_id(db, created.id)
        
        assert result is not None
        assert result.id == created.id
        assert result.name == created.name
    
    @pytest.mark.asyncio
    async def test_list_tenants(self, db, sample_tenant_data, sample_tenant_data_beta):
        """Test listing all tenants."""
        await service.create_tenant(db, TenantCreate(**sample_tenant_data))
        await service.create_tenant(db, TenantCreate(**sample_tenant_data_beta))
        
        result = await service.list_tenants(db)
        
        assert len(result) == 2
    
    @pytest.mark.asyncio
    async def test_deactivate_tenant(self, db, sample_tenant_data):
        """Test soft-deleting a tenant."""
        created = await service.create_tenant(db, TenantCreate(**sample_tenant_data))
        
        success = await service.deactivate_tenant(db, created.id)
        
        assert success is True
        
        # Verify tenant is now inactive
        tenant = await service.get_tenant_by_id(db, created.id)
        assert tenant.is_active is False
