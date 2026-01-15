"""Add addon module tables (inventory, billing, lab, radio, hospital, specialty)

Revision ID: 20251229_addon_tables
Revises: 20251229_clinical_tables
Create Date: 2025-12-29 17:40:00
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '20251229_addon_tables'
down_revision: Union[str, None] = '20251229_clinical_tables'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Inventory
    op.create_table('stk_products',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('generic_name', sa.String(200), nullable=True),
        sa.Column('sku', sa.String(50), nullable=False),
        sa.Column('product_type', sa.String(20), nullable=False),
        sa.Column('category', sa.String(100), nullable=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('unit', sa.String(30), default='unit'),
        sa.Column('packaging', sa.String(100), nullable=True),
        sa.Column('min_stock_level', sa.Integer(), default=10),
        sa.Column('max_stock_level', sa.Integer(), nullable=True),
        sa.Column('reorder_quantity', sa.Integer(), nullable=True),
        sa.Column('price_cost_cents', sa.Integer(), default=0),
        sa.Column('price_sell_cents', sa.Integer(), default=0),
        sa.Column('tax_rate', sa.Float(), default=0.0),
        sa.Column('requires_prescription', sa.Boolean(), default=True),
        sa.Column('is_controlled', sa.Boolean(), default=False),
        sa.Column('supplier', sa.String(200), nullable=True),
        sa.Column('manufacturer', sa.String(200), nullable=True),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_stk_products_tenant_id', 'stk_products', ['tenant_id'])

    op.create_table('stk_lots',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('product_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('batch_number', sa.String(100), nullable=False),
        sa.Column('expiry_date', sa.Date(), nullable=True),
        sa.Column('location_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('quantity_on_hand', sa.Integer(), default=0),
        sa.Column('quantity_reserved', sa.Integer(), default=0),
        sa.Column('unit_cost_cents', sa.Integer(), nullable=True),
        sa.Column('received_date', sa.Date(), nullable=False),
        sa.Column('received_by_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('purchase_order', sa.String(100), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['product_id'], ['stk_products.id']),
        sa.ForeignKeyConstraint(['location_id'], ['locations.id']),
        sa.ForeignKeyConstraint(['received_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_stk_lots_tenant_id', 'stk_lots', ['tenant_id'])

    op.create_table('stk_movements',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('product_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('lot_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('qty_change', sa.Integer(), nullable=False),
        sa.Column('reason', sa.String(20), nullable=False),
        sa.Column('reference_type', sa.String(50), nullable=True),
        sa.Column('reference_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('from_location_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('to_location_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('unit_cost_cents', sa.Integer(), nullable=True),
        sa.Column('total_cost_cents', sa.Integer(), nullable=True),
        sa.Column('performed_by_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['product_id'], ['stk_products.id']),
        sa.ForeignKeyConstraint(['lot_id'], ['stk_lots.id']),
        sa.ForeignKeyConstraint(['performed_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_stk_movements_created_at', 'stk_movements', ['created_at'])

    # Patient Billing
    op.create_table('fin_services',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('code', sa.String(50), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('category', sa.String(100), nullable=True),
        sa.Column('base_price_cents', sa.Integer(), default=0),
        sa.Column('duration_minutes', sa.Integer(), nullable=True),
        sa.Column('tax_rate', sa.Float(), default=0.0),
        sa.Column('insurance_code', sa.String(50), nullable=True),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.PrimaryKeyConstraint('id')
    )

    op.create_table('fin_insurance_policies',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('patient_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('insurer_name', sa.String(200), nullable=False),
        sa.Column('policy_number', sa.String(100), nullable=False),
        sa.Column('group_number', sa.String(100), nullable=True),
        sa.Column('coverage_percent', sa.Integer(), default=80),
        sa.Column('deductible_cents', sa.Integer(), nullable=True),
        sa.Column('deductible_met_cents', sa.Integer(), default=0),
        sa.Column('max_coverage_cents', sa.Integer(), nullable=True),
        sa.Column('valid_from', sa.Date(), nullable=False),
        sa.Column('valid_until', sa.Date(), nullable=False),
        sa.Column('holder_name', sa.String(200), nullable=True),
        sa.Column('holder_relationship', sa.String(50), nullable=True),
        sa.Column('insurer_phone', sa.String(20), nullable=True),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('is_primary', sa.Boolean(), default=True),
        sa.Column('verified', sa.Boolean(), default=False),
        sa.Column('verified_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['patient_id'], ['emr_patients.id']),
        sa.PrimaryKeyConstraint('id')
    )

    op.create_table('fin_invoices',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('human_id', sa.String(50), nullable=False, unique=True),
        sa.Column('patient_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('encounter_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('subtotal_cents', sa.Integer(), default=0),
        sa.Column('tax_amount_cents', sa.Integer(), default=0),
        sa.Column('discount_cents', sa.Integer(), default=0),
        sa.Column('total_amount_cents', sa.Integer(), default=0),
        sa.Column('insurance_share_cents', sa.Integer(), default=0),
        sa.Column('patient_share_cents', sa.Integer(), default=0),
        sa.Column('amount_paid_cents', sa.Integer(), default=0),
        sa.Column('balance_due_cents', sa.Integer(), default=0),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('issue_date', sa.Date(), nullable=False),
        sa.Column('due_date', sa.Date(), nullable=True),
        sa.Column('paid_at', sa.DateTime(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('pdf_s3_key', sa.String(500), nullable=True),
        sa.Column('created_by_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['patient_id'], ['emr_patients.id']),
        sa.ForeignKeyConstraint(['created_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_fin_invoices_human_id', 'fin_invoices', ['human_id'])

    op.create_table('fin_invoice_items',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('invoice_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('item_type', sa.String(20), nullable=False),
        sa.Column('item_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('code', sa.String(50), nullable=True),
        sa.Column('description', sa.String(500), nullable=False),
        sa.Column('quantity', sa.Integer(), default=1),
        sa.Column('unit_price_cents', sa.Integer(), default=0),
        sa.Column('discount_cents', sa.Integer(), default=0),
        sa.Column('tax_rate', sa.Float(), default=0.0),
        sa.Column('tax_amount_cents', sa.Integer(), default=0),
        sa.Column('total_cents', sa.Integer(), default=0),
        sa.Column('sort_order', sa.Integer(), default=0),
        sa.ForeignKeyConstraint(['invoice_id'], ['fin_invoices.id']),
        sa.PrimaryKeyConstraint('id')
    )

    op.create_table('fin_payments',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('invoice_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('amount_cents', sa.Integer(), nullable=False),
        sa.Column('payment_method', sa.String(20), nullable=False),
        sa.Column('reference_number', sa.String(100), nullable=True),
        sa.Column('insurance_policy_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('insurance_claim_number', sa.String(100), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('received_by_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('paid_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['invoice_id'], ['fin_invoices.id']),
        sa.ForeignKeyConstraint(['received_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )


def downgrade() -> None:
    op.drop_table('fin_payments')
    op.drop_table('fin_invoice_items')
    op.drop_table('fin_invoices')
    op.drop_table('fin_insurance_policies')
    op.drop_table('fin_services')
    op.drop_table('stk_movements')
    op.drop_table('stk_lots')
    op.drop_table('stk_products')
