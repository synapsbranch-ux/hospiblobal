"""
HospiGlobal - Laboratory Test Catalog Data
============================================
Reference data for laboratory tests and their parameters.
"""

from enum import Enum


class LabTestCategory(str, Enum):
    BIOCHEMISTRY = "biochemistry"
    HEMATOLOGY = "hematology"
    COAGULATION = "coagulation"
    URINALYSIS = "urinalysis"
    MICROBIOLOGY = "microbiology"
    SEROLOGY = "serology"
    IMMUNOLOGY = "immunology"
    ENDOCRINOLOGY = "endocrinology"
    TOXICOLOGY = "toxicology"
    PARASITOLOGY = "parasitology"


class ParameterType(str, Enum):
    NUMERIC = "numeric"
    TEXT = "text"
    CODED = "coded"
    RATIO = "ratio"
    TITER = "titer"


# =============================================================================
# TEST CATALOG
# =============================================================================

LAB_TESTS = [
    # -------------------------------------------------------------------------
    # BIOCHEMISTRY
    # -------------------------------------------------------------------------
    {
        "test_code": "GLU",
        "test_name": "Glycémie à jeun",
        "test_name_en": "Fasting Glucose",
        "category": LabTestCategory.BIOCHEMISTRY,
        "sample_type_code": "SER",
        "loinc_code": "2345-7",
        "turnaround_hours": 4,
        "price_cents": 500,
        "requires_fasting": True,
        "is_panel": False,
        "parameters": [
            {"code": "GLU", "name": "Glucose", "loinc": "2345-7", "value_type": ParameterType.NUMERIC, "unit": "mg/dL", "ref_min_m": 70, "ref_max_m": 100, "ref_min_f": 70, "ref_max_f": 100, "critical_low": 50, "critical_high": 400},
        ]
    },
    {
        "test_code": "HBA1C",
        "test_name": "Hémoglobine Glyquée",
        "test_name_en": "Hemoglobin A1c",
        "category": LabTestCategory.BIOCHEMISTRY,
        "sample_type_code": "BLD",
        "loinc_code": "4548-4",
        "turnaround_hours": 24,
        "price_cents": 1500,
        "requires_fasting": False,
        "is_panel": False,
        "parameters": [
            {"code": "HBA1C", "name": "HbA1c", "loinc": "4548-4", "value_type": ParameterType.NUMERIC, "unit": "%", "ref_min_m": 4.0, "ref_max_m": 5.6, "ref_min_f": 4.0, "ref_max_f": 5.6, "critical_low": None, "critical_high": 15},
        ]
    },
    {
        "test_code": "LIPID",
        "test_name": "Bilan Lipidique",
        "test_name_en": "Lipid Panel",
        "category": LabTestCategory.BIOCHEMISTRY,
        "sample_type_code": "SER",
        "loinc_code": "57698-3",
        "turnaround_hours": 4,
        "price_cents": 2000,
        "requires_fasting": True,
        "is_panel": True,
        "parameters": [
            {"code": "CHOL", "name": "Cholestérol Total", "loinc": "2093-3", "value_type": ParameterType.NUMERIC, "unit": "mg/dL", "ref_min_m": 0, "ref_max_m": 200, "ref_min_f": 0, "ref_max_f": 200, "critical_low": None, "critical_high": 400},
            {"code": "HDL", "name": "Cholestérol HDL", "loinc": "2085-9", "value_type": ParameterType.NUMERIC, "unit": "mg/dL", "ref_min_m": 40, "ref_max_m": 60, "ref_min_f": 50, "ref_max_f": 70, "critical_low": 20, "critical_high": None},
            {"code": "LDL", "name": "Cholestérol LDL", "loinc": "18262-6", "value_type": ParameterType.NUMERIC, "unit": "mg/dL", "ref_min_m": 0, "ref_max_m": 100, "ref_min_f": 0, "ref_max_f": 100, "critical_low": None, "critical_high": 190},
            {"code": "TG", "name": "Triglycérides", "loinc": "2571-8", "value_type": ParameterType.NUMERIC, "unit": "mg/dL", "ref_min_m": 0, "ref_max_m": 150, "ref_min_f": 0, "ref_max_f": 150, "critical_low": None, "critical_high": 500},
        ]
    },
    {
        "test_code": "HEPAT",
        "test_name": "Bilan Hépatique",
        "test_name_en": "Liver Function Tests",
        "category": LabTestCategory.BIOCHEMISTRY,
        "sample_type_code": "SER",
        "loinc_code": "24325-3",
        "turnaround_hours": 4,
        "price_cents": 2500,
        "requires_fasting": False,
        "is_panel": True,
        "parameters": [
            {"code": "ASAT", "name": "ASAT (GOT)", "loinc": "1920-8", "value_type": ParameterType.NUMERIC, "unit": "U/L", "ref_min_m": 10, "ref_max_m": 40, "ref_min_f": 10, "ref_max_f": 35, "critical_low": None, "critical_high": 500},
            {"code": "ALAT", "name": "ALAT (GPT)", "loinc": "1742-6", "value_type": ParameterType.NUMERIC, "unit": "U/L", "ref_min_m": 10, "ref_max_m": 45, "ref_min_f": 10, "ref_max_f": 35, "critical_low": None, "critical_high": 500},
            {"code": "GGT", "name": "Gamma GT", "loinc": "2324-2", "value_type": ParameterType.NUMERIC, "unit": "U/L", "ref_min_m": 10, "ref_max_m": 60, "ref_min_f": 10, "ref_max_f": 40, "critical_low": None, "critical_high": 1000},
            {"code": "PAL", "name": "Phosphatase Alcaline", "loinc": "6768-6", "value_type": ParameterType.NUMERIC, "unit": "U/L", "ref_min_m": 40, "ref_max_m": 130, "ref_min_f": 35, "ref_max_f": 105, "critical_low": None, "critical_high": 800},
            {"code": "TBIL", "name": "Bilirubine Totale", "loinc": "1975-2", "value_type": ParameterType.NUMERIC, "unit": "mg/dL", "ref_min_m": 0.1, "ref_max_m": 1.2, "ref_min_f": 0.1, "ref_max_f": 1.2, "critical_low": None, "critical_high": 15},
        ]
    },
    {
        "test_code": "RENAL",
        "test_name": "Bilan Rénal",
        "test_name_en": "Renal Function Tests",
        "category": LabTestCategory.BIOCHEMISTRY,
        "sample_type_code": "SER",
        "loinc_code": "24362-6",
        "turnaround_hours": 4,
        "price_cents": 1500,
        "requires_fasting": False,
        "is_panel": True,
        "parameters": [
            {"code": "UREA", "name": "Urée", "loinc": "3091-6", "value_type": ParameterType.NUMERIC, "unit": "mg/dL", "ref_min_m": 15, "ref_max_m": 45, "ref_min_f": 10, "ref_max_f": 40, "critical_low": None, "critical_high": 200},
            {"code": "CREA", "name": "Créatinine", "loinc": "2160-0", "value_type": ParameterType.NUMERIC, "unit": "mg/dL", "ref_min_m": 0.7, "ref_max_m": 1.3, "ref_min_f": 0.6, "ref_max_f": 1.1, "critical_low": None, "critical_high": 10},
            {"code": "UA", "name": "Acide Urique", "loinc": "3084-1", "value_type": ParameterType.NUMERIC, "unit": "mg/dL", "ref_min_m": 3.5, "ref_max_m": 7.2, "ref_min_f": 2.5, "ref_max_f": 6.0, "critical_low": None, "critical_high": 15},
        ]
    },
    {
        "test_code": "IONO",
        "test_name": "Ionogramme",
        "test_name_en": "Electrolyte Panel",
        "category": LabTestCategory.BIOCHEMISTRY,
        "sample_type_code": "SER",
        "loinc_code": "24326-1",
        "turnaround_hours": 2,
        "price_cents": 1500,
        "requires_fasting": False,
        "is_panel": True,
        "parameters": [
            {"code": "NA", "name": "Sodium", "loinc": "2951-2", "value_type": ParameterType.NUMERIC, "unit": "mmol/L", "ref_min_m": 136, "ref_max_m": 145, "ref_min_f": 136, "ref_max_f": 145, "critical_low": 120, "critical_high": 160},
            {"code": "K", "name": "Potassium", "loinc": "2823-3", "value_type": ParameterType.NUMERIC, "unit": "mmol/L", "ref_min_m": 3.5, "ref_max_m": 5.0, "ref_min_f": 3.5, "ref_max_f": 5.0, "critical_low": 2.5, "critical_high": 6.5},
            {"code": "CL", "name": "Chlorure", "loinc": "2075-0", "value_type": ParameterType.NUMERIC, "unit": "mmol/L", "ref_min_m": 98, "ref_max_m": 107, "ref_min_f": 98, "ref_max_f": 107, "critical_low": 80, "critical_high": 120},
            {"code": "CO2", "name": "Bicarbonates", "loinc": "2028-9", "value_type": ParameterType.NUMERIC, "unit": "mmol/L", "ref_min_m": 22, "ref_max_m": 29, "ref_min_f": 22, "ref_max_f": 29, "critical_low": 10, "critical_high": 40},
        ]
    },
    {
        "test_code": "CRP",
        "test_name": "Protéine C-Réactive",
        "test_name_en": "C-Reactive Protein",
        "category": LabTestCategory.BIOCHEMISTRY,
        "sample_type_code": "SER",
        "loinc_code": "1988-5",
        "turnaround_hours": 2,
        "price_cents": 800,
        "requires_fasting": False,
        "is_panel": False,
        "parameters": [
            {"code": "CRP", "name": "CRP", "loinc": "1988-5", "value_type": ParameterType.NUMERIC, "unit": "mg/L", "ref_min_m": 0, "ref_max_m": 5, "ref_min_f": 0, "ref_max_f": 5, "critical_low": None, "critical_high": 200},
        ]
    },
    
    # -------------------------------------------------------------------------
    # HEMATOLOGY
    # -------------------------------------------------------------------------
    {
        "test_code": "NFS",
        "test_name": "Numération Formule Sanguine",
        "test_name_en": "Complete Blood Count",
        "category": LabTestCategory.HEMATOLOGY,
        "sample_type_code": "BLD",
        "loinc_code": "58410-2",
        "turnaround_hours": 2,
        "price_cents": 1500,
        "requires_fasting": False,
        "is_panel": True,
        "parameters": [
            {"code": "WBC", "name": "Leucocytes", "loinc": "6690-2", "value_type": ParameterType.NUMERIC, "unit": "x10^9/L", "ref_min_m": 4.0, "ref_max_m": 10.0, "ref_min_f": 4.0, "ref_max_f": 10.0, "critical_low": 2.0, "critical_high": 30.0},
            {"code": "RBC", "name": "Érythrocytes", "loinc": "789-8", "value_type": ParameterType.NUMERIC, "unit": "x10^12/L", "ref_min_m": 4.5, "ref_max_m": 5.5, "ref_min_f": 4.0, "ref_max_f": 5.0, "critical_low": 2.0, "critical_high": 8.0},
            {"code": "HGB", "name": "Hémoglobine", "loinc": "718-7", "value_type": ParameterType.NUMERIC, "unit": "g/dL", "ref_min_m": 13.5, "ref_max_m": 17.5, "ref_min_f": 12.0, "ref_max_f": 16.0, "critical_low": 7.0, "critical_high": 20.0},
            {"code": "HCT", "name": "Hématocrite", "loinc": "4544-3", "value_type": ParameterType.NUMERIC, "unit": "%", "ref_min_m": 40, "ref_max_m": 52, "ref_min_f": 36, "ref_max_f": 48, "critical_low": 20, "critical_high": 60},
            {"code": "PLT", "name": "Plaquettes", "loinc": "777-3", "value_type": ParameterType.NUMERIC, "unit": "x10^9/L", "ref_min_m": 150, "ref_max_m": 400, "ref_min_f": 150, "ref_max_f": 400, "critical_low": 50, "critical_high": 1000},
            {"code": "MCV", "name": "VGM", "loinc": "787-2", "value_type": ParameterType.NUMERIC, "unit": "fL", "ref_min_m": 80, "ref_max_m": 100, "ref_min_f": 80, "ref_max_f": 100, "critical_low": None, "critical_high": None},
            {"code": "MCH", "name": "TCMH", "loinc": "785-6", "value_type": ParameterType.NUMERIC, "unit": "pg", "ref_min_m": 27, "ref_max_m": 33, "ref_min_f": 27, "ref_max_f": 33, "critical_low": None, "critical_high": None},
            {"code": "MCHC", "name": "CCMH", "loinc": "786-4", "value_type": ParameterType.NUMERIC, "unit": "g/dL", "ref_min_m": 32, "ref_max_m": 36, "ref_min_f": 32, "ref_max_f": 36, "critical_low": None, "critical_high": None},
        ]
    },
    {
        "test_code": "DIFF",
        "test_name": "Formule Leucocytaire",
        "test_name_en": "WBC Differential",
        "category": LabTestCategory.HEMATOLOGY,
        "sample_type_code": "BLD",
        "loinc_code": "24318-8",
        "turnaround_hours": 2,
        "price_cents": 1000,
        "requires_fasting": False,
        "is_panel": True,
        "parameters": [
            {"code": "NEUT", "name": "Neutrophiles", "loinc": "770-8", "value_type": ParameterType.NUMERIC, "unit": "%", "ref_min_m": 40, "ref_max_m": 70, "ref_min_f": 40, "ref_max_f": 70, "critical_low": 5, "critical_high": 95},
            {"code": "LYMPH", "name": "Lymphocytes", "loinc": "736-9", "value_type": ParameterType.NUMERIC, "unit": "%", "ref_min_m": 20, "ref_max_m": 45, "ref_min_f": 20, "ref_max_f": 45, "critical_low": None, "critical_high": None},
            {"code": "MONO", "name": "Monocytes", "loinc": "742-7", "value_type": ParameterType.NUMERIC, "unit": "%", "ref_min_m": 2, "ref_max_m": 10, "ref_min_f": 2, "ref_max_f": 10, "critical_low": None, "critical_high": None},
            {"code": "EOS", "name": "Éosinophiles", "loinc": "713-8", "value_type": ParameterType.NUMERIC, "unit": "%", "ref_min_m": 1, "ref_max_m": 6, "ref_min_f": 1, "ref_max_f": 6, "critical_low": None, "critical_high": 20},
            {"code": "BASO", "name": "Basophiles", "loinc": "706-2", "value_type": ParameterType.NUMERIC, "unit": "%", "ref_min_m": 0, "ref_max_m": 2, "ref_min_f": 0, "ref_max_f": 2, "critical_low": None, "critical_high": None},
        ]
    },
    {
        "test_code": "VS",
        "test_name": "Vitesse de Sédimentation",
        "test_name_en": "ESR",
        "category": LabTestCategory.HEMATOLOGY,
        "sample_type_code": "BLD",
        "loinc_code": "4537-7",
        "turnaround_hours": 2,
        "price_cents": 500,
        "requires_fasting": False,
        "is_panel": False,
        "parameters": [
            {"code": "VS1", "name": "VS 1ère heure", "loinc": "4537-7", "value_type": ParameterType.NUMERIC, "unit": "mm/h", "ref_min_m": 0, "ref_max_m": 15, "ref_min_f": 0, "ref_max_f": 20, "critical_low": None, "critical_high": 100},
        ]
    },
    
    # -------------------------------------------------------------------------
    # COAGULATION
    # -------------------------------------------------------------------------
    {
        "test_code": "TP",
        "test_name": "Temps de Prothrombine / INR",
        "test_name_en": "Prothrombin Time / INR",
        "category": LabTestCategory.COAGULATION,
        "sample_type_code": "PLA",
        "loinc_code": "5902-2",
        "turnaround_hours": 2,
        "price_cents": 800,
        "requires_fasting": False,
        "is_panel": True,
        "parameters": [
            {"code": "PT_SEC", "name": "TP (secondes)", "loinc": "5902-2", "value_type": ParameterType.NUMERIC, "unit": "s", "ref_min_m": 11, "ref_max_m": 14, "ref_min_f": 11, "ref_max_f": 14, "critical_low": None, "critical_high": 30},
            {"code": "PT_PCT", "name": "TP (%)", "loinc": "5894-1", "value_type": ParameterType.NUMERIC, "unit": "%", "ref_min_m": 70, "ref_max_m": 100, "ref_min_f": 70, "ref_max_f": 100, "critical_low": 30, "critical_high": None},
            {"code": "INR", "name": "INR", "loinc": "6301-6", "value_type": ParameterType.NUMERIC, "unit": None, "ref_min_m": 0.9, "ref_max_m": 1.1, "ref_min_f": 0.9, "ref_max_f": 1.1, "critical_low": None, "critical_high": 5.0},
        ]
    },
    {
        "test_code": "TCA",
        "test_name": "Temps de Céphaline Activée",
        "test_name_en": "Activated PTT",
        "category": LabTestCategory.COAGULATION,
        "sample_type_code": "PLA",
        "loinc_code": "3173-2",
        "turnaround_hours": 2,
        "price_cents": 800,
        "requires_fasting": False,
        "is_panel": False,
        "parameters": [
            {"code": "APTT", "name": "TCA", "loinc": "3173-2", "value_type": ParameterType.NUMERIC, "unit": "s", "ref_min_m": 25, "ref_max_m": 35, "ref_min_f": 25, "ref_max_f": 35, "critical_low": None, "critical_high": 100},
        ]
    },
    {
        "test_code": "DDIM",
        "test_name": "D-Dimères",
        "test_name_en": "D-Dimer",
        "category": LabTestCategory.COAGULATION,
        "sample_type_code": "PLA",
        "loinc_code": "48065-7",
        "turnaround_hours": 2,
        "price_cents": 1500,
        "requires_fasting": False,
        "is_panel": False,
        "parameters": [
            {"code": "DDIM", "name": "D-Dimères", "loinc": "48065-7", "value_type": ParameterType.NUMERIC, "unit": "ng/mL", "ref_min_m": 0, "ref_max_m": 500, "ref_min_f": 0, "ref_max_f": 500, "critical_low": None, "critical_high": 5000},
        ]
    },
    
    # -------------------------------------------------------------------------
    # URINALYSIS
    # -------------------------------------------------------------------------
    {
        "test_code": "ECBU",
        "test_name": "Examen Cytobactériologique des Urines",
        "test_name_en": "Urinalysis",
        "category": LabTestCategory.URINALYSIS,
        "sample_type_code": "URI",
        "loinc_code": "24356-8",
        "turnaround_hours": 4,
        "price_cents": 1000,
        "requires_fasting": False,
        "is_panel": True,
        "parameters": [
            {"code": "UR_ASPT", "name": "Aspect", "loinc": "5778-6", "value_type": ParameterType.TEXT, "unit": None, "ref_min_m": None, "ref_max_m": None, "ref_min_f": None, "ref_max_f": None, "critical_low": None, "critical_high": None},
            {"code": "UR_PH", "name": "pH", "loinc": "2756-5", "value_type": ParameterType.NUMERIC, "unit": None, "ref_min_m": 5.0, "ref_max_m": 8.0, "ref_min_f": 5.0, "ref_max_f": 8.0, "critical_low": None, "critical_high": None},
            {"code": "UR_SG", "name": "Densité", "loinc": "2965-2", "value_type": ParameterType.NUMERIC, "unit": None, "ref_min_m": 1.005, "ref_max_m": 1.030, "ref_min_f": 1.005, "ref_max_f": 1.030, "critical_low": None, "critical_high": None},
            {"code": "UR_LEU", "name": "Leucocytes", "loinc": "5799-2", "value_type": ParameterType.TEXT, "unit": "/HPF", "ref_min_m": None, "ref_max_m": None, "ref_min_f": None, "ref_max_f": None, "critical_low": None, "critical_high": None},
            {"code": "UR_RBC", "name": "Hématies", "loinc": "5794-3", "value_type": ParameterType.TEXT, "unit": "/HPF", "ref_min_m": None, "ref_max_m": None, "ref_min_f": None, "ref_max_f": None, "critical_low": None, "critical_high": None},
            {"code": "UR_PROT", "name": "Protéines", "loinc": "5804-0", "value_type": ParameterType.TEXT, "unit": None, "ref_min_m": None, "ref_max_m": None, "ref_min_f": None, "ref_max_f": None, "critical_low": None, "critical_high": None},
            {"code": "UR_GLU", "name": "Glucose", "loinc": "5792-7", "value_type": ParameterType.TEXT, "unit": None, "ref_min_m": None, "ref_max_m": None, "ref_min_f": None, "ref_max_f": None, "critical_low": None, "critical_high": None},
            {"code": "UR_NIT", "name": "Nitrites", "loinc": "5802-4", "value_type": ParameterType.TEXT, "unit": None, "ref_min_m": None, "ref_max_m": None, "ref_min_f": None, "ref_max_f": None, "critical_low": None, "critical_high": None},
        ]
    },
    
    # -------------------------------------------------------------------------
    # SEROLOGY
    # -------------------------------------------------------------------------
    {
        "test_code": "HIV",
        "test_name": "Sérologie HIV 1/2",
        "test_name_en": "HIV 1/2 Antibody",
        "category": LabTestCategory.SEROLOGY,
        "sample_type_code": "SER",
        "loinc_code": "7917-8",
        "turnaround_hours": 24,
        "price_cents": 2000,
        "requires_fasting": False,
        "is_panel": False,
        "parameters": [
            {"code": "HIV", "name": "Anti-HIV 1/2", "loinc": "7917-8", "value_type": ParameterType.CODED, "unit": None, "ref_min_m": None, "ref_max_m": None, "ref_min_f": None, "ref_max_f": None, "critical_low": None, "critical_high": None},
        ]
    },
    {
        "test_code": "HBS",
        "test_name": "Antigène HBs",
        "test_name_en": "Hepatitis B Surface Antigen",
        "category": LabTestCategory.SEROLOGY,
        "sample_type_code": "SER",
        "loinc_code": "5195-3",
        "turnaround_hours": 24,
        "price_cents": 1500,
        "requires_fasting": False,
        "is_panel": False,
        "parameters": [
            {"code": "HBSAG", "name": "Ag HBs", "loinc": "5195-3", "value_type": ParameterType.CODED, "unit": None, "ref_min_m": None, "ref_max_m": None, "ref_min_f": None, "ref_max_f": None, "critical_low": None, "critical_high": None},
        ]
    },
    {
        "test_code": "HCV",
        "test_name": "Anticorps Anti-HCV",
        "test_name_en": "Hepatitis C Antibody",
        "category": LabTestCategory.SEROLOGY,
        "sample_type_code": "SER",
        "loinc_code": "16128-1",
        "turnaround_hours": 24,
        "price_cents": 1500,
        "requires_fasting": False,
        "is_panel": False,
        "parameters": [
            {"code": "ANTIHCV", "name": "Anti-HCV", "loinc": "16128-1", "value_type": ParameterType.CODED, "unit": None, "ref_min_m": None, "ref_max_m": None, "ref_min_f": None, "ref_max_f": None, "critical_low": None, "critical_high": None},
        ]
    },
    {
        "test_code": "GS",
        "test_name": "Groupe Sanguin ABO-Rhésus",
        "test_name_en": "ABO-Rh Blood Group",
        "category": LabTestCategory.SEROLOGY,
        "sample_type_code": "BLD",
        "loinc_code": "883-9",
        "turnaround_hours": 2,
        "price_cents": 1000,
        "requires_fasting": False,
        "is_panel": True,
        "parameters": [
            {"code": "ABO", "name": "Groupe ABO", "loinc": "883-9", "value_type": ParameterType.CODED, "unit": None, "ref_min_m": None, "ref_max_m": None, "ref_min_f": None, "ref_max_f": None, "critical_low": None, "critical_high": None},
            {"code": "RH", "name": "Rhésus D", "loinc": "10331-7", "value_type": ParameterType.CODED, "unit": None, "ref_min_m": None, "ref_max_m": None, "ref_min_f": None, "ref_max_f": None, "critical_low": None, "critical_high": None},
        ]
    },
    
    # -------------------------------------------------------------------------
    # ENDOCRINOLOGY
    # -------------------------------------------------------------------------
    {
        "test_code": "TSH",
        "test_name": "TSH",
        "test_name_en": "Thyroid Stimulating Hormone",
        "category": LabTestCategory.ENDOCRINOLOGY,
        "sample_type_code": "SER",
        "loinc_code": "3016-3",
        "turnaround_hours": 24,
        "price_cents": 1500,
        "requires_fasting": False,
        "is_panel": False,
        "parameters": [
            {"code": "TSH", "name": "TSH", "loinc": "3016-3", "value_type": ParameterType.NUMERIC, "unit": "mUI/L", "ref_min_m": 0.4, "ref_max_m": 4.0, "ref_min_f": 0.4, "ref_max_f": 4.0, "critical_low": 0.01, "critical_high": 50},
        ]
    },
    {
        "test_code": "THYR",
        "test_name": "Bilan Thyroïdien",
        "test_name_en": "Thyroid Panel",
        "category": LabTestCategory.ENDOCRINOLOGY,
        "sample_type_code": "SER",
        "loinc_code": "24348-5",
        "turnaround_hours": 24,
        "price_cents": 3500,
        "requires_fasting": False,
        "is_panel": True,
        "parameters": [
            {"code": "TSH", "name": "TSH", "loinc": "3016-3", "value_type": ParameterType.NUMERIC, "unit": "mUI/L", "ref_min_m": 0.4, "ref_max_m": 4.0, "ref_min_f": 0.4, "ref_max_f": 4.0, "critical_low": 0.01, "critical_high": 50},
            {"code": "FT4", "name": "T4 Libre", "loinc": "3024-7", "value_type": ParameterType.NUMERIC, "unit": "pmol/L", "ref_min_m": 12, "ref_max_m": 22, "ref_min_f": 12, "ref_max_f": 22, "critical_low": 5, "critical_high": 50},
            {"code": "FT3", "name": "T3 Libre", "loinc": "3051-0", "value_type": ParameterType.NUMERIC, "unit": "pmol/L", "ref_min_m": 3.1, "ref_max_m": 6.8, "ref_min_f": 3.1, "ref_max_f": 6.8, "critical_low": None, "critical_high": None},
        ]
    },
    {
        "test_code": "BHCG",
        "test_name": "Beta-HCG",
        "test_name_en": "Beta Human Chorionic Gonadotropin",
        "category": LabTestCategory.ENDOCRINOLOGY,
        "sample_type_code": "SER",
        "loinc_code": "19080-1",
        "turnaround_hours": 4,
        "price_cents": 1500,
        "requires_fasting": False,
        "is_panel": False,
        "parameters": [
            {"code": "BHCG", "name": "Beta-HCG", "loinc": "19080-1", "value_type": ParameterType.NUMERIC, "unit": "mUI/mL", "ref_min_m": 0, "ref_max_m": 5, "ref_min_f": 0, "ref_max_f": 5, "critical_low": None, "critical_high": None},
        ]
    },
    {
        "test_code": "PSA",
        "test_name": "PSA Total",
        "test_name_en": "Prostate Specific Antigen",
        "category": LabTestCategory.ENDOCRINOLOGY,
        "sample_type_code": "SER",
        "loinc_code": "2857-1",
        "turnaround_hours": 24,
        "price_cents": 2000,
        "requires_fasting": False,
        "is_panel": False,
        "parameters": [
            {"code": "PSA", "name": "PSA Total", "loinc": "2857-1", "value_type": ParameterType.NUMERIC, "unit": "ng/mL", "ref_min_m": 0, "ref_max_m": 4.0, "ref_min_f": None, "ref_max_f": None, "critical_low": None, "critical_high": 20},
        ]
    },
]
