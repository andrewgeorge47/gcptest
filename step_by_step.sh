#!/bin/bash

# Step-by-Step Pipeline Execution (Educational Version)
# This script breaks down the pipeline into individual steps with explanations

set -e

echo "=========================================="
echo "Healthcare Pipeline - Educational Mode"
echo "Step-by-Step Execution"
echo "=========================================="
echo ""

# Check environment variables
if [ -z "$GCP_PROJECT_ID" ]; then
    echo "Error: GCP_PROJECT_ID not set"
    echo "Run: export GCP_PROJECT_ID=your-project-id"
    exit 1
fi

if [ -z "$GOOGLE_SHEETS_SPREADSHEET_ID" ]; then
    echo "Error: GOOGLE_SHEETS_SPREADSHEET_ID not set"
    echo "Run: export GOOGLE_SHEETS_SPREADSHEET_ID=your-sheet-id"
    exit 1
fi

echo "Configuration:"
echo "  Project: $GCP_PROJECT_ID"
echo "  Spreadsheet: ${GOOGLE_SHEETS_SPREADSHEET_ID:0:20}..."
echo ""
read -p "Press Enter to begin step-by-step execution..."
echo ""

# ==========================================
# STEP 1: BigQuery Infrastructure Setup
# ==========================================
echo "=========================================="
echo "STEP 1: BigQuery Infrastructure Setup"
echo "=========================================="
echo ""
echo "This step creates:"
echo "  - BigQuery dataset (healthcare_data)"
echo "  - BigQuery table with FHIR schema"
echo ""
echo "Schema fields:"
echo "  - patient_id (STRING)"
echo "  - ingestion_timestamp (TIMESTAMP)"
echo "  - patient_resource (JSON) - FHIR Patient"
echo "  - encounter_resource (JSON) - FHIR Encounter"
echo "  - condition_resource (JSON) - FHIR Condition"
echo "  - source_data (JSON) - Original Google Sheets data"
echo ""
read -p "Press Enter to create BigQuery infrastructure..."

# Create dataset
echo "Creating dataset..."
bq mk --dataset --location=US --description="Healthcare FHIR data" \
  ${GCP_PROJECT_ID}:healthcare_data 2>/dev/null || echo "Dataset already exists"

# Create table with schema
echo "Creating table with schema..."
bq mk --table ${GCP_PROJECT_ID}:healthcare_data.patient_fhir_records \
  patient_id:STRING,ingestion_timestamp:TIMESTAMP,patient_resource:JSON,encounter_resource:JSON,condition_resource:JSON,source_data:JSON \
  2>/dev/null || echo "Table already exists"

echo ""
echo "✓ BigQuery infrastructure created"
echo ""
echo "Verify with:"
echo "  bq show ${GCP_PROJECT_ID}:healthcare_data.patient_fhir_records"
echo ""
read -p "Press Enter to continue to Step 2..."
echo ""

# ==========================================
# STEP 2: Data Ingestion from Google Sheets
# ==========================================
echo "=========================================="
echo "STEP 2: Data Ingestion from Google Sheets"
echo "=========================================="
echo ""
echo "This step:"
echo "  1. Authenticates with Google Sheets API"
echo "  2. Opens the spreadsheet by ID"
echo "  3. Reads all rows from the specified sheet"
echo "  4. Converts to Python data structure"
echo ""
echo "Technical details:"
echo "  - Uses gspread library"
echo "  - OAuth2 authentication via service account"
echo "  - Returns data as list of dictionaries"
echo ""
read -p "Press Enter to ingest data from Google Sheets..."

python3 - <<EOF
import sys
import os
sys.path.insert(0, 'src')

from ingestion.sheets_ingestion import SheetsIngestion
import json

print("\n🔄 Connecting to Google Sheets...")
ingestion = SheetsIngestion(
    os.getenv('GOOGLE_SHEETS_CREDENTIALS', './service-account-key.json')
)

print("📊 Reading data...")
data = ingestion.read_sheet_to_dict(
    os.getenv('GOOGLE_SHEETS_SPREADSHEET_ID'),
    os.getenv('GOOGLE_SHEETS_SHEET_NAME', 'Sheet1')
)

print(f"\n✓ Successfully read {len(data)} rows")
print("\nSample row (first record):")
print(json.dumps(data[0], indent=2))

# Save to temp file for next step
with open('/tmp/ingested_data.json', 'w') as f:
    json.dump(data, f)

print(f"\n✓ Data saved to /tmp/ingested_data.json")
EOF

echo ""
read -p "Press Enter to continue to Step 3..."
echo ""

# ==========================================
# STEP 3: FHIR Transformation
# ==========================================
echo "=========================================="
echo "STEP 3: FHIR Transformation"
echo "=========================================="
echo ""
echo "This step converts each row to FHIR R4 resources:"
echo ""
echo "  Input (Google Sheets row):"
echo "    {patient_id, first_name, last_name, diagnosis_code, ...}"
echo ""
echo "  Output (3 FHIR resources):"
echo "    1. Patient resource - Demographics"
echo "    2. Encounter resource - Clinical visit"
echo "    3. Condition resource - Diagnosis"
echo ""
echo "FHIR benefits:"
echo "  - Industry standard format"
echo "  - Interoperable between systems"
echo "  - Rich, structured data model"
echo ""
read -p "Press Enter to transform data to FHIR format..."

python3 - <<EOF
import sys
sys.path.insert(0, 'src')

from transformation.fhir_transformer import FHIRTransformer
import json

print("\n🔄 Loading ingested data...")
with open('/tmp/ingested_data.json', 'r') as f:
    data = json.load(f)

print(f"📋 Transforming {len(data)} rows to FHIR format...")
transformer = FHIRTransformer()
fhir_data = transformer.transform_batch(data)

print(f"\n✓ Successfully transformed {len(fhir_data)} rows")
print("\nSample FHIR resources (first record):")
print("\n--- Patient Resource ---")
print(json.dumps(fhir_data[0]['patient'], indent=2)[:500] + "...")
print("\n--- Condition Resource ---")
print(json.dumps(fhir_data[0]['condition'], indent=2)[:500] + "...")

# Save for next step
with open('/tmp/fhir_data.json', 'w') as f:
    json.dump(fhir_data, f)

print(f"\n✓ FHIR data saved to /tmp/fhir_data.json")
EOF

echo ""
read -p "Press Enter to continue to Step 4..."
echo ""

# ==========================================
# STEP 4: Load into BigQuery
# ==========================================
echo "=========================================="
echo "STEP 4: Load Data into BigQuery"
echo "=========================================="
echo ""
echo "This step:"
echo "  1. Prepares FHIR data for BigQuery"
echo "  2. Adds ingestion timestamp"
echo "  3. Batch inserts into table"
echo ""
echo "Data flow:"
echo "  FHIR Resources → JSON strings → BigQuery JSON columns"
echo ""
read -p "Press Enter to load data into BigQuery..."

python3 - <<EOF
import sys
sys.path.insert(0, 'src')

from loading.bigquery_loader import BigQueryLoader
import json
import os

print("\n🔄 Loading FHIR data...")
with open('/tmp/fhir_data.json', 'r') as f:
    fhir_data = json.load(f)

print("📤 Connecting to BigQuery...")
loader = BigQueryLoader(
    project_id=os.getenv('GCP_PROJECT_ID'),
    dataset_id='healthcare_data',
    table_id='patient_fhir_records'
)

print(f"⬆️  Uploading {len(fhir_data)} records to BigQuery...")
result = loader.load_data(fhir_data)

print(f"\n✓ Successfully loaded {result['rows_loaded']} of {result['total_rows']} rows")
if result['errors']:
    print(f"⚠️  {len(result['errors'])} errors occurred")
    for error in result['errors'][:3]:
        print(f"   - {error}")
else:
    print("✓ No errors!")
EOF

echo ""
echo "✓ Data loading complete!"
echo ""
read -p "Press Enter to continue to verification..."
echo ""

# ==========================================
# STEP 5: Verify and Query Data
# ==========================================
echo "=========================================="
echo "STEP 5: Verify and Query Data"
echo "=========================================="
echo ""
echo "Let's verify the data was loaded correctly"
echo ""

echo "Query 1: Count total records"
echo "----------------------------"
bq query --use_legacy_sql=false \
  "SELECT COUNT(*) as total_records FROM \`${GCP_PROJECT_ID}.healthcare_data.patient_fhir_records\`"

echo ""
echo "Query 2: View sample data"
echo "-------------------------"
bq query --use_legacy_sql=false --format=prettyjson \
  "SELECT patient_id, ingestion_timestamp FROM \`${GCP_PROJECT_ID}.healthcare_data.patient_fhir_records\` LIMIT 3"

echo ""
echo "Query 3: Extract patient names from FHIR JSON"
echo "----------------------------------------------"
bq query --use_legacy_sql=false --format=pretty \
  "SELECT
    patient_id,
    JSON_VALUE(patient_resource, '$.name[0].given[0]') as first_name,
    JSON_VALUE(patient_resource, '$.name[0].family') as last_name,
    JSON_VALUE(condition_resource, '$.code.text') as diagnosis
  FROM \`${GCP_PROJECT_ID}.healthcare_data.patient_fhir_records\`
  LIMIT 5"

echo ""
echo "=========================================="
echo "Pipeline Execution Complete!"
echo "=========================================="
echo ""
echo "Summary:"
echo "  ✓ BigQuery infrastructure created"
echo "  ✓ Data ingested from Google Sheets"
echo "  ✓ Transformed to FHIR R4 format"
echo "  ✓ Loaded into BigQuery"
echo "  ✓ Data verified and queryable"
echo ""
echo "Next steps:"
echo "  - View data in BigQuery console"
echo "  - Try more complex queries"
echo "  - Explore FHIR resources"
echo "  - Read EDUCATIONAL_GUIDE.md for detailed explanations"
echo ""
echo "Useful commands:"
echo "  bq show ${GCP_PROJECT_ID}:healthcare_data.patient_fhir_records"
echo "  bq query --use_legacy_sql=false 'SELECT * FROM \`${GCP_PROJECT_ID}.healthcare_data.patient_fhir_records\`'"
echo ""
