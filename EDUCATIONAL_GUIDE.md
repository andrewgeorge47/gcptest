# Educational Guide: Understanding the Healthcare Data Pipeline

This guide walks through each component of the pipeline step-by-step for learning purposes. Instead of hiding everything in automation, we'll execute and understand each step individually.

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Step 1: BigQuery Setup](#step-1-bigquery-setup)
3. [Step 2: Google Sheets Ingestion](#step-2-google-sheets-ingestion)
4. [Step 3: FHIR Transformation](#step-3-fhir-transformation)
5. [Step 4: BigQuery Loading](#step-4-bigquery-loading)
6. [Step 5: Understanding Cloud Run](#step-5-understanding-cloud-run)
7. [Query and Analysis](#query-and-analysis)

---

## Architecture Overview

```
┌─────────────────┐
│  Google Sheets  │  ← Source: Patient data in spreadsheet format
└────────┬────────┘
         │ (1) API Call
         ↓
┌─────────────────┐
│  Ingestion      │  ← Read data using gspread library
│  Module         │     (src/ingestion/sheets_ingestion.py)
└────────┬────────┘
         │ (2) Raw patient data (Python dict/DataFrame)
         ↓
┌─────────────────┐
│  Transformation │  ← Convert to FHIR R4 format
│  Module         │     Creates: Patient, Encounter, Condition resources
└────────┬────────┘     (src/transformation/fhir_transformer.py)
         │ (3) FHIR JSON resources
         ↓
┌─────────────────┐
│  Loading        │  ← Insert into BigQuery
│  Module         │     (src/loading/bigquery_loader.py)
└────────┬────────┘
         │ (4) Batch insert
         ↓
┌─────────────────┐
│    BigQuery     │  ← Final storage: FHIR data in data warehouse
│    Table        │     Queryable for analytics
└─────────────────┘
```

### Key Concepts

**Why FHIR?**
- Fast Healthcare Interoperability Resources
- Industry standard for healthcare data exchange
- Structured, machine-readable format
- Supports complex medical concepts (patients, encounters, conditions, medications, etc.)

**Why BigQuery?**
- Handles petabyte-scale data
- SQL interface for analytics
- JSON support for semi-structured FHIR data
- HIPAA compliant when configured properly

**Why Cloud Run?**
- Serverless (no server management)
- Auto-scaling based on demand
- Pay only for actual usage
- Secure by default (requires authentication)

---

## Step 1: BigQuery Setup

### Understanding BigQuery Structure

```
Project (healthdatapipeline-501017)
  └── Dataset (healthcare_data) ← Logical container for tables
        └── Table (patient_fhir_records) ← Actual data storage
              ├── Schema ← Column definitions
              └── Data ← Rows of FHIR resources
```

### Manually Create Dataset and Table

Let's create these step-by-step to understand the schema:

```bash
# 1. Create the dataset
bq mk \
  --dataset \
  --location=US \
  --description="Healthcare data for FHIR pipeline educational example" \
  ${GCP_PROJECT_ID}:healthcare_data

# 2. Examine what we created
bq show ${GCP_PROJECT_ID}:healthcare_data
```

**Understanding the schema:**

```bash
# Create table with explicit schema
bq mk --table \
  ${GCP_PROJECT_ID}:healthcare_data.patient_fhir_records \
  patient_id:STRING,\
ingestion_timestamp:TIMESTAMP,\
patient_resource:JSON,\
encounter_resource:JSON,\
condition_resource:JSON,\
source_data:JSON
```

**Schema Breakdown:**

| Column | Type | Purpose | Example |
|--------|------|---------|---------|
| `patient_id` | STRING | Unique identifier for patient | "P001" |
| `ingestion_timestamp` | TIMESTAMP | When data was loaded | "2024-01-15 10:30:00 UTC" |
| `patient_resource` | JSON | FHIR Patient resource | `{"resourceType": "Patient", ...}` |
| `encounter_resource` | JSON | FHIR Encounter resource | `{"resourceType": "Encounter", ...}` |
| `condition_resource` | JSON | FHIR Condition resource | `{"resourceType": "Condition", ...}` |
| `source_data` | JSON | Original data from Google Sheets | `{"first_name": "John", ...}` |

**Verify the schema:**

```bash
# See the schema definition
bq show --schema --format=prettyjson ${GCP_PROJECT_ID}:healthcare_data.patient_fhir_records

# Or view in table format
bq show ${GCP_PROJECT_ID}:healthcare_data.patient_fhir_records
```

---

## Step 2: Google Sheets Ingestion

### Understanding the Data Source

Google Sheets structure:
```
Row 1 (Headers):  patient_id | first_name | last_name | date_of_birth | gender | ...
Row 2 (Data):     P001       | John       | Doe       | 1980-05-15    | male   | ...
Row 3 (Data):     P002       | Jane       | Smith     | 1975-08-22    | female | ...
```

### How Authentication Works

```python
# The code in src/ingestion/sheets_ingestion.py does this:

# 1. Load credentials from service account JSON file (locally)
#    OR use Application Default Credentials (in Cloud Run)
credentials = Credentials.from_service_account_file(path)

# 2. Authorize gspread client
client = gspread.authorize(credentials)

# 3. Open spreadsheet by ID
spreadsheet = client.open_by_key(spreadsheet_id)

# 4. Get specific worksheet (tab)
worksheet = spreadsheet.worksheet(sheet_name)

# 5. Read all data as list of dictionaries
data = worksheet.get_all_records()
# Returns: [
#   {"patient_id": "P001", "first_name": "John", ...},
#   {"patient_id": "P002", "first_name": "Jane", ...}
# ]
```

### Test Ingestion Manually

Let's see what the ingestion code actually does:

```bash
# Activate virtual environment
source venv/bin/activate

# Set environment variables
export GCP_PROJECT_ID="healthdatapipeline-501017"
export GOOGLE_SHEETS_SPREADSHEET_ID="your-spreadsheet-id"
export GOOGLE_SHEETS_SHEET_NAME="Sheet1"
export GOOGLE_SHEETS_CREDENTIALS="./service-account-key.json"

# Run ONLY the ingestion step
python src/ingestion/sheets_ingestion.py
```

**What you'll see:**
```
INFO:__main__:Successfully authenticated with Google Sheets API
INFO:__main__:Reading data from spreadsheet: 1AbC..., sheet: Sheet1
INFO:__main__:Successfully read 5 rows from Google Sheets
Retrieved 5 rows
   patient_id first_name last_name  ...
0        P001       John       Doe  ...
1        P002       Jane     Smith  ...
```

### Inspect the Python Code

Open `src/ingestion/sheets_ingestion.py` and look at the `read_sheet()` method:

```python
def read_sheet(self, spreadsheet_id: str, sheet_name: str) -> pd.DataFrame:
    """
    Read data from a specific Google Sheet.

    EDUCATIONAL NOTES:
    - Uses gspread library to interact with Google Sheets API
    - Requires OAuth2 authentication via service account
    - Returns pandas DataFrame for easy data manipulation
    """
    if not self.client:
        self.authenticate()  # Step 1: Authenticate

    spreadsheet = self.client.open_by_key(spreadsheet_id)  # Step 2: Open sheet
    worksheet = spreadsheet.worksheet(sheet_name)  # Step 3: Get specific tab
    data = worksheet.get_all_records()  # Step 4: Read all rows

    df = pd.DataFrame(data)  # Step 5: Convert to DataFrame
    return df
```

---

## Step 3: FHIR Transformation

### Understanding FHIR Resources

FHIR represents healthcare data as "Resources". Each resource is a JSON object with:
- `resourceType` - What kind of resource (Patient, Encounter, Condition, etc.)
- `id` - Unique identifier
- Structured fields specific to that resource type

### Example Transformation

**Input (from Google Sheets):**
```json
{
  "patient_id": "P001",
  "first_name": "John",
  "last_name": "Doe",
  "date_of_birth": "1980-05-15",
  "gender": "male",
  "phone": "555-0101",
  "diagnosis_code": "E11.9",
  "diagnosis_description": "Type 2 diabetes",
  "encounter_date": "2024-01-15"
}
```

**Output (FHIR Patient Resource):**
```json
{
  "resourceType": "Patient",
  "id": "P001",
  "name": [
    {
      "family": "Doe",
      "given": ["John"],
      "use": "official"
    }
  ],
  "gender": "male",
  "birthDate": "1980-05-15",
  "telecom": [
    {
      "system": "phone",
      "value": "555-0101",
      "use": "home"
    }
  ]
}
```

**Output (FHIR Condition Resource):**
```json
{
  "resourceType": "Condition",
  "id": "P001-E11.9",
  "subject": {
    "reference": "Patient/P001"
  },
  "code": {
    "coding": [
      {
        "system": "http://hl7.org/fhir/sid/icd-10",
        "code": "E11.9",
        "display": "Type 2 diabetes mellitus without complications"
      }
    ],
    "text": "Type 2 diabetes mellitus without complications"
  },
  "recordedDate": "2024-01-15"
}
```

### Test Transformation Manually

```bash
# Run ONLY the transformation step
python src/transformation/fhir_transformer.py
```

**What you'll see:**
```
Patient Resource:
{
  "resourceType": "Patient",
  "id": "P001",
  "name": [{"family": "Doe", "given": ["John"]}],
  ...
}

Encounter Resource:
{
  "resourceType": "Encounter",
  ...
}

Condition Resource:
{
  "resourceType": "Condition",
  ...
}
```

### Deep Dive: Transformation Code

Open `src/transformation/fhir_transformer.py` and examine `transform_patient()`:

```python
def transform_patient(self, patient_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Transform patient data into FHIR Patient resource.

    EDUCATIONAL NOTES:
    - HumanName represents a person's name with family/given structure
    - ContactPoint represents phone, email, etc.
    - FHIR uses specific codes for gender (male, female, other, unknown)
    """
    # Create name structure (FHIR format)
    name = HumanName(
        family=patient_data.get('last_name'),    # Last name
        given=[patient_data.get('first_name')],  # First name (array)
        use="official"                            # Name type
    )

    # Create contact points (phone, email)
    contact_points = []
    if patient_data.get('phone'):
        contact_points.append(ContactPoint(
            system="phone",                       # Type of contact
            value=patient_data.get('phone'),     # Actual value
            use="home"                            # Home/work/mobile
        ))

    # Build Patient resource using fhir.resources library
    patient = Patient(
        id=patient_data.get('patient_id'),
        name=[name],
        gender=patient_data.get('gender'),
        birthDate=patient_data.get('date_of_birth'),
        telecom=contact_points
    )

    # Convert to dictionary
    return json.loads(patient.json())
```

**Why use the `fhir.resources` library?**
- Validates FHIR structure automatically
- Ensures compliance with FHIR R4 specification
- Provides type hints and IDE autocomplete
- Catches errors before data reaches BigQuery

---

## Step 4: BigQuery Loading

### Understanding the Loading Process

The loading module (`src/loading/bigquery_loader.py`) does three things:

1. **Create infrastructure** (dataset, table)
2. **Prepare data** (format for BigQuery)
3. **Insert data** (batch loading)

### How Data is Inserted

```python
# Prepare a row for insertion
row = {
    "patient_id": "P001",
    "ingestion_timestamp": "2024-01-15T10:30:00",
    "patient_resource": '{"resourceType": "Patient", ...}',  # JSON as string
    "encounter_resource": '{"resourceType": "Encounter", ...}',
    "condition_resource": '{"resourceType": "Condition", ...}',
    "source_data": '{"patient_id": "P001", "first_name": "John", ...}'
}

# Insert using BigQuery client
errors = client.insert_rows_json(table_ref, [row])
```

### Test Loading Manually

```bash
# Set environment variables
export GCP_PROJECT_ID="healthdatapipeline-501017"
export GOOGLE_APPLICATION_CREDENTIALS="./service-account-key.json"

# Run ONLY the loading step (this also sets up the table)
python src/loading/bigquery_loader.py
```

**What you'll see:**
```
INFO:__main__:Created dataset healthdatapipeline-501017.healthcare_data
INFO:__main__:Created table healthdatapipeline-501017.healthcare_data.patient_fhir_records
INFO:__main__:BigQuery infrastructure setup complete
```

### Examine the Code

Look at `src/loading/bigquery_loader.py` method `create_table()`:

```python
def create_table(self) -> None:
    """
    Create the BigQuery table with FHIR schema if it doesn't exist.

    EDUCATIONAL NOTES:
    - BigQuery tables require explicit schema definition
    - JSON type allows flexible, nested data storage
    - mode="REQUIRED" means field cannot be NULL
    - mode="NULLABLE" means field can be NULL
    """
    schema = [
        # Primary identifier - must exist
        bigquery.SchemaField("patient_id", "STRING", mode="REQUIRED"),

        # When data was ingested - for tracking/auditing
        bigquery.SchemaField("ingestion_timestamp", "TIMESTAMP", mode="REQUIRED"),

        # FHIR resources as JSON - flexible structure
        bigquery.SchemaField("patient_resource", "JSON", mode="NULLABLE"),
        bigquery.SchemaField("encounter_resource", "JSON", mode="NULLABLE"),
        bigquery.SchemaField("condition_resource", "JSON", mode="NULLABLE"),

        # Original source data - for debugging/verification
        bigquery.SchemaField("source_data", "JSON", mode="NULLABLE"),
    ]

    table = bigquery.Table(self.table_ref, schema=schema)
    table = self.client.create_table(table)
```

---

## Step 5: Understanding Cloud Run

### Why Cloud Run for Healthcare Data?

**Security:**
- No public access without authentication
- Uses service accounts (no passwords)
- Automatic HTTPS encryption
- Audit logging enabled

**Scalability:**
- Auto-scales from 0 to thousands of instances
- Handles sudden spikes in data loads
- Serverless (no server management)

**Cost-effective:**
- Pay only when pipeline runs
- No idle server costs
- Free tier available

### How Cloud Run Works

```
┌──────────────┐
│    User      │
└──────┬───────┘
       │ (1) HTTP Request + Auth Token
       ↓
┌──────────────────────┐
│   Cloud Run Service  │ ← Container running app.py
│  (Auto-scales 0-N)   │
└──────────┬───────────┘
           │ (2) Execute pipeline
           ↓
     ┌─────────────┐
     │   Pipeline  │
     └─────────────┘
```

### The Dockerfile Explained

Open `Dockerfile` and let's understand each line:

```dockerfile
# Start with official Python image
FROM python:3.11-slim

# Set working directory inside container
WORKDIR /app

# Install system dependencies (gcc needed for some Python packages)
RUN apt-get update && apt-get install -y gcc

# Copy requirements file
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY src/ ./src/
COPY pipeline.py .
COPY app.py .

# Create non-root user (security best practice)
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

# Set environment variables
ENV PYTHONUNBUFFERED=1  # Show logs in real-time
ENV PORT=8080           # Cloud Run expects port 8080

# Run the Flask web service
CMD exec gunicorn --bind :$PORT --workers 1 --threads 8 --timeout 600 app:app
```

**Key concepts:**
- **Container**: Isolated environment with code + dependencies
- **gunicorn**: Production-ready web server for Python
- **workers/threads**: Handle concurrent requests
- **timeout**: Allow up to 600 seconds for pipeline execution

### The Flask App Explained

Open `app.py` and look at the `/run` endpoint:

```python
@app.route('/run', methods=['POST'])
def run_pipeline():
    """
    Trigger pipeline execution.

    EDUCATIONAL NOTES:
    - This is an HTTP endpoint that triggers the pipeline
    - Accepts POST requests (for triggering actions)
    - Returns JSON response with execution statistics
    - Can be called manually or via Cloud Scheduler
    """
    try:
        # Create pipeline instance
        pipeline = HealthcarePipeline()

        # Execute all three steps
        result = pipeline.run()  # ← This runs ingestion → transform → load

        # Return results as JSON
        return jsonify(result), 200

    except Exception as e:
        return jsonify({
            'status': 'failed',
            'error': str(e)
        }), 500
```

### Triggering the Pipeline

```bash
# Get service URL
SERVICE_URL=$(gcloud run services describe healthcare-pipeline \
  --region us-central1 \
  --project $GCP_PROJECT_ID \
  --format 'value(status.url)')

# Get authentication token
TOKEN=$(gcloud auth print-identity-token)

# Trigger pipeline
curl -X POST \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  $SERVICE_URL/run

# Response:
# {
#   "status": "success",
#   "start_time": "2024-01-15T10:00:00",
#   "end_time": "2024-01-15T10:01:30",
#   "duration_seconds": 90.5,
#   "rows_ingested": 100,
#   "rows_transformed": 100,
#   "rows_loaded": 100,
#   "errors": []
# }
```

### View Logs in Real-Time

```bash
# Tail logs as pipeline runs
gcloud run services logs tail healthcare-pipeline \
  --region=us-central1 \
  --project=$GCP_PROJECT_ID
```

**What you'll see:**
```
2024-01-15 10:00:00 Starting Healthcare Data Pipeline in Cloud Run
2024-01-15 10:00:05 Step 1/3: Ingesting data from Google Sheets
2024-01-15 10:00:10 ✓ Ingested 100 rows from Google Sheets
2024-01-15 10:00:15 Step 2/3: Transforming data to FHIR format
2024-01-15 10:00:45 ✓ Transformed 100 rows to FHIR format
2024-01-15 10:00:50 Step 3/3: Loading data into BigQuery
2024-01-15 10:01:30 ✓ Loaded 100 rows into BigQuery
2024-01-15 10:01:30 Pipeline completed in 90.00 seconds
```

---

## Query and Analysis

### Basic Queries

```sql
-- Count total records
SELECT COUNT(*) as total_patients
FROM `healthdatapipeline-501017.healthcare_data.patient_fhir_records`;

-- View all data
SELECT *
FROM `healthdatapipeline-501017.healthcare_data.patient_fhir_records`
LIMIT 10;

-- Get specific patient
SELECT
  patient_id,
  ingestion_timestamp,
  patient_resource,
  condition_resource
FROM `healthdatapipeline-501017.healthcare_data.patient_fhir_records`
WHERE patient_id = 'P001';
```

### Extract Data from JSON

```sql
-- Extract patient demographics from FHIR JSON
SELECT
  patient_id,
  JSON_VALUE(patient_resource, '$.name[0].given[0]') as first_name,
  JSON_VALUE(patient_resource, '$.name[0].family') as last_name,
  JSON_VALUE(patient_resource, '$.gender') as gender,
  JSON_VALUE(patient_resource, '$.birthDate') as birth_date,
  JSON_VALUE(condition_resource, '$.code.coding[0].code') as diagnosis_code,
  JSON_VALUE(condition_resource, '$.code.text') as diagnosis_description
FROM `healthdatapipeline-501017.healthcare_data.patient_fhir_records`;
```

### Analytics Queries

```sql
-- Count patients by gender
SELECT
  JSON_VALUE(patient_resource, '$.gender') as gender,
  COUNT(*) as patient_count
FROM `healthdatapipeline-501017.healthcare_data.patient_fhir_records`
GROUP BY gender;

-- Most common diagnoses
SELECT
  JSON_VALUE(condition_resource, '$.code.coding[0].code') as icd10_code,
  JSON_VALUE(condition_resource, '$.code.text') as diagnosis,
  COUNT(*) as occurrence_count
FROM `healthdatapipeline-501017.healthcare_data.patient_fhir_records`
GROUP BY icd10_code, diagnosis
ORDER BY occurrence_count DESC;

-- Data ingestion timeline
SELECT
  DATE(ingestion_timestamp) as ingestion_date,
  COUNT(*) as records_loaded
FROM `healthdatapipeline-501017.healthcare_data.patient_fhir_records`
GROUP BY ingestion_date
ORDER BY ingestion_date DESC;
```

---

## Key Takeaways

### What You've Learned

1. **Data Ingestion**: How to read structured data from Google Sheets using APIs
2. **Data Transformation**: How to convert tabular data to FHIR standard format
3. **Data Loading**: How to bulk load JSON data into BigQuery
4. **Containerization**: How Docker packages applications for cloud deployment
5. **Serverless Computing**: How Cloud Run executes code on-demand without managing servers
6. **Healthcare Standards**: How FHIR represents clinical data in interoperable format
7. **Cloud Security**: How service accounts and IAM provide secure authentication

### Next Steps for Learning

- **Add new FHIR resources**: Try adding Medication or Observation resources
- **Enhance transformations**: Add data validation and error handling
- **Advanced queries**: Practice complex SQL with JSON functions
- **Monitoring**: Set up alerts for pipeline failures
- **Performance**: Optimize for larger datasets (millions of rows)

---

## Exercises

1. **Modify the schema**: Add a new column for `last_updated` timestamp
2. **Create new resource**: Transform medication data to FHIR Medication resource
3. **Data quality**: Add validation to check for required fields before loading
4. **Query practice**: Write SQL to find all patients with diabetes (ICD-10 E11.*)
5. **Extend the API**: Add a new endpoint to query specific patients by ID

---

## Resources

- [FHIR R4 Specification](https://hl7.org/fhir/R4/)
- [BigQuery JSON Functions](https://cloud.google.com/bigquery/docs/reference/standard-sql/json_functions)
- [Cloud Run Documentation](https://cloud.google.com/run/docs)
- [Google Sheets API](https://developers.google.com/sheets/api)
