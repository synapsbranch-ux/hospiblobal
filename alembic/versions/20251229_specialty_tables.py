"""Add lab, radiology, hospital and specialty tables

Revision ID: 20251229_specialty_tables
Revises: 20251229_addon_tables
Create Date: 2025-12-29 17:45:00
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '20251229_specialty_tables'
down_revision: Union[str, None] = '20251229_addon_tables'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Lab Tables
    op.create_table('lab_analyzers',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('manufacturer', sa.String(100), nullable=True),
        sa.Column('model', sa.String(100), nullable=True),
        sa.Column('serial_number', sa.String(100), nullable=True),
        sa.Column('location_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('protocol', sa.String(20), nullable=False),
        sa.Column('ip_address', sa.String(45), nullable=True),
        sa.Column('port', sa.Integer(), nullable=True),
        sa.Column('config', postgresql.JSONB(), server_default='{}'),
        sa.Column('supported_tests', postgresql.JSONB(), server_default='[]'),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('last_connected_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['location_id'], ['locations.id']),
        sa.PrimaryKeyConstraint('id')
    )

    op.create_table('lab_orders',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('human_id', sa.String(50), nullable=False, unique=True),
        sa.Column('encounter_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('patient_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('ordering_doctor_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('is_urgent', sa.Boolean(), default=False),
        sa.Column('clinical_info', sa.Text(), nullable=True),
        sa.Column('diagnosis_code', sa.String(20), nullable=True),
        sa.Column('tests_ordered', postgresql.JSONB(), server_default='[]'),
        sa.Column('special_instructions', sa.Text(), nullable=True),
        sa.Column('fasting_required', sa.Boolean(), default=False),
        sa.Column('ordered_at', sa.DateTime(), nullable=False),
        sa.Column('collected_at', sa.DateTime(), nullable=True),
        sa.Column('received_at', sa.DateTime(), nullable=True),
        sa.Column('verified_at', sa.DateTime(), nullable=True),
        sa.Column('released_at', sa.DateTime(), nullable=True),
        sa.Column('verified_by_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('report_s3_key', sa.String(500), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['encounter_id'], ['med_encounters.id']),
        sa.ForeignKeyConstraint(['patient_id'], ['emr_patients.id']),
        sa.ForeignKeyConstraint(['ordering_doctor_id'], ['users.id']),
        sa.ForeignKeyConstraint(['verified_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_lab_orders_human_id', 'lab_orders', ['human_id'])

    op.create_table('lab_results',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('order_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('test_code', sa.String(50), nullable=False),
        sa.Column('test_name', sa.String(200), nullable=False),
        sa.Column('value', sa.String(100), nullable=False),
        sa.Column('numeric_value', sa.Float(), nullable=True),
        sa.Column('unit', sa.String(30), nullable=True),
        sa.Column('reference_range', sa.String(100), nullable=True),
        sa.Column('reference_low', sa.Float(), nullable=True),
        sa.Column('reference_high', sa.Float(), nullable=True),
        sa.Column('is_abnormal', sa.Boolean(), default=False),
        sa.Column('is_critical', sa.Boolean(), default=False),
        sa.Column('abnormal_flag', sa.String(10), nullable=True),
        sa.Column('method', sa.String(100), nullable=True),
        sa.Column('analyzer_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('comments', sa.Text(), nullable=True),
        sa.Column('performed_by_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('analyzed_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['order_id'], ['lab_orders.id']),
        sa.ForeignKeyConstraint(['analyzer_id'], ['lab_analyzers.id']),
        sa.ForeignKeyConstraint(['performed_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )

    op.create_table('lab_sample_tracking',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('order_id', postgresql.UUID(as_uuid=True), nullable=False, unique=True),
        sa.Column('barcode', sa.String(100), nullable=False),
        sa.Column('sample_type', sa.String(50), nullable=False),
        sa.Column('container_type', sa.String(50), nullable=True),
        sa.Column('volume_ml', sa.Float(), nullable=True),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('storage_location', sa.String(100), nullable=True),
        sa.Column('storage_temperature', sa.String(20), nullable=True),
        sa.Column('temperature_log', postgresql.JSONB(), server_default='[]'),
        sa.Column('collected_by_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('collected_at', sa.DateTime(), nullable=False),
        sa.Column('received_by_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('received_at', sa.DateTime(), nullable=True),
        sa.Column('is_rejected', sa.Boolean(), default=False),
        sa.Column('rejection_reason', sa.String(500), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['order_id'], ['lab_orders.id']),
        sa.ForeignKeyConstraint(['collected_by_id'], ['users.id']),
        sa.ForeignKeyConstraint(['received_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_lab_sample_tracking_barcode', 'lab_sample_tracking', ['barcode'])

    # Radiology
    op.create_table('rad_studies',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('accession_number', sa.String(50), nullable=False, unique=True),
        sa.Column('encounter_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('patient_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('ordering_doctor_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('modality', sa.String(10), nullable=False),
        sa.Column('study_description', sa.String(500), nullable=False),
        sa.Column('body_part', sa.String(100), nullable=False),
        sa.Column('clinical_indication', sa.Text(), nullable=True),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('is_urgent', sa.Boolean(), default=False),
        sa.Column('study_instance_uid', sa.String(100), nullable=True, unique=True),
        sa.Column('pacs_url', sa.String(500), nullable=True),
        sa.Column('performed_by_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('performed_at', sa.DateTime(), nullable=True),
        sa.Column('radiologist_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('report_content', sa.Text(), nullable=True),
        sa.Column('report_impression', sa.Text(), nullable=True),
        sa.Column('reported_at', sa.DateTime(), nullable=True),
        sa.Column('dictation_audio_key', sa.String(500), nullable=True),
        sa.Column('has_critical_findings', sa.Boolean(), default=False),
        sa.Column('critical_findings_communicated', sa.Boolean(), default=False),
        sa.Column('critical_findings_communicated_to', sa.String(200), nullable=True),
        sa.Column('critical_findings_communicated_at', sa.DateTime(), nullable=True),
        sa.Column('dose_area_product', sa.Float(), nullable=True),
        sa.Column('effective_dose', sa.Float(), nullable=True),
        sa.Column('technical_params', postgresql.JSONB(), server_default='{}'),
        sa.Column('num_images', sa.Integer(), nullable=True),
        sa.Column('num_series', sa.Integer(), nullable=True),
        sa.Column('ordered_at', sa.DateTime(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['encounter_id'], ['med_encounters.id']),
        sa.ForeignKeyConstraint(['patient_id'], ['emr_patients.id']),
        sa.ForeignKeyConstraint(['ordering_doctor_id'], ['users.id']),
        sa.ForeignKeyConstraint(['performed_by_id'], ['users.id']),
        sa.ForeignKeyConstraint(['radiologist_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )

    # Hospital (Inpatient)
    op.create_table('hosp_beds',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('location_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('bed_number', sa.String(20), nullable=False),
        sa.Column('display_name', sa.String(100), nullable=True),
        sa.Column('bed_type', sa.String(50), nullable=True),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('has_oxygen', sa.Boolean(), default=True),
        sa.Column('has_suction', sa.Boolean(), default=True),
        sa.Column('has_monitoring', sa.Boolean(), default=False),
        sa.Column('is_isolation', sa.Boolean(), default=False),
        sa.Column('daily_rate_cents', sa.Integer(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['location_id'], ['locations.id']),
        sa.PrimaryKeyConstraint('id')
    )

    op.create_table('hosp_admissions',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('human_id', sa.String(50), nullable=False, unique=True),
        sa.Column('patient_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('encounter_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('admission_type', sa.String(20), nullable=False),
        sa.Column('attending_doctor_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('department_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('admission_diagnosis', sa.String(500), nullable=True),
        sa.Column('admission_diagnosis_code', sa.String(20), nullable=True),
        sa.Column('admitted_at', sa.DateTime(), nullable=False),
        sa.Column('expected_los_days', sa.Integer(), nullable=True),
        sa.Column('discharged_at', sa.DateTime(), nullable=True),
        sa.Column('discharge_disposition', sa.String(20), nullable=True),
        sa.Column('discharge_diagnosis', sa.String(500), nullable=True),
        sa.Column('discharge_diagnosis_code', sa.String(20), nullable=True),
        sa.Column('discharge_notes', sa.Text(), nullable=True),
        sa.Column('discharge_instructions', sa.Text(), nullable=True),
        sa.Column('follow_up_date', sa.DateTime(), nullable=True),
        sa.Column('follow_up_doctor_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['patient_id'], ['emr_patients.id']),
        sa.ForeignKeyConstraint(['encounter_id'], ['med_encounters.id']),
        sa.ForeignKeyConstraint(['attending_doctor_id'], ['users.id']),
        sa.ForeignKeyConstraint(['department_id'], ['departments.id']),
        sa.PrimaryKeyConstraint('id')
    )

    op.create_table('hosp_bed_assignments',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('admission_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('bed_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('start_time', sa.DateTime(), nullable=False),
        sa.Column('end_time', sa.DateTime(), nullable=True),
        sa.Column('assignment_reason', sa.String(200), nullable=True),
        sa.Column('transferred_from_bed_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('transfer_reason', sa.String(500), nullable=True),
        sa.Column('assigned_by_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('is_current', sa.Boolean(), default=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['admission_id'], ['hosp_admissions.id']),
        sa.ForeignKeyConstraint(['bed_id'], ['hosp_beds.id']),
        sa.ForeignKeyConstraint(['assigned_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )

    # Specialty: Ophthalmology
    op.create_table('oph_exams',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('encounter_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('patient_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('exam_type', sa.String(20), nullable=False),
        sa.Column('data', postgresql.JSONB(), server_default='{}'),
        sa.Column('equipment', sa.String(100), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('performed_by_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('performed_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['encounter_id'], ['med_encounters.id']),
        sa.ForeignKeyConstraint(['patient_id'], ['emr_patients.id']),
        sa.ForeignKeyConstraint(['performed_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )

    op.create_table('oph_prescriptions',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('encounter_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('patient_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('prescription_type', sa.String(20), nullable=False),
        sa.Column('visual_data', postgresql.JSONB(), server_default='{}'),
        sa.Column('issued_date', sa.Date(), nullable=False),
        sa.Column('expiry_date', sa.Date(), nullable=False),
        sa.Column('lens_type', sa.String(100), nullable=True),
        sa.Column('lens_material', sa.String(100), nullable=True),
        sa.Column('coatings', sa.String(200), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('prescribed_by_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['encounter_id'], ['med_encounters.id']),
        sa.ForeignKeyConstraint(['patient_id'], ['emr_patients.id']),
        sa.ForeignKeyConstraint(['prescribed_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )

    # Specialty: Dental
    op.create_table('dent_charts',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('patient_id', postgresql.UUID(as_uuid=True), nullable=False, unique=True),
        sa.Column('chart_data', postgresql.JSONB(), server_default='{}'),
        sa.Column('periodontal_data', postgresql.JSONB(), server_default='{}'),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('last_updated_by_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['patient_id'], ['emr_patients.id']),
        sa.ForeignKeyConstraint(['last_updated_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )

    op.create_table('dent_treatments',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('encounter_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('patient_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tooth_number', sa.Integer(), nullable=True),
        sa.Column('region', sa.String(100), nullable=True),
        sa.Column('surface', sa.String(10), nullable=True),
        sa.Column('procedure_code', sa.String(50), nullable=True),
        sa.Column('procedure_name', sa.String(200), nullable=False),
        sa.Column('service_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('material_used', sa.String(100), nullable=True),
        sa.Column('shade', sa.String(20), nullable=True),
        sa.Column('anesthesia_used', sa.Boolean(), default=False),
        sa.Column('anesthesia_type', sa.String(100), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('performed_by_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('performed_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['encounter_id'], ['med_encounters.id']),
        sa.ForeignKeyConstraint(['patient_id'], ['emr_patients.id']),
        sa.ForeignKeyConstraint(['performed_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )

    # Specialty: OB/GYN
    op.create_table('obs_pregnancies',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('patient_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('lmp_date', sa.Date(), nullable=False),
        sa.Column('edd_date', sa.Date(), nullable=False),
        sa.Column('conception_method', sa.String(50), default='natural'),
        sa.Column('gravida', sa.Integer(), default=1),
        sa.Column('para', sa.Integer(), default=0),
        sa.Column('abortus', sa.Integer(), default=0),
        sa.Column('living_children', sa.Integer(), default=0),
        sa.Column('blood_type', sa.String(10), nullable=True),
        sa.Column('rh_factor', sa.String(10), nullable=True),
        sa.Column('rh_antibody_status', sa.String(50), nullable=True),
        sa.Column('is_high_risk', sa.Boolean(), default=False),
        sa.Column('risk_factors', postgresql.JSONB(), server_default='{}'),
        sa.Column('is_multiple', sa.Boolean(), default=False),
        sa.Column('fetus_count', sa.Integer(), default=1),
        sa.Column('delivery_date', sa.DateTime(), nullable=True),
        sa.Column('delivery_method', sa.String(30), nullable=True),
        sa.Column('delivery_location_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('deliverer_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('newborn_data', postgresql.JSONB(), server_default='{}'),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['patient_id'], ['emr_patients.id']),
        sa.ForeignKeyConstraint(['deliverer_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )

    op.create_table('obs_prenatal_visits',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('encounter_id', postgresql.UUID(as_uuid=True), nullable=False, unique=True),
        sa.Column('pregnancy_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('gestational_weeks', sa.Integer(), nullable=False),
        sa.Column('gestational_days', sa.Integer(), default=0),
        sa.Column('weight_kg', sa.Float(), nullable=True),
        sa.Column('weight_gain_kg', sa.Float(), nullable=True),
        sa.Column('blood_pressure_systolic', sa.Integer(), nullable=True),
        sa.Column('blood_pressure_diastolic', sa.Integer(), nullable=True),
        sa.Column('fundal_height_cm', sa.Float(), nullable=True),
        sa.Column('fetal_heart_rate', sa.Integer(), nullable=True),
        sa.Column('fetal_movement', sa.Boolean(), nullable=True),
        sa.Column('fetal_presentation', sa.String(50), nullable=True),
        sa.Column('fetal_position', sa.String(50), nullable=True),
        sa.Column('cervical_dilation_cm', sa.Float(), nullable=True),
        sa.Column('cervical_effacement_percent', sa.Integer(), nullable=True),
        sa.Column('station', sa.String(10), nullable=True),
        sa.Column('urine_protein', sa.String(20), nullable=True),
        sa.Column('urine_glucose', sa.String(20), nullable=True),
        sa.Column('edema', sa.String(50), nullable=True),
        sa.Column('symptoms', postgresql.JSONB(), server_default='{}'),
        sa.Column('ultrasound_data', postgresql.JSONB(), server_default='{}'),
        sa.Column('labs_ordered', postgresql.JSONB(), server_default='[]'),
        sa.Column('next_visit_weeks', sa.Integer(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['encounter_id'], ['med_encounters.id']),
        sa.ForeignKeyConstraint(['pregnancy_id'], ['obs_pregnancies.id']),
        sa.PrimaryKeyConstraint('id')
    )


def downgrade() -> None:
    op.drop_table('obs_prenatal_visits')
    op.drop_table('obs_pregnancies')
    op.drop_table('dent_treatments')
    op.drop_table('dent_charts')
    op.drop_table('oph_prescriptions')
    op.drop_table('oph_exams')
    op.drop_table('hosp_bed_assignments')
    op.drop_table('hosp_admissions')
    op.drop_table('hosp_beds')
    op.drop_table('rad_studies')
    op.drop_table('lab_sample_tracking')
    op.drop_table('lab_results')
    op.drop_table('lab_orders')
    op.drop_table('lab_analyzers')
