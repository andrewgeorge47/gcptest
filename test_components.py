"""
Component Testing Script

Test individual components of the pipeline independently to verify setup.
"""

import os
import sys
import json
from dotenv import load_dotenv

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from ingestion.sheets_ingestion import SheetsIngestion
from transformation.fhir_transformer import FHIRTransformer
from loading.bigquery_loader import BigQueryLoader


def test_google_sheets():
    """Test Google Sheets connection and data reading."""
    print("\n" + "="*60)
    print("Testing Google Sheets Ingestion")
    print("="*60)

    load_dotenv()

    spreadsheet_id = os.getenv('GOOGLE_SHEETS_SPREADSHEET_ID')
    sheet_name = os.getenv('GOOGLE_SHEETS_SHEET_NAME', 'PatientData')
    credentials = os.getenv('GOOGLE_SHEETS_CREDENTIALS')

    if not all([spreadsheet_id, credentials]):
        print("❌ Missing configuration. Check GOOGLE_SHEETS_SPREADSHEET_ID and GOOGLE_SHEETS_CREDENTIALS in .env")
        return False

    try:
        ingestion = SheetsIngestion(credentials)
        data = ingestion.read_sheet_to_dict(spreadsheet_id, sheet_name)

        print(f"✓ Successfully connected to Google Sheets")
        print(f"✓ Read {len(data)} rows")
        print(f"\nSample data (first row):")
        if data:
            print(json.dumps(data[0], indent=2))
        return True

    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def test_fhir_transformation():
    """Test FHIR transformation with sample data."""
    print("\n" + "="*60)
    print("Testing FHIR Transformation")
    print("="*60)

    sample_data = {
        'patient_id': 'P001',
        'first_name': 'John',
        'last_name': 'Doe',
        'date_of_birth': '1980-05-15',
        'gender': 'male',
        'phone': '555-0101',
        'email': 'john.doe@email.com',
        'diagnosis_code': 'E11.9',
        'diagnosis_description': 'Type 2 diabetes mellitus without complications',
        'encounter_date': '2024-01-15',
        'practitioner_name': 'Dr. Smith'
    }

    try:
        transformer = FHIRTransformer()
        result = transformer.transform_row(sample_data)

        print("✓ Successfully transformed data to FHIR format")
        print("\nGenerated FHIR Resources:")
        print(f"  - Patient Resource: {result['patient']['resourceType']}")
        print(f"  - Encounter Resource: {result['encounter']['resourceType']}")
        print(f"  - Condition Resource: {result['condition']['resourceType']}")

        print(f"\nSample Patient Resource:")
        print(json.dumps(result['patient'], indent=2)[:500] + "...")

        return True

    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def test_bigquery_connection():
    """Test BigQuery connection and setup."""
    print("\n" + "="*60)
    print("Testing BigQuery Connection")
    print("="*60)

    load_dotenv()

    project_id = os.getenv('GCP_PROJECT_ID')
    dataset_id = os.getenv('GCP_DATASET_ID', 'healthcare_data')
    table_id = os.getenv('GCP_TABLE_ID', 'patient_fhir_records')

    if not project_id:
        print("❌ Missing GCP_PROJECT_ID in .env")
        return False

    try:
        loader = BigQueryLoader(project_id, dataset_id, table_id)

        print(f"✓ Successfully created BigQuery client")
        print(f"  Project: {project_id}")
        print(f"  Dataset: {dataset_id}")
        print(f"  Table: {table_id}")

        # Try to setup infrastructure
        print("\nAttempting to create/verify dataset and table...")
        loader.setup_infrastructure()

        print("✓ Dataset and table verified/created successfully")

        # Try to query existing data
        print("\nQuerying existing data...")
        results = loader.query_patient_data()
        print(f"✓ Found {len(results)} existing records in BigQuery")

        return True

    except Exception as e:
        print(f"❌ Error: {e}")
        print("\nNote: This may be normal if running for the first time.")
        print("The pipeline will create the dataset/table on first run.")
        return False


def test_all():
    """Run all component tests."""
    print("\n" + "="*60)
    print("HEALTHCARE DATA PIPELINE - COMPONENT TESTS")
    print("="*60)

    results = {
        'Google Sheets': test_google_sheets(),
        'FHIR Transformation': test_fhir_transformation(),
        'BigQuery': test_bigquery_connection()
    }

    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)

    all_passed = True
    for component, passed in results.items():
        status = "✓ PASSED" if passed else "❌ FAILED"
        print(f"{component:.<40} {status}")
        if not passed:
            all_passed = False

    print("="*60)

    if all_passed:
        print("\n🎉 All tests passed! You're ready to run the pipeline.")
        print("\nRun the pipeline with:")
        print("  python pipeline.py")
    else:
        print("\n⚠️  Some tests failed. Please review the errors above.")
        print("See README.md and QUICKSTART.md for setup instructions.")

    return all_passed


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='Test pipeline components')
    parser.add_argument('--component', choices=['sheets', 'fhir', 'bigquery', 'all'],
                        default='all', help='Component to test')

    args = parser.parse_args()

    if args.component == 'sheets':
        success = test_google_sheets()
    elif args.component == 'fhir':
        success = test_fhir_transformation()
    elif args.component == 'bigquery':
        success = test_bigquery_connection()
    else:
        success = test_all()

    sys.exit(0 if success else 1)
