# HospiGlobal Database Documentation

This document summarizes the database schema for the HospiGlobal SaaS platform. The application uses a "Code-First" approach via **SQLModel** (SQLAlchemy).

> **Note**: This schema is managed by `app/module/*/models.py` files. The `scripts/schema.sql` file is a reference snapshot and may lag behind the actual code logic.

## 1. Core Administration (SaaS)
Managed by `app/module/admin/models.py`.

| Table | Description | Key Columns |
| :--- | :--- | :--- |
| **tenants** | Core Multi-tenant Entity | `id`, `name`, `domains` (JSON), `plan_id`, `config_overrides` (JSON) |
| **users** | Platform Users (Global) | `id`, `tenant_id`, `email`, `role` (super_admin, tenant_admin, doctor...), `specialty_id` |
| **plans** | Subscription Tiers | `id` (e.g. tier_starter), `price_cents`, `quota_limits` (JSON) |
| **catalog_features** | Feature Flags Reference | `id`, `category` (module, security), `is_core` |
| **catalog_quotas** | Quota Definitions | `id`, `unit`, `default_value` |

## 2. Billing & Finance
Managed by `app/module/billing/models.py`.

| Table | Description | Key Columns |
| :--- | :--- | :--- |
| **invoices** | SaaS Invoices | `id`, `tenant_id`, `status` (DRAFT, SENT, PAID), `amount_cents`, `line_items` (JSON) |
| **quotes** | Estimates/Devis (**NEW**) | `id`, `tenant_id`, `status` (DRAFT, SENT, ACCEPTED, CONVERTED), `valid_until` |
| **payments** | Transactions | `id`, `invoice_id`, `amount_cents`, `provider_id` (Stripe ID), `status` |
| **subscriptions** | Recurring Billing | `id`, `tenant_id`, `plan_id`, `stripe_subscription_id`, `current_period_end` |
| **payment_methods** | Stored Cards/Banks | `id`, `tenant_id`, `stripe_payment_method_id`, `last4`, `brand` |

## 3. Support (Help Desk)
Managed by `app/module/support/models.py`.

| Table | Description | Key Columns |
| :--- | :--- | :--- |
| **support_tickets** | Support Tickets | `id`, `tenant_id`, `user_id` (creator), `assigned_to` (admin), `status` (OPEN, IN_PROGRESS...), `priority` |
| **ticket_messages** | Ticket Conversation | `id`, `ticket_id`, `user_id` (sender), `content`, `is_internal` (bool), `attachments` (List) |

## 4. Medical Core (EMR)
Managed by `app/module/emr/models.py` (Reference).

| Table | Description | Key Columns |
| :--- | :--- | :--- |
| **emr_patients** | Patient Records | `id`, `tenant_id`, `first_name`, `last_name`, `dob` |
| **med_appointments** | Scheduling | `id`, `patient_id`, `practitioner_id`, `scheduled_start`, `status` |
| **med_encounters** | Clinical Visits | `id`, `patient_id`, `encounter_type`, `clinincal_notes` |

## 5. Ghost Tables vs Real Tables
- **Real Tables**: Tables defined in `models.py` that correspond to `SQLModel(table=True)`. These are created automatically on startup or via Alembic.
- **Ghost Tables**: Any table mentioned in old documentation or `schema.sql` that does NOT have a corresponding Python model is considered deprecated/ghost.
- **Sync Status**: The `quotes` table was recently added in the Python code. If using a pre-existing DB dump, you must run migrations or let the app auto-create it (if configured) to sync the schema.
