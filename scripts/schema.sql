-- =============================================================================
-- HOSPIGLOBAL - DATABASE SCHEMA
-- =============================================================================
-- Run this file directly in PostgreSQL or via psql command
-- =============================================================================

-- =============================================================================
-- ENUMS (drop and recreate to avoid issues)
-- =============================================================================

DROP TYPE IF EXISTS user_role CASCADE;
CREATE TYPE user_role AS ENUM (
    'super_admin', 'tenant_admin', 'doctor', 'nurse', 
    'receptionist', 'billing_agent', 'lab_tech', 
    'pharmacist', 'radiologist', 'patient'
);

DROP TYPE IF EXISTS feature_category CASCADE;
CREATE TYPE feature_category AS ENUM ('module', 'integration', 'security', 'reporting', 'addon');

DROP TYPE IF EXISTS appointment_status CASCADE;
CREATE TYPE appointment_status AS ENUM (
    'scheduled', 'confirmed', 'arrived', 'in_progress', 
    'completed', 'cancelled', 'no_show'
);

DROP TYPE IF EXISTS encounter_status CASCADE;
CREATE TYPE encounter_status AS ENUM (
    'in_progress', 'completed', 'finalized', 'cancelled'
);

DROP TYPE IF EXISTS lab_order_status CASCADE;
CREATE TYPE lab_order_status AS ENUM (
    'draft', 'ordered', 'collected', 'received', 
    'in_progress', 'partial', 'completed', 'validated', 
    'released', 'cancelled'
);

DROP TYPE IF EXISTS sample_status CASCADE;
CREATE TYPE sample_status AS ENUM (
    'pending', 'collected', 'in_transit', 'received', 
    'processing', 'stored', 'discarded', 'rejected'
);

DROP TYPE IF EXISTS result_flag CASCADE;
CREATE TYPE result_flag AS ENUM (
    'normal', 'low', 'high', 'critical_low', 
    'critical_high', 'abnormal', 'delta_fail'
);

DROP TYPE IF EXISTS invoice_status CASCADE;
CREATE TYPE invoice_status AS ENUM (
    'draft', 'sent', 'pending', 'processing', 
    'paid', 'partial', 'overdue', 'cancelled', 'refunded'
);

DROP TYPE IF EXISTS payment_status CASCADE;
CREATE TYPE payment_status AS ENUM (
    'initiated', 'pending', 'processing', 
    'completed', 'failed', 'cancelled', 'refunded'
);

DROP TYPE IF EXISTS ticket_status CASCADE;
CREATE TYPE ticket_status AS ENUM (
    'open', 'in_progress', 'waiting_customer', 
    'waiting_admin', 'resolved', 'closed'
);

-- =============================================================================
-- REFERENCE TABLES (Global - No tenant_id)
-- =============================================================================

-- Catalog Quotas
CREATE TABLE IF NOT EXISTS catalog_quotas (
    id VARCHAR(100) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    unit VARCHAR(50) NOT NULL,
    description TEXT,
    default_value INTEGER
);

-- Catalog Features
CREATE TABLE IF NOT EXISTS catalog_features (
    id VARCHAR(100) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    category feature_category NOT NULL,
    is_core BOOLEAN DEFAULT FALSE,
    description TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_features_category ON catalog_features(category);

-- Plans
CREATE TABLE IF NOT EXISTS plans (
    id VARCHAR(100) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    price_cents INTEGER NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    quota_limits JSONB DEFAULT '{}'::jsonb
);

-- Market Addons
CREATE TABLE IF NOT EXISTS market_addons (
    id VARCHAR(100) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    price_cents INTEGER NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    quota_bonuses JSONB DEFAULT '{}'::jsonb
);

-- Plan-Feature Links
CREATE TABLE IF NOT EXISTS plan_feature_links (
    plan_id VARCHAR(100) REFERENCES plans(id) ON DELETE CASCADE,
    feature_id VARCHAR(100) REFERENCES catalog_features(id) ON DELETE CASCADE,
    PRIMARY KEY (plan_id, feature_id)
);

-- Addon-Feature Links
CREATE TABLE IF NOT EXISTS addon_feature_links (
    addon_id VARCHAR(100) REFERENCES market_addons(id) ON DELETE CASCADE,
    feature_id VARCHAR(100) REFERENCES catalog_features(id) ON DELETE CASCADE,
    PRIMARY KEY (addon_id, feature_id)
);

-- Medical Specialties (Reference)
CREATE TABLE IF NOT EXISTS ref_specialties (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code VARCHAR(50) UNIQUE NOT NULL,
    name VARCHAR(100) NOT NULL,
    name_en VARCHAR(100),
    description TEXT,
    icon VARCHAR(50),
    color VARCHAR(20),
    default_duration_minutes INTEGER DEFAULT 30,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_specialties_code ON ref_specialties(code);

-- Sample Types (Lab Reference)
CREATE TABLE IF NOT EXISTS ref_sample_types (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code VARCHAR(20) UNIQUE NOT NULL,
    name VARCHAR(100) NOT NULL,
    name_en VARCHAR(100),
    description TEXT,
    collection_instructions TEXT,
    handling_requirements TEXT,
    container_type VARCHAR(100),
    container_color VARCHAR(50),
    stability_hours INTEGER,
    requires_fasting BOOLEAN DEFAULT FALSE,
    is_active BOOLEAN DEFAULT TRUE
);
CREATE INDEX IF NOT EXISTS idx_sample_types_code ON ref_sample_types(code);

-- Lab Test Catalog (Reference)
CREATE TABLE IF NOT EXISTS ref_lab_test_catalog (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    test_code VARCHAR(50) UNIQUE NOT NULL,
    test_name VARCHAR(200) NOT NULL,
    test_name_en VARCHAR(200),
    category VARCHAR(50) NOT NULL,
    sample_type_id UUID REFERENCES ref_sample_types(id),
    loinc_code VARCHAR(20),
    description TEXT,
    turnaround_hours INTEGER,
    price_cents INTEGER,
    requires_fasting BOOLEAN DEFAULT FALSE,
    special_instructions TEXT,
    is_panel BOOLEAN DEFAULT FALSE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_lab_tests_code ON ref_lab_test_catalog(test_code);
CREATE INDEX IF NOT EXISTS idx_lab_tests_category ON ref_lab_test_catalog(category);

-- Lab Test Parameters (Reference)
CREATE TABLE IF NOT EXISTS ref_lab_test_parameters (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    test_id UUID REFERENCES ref_lab_test_catalog(id) ON DELETE CASCADE,
    parameter_code VARCHAR(50) NOT NULL,
    parameter_name VARCHAR(200) NOT NULL,
    loinc_code VARCHAR(20),
    value_type VARCHAR(20) NOT NULL,
    unit VARCHAR(50),
    ref_range_min_male DECIMAL,
    ref_range_max_male DECIMAL,
    ref_range_min_female DECIMAL,
    ref_range_max_female DECIMAL,
    critical_low DECIMAL,
    critical_high DECIMAL,
    age_specific_ranges JSONB,
    sort_order INTEGER DEFAULT 0,
    is_reportable BOOLEAN DEFAULT TRUE,
    UNIQUE(test_id, parameter_code)
);

-- =============================================================================
-- TENANT & AUTH TABLES
-- =============================================================================

-- Tenants
CREATE TABLE IF NOT EXISTS tenants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    subdomain VARCHAR(100),
    plan_id VARCHAR(100) REFERENCES plans(id),
    settings JSONB DEFAULT '{}'::jsonb,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_tenants_plan ON tenants(plan_id);

-- Users
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    cognito_sub VARCHAR(255) UNIQUE,
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    email VARCHAR(255) NOT NULL,
    first_name VARCHAR(100),
    last_name VARCHAR(100),
    role user_role DEFAULT 'receptionist',
    permissions JSONB DEFAULT '{}'::jsonb,
    specialty_id UUID REFERENCES ref_specialties(id),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW(),
    last_login TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_users_tenant ON users(tenant_id);
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);

-- Tenant Addons (Purchased)
CREATE TABLE IF NOT EXISTS tenant_addons (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    addon_id VARCHAR(100) REFERENCES market_addons(id),
    status VARCHAR(50) DEFAULT 'active',
    purchased_at TIMESTAMP DEFAULT NOW(),
    expires_at TIMESTAMP,
    price_paid_cents INTEGER,
    quota_bonuses JSONB DEFAULT '{}'::jsonb,
    purchased_by_id UUID REFERENCES users(id),
    cancelled_at TIMESTAMP,
    cancellation_reason TEXT
);
CREATE INDEX IF NOT EXISTS idx_tenant_addons_tenant ON tenant_addons(tenant_id);

-- =============================================================================
-- EMR TABLES (Electronic Medical Records)
-- =============================================================================

-- Patients
CREATE TABLE IF NOT EXISTS emr_patients (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    medical_record_number VARCHAR(100),
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    date_of_birth DATE,
    sex VARCHAR(20),
    blood_type VARCHAR(10),
    phone VARCHAR(50),
    email VARCHAR(255),
    address JSONB,
    emergency_contact_name VARCHAR(200),
    emergency_contact_phone VARCHAR(50),
    insurance_info JSONB,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_patients_tenant ON emr_patients(tenant_id);
CREATE INDEX IF NOT EXISTS idx_patients_mrn ON emr_patients(tenant_id, medical_record_number);
CREATE INDEX IF NOT EXISTS idx_patients_name ON emr_patients(tenant_id, last_name, first_name);

-- Medical History
CREATE TABLE IF NOT EXISTS emr_medical_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    patient_id UUID REFERENCES emr_patients(id) ON DELETE CASCADE,
    condition_name VARCHAR(255) NOT NULL,
    icd10_code VARCHAR(20),
    status VARCHAR(50) DEFAULT 'active',
    onset_date DATE,
    resolution_date DATE,
    notes TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_medical_history_patient ON emr_medical_history(patient_id);

-- Allergies
CREATE TABLE IF NOT EXISTS emr_allergies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    patient_id UUID REFERENCES emr_patients(id) ON DELETE CASCADE,
    allergen VARCHAR(255) NOT NULL,
    allergen_type VARCHAR(50),
    severity VARCHAR(50),
    reaction TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    verified_by_id UUID REFERENCES users(id),
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_allergies_patient ON emr_allergies(patient_id);

-- Patient Documents
CREATE TABLE IF NOT EXISTS emr_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    patient_id UUID REFERENCES emr_patients(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    document_type VARCHAR(50),
    file_path TEXT,
    mime_type VARCHAR(100),
    file_size_bytes INTEGER,
    s3_key TEXT,
    metadata JSONB,
    uploaded_by_id UUID REFERENCES users(id),
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_documents_patient ON emr_documents(patient_id);

-- =============================================================================
-- CLINICAL TABLES
-- =============================================================================

-- Appointments
CREATE TABLE IF NOT EXISTS med_appointments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    patient_id UUID REFERENCES emr_patients(id) ON DELETE CASCADE,
    practitioner_id UUID REFERENCES users(id),
    scheduled_start TIMESTAMP NOT NULL,
    scheduled_end TIMESTAMP,
    status appointment_status DEFAULT 'scheduled',
    source VARCHAR(50) DEFAULT 'system',
    reason TEXT,
    notes TEXT,
    arrived_at TIMESTAMP,
    created_by_id UUID REFERENCES users(id),
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_appointments_tenant_date ON med_appointments(tenant_id, scheduled_start);
CREATE INDEX IF NOT EXISTS idx_appointments_patient ON med_appointments(patient_id);
CREATE INDEX IF NOT EXISTS idx_appointments_practitioner ON med_appointments(practitioner_id);

-- Encounters
CREATE TABLE IF NOT EXISTS med_encounters (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    patient_id UUID REFERENCES emr_patients(id) ON DELETE CASCADE,
    practitioner_id UUID REFERENCES users(id),
    appointment_id UUID REFERENCES med_appointments(id),
    encounter_type VARCHAR(50) DEFAULT 'routine',
    status encounter_status DEFAULT 'in_progress',
    start_time TIMESTAMP DEFAULT NOW(),
    end_time TIMESTAMP,
    chief_complaint TEXT,
    notes TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_encounters_tenant ON med_encounters(tenant_id);
CREATE INDEX IF NOT EXISTS idx_encounters_patient ON med_encounters(patient_id);

-- Vitals
CREATE TABLE IF NOT EXISTS med_vitals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    encounter_id UUID REFERENCES med_encounters(id) ON DELETE CASCADE,
    height_cm DECIMAL,
    weight_kg DECIMAL,
    temperature_celsius DECIMAL,
    systolic_bp INTEGER,
    diastolic_bp INTEGER,
    heart_rate INTEGER,
    respiratory_rate INTEGER,
    oxygen_saturation INTEGER,
    recorded_by_id UUID REFERENCES users(id),
    recorded_at TIMESTAMP DEFAULT NOW()
);

-- Clinical Notes (SOAP)
CREATE TABLE IF NOT EXISTS med_clinical_notes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    encounter_id UUID REFERENCES med_encounters(id) ON DELETE CASCADE,
    author_id UUID REFERENCES users(id),
    subjective TEXT,
    objective TEXT,
    assessment TEXT,
    plan TEXT,
    template_id UUID,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Diagnoses
CREATE TABLE IF NOT EXISTS med_diagnoses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    encounter_id UUID REFERENCES med_encounters(id) ON DELETE CASCADE,
    icd10_code VARCHAR(20),
    description TEXT NOT NULL,
    diagnosis_type VARCHAR(50) DEFAULT 'working',
    is_primary BOOLEAN DEFAULT FALSE,
    notes TEXT,
    diagnosed_by_id UUID REFERENCES users(id),
    created_at TIMESTAMP DEFAULT NOW()
);

-- Prescriptions
CREATE TABLE IF NOT EXISTS med_prescriptions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    encounter_id UUID REFERENCES med_encounters(id) ON DELETE CASCADE,
    patient_id UUID REFERENCES emr_patients(id),
    medication_name VARCHAR(255) NOT NULL,
    dosage VARCHAR(100),
    frequency VARCHAR(100),
    route VARCHAR(50),
    duration_days INTEGER,
    quantity INTEGER,
    instructions TEXT,
    is_dispensed BOOLEAN DEFAULT FALSE,
    prescribed_by_id UUID REFERENCES users(id),
    created_at TIMESTAMP DEFAULT NOW()
);

-- =============================================================================
-- LAB TABLES
-- =============================================================================

-- Lab Orders
CREATE TABLE IF NOT EXISTS lab_orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    encounter_id UUID REFERENCES med_encounters(id),
    patient_id UUID REFERENCES emr_patients(id) ON DELETE CASCADE,
    order_number VARCHAR(50),
    status lab_order_status DEFAULT 'draft',
    priority VARCHAR(20) DEFAULT 'routine',
    clinical_info TEXT,
    diagnosis_icd10 VARCHAR(20),
    is_fasting BOOLEAN DEFAULT FALSE,
    ordering_physician_id UUID REFERENCES users(id),
    ordered_at TIMESTAMP,
    collected_at TIMESTAMP,
    received_at TIMESTAMP,
    resulted_at TIMESTAMP,
    released_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_lab_orders_tenant ON lab_orders(tenant_id);
CREATE INDEX IF NOT EXISTS idx_lab_orders_patient ON lab_orders(patient_id);

-- Lab Order Items
CREATE TABLE IF NOT EXISTS lab_order_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    order_id UUID REFERENCES lab_orders(id) ON DELETE CASCADE,
    test_catalog_id UUID REFERENCES ref_lab_test_catalog(id),
    status VARCHAR(50) DEFAULT 'pending',
    price_cents INTEGER,
    resulted_at TIMESTAMP,
    validated_by_id UUID REFERENCES users(id)
);

-- Lab Samples
CREATE TABLE IF NOT EXISTS lab_samples (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    order_id UUID REFERENCES lab_orders(id) ON DELETE CASCADE,
    sample_barcode VARCHAR(100),
    sample_type_id UUID REFERENCES ref_sample_types(id),
    status sample_status DEFAULT 'pending',
    collected_at TIMESTAMP,
    collected_by_id UUID REFERENCES users(id),
    received_at TIMESTAMP,
    received_by_id UUID REFERENCES users(id),
    storage_location VARCHAR(100),
    processed_at TIMESTAMP,
    is_rejected BOOLEAN DEFAULT FALSE,
    rejection_reason TEXT,
    notes TEXT
);

-- Lab Analyzers
CREATE TABLE IF NOT EXISTS lab_analyzers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    name VARCHAR(100) NOT NULL,
    model VARCHAR(100),
    manufacturer VARCHAR(100),
    serial_number VARCHAR(100),
    protocol VARCHAR(50),
    connection_config JSONB,
    department VARCHAR(100),
    is_active BOOLEAN DEFAULT TRUE,
    last_connected_at TIMESTAMP,
    last_maintenance_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Lab Results
CREATE TABLE IF NOT EXISTS lab_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    order_item_id UUID REFERENCES lab_order_items(id) ON DELETE CASCADE,
    sample_id UUID REFERENCES lab_samples(id),
    test_parameter_id UUID REFERENCES ref_lab_test_parameters(id),
    result_value TEXT,
    result_numeric DECIMAL,
    unit VARCHAR(50),
    reference_range VARCHAR(100),
    flag result_flag DEFAULT 'normal',
    is_abnormal BOOLEAN DEFAULT FALSE,
    is_critical BOOLEAN DEFAULT FALSE,
    is_delta_check_fail BOOLEAN DEFAULT FALSE,
    previous_value DECIMAL,
    analyzer_id UUID REFERENCES lab_analyzers(id),
    performed_by_id UUID REFERENCES users(id),
    validated_by_id UUID REFERENCES users(id),
    analyzed_at TIMESTAMP,
    validated_at TIMESTAMP,
    comment TEXT
);

-- =============================================================================
-- HOSPITAL (INPATIENT) TABLES
-- =============================================================================

-- Beds
CREATE TABLE IF NOT EXISTS hosp_beds (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    bed_number VARCHAR(50) NOT NULL,
    room_number VARCHAR(50),
    ward_name VARCHAR(100),
    floor VARCHAR(50),
    status VARCHAR(50) DEFAULT 'available',
    bed_type VARCHAR(50),
    equipment JSONB,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Admissions
CREATE TABLE IF NOT EXISTS hosp_admissions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    patient_id UUID REFERENCES emr_patients(id) ON DELETE CASCADE,
    encounter_id UUID REFERENCES med_encounters(id),
    admission_number VARCHAR(50),
    admission_type VARCHAR(50) DEFAULT 'elective',
    admitted_at TIMESTAMP DEFAULT NOW(),
    expected_discharge TIMESTAMP,
    discharged_at TIMESTAMP,
    discharge_disposition VARCHAR(50),
    admitting_diagnosis TEXT,
    discharge_diagnosis TEXT,
    attending_physician_id UUID REFERENCES users(id),
    created_at TIMESTAMP DEFAULT NOW()
);

-- Bed Assignments
CREATE TABLE IF NOT EXISTS hosp_bed_assignments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    admission_id UUID REFERENCES hosp_admissions(id) ON DELETE CASCADE,
    bed_id UUID REFERENCES hosp_beds(id),
    assigned_at TIMESTAMP DEFAULT NOW(),
    vacated_at TIMESTAMP,
    assignment_reason TEXT,
    is_current BOOLEAN DEFAULT TRUE
);

-- =============================================================================
-- INVENTORY TABLES
-- =============================================================================

-- Products
CREATE TABLE IF NOT EXISTS stk_products (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    sku VARCHAR(100),
    name VARCHAR(255) NOT NULL,
    generic_name VARCHAR(255),
    product_type VARCHAR(50),
    category VARCHAR(100),
    manufacturer VARCHAR(200),
    sell_price_cents INTEGER,
    cost_price_cents INTEGER,
    reorder_level INTEGER DEFAULT 0,
    unit_of_measure VARCHAR(50),
    requires_prescription BOOLEAN DEFAULT FALSE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_products_tenant ON stk_products(tenant_id);
CREATE INDEX IF NOT EXISTS idx_products_sku ON stk_products(tenant_id, sku);

-- Stock Lots
CREATE TABLE IF NOT EXISTS stk_lots (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    product_id UUID REFERENCES stk_products(id) ON DELETE CASCADE,
    batch_number VARCHAR(100),
    expiry_date DATE,
    initial_quantity INTEGER NOT NULL,
    current_quantity INTEGER NOT NULL,
    reserved_quantity INTEGER DEFAULT 0,
    storage_location VARCHAR(100),
    received_by_id UUID REFERENCES users(id),
    received_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_lots_product ON stk_lots(product_id);
CREATE INDEX IF NOT EXISTS idx_lots_expiry ON stk_lots(tenant_id, expiry_date);

-- Stock Movements
CREATE TABLE IF NOT EXISTS stk_movements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    lot_id UUID REFERENCES stk_lots(id),
    product_id UUID REFERENCES stk_products(id),
    reason VARCHAR(50) NOT NULL,
    quantity_change INTEGER NOT NULL,
    quantity_before INTEGER,
    quantity_after INTEGER,
    reference_id UUID,
    reference_type VARCHAR(50),
    performed_by_id UUID REFERENCES users(id),
    notes TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

-- =============================================================================
-- BILLING TABLES
-- =============================================================================

-- Payment Methods
CREATE TABLE IF NOT EXISTS payment_methods (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    method_type VARCHAR(50) NOT NULL,
    display_name VARCHAR(100),
    config JSONB,
    is_default BOOLEAN DEFAULT FALSE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Subscriptions
CREATE TABLE IF NOT EXISTS subscriptions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    plan_id VARCHAR(100) REFERENCES plans(id),
    status VARCHAR(50) DEFAULT 'active',
    period VARCHAR(20) DEFAULT 'monthly',
    stripe_subscription_id VARCHAR(255),
    current_period_start TIMESTAMP,
    current_period_end TIMESTAMP,
    cancel_at_period_end BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP
);

-- Invoices
CREATE TABLE IF NOT EXISTS invoices (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    invoice_number VARCHAR(50),
    status invoice_status DEFAULT 'draft',
    amount_cents INTEGER NOT NULL,
    paid_cents INTEGER DEFAULT 0,
    currency VARCHAR(3) DEFAULT 'USD',
    line_items JSONB,
    issue_date DATE DEFAULT CURRENT_DATE,
    due_date DATE,
    paid_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Payments
CREATE TABLE IF NOT EXISTS payments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    invoice_id UUID REFERENCES invoices(id) ON DELETE CASCADE,
    method VARCHAR(50) NOT NULL,
    status payment_status DEFAULT 'pending',
    amount_cents INTEGER NOT NULL,
    currency VARCHAR(3) DEFAULT 'USD',
    provider_id VARCHAR(255),
    provider_response JSONB,
    proof_file_path TEXT,
    confirmed_by_id UUID REFERENCES users(id),
    confirmed_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

-- =============================================================================
-- SUPPORT TABLES
-- =============================================================================

-- Support Tickets
CREATE TABLE IF NOT EXISTS support_tickets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    ticket_number VARCHAR(50),
    subject VARCHAR(255) NOT NULL,
    description TEXT,
    category VARCHAR(50),
    priority VARCHAR(20) DEFAULT 'medium',
    status ticket_status DEFAULT 'open',
    created_by_id UUID REFERENCES users(id),
    assigned_to_id UUID REFERENCES users(id),
    created_at TIMESTAMP DEFAULT NOW(),
    resolved_at TIMESTAMP,
    resolution_notes TEXT
);

-- Ticket Messages
CREATE TABLE IF NOT EXISTS ticket_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ticket_id UUID REFERENCES support_tickets(id) ON DELETE CASCADE,
    sender_id UUID REFERENCES users(id),
    is_from_admin BOOLEAN DEFAULT FALSE,
    content TEXT NOT NULL,
    attachments JSONB,
    created_at TIMESTAMP DEFAULT NOW()
);

-- =============================================================================
-- AUDIT TABLES
-- =============================================================================

-- Audit Logs
CREATE TABLE IF NOT EXISTS audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    user_id UUID REFERENCES users(id),
    action VARCHAR(100) NOT NULL,
    resource_type VARCHAR(100),
    resource_id UUID,
    old_values JSONB,
    new_values JSONB,
    ip_address VARCHAR(45),
    user_agent TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_audit_logs_tenant ON audit_logs(tenant_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created ON audit_logs(created_at);

-- System Logs (Global)
CREATE TABLE IF NOT EXISTS system_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    level VARCHAR(20) NOT NULL,
    service VARCHAR(100),
    message TEXT,
    context JSONB,
    trace_id VARCHAR(100),
    created_at TIMESTAMP DEFAULT NOW()
);

-- =============================================================================
-- SPECIALTY TABLES: OPHTHALMOLOGY
-- =============================================================================

-- Eye Exams
CREATE TABLE IF NOT EXISTS ophtalmo_eye_exams (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    encounter_id UUID REFERENCES med_encounters(id),
    patient_id UUID REFERENCES emr_patients(id) ON DELETE CASCADE,
    od_sphere DECIMAL, od_cylinder DECIMAL, od_axis INTEGER,
    os_sphere DECIMAL, os_cylinder DECIMAL, os_axis INTEGER,
    od_add DECIMAL, os_add DECIMAL,
    pd_distance DECIMAL, pd_near DECIMAL,
    od_visual_acuity VARCHAR(20), os_visual_acuity VARCHAR(20),
    od_corrected_acuity VARCHAR(20), os_corrected_acuity VARCHAR(20),
    examined_by_id UUID REFERENCES users(id),
    examined_at TIMESTAMP DEFAULT NOW()
);

-- Ophthalmology Exam Details
CREATE TABLE IF NOT EXISTS ophtalmo_exam_details (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    eye_exam_id UUID REFERENCES ophtalmo_eye_exams(id) ON DELETE CASCADE,
    od_iop INTEGER, os_iop INTEGER,
    od_slit_lamp TEXT, os_slit_lamp TEXT,
    od_fundus TEXT, os_fundus TEXT,
    od_cornea TEXT, os_cornea TEXT,
    additional_tests JSONB,
    notes TEXT
);

-- Optical Prescriptions
CREATE TABLE IF NOT EXISTS ophtalmo_prescriptions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    eye_exam_id UUID REFERENCES ophtalmo_eye_exams(id) ON DELETE CASCADE,
    patient_id UUID REFERENCES emr_patients(id),
    prescription_type VARCHAR(50),
    lens_type VARCHAR(100),
    frame_type VARCHAR(100),
    od_lens_specs JSONB, os_lens_specs JSONB,
    coating VARCHAR(100),
    tint VARCHAR(100),
    valid_until DATE,
    prescribed_by_id UUID REFERENCES users(id),
    created_at TIMESTAMP DEFAULT NOW()
);

-- =============================================================================
-- SPECIALTY TABLES: DENTAL
-- =============================================================================

-- Dental Charts
CREATE TABLE IF NOT EXISTS dental_charts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    patient_id UUID REFERENCES emr_patients(id) ON DELETE CASCADE,
    permanent_teeth JSONB DEFAULT '{}'::jsonb,
    deciduous_teeth JSONB DEFAULT '{}'::jsonb,
    last_updated TIMESTAMP DEFAULT NOW(),
    updated_by_id UUID REFERENCES users(id)
);

-- Tooth Conditions
CREATE TABLE IF NOT EXISTS dental_tooth_conditions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    dental_chart_id UUID REFERENCES dental_charts(id) ON DELETE CASCADE,
    tooth_number INTEGER NOT NULL,
    is_deciduous BOOLEAN DEFAULT FALSE,
    status VARCHAR(50),
    surfaces_affected JSONB,
    condition_code VARCHAR(50),
    notes TEXT,
    recorded_by_id UUID REFERENCES users(id),
    recorded_at TIMESTAMP DEFAULT NOW()
);

-- Dental Treatments
CREATE TABLE IF NOT EXISTS dental_treatments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    encounter_id UUID REFERENCES med_encounters(id),
    patient_id UUID REFERENCES emr_patients(id) ON DELETE CASCADE,
    tooth_number INTEGER,
    procedure_code VARCHAR(50),
    procedure_name VARCHAR(255),
    surfaces_treated JSONB,
    status VARCHAR(50) DEFAULT 'planned',
    price_cents INTEGER,
    notes TEXT,
    performed_by_id UUID REFERENCES users(id),
    performed_at TIMESTAMP
);

-- =============================================================================
-- SPECIALTY TABLES: OB/GYN
-- =============================================================================

-- Pregnancies
CREATE TABLE IF NOT EXISTS obgyn_pregnancies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    patient_id UUID REFERENCES emr_patients(id) ON DELETE CASCADE,
    lmp_date DATE,
    estimated_due_date DATE,
    gravida INTEGER,
    para INTEGER,
    abortions INTEGER,
    status VARCHAR(50) DEFAULT 'active',
    outcome VARCHAR(50),
    outcome_date TIMESTAMP,
    notes TEXT,
    created_by_id UUID REFERENCES users(id),
    created_at TIMESTAMP DEFAULT NOW()
);

-- Prenatal Visits
CREATE TABLE IF NOT EXISTS obgyn_prenatal_visits (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    pregnancy_id UUID REFERENCES obgyn_pregnancies(id) ON DELETE CASCADE,
    encounter_id UUID REFERENCES med_encounters(id),
    gestational_age_weeks INTEGER,
    gestational_age_days INTEGER,
    fundal_height_cm DECIMAL,
    fetal_heart_rate INTEGER,
    fetal_presentation VARCHAR(50),
    maternal_weight_kg DECIMAL,
    systolic_bp INTEGER, diastolic_bp INTEGER,
    urine_protein VARCHAR(20),
    urine_glucose VARCHAR(20),
    edema BOOLEAN DEFAULT FALSE,
    ultrasound_findings JSONB,
    notes TEXT,
    visit_date TIMESTAMP DEFAULT NOW()
);

-- Deliveries
CREATE TABLE IF NOT EXISTS obgyn_deliveries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    pregnancy_id UUID REFERENCES obgyn_pregnancies(id) ON DELETE CASCADE,
    admission_id UUID REFERENCES hosp_admissions(id),
    delivery_type VARCHAR(50),
    delivery_datetime TIMESTAMP,
    gestational_age_weeks INTEGER,
    labor_details JSONB,
    newborn_info JSONB,
    birth_weight_kg DECIMAL,
    apgar_1min INTEGER,
    apgar_5min INTEGER,
    complications TEXT,
    delivered_by_id UUID REFERENCES users(id)
);

-- Done!
SELECT 'All HospiGlobal tables created successfully!' as status;
