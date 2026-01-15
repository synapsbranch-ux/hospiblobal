"""
HOSPIGLOBAL - Middleware Resolution Tests (PostgreSQL)
=======================================================
Tests d'intégration pour le TenantMiddleware.

C'EST LE TEST LE PLUS IMPORTANT DU PROJET.

Usage:
    pytest tests/test_middleware_resolution.py -v
"""

import pytest
from httpx import AsyncClient


# =============================================================================
# TEST: TENANT CREATION VIA API
# =============================================================================

class TestTenantCreationAPI:
    """Tests for tenant creation through the REST API."""
    
    @pytest.mark.asyncio
    async def test_create_tenant_via_api(self, client: AsyncClient):
        """
        Test Case 1: Setup - Create a hospital via API.
        """
        tenant_data = {
            "name": "Clinique A",
            "domains": ["clinique-a.local"]
        }
        
        response = await client.post(
            "/admin/tenants",
            json=tenant_data
        )
        
        assert response.status_code == 201
        
        data = response.json()
        assert data["name"] == "Clinique A"
        assert "clinique-a.local" in data["domains"]
        assert data["is_active"] is True
        assert "id" in data
    
    @pytest.mark.asyncio
    async def test_create_tenant_duplicate_domain_rejected(self, client: AsyncClient):
        """
        Test that duplicate domains are rejected via API.
        """
        # Create first tenant
        first = {
            "name": "First Hospital",
            "domains": ["test.local"]
        }
        response1 = await client.post("/admin/tenants", json=first)
        assert response1.status_code == 201
        
        # Try to create duplicate
        duplicate = {
            "name": "Duplicate Hospital",
            "domains": ["test.local"]  # Same domain
        }
        response2 = await client.post("/admin/tenants", json=duplicate)
        
        assert response2.status_code == 409
        assert "conflicting_domains" in response2.json()["detail"]


# =============================================================================
# TEST: SUCCESSFUL TENANT RESOLUTION (200 OK)
# =============================================================================

class TestSuccessfulResolution:
    """Tests for successful tenant resolution."""
    
    @pytest.mark.asyncio
    async def test_resolution_with_registered_domain(self, client: AsyncClient):
        """
        Test Case 2: Résolution Réussie (200 OK).
        """
        # Setup: Create the tenant
        tenant_data = {
            "name": "Clinique A",
            "domains": ["clinique-a.local"]
        }
        create_response = await client.post("/admin/tenants", json=tenant_data)
        assert create_response.status_code == 201
        created_tenant = create_response.json()
        
        # Test: Request with the registered Host
        response = await client.get(
            "/debug",
            headers={"Host": "clinique-a.local"}
        )
        
        # Assert
        assert response.status_code == 200
        
        data = response.json()
        assert data["connected_tenant"] is not None
        assert data["connected_tenant"]["name"] == "Clinique A"
        assert data["connected_tenant"]["id"] == created_tenant["id"]
    
    @pytest.mark.asyncio
    async def test_resolution_with_secondary_domain(self, client: AsyncClient):
        """
        Test resolution with a secondary domain.
        """
        tenant_data = {
            "name": "Multi-Domain Hospital",
            "domains": ["primary.local", "secondary.local", "tertiary.local"]
        }
        create_response = await client.post("/admin/tenants", json=tenant_data)
        assert create_response.status_code == 201
        
        # Test with each domain
        for domain in ["primary.local", "secondary.local", "tertiary.local"]:
            response = await client.get(
                "/debug",
                headers={"Host": domain}
            )
            assert response.status_code == 200
            assert response.json()["connected_tenant"]["name"] == "Multi-Domain Hospital"


# =============================================================================
# TEST: FAILED TENANT RESOLUTION (404 NOT FOUND)
# =============================================================================

class TestFailedResolution:
    """Tests for failed tenant resolution."""
    
    @pytest.mark.asyncio
    async def test_unknown_domain_returns_404(self, client: AsyncClient):
        """
        Test Case 3: Résolution Échouée (404 Not Found).
        """
        response = await client.get(
            "/debug",
            headers={"Host": "hacker.bad-domain.com"}
        )
        
        assert response.status_code == 404
        assert "Institution not found" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_similar_domain_not_resolved(self, client: AsyncClient):
        """
        Test that similar-looking domains don't accidentally match.
        """
        # Create legitimate tenant
        await client.post("/admin/tenants", json={
            "name": "Legit Hospital",
            "domains": ["hospital.local"]
        })
        
        # Test various attack vectors
        attack_domains = [
            "hospital.local.evil.com",  # Subdomain attack
            "xhospital.local",           # Prefix attack
            "hospital.localx",           # Suffix attack
        ]
        
        for domain in attack_domains:
            response = await client.get(
                "/debug",
                headers={"Host": domain}
            )
            assert response.status_code == 404, f"Expected 404 for {domain}"
        
        # Case insensitive should work
        response = await client.get("/debug", headers={"Host": "HOSPITAL.LOCAL"})
        assert response.status_code == 200
    
    @pytest.mark.asyncio
    async def test_inactive_tenant_returns_404(self, client: AsyncClient):
        """
        Test that deactivated tenants return 404.
        """
        # Create and then deactivate
        create_response = await client.post("/admin/tenants", json={
            "name": "To Be Deactivated",
            "domains": ["deactivated.local"]
        })
        tenant_id = create_response.json()["id"]
        
        # Deactivate
        delete_response = await client.delete(f"/admin/tenants/{tenant_id}")
        assert delete_response.status_code == 204
        
        # Try to access
        response = await client.get(
            "/debug",
            headers={"Host": "deactivated.local"}
        )
        
        assert response.status_code == 404


# =============================================================================
# TEST: EXCLUDED ROUTES (PUBLIC ACCESS)
# =============================================================================

class TestExcludedRoutes:
    """Tests for routes that bypass tenant resolution."""
    
    @pytest.mark.asyncio
    async def test_admin_routes_bypass_resolution(self, client: AsyncClient):
        """
        Test Case 4: Exclusion (Routes Publiques).
        """
        response = await client.get(
            "/admin/tenants",
            headers={"Host": "random-invalid-host.evil"}
        )
        
        assert response.status_code != 404
        assert response.status_code == 200
    
    @pytest.mark.asyncio
    async def test_docs_route_accessible(self, client: AsyncClient):
        """Test that Swagger docs are accessible without tenant context."""
        response = await client.get(
            "/docs",
            headers={"Host": "any-domain.com"}
        )
        
        assert response.status_code != 404
        assert response.status_code in [200, 307]
    
    @pytest.mark.asyncio
    async def test_health_endpoint_accessible(self, client: AsyncClient):
        """Test that health check is accessible without tenant context."""
        response = await client.get(
            "/health",
            headers={"Host": "monitoring.internal"}
        )
        
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"
    
    @pytest.mark.asyncio
    async def test_root_endpoint_accessible(self, client: AsyncClient):
        """Test that root endpoint is accessible without tenant context."""
        response = await client.get(
            "/",
            headers={"Host": "any.domain.com"}
        )
        
        assert response.status_code == 200
        assert response.json()["status"] == "operational"


# =============================================================================
# TEST: MULTI-TENANT ISOLATION
# =============================================================================

class TestMultiTenantIsolation:
    """Tests to verify strict isolation between tenants."""
    
    @pytest.mark.asyncio
    async def test_different_tenants_different_contexts(self, client: AsyncClient):
        """
        Test that different domains resolve to different tenants.
        """
        # Create two tenants
        tenant_a = await client.post("/admin/tenants", json={
            "name": "Hospital A",
            "domains": ["hospital-a.local"]
        })
        tenant_b = await client.post("/admin/tenants", json={
            "name": "Hospital B",
            "domains": ["hospital-b.local"]
        })
        
        # Verify each resolves correctly
        response_a = await client.get("/debug", headers={"Host": "hospital-a.local"})
        response_b = await client.get("/debug", headers={"Host": "hospital-b.local"})
        
        assert response_a.status_code == 200
        assert response_b.status_code == 200
        
        # Verify DIFFERENT tenants
        context_a = response_a.json()["connected_tenant"]
        context_b = response_b.json()["connected_tenant"]
        
        assert context_a["id"] != context_b["id"]
        assert context_a["name"] == "Hospital A"
        assert context_b["name"] == "Hospital B"
