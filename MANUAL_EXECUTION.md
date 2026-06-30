# Manual Step-by-Step Execution Guide

This guide shows you how to manually execute each component of the pipeline to understand what's happening at each stage.

## Prerequisites

```bash
# Set environment variables
export GCP_PROJECT_ID="healthdatapipeline-501017"
export GOOGLE_SHEETS_SPREADSHEET_ID="your-spreadsheet-id"
export GOOGLE_SHEETS_SHEET_NAME="Sheet1"
export GOOGLE_APPLICATION_CREDENTIALS="./service-account-key.json"
export GOOGLE_SHEETS_CREDENTIALS="./service-account-key.json"

# Activate virtual environment
source venv/bin/activate
```

---

## Option 1: Automated Step-by-Step (Interactive)

Run the interactive script that explains each step:

```bash
./step_by_step.sh
```

This script will:
- Pause at each step with explanations
- Show you what's happening
- Let you verify results before continuing
- Display sample data at each stage

---

## Option 2: Manual Execution (Full Control)

### Step 1: Create BigQuery Infrastructure

```bash
# Create dataset
bq mk --dataset --location=US \
  --description="Healthcare FHIR data" \
  ${GCP_PROJECT_ID}:healthcare_data

# Create table with schema
bq mk --table \
  ${GCP_PROJECT_ID}:healthcare_data.patient_fhir_records \
  patient_id:STRING,\
ingestion_timestamp:TIMESTAMP,\
patient_resource:JSON,\
encounter_resource:JSON,\
condition_resource:JSON,\
source_data:JSON

# Verify
bq show ${GCP_PROJECT_ID}:healthcare_data.patient_fhir_records
```

**What you'll see:**
```
Table healthdatapipeline-501017:healthcare_data.patient_fhir_records

   Last modified         Schema         Total Rows   Total Bytes
 ----------------- ------------------- ------------ -------------
  15 Jan 10:00:00   |- patient_id: string            0            0
                    |- ingestion_timestamp: timestamp
                    |- patient_resource: json
                    |- encounter_resource: json
                    |- condition_resource: json
                    |- source_data: json
```

### Step 2: Test Google Sheets Ingestion

```bash
# Run the ingestion module standalone
python src/ingestion/sheets_ingestion.py
```

**What you'll see:**
```
INFO:__main__:Successfully authenticated with Google Sheets API
INFO:__main__:Reading data from spreadsheet: 1AbCdEf..., sheet: Sheet1
INFO:__main__:Successfully read 5 rows from Google Sheets
Retrieved 5 rows
   patient_id first_name last_name date_of_birth  gender       phone  ...
0        P001       John       Doe    1980-05-15    male  555-0101  ...
1        P002       Jane     Smith    1975-08-22  female  555-0102  ...
```

**Understanding the output:**
- Shows authentication success
- Displays number of rows read
- Shows data in tabular format

### Step 3: Test FHIR Transformation

```bash
# Run the transformation module standalone
python src/transformation/fhir_transformer.py
```

**What you'll see:**
```
Patient Resource:
{
  "resourceType": "Patient",
  "id": "P001",
  "name": [
    {
      "family": "Doe",
      "given": [
        "John"
      ],
      "use": "official"
    }
  ],
  "gender": "male",
  "birthDate": "1980-05-15",
  "telecom": [...]
}

Encounter Resource:
{
  "resourceType": "Encounter",
  "id": "P001-2024-01-15",
  ...
}

Condition Resource:
{
  "resourceType": "Condition",
  "id": "P001-E11.9",
  "code": {
    "coding": [
      {
        "system": "http://hl7.org/fhir/sid/icd-10",
        "code": "E11.9",
        "display": "Type 2 diabetes mellitus without complications"
      }
    ]
  },
  ...
}
```

**Understanding the output:**
- Shows all three FHIR resources
- Notice the structure: resourceType, id, structured fields
- See how tabular data becomes nested JSON

### Step 4: Test BigQuery Loading

```bash
# Run the loading module standalone
python src/loading/bigquery_loader.py
```

**What you'll see:**
```
INFO:__main__:Dataset healthdatapipeline-501017.healthcare_data already exists
INFO:__main__:Table healthdatapipeline-501017.healthcare_data.patient_fhir_records already exists
INFO:__main__:BigQuery infrastructure setup complete
INFO:__main__:Found 0 records
```

**Understanding the output:**
- Verifies dataset and table exist
- Shows it can query the table
- No data yet (we haven't run full pipeline)

### Step 5: Run Complete Pipeline

```bash
# Run the full pipeline CLI
python pipeline.py
```

**What you'll see:**
```
2024-01-15 10:00:00 - __main__ - INFO - ================================================================================
2024-01-15 10:00:00 - __main__ - INFO - Starting Healthcare Data Pipeline
2024-01-15 10:00:00 - __main__ - INFO - ================================================================================
2024-01-15 10:00:05 - __main__ - INFO - Step 1/3: Ingesting data from Google Sheets
2024-01-15 10:00:10 - __main__ - INFO - ✓ Ingested 5 rows from Google Sheets
2024-01-15 10:00:15 - __main__ - INFO - Step 2/3: Transforming data to FHIR format
2024-01-15 10:00:20 - __main__ - INFO - ✓ Transformed 5 rows to FHIR format
2024-01-15 10:00:25 - __main__ - INFO - Step 3/3: Loading data into BigQuery
2024-01-15 10:00:30 - __main__ - INFO - ✓ Loaded 5 rows into BigQuery
2024-01-15 10:00:30 - __main__ - INFO - ================================================================================
2024-01-15 10:00:30 - __main__ - INFO - Pipeline Execution Summary
2024-01-15 10:00:30 - __main__ - INFO - ================================================================================
2024-01-15 10:00:30 - __main__ - INFO - Duration: 30.50 seconds
2024-01-15 10:00:30 - __main__ - INFO - Rows Ingested: 5
2024-01-15 10:00:30 - __main__ - INFO - Rows Transformed: 5
2024-01-15 10:00:30 - __main__ - INFO - Rows Loaded: 5
2024-01-15 10:00:30 - __main__ - INFO - Errors: 0
2024-01-15 10:00:30 - __main__ - INFO - ================================================================================
2024-01-15 10:00:30 - __main__ - INFO - ✓ Pipeline completed successfully!
```

**Understanding the output:**
- See each step execute in sequence
- Watch progress through the pipeline
- Final summary with statistics
- Duration shows how long it took

### Step 6: Query and Verify Data

```bash
# Count records
bq query --use_legacy_sql=false \
  "SELECT COUNT(*) as total FROM \`${GCP_PROJECT_ID}.healthcare_data.patient_fhir_records\`"
```

**Output:**
```
+-------+
| total |
+-------+
|     5 |
+-------+
```

```bash
# View raw data
bq query --use_legacy_sql=false --format=pretty \
  "SELECT patient_id, ingestion_timestamp FROM \`${GCP_PROJECT_ID}.healthcare_data.patient_fhir_records\`"
```

**Output:**
```
+------------+---------------------+
| patient_id | ingestion_timestamp |
+------------+---------------------+
| P001       | 2024-01-15 10:00:30 |
| P002       | 2024-01-15 10:00:30 |
| P003       | 2024-01-15 10:00:30 |
+------------+---------------------+
```

```bash
# Extract data from FHIR JSON
bq query --use_legacy_sql=false --format=pretty \
  "SELECT
    patient_id,
    JSON_VALUE(patient_resource, '$.name[0].given[0]') as first_name,
    JSON_VALUE(patient_resource, '$.name[0].family') as last_name,
    JSON_VALUE(patient_resource, '$.gender') as gender,
    JSON_VALUE(condition_resource, '$.code.text') as diagnosis
  FROM \`${GCP_PROJECT_ID}.healthcare_data.patient_fhir_records\`"
```

**Output:**
```
+------------+------------+-----------+--------+----------------------------------------+
| patient_id | first_name | last_name | gender | diagnosis                              |
+------------+------------+-----------+--------+----------------------------------------+
| P001       | John       | Doe       | male   | Type 2 diabetes mellitus               |
| P002       | Jane       | Smith     | female | Essential hypertension                 |
| P003       | Robert     | Johnson   | male   | Unspecified asthma                     |
+------------+------------+-----------+--------+----------------------------------------+
```

---

## Understanding the Data Flow

### 1. Google Sheets (Source)

```
+------------+------------+-----------+----------------+--------+----------+
| patient_id | first_name | last_name | date_of_birth  | gender | phone    |
+------------+------------+-----------+----------------+--------+----------+
| P001       | John       | Doe       | 1980-05-15     | male   | 555-0101 |
+------------+------------+-----------+----------------+--------+----------+
```

### 2. After Ingestion (Python Dictionary)

```python
{
  'patient_id': 'P001',
  'first_name': 'John',
  'last_name': 'Doe',
  'date_of_birth': '1980-05-15',
  'gender': 'male',
  'phone': '555-0101',
  'diagnosis_code': 'E11.9',
  'diagnosis_description': 'Type 2 diabetes mellitus'
}
```

### 3. After Transformation (FHIR JSON)

```json
{
  "patient": {
    "resourceType": "Patient",
    "id": "P001",
    "name": [{"family": "Doe", "given": ["John"]}],
    "gender": "male",
    "birthDate": "1980-05-15"
  },
  "encounter": {
    "resourceType": "Encounter",
    "id": "P001-2024-01-15",
    "status": "finished"
  },
  "condition": {
    "resourceType": "Condition",
    "id": "P001-E11.9",
    "code": {
      "coding": [{
        "system": "http://hl7.org/fhir/sid/icd-10",
        "code": "E11.9",
        "display": "Type 2 diabetes mellitus"
      }]
    }
  }
}
```

### 4. In BigQuery (Table Row)

```
patient_id: "P001"
ingestion_timestamp: 2024-01-15 10:00:30
patient_resource: {"resourceType": "Patient", ...}
encounter_resource: {"resourceType": "Encounter", ...}
condition_resource: {"resourceType": "Condition", ...}
source_data: {"patient_id": "P001", "first_name": "John", ...}
```

---

## Debugging and Troubleshooting

### Enable Debug Logging

```bash
# Add to your Python scripts
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Check What's Happening

```bash
# View BigQuery table details
bq show --schema --format=prettyjson \
  ${GCP_PROJECT_ID}:healthcare_data.patient_fhir_records

# Query specific FHIR resource
bq query --use_legacy_sql=false --format=prettyjson \
  "SELECT patient_resource FROM \`${GCP_PROJECT_ID}.healthcare_data.patient_fhir_records\` WHERE patient_id='P001'"

# Check ingestion timestamp
bq query --use_legacy_sql=false \
  "SELECT MAX(ingestion_timestamp) as latest_load FROM \`${GCP_PROJECT_ID}.healthcare_data.patient_fhir_records\`"
```

### Common Issues

**Issue: "Table has no schema"**
```bash
# Solution: Delete and recreate
bq rm -f -t ${GCP_PROJECT_ID}:healthcare_data.patient_fhir_records
# Then re-run pipeline
```

**Issue: "Authentication failed"**
```bash
# Check credentials file exists
ls -l service-account-key.json

# Verify environment variable
echo $GOOGLE_APPLICATION_CREDENTIALS

# Test authentication
gcloud auth application-default print-access-token
```

**Issue: "Sheet not found"**
```bash
# Verify spreadsheet ID
echo $GOOGLE_SHEETS_SPREADSHEET_ID

# Check sheet name
echo $GOOGLE_SHEETS_SHEET_NAME

# Verify sharing (sheet must be shared with service account)
```

---

## Exercises

### Exercise 1: Modify and Re-run

1. Add a new patient to your Google Sheet
2. Re-run the pipeline: `python pipeline.py`
3. Query to see the new data
4. Notice the ingestion_timestamp is newer

### Exercise 2: Custom Query

Write a SQL query to find all patients with diabetes (ICD-10 code E11.*):

```sql
SELECT
  patient_id,
  JSON_VALUE(patient_resource, '$.name[0].given[0]') as first_name,
  JSON_VALUE(condition_resource, '$.code.coding[0].code') as icd10_code,
  JSON_VALUE(condition_resource, '$.code.text') as diagnosis
FROM `healthdatapipeline-501017.healthcare_data.patient_fhir_records`
WHERE JSON_VALUE(condition_resource, '$.code.coding[0].code') LIKE 'E11%'
```

### Exercise 3: Add Validation

Modify `src/transformation/fhir_transformer.py` to validate required fields:

```python
def transform_patient(self, patient_data: Dict[str, Any]) -> Dict[str, Any]:
    # Add validation
    required_fields = ['patient_id', 'first_name', 'last_name']
    for field in required_fields:
        if not patient_data.get(field):
            raise ValueError(f"Missing required field: {field}")

    # Continue with transformation...
```

---

## Next Steps

1. **Read EDUCATIONAL_GUIDE.md** - Detailed explanations of each component
2. **Explore FHIR specification** - Learn more resource types
3. **Practice SQL queries** - Extract insights from FHIR JSON
4. **Extend the pipeline** - Add new FHIR resources (Medication, Observation)
5. **Deploy to Cloud Run** - Scale to production workloads

## Resources

- Code: Review the source files with inline comments
- Logs: Watch pipeline execution in real-time
- BigQuery Console: Visual query interface
- FHIR Spec: https://hl7.org/fhir/R4/
