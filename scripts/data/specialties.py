"""
HospiGlobal - Medical Specialties Data
========================================
Reference data for medical specialties.
"""

SPECIALTIES = [
    # General Medicine
    {"code": "GP", "name": "Médecine Générale", "name_en": "General Practice", "icon": "stethoscope", "color": "#3B82F6", "default_duration_minutes": 20},
    {"code": "IM", "name": "Médecine Interne", "name_en": "Internal Medicine", "icon": "heart-pulse", "color": "#6366F1", "default_duration_minutes": 30},
    {"code": "ER", "name": "Urgences", "name_en": "Emergency Medicine", "icon": "ambulance", "color": "#EF4444", "default_duration_minutes": 15},
    
    # Cardio & Pulmo
    {"code": "CARDIO", "name": "Cardiologie", "name_en": "Cardiology", "icon": "heart", "color": "#DC2626", "default_duration_minutes": 30},
    {"code": "PULMO", "name": "Pneumologie", "name_en": "Pulmonology", "icon": "lungs", "color": "#0EA5E9", "default_duration_minutes": 30},
    
    # Gastro & Hepato
    {"code": "GASTRO", "name": "Gastro-Entérologie", "name_en": "Gastroenterology", "icon": "stomach", "color": "#F59E0B", "default_duration_minutes": 30},
    
    # Neuro & Psych
    {"code": "NEURO", "name": "Neurologie", "name_en": "Neurology", "icon": "brain", "color": "#8B5CF6", "default_duration_minutes": 45},
    {"code": "PSYCH", "name": "Psychiatrie", "name_en": "Psychiatry", "icon": "brain", "color": "#A855F7", "default_duration_minutes": 60},
    
    # Nephro & Uro
    {"code": "NEPHRO", "name": "Néphrologie", "name_en": "Nephrology", "icon": "kidney", "color": "#F97316", "default_duration_minutes": 30},
    {"code": "URO", "name": "Urologie", "name_en": "Urology", "icon": "bladder", "color": "#EA580C", "default_duration_minutes": 30},
    
    # OB/GYN
    {"code": "GYNECO", "name": "Gynécologie", "name_en": "Gynecology", "icon": "venus", "color": "#EC4899", "default_duration_minutes": 30},
    {"code": "OBS", "name": "Obstétrique", "name_en": "Obstetrics", "icon": "baby", "color": "#F472B6", "default_duration_minutes": 30},
    
    # Pediatrics
    {"code": "PEDIA", "name": "Pédiatrie", "name_en": "Pediatrics", "icon": "baby", "color": "#10B981", "default_duration_minutes": 25},
    {"code": "NEO", "name": "Néonatologie", "name_en": "Neonatology", "icon": "baby", "color": "#34D399", "default_duration_minutes": 30},
    
    # Surgery
    {"code": "CHIR", "name": "Chirurgie Générale", "name_en": "General Surgery", "icon": "scalpel", "color": "#1E40AF", "default_duration_minutes": 30},
    {"code": "ORTHO", "name": "Orthopédie", "name_en": "Orthopedics", "icon": "bone", "color": "#64748B", "default_duration_minutes": 30},
    
    # Head & Senses
    {"code": "ORL", "name": "ORL", "name_en": "ENT", "icon": "ear", "color": "#0D9488", "default_duration_minutes": 20},
    {"code": "OPHTALMO", "name": "Ophtalmologie", "name_en": "Ophthalmology", "icon": "eye", "color": "#06B6D4", "default_duration_minutes": 30},
    {"code": "DENTAL", "name": "Dentisterie", "name_en": "Dentistry", "icon": "tooth", "color": "#14B8A6", "default_duration_minutes": 45},
    
    # Skin
    {"code": "DERMATO", "name": "Dermatologie", "name_en": "Dermatology", "icon": "hand-sparkles", "color": "#F9A8D4", "default_duration_minutes": 20},
    
    # Endocrine
    {"code": "ENDO", "name": "Endocrinologie", "name_en": "Endocrinology", "icon": "thyroid", "color": "#84CC16", "default_duration_minutes": 30},
    
    # Oncology
    {"code": "ONCO", "name": "Oncologie", "name_en": "Oncology", "icon": "ribbon", "color": "#BE185D", "default_duration_minutes": 45},
    
    # Radiology
    {"code": "RADIO", "name": "Radiologie", "name_en": "Radiology", "icon": "x-ray", "color": "#1F2937", "default_duration_minutes": 15},
]
