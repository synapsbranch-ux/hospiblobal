-- Fallback Seed Data
-- Run this if the Python script fails to connect to DB
-- Usage: psql -d railway -f scripts/seed_user.sql

-- 1. Insert Tenant (if not exists)
INSERT INTO tenants (id, name, is_active, plan_id, config_overrides, domains, created_at)
VALUES (
    '1e668694-3398-4daf-9bfc-bf739d94b953', 
    'Hospiglobal Demo', 
    true, 
    'tier_hospital', 
    '{}', 
    '["demo-hospital.localhost"]', 
    NOW()
) ON CONFLICT (id) DO NOTHING;

-- 2. Insert User (Linked to Cognito Sub)
-- Cognito Sub: 44489438-70a1-7085-78b7-2400ae731345
INSERT INTO users (id, email, hashed_password, first_name, last_name, is_active, is_superuser, role, tenant_id, created_at, updated_at)
VALUES (
    '44489438-70a1-7085-78b7-2400ae731345',
    'admin@demo.hospiglobal.com',
    'COGNITO_MANAGED',
    'Jean',
    'Dupont',
    true,
    false,
    'admin',
    '1e668694-3398-4daf-9bfc-bf739d94b953',
    NOW(),
    NOW()
) ON CONFLICT (id) DO UPDATE 
SET tenant_id = EXCLUDED.tenant_id;
