"""Add medical module tables

Revision ID: 20251229_medical_tables
Revises: 20251228_1428_17e5b49df509_add_tenant_structure_tables
Create Date: 2025-12-29 17:30:00

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers
revision: str = '20251229_medical_tables'
down_revision: Union[str, None] = '17e5b49df509'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Reference Tables
    op.create_table('ref_specialties',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('code', sa.String(50), nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('name_en', sa.String(100), nullable=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('icon', sa.String(50), nullable=True),
        sa.Column('color', sa.String(20), nullable=True),
        sa.Column('default_duration_minutes', sa.Integer(), nullable=False, default=30),
        sa.Column('is_active', sa.Boolean(), nullable=False, default=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code')
    )
    op.create_index('ix_ref_specialties_code', 'ref_specialties', ['code'])

    # EMR Tables
    op.create_table('emr_patients',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('human_id', sa.String(50), nullable=False),
        sa.Column('first_name', sa.String(100), nullable=False),
        sa.Column('last_name', sa.String(100), nullable=False),
        sa.Column('date_of_birth', sa.Date(), nullable=False),
        sa.Column('gender', sa.String(20), nullable=False),
        sa.Column('blood_type', sa.String(10), nullable=True),
        sa.Column('phone', sa.String(20), nullable=True),
        sa.Column('email', sa.String(255), nullable=True),
        sa.Column('national_id', sa.String(50), nullable=True),
        sa.Column('addresses', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('emergency_contacts', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('photo_url', sa.String(500), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, default=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('human_id')
    )
    op.create_index('ix_emr_patients_tenant_id', 'emr_patients', ['tenant_id'])
    op.create_index('ix_emr_patients_human_id', 'emr_patients', ['human_id'])

    op.create_table('emr_medical_history',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('patient_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('condition_type', sa.String(30), nullable=False),
        sa.Column('condition_name', sa.String(200), nullable=False),
        sa.Column('icd10_code', sa.String(20), nullable=True),
        sa.Column('onset_date', sa.Date(), nullable=True),
        sa.Column('resolution_date', sa.Date(), nullable=True),
        sa.Column('is_current', sa.Boolean(), nullable=False, default=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['patient_id'], ['emr_patients.id']),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_emr_medical_history_tenant_id', 'emr_medical_history', ['tenant_id'])
    op.create_index('ix_emr_medical_history_patient_id', 'emr_medical_history', ['patient_id'])

    op.create_table('emr_allergies',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('patient_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('allergen_type', sa.String(20), nullable=False),
        sa.Column('allergen_name', sa.String(200), nullable=False),
        sa.Column('reaction', sa.String(500), nullable=True),
        sa.Column('severity', sa.String(20), nullable=False),
        sa.Column('onset_date', sa.Date(), nullable=True),
        sa.Column('is_verified', sa.Boolean(), nullable=False, default=False),
        sa.Column('verified_by_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('verified_at', sa.DateTime(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['patient_id'], ['emr_patients.id']),
        sa.ForeignKeyConstraint(['verified_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_emr_allergies_tenant_id', 'emr_allergies', ['tenant_id'])
    op.create_index('ix_emr_allergies_patient_id', 'emr_allergies', ['patient_id'])

    op.create_table('emr_documents',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('patient_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('document_type', sa.String(50), nullable=False),
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('s3_key', sa.String(500), nullable=False),
        sa.Column('file_name', sa.String(255), nullable=False),
        sa.Column('file_size_bytes', sa.Integer(), nullable=True),
        sa.Column('mime_type', sa.String(100), nullable=True),
        sa.Column('uploaded_by_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['patient_id'], ['emr_patients.id']),
        sa.ForeignKeyConstraint(['uploaded_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_emr_documents_tenant_id', 'emr_documents', ['tenant_id'])
    op.create_index('ix_emr_documents_patient_id', 'emr_documents', ['patient_id'])


def downgrade() -> None:
    op.drop_table('emr_documents')
    op.drop_table('emr_allergies')
    op.drop_table('emr_medical_history')
    op.drop_table('emr_patients')
    op.drop_table('ref_specialties')
