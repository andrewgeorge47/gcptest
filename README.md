# Healthcare Data Pipeline: Google Sheets → FHIR → BigQuery

A cloud-native pipeline that ingests patient data from Google Sheets, transforms it to FHIR R4 format, and loads it into Google BigQuery. **Runs on Google Cloud Run** for secure handling of PHI (Protected Health Information) within Google Cloud Platform.

## Overview

This pipeline demonstrates:
- **Cloud Run deployment** - Containerized service running on Google Cloud
- **HTTP API** - Trigger pipeline via REST endpoints or Cloud Scheduler
- **Automated ingestion** - Pull healthcare data from Google Sheets
- **FHIR R4 transformation** - Convert to HL7 FHIR format (Patient, Encounter, Condition resources)
- **Secure storage** - Store in BigQuery within GCP red zone (PHI-compliant)

## Architecture

```
Cloud Scheduler (Optional) → Cloud Run Service → Google Sheets API
                                   ↓
                              FHIR Transform
                                   ↓
                                BigQuery
```

## Deployment Options

### ⭐ Recommended: Cloud Run (Production)

Deploy as a containerized service on Cloud Run:
- Auto-scaling and serverless
- Scheduled execution via Cloud Scheduler
- Secure authentication via service accounts
- Full Cloud Run documentation: [CLOUD_RUN_DEPLOYMENT.md](CLOUD_RUN_DEPLOYMENT.md)

### 🔧 Alternative: Local Development

Run locally for testing and development (see "Local Development" section below)

## Quick Start - Cloud Run Deployment

Deploy to Cloud Run in 5 steps (10 minutes):

```bash
# 1. Set your GCP project
export GCP_PROJECT_ID="your-project-id"

# 2. Enable required APIs
gcloud services enable run.googleapis.com cloudbuild.googleapis.com \
  sheets.googleapis.com bigquery.googleapis.com --project=$GCP_PROJECT_ID

# 3. Create service account
gcloud iam service-accounts create healthcare-pipeline \
  --display-name="Healthcare Pipeline" --project=$GCP_PROJECT_ID

gcloud projects add-iam-policy-binding $GCP_PROJECT_ID \
  --member="serviceAccount:healthcare-pipeline@${GCP_PROJECT_ID}.iam.gserviceaccount.com" \
  --role="roles/bigquery.admin"

# 4. Prepare Google Sheet and get its ID
# - Create a sheet with patient data (see data/sample_data.csv for schema)
# - Share with: healthcare-pipeline@YOUR_PROJECT_ID.iam.gserviceaccount.com
export GOOGLE_SHEETS_SPREADSHEET_ID="your-spreadsheet-id"

# 5. Deploy to Cloud Run
./deploy.sh
```

**Full deployment guide:** [CLOUD_RUN_DEPLOYMENT.md](CLOUD_RUN_DEPLOYMENT.md)

## Project Structure

```
gcptest/
├── src/
│   ├── ingestion/
│   │   └── sheets_ingestion.py   # Google Sheets API client
│   ├── transformation/
│   │   └── fhir_transformer.py   # FHIR R4 transformer
│   └── loading/
│       └── bigquery_loader.py    # BigQuery loader
├── app.py                         # Flask web service (Cloud Run)
├── pipeline.py                    # CLI orchestration script
├── Dockerfile                     # Container image definition
├── cloudbuild.yaml                # CI/CD configuration
├── deploy.sh                      # Cloud Run deployment script
├── setup_scheduler.sh             # Cloud Scheduler setup script
├── requirements.txt               # Python dependencies
├── CLOUD_RUN_DEPLOYMENT.md        # Cloud Run deployment guide
└── README.md                      # This file
```

## Cloud Run Features

### HTTP API Endpoints

Once deployed, the service exposes these endpoints:

- **GET /** - Health check and API documentation
- **GET /health** - Detailed health check with configuration validation
- **GET /config** - View current configuration (masked)
- **POST /run** - Trigger pipeline execution
- **POST /trigger** - Alternative trigger endpoint (Cloud Scheduler compatible)

### Triggering the Pipeline

**Manual Execution:**
```bash
TOKEN=$(gcloud auth print-identity-token)
curl -X POST -H "Authorization: Bearer $TOKEN" \
  https://YOUR-SERVICE-URL/run
```

**Scheduled Execution with Cloud Scheduler:**
```bash
# Run daily at 2 AM
export SCHEDULE="0 2 * * *"
./setup_scheduler.sh
```

### Monitoring

View logs in real-time:
```bash
gcloud run services logs tail healthcare-pipeline \
  --region=us-central1 \
  --project=$GCP_PROJECT_ID
```

See **[CLOUD_RUN_DEPLOYMENT.md](CLOUD_RUN_DEPLOYMENT.md)** for comprehensive deployment instructions including:
- CI/CD setup with Cloud Build
- VPC configuration for private networks
- Secrets management
- Detailed troubleshooting

## Sample Data Schema

The pipeline expects data in the following format:

| Column | Description | Example |
|--------|-------------|---------|
| patient_id | Unique patient identifier | P001 |
| first_name | Patient first name | John |
| last_name | Patient last name | Doe |
| date_of_birth | Birth date (YYYY-MM-DD) | 1980-05-15 |
| gender | Patient gender | male |
| phone | Contact phone | 555-0101 |
| email | Contact email | john.doe@email.com |
| diagnosis_code | ICD-10 code | E11.9 |
| diagnosis_description | Diagnosis text | Type 2 diabetes mellitus |
| encounter_date | Encounter date (YYYY-MM-DD) | 2024-01-15 |
| practitioner_name | Provider name | Dr. Smith |

## FHIR Resources Generated

The pipeline creates three FHIR R4 resources per patient record:

1. **Patient** - Demographics and contact information
2. **Encounter** - Clinical encounter/visit information
3. **Condition** - Diagnosis/condition information

## BigQuery Schema

The data is stored in BigQuery with the following schema:

| Field | Type | Description |
|-------|------|-------------|
| patient_id | STRING | Patient identifier (required) |
| ingestion_timestamp | TIMESTAMP | When data was loaded (required) |
| patient_resource | JSON | FHIR Patient resource |
| encounter_resource | JSON | FHIR Encounter resource |
| condition_resource | JSON | FHIR Condition resource |
| source_data | JSON | Original source data |

## Querying Data in BigQuery

```sql
-- View all patient records
SELECT * FROM `your-project.healthcare_data.patient_fhir_records`;

-- Get specific patient
SELECT *
FROM `your-project.healthcare_data.patient_fhir_records`
WHERE patient_id = 'P001';

-- Extract patient name from FHIR resource
SELECT
  patient_id,
  JSON_VALUE(patient_resource, '$.name[0].given[0]') as first_name,
  JSON_VALUE(patient_resource, '$.name[0].family') as last_name,
  JSON_VALUE(condition_resource, '$.code.text') as diagnosis
FROM `your-project.healthcare_data.patient_fhir_records`;
```

## Security & Compliance (Cloud Run)

### Security Features

- **No Public Access**: Service requires authentication (--no-allow-unauthenticated)
- **Service Account Authentication**: Uses Cloud Run managed service accounts
- **No Credential Files**: No JSON keys stored in containers
- **Encrypted at Rest**: BigQuery encrypts all data by default
- **Encrypted in Transit**: All API calls use TLS
- **IAM-based Access Control**: Fine-grained permissions via Cloud IAM
- **Audit Logging**: All API calls logged via Cloud Audit Logs

### HIPAA Compliance for PHI

For production use with Protected Health Information:

1. **Business Associate Agreement (BAA)** - Sign with Google Cloud
2. **GCP Compliance** - Use HIPAA-compliant GCP services only
3. **Audit Logging** - Enable and monitor Cloud Audit Logs
4. **Access Controls** - Implement strict IAM policies
5. **VPC Service Controls** - Add perimeter for additional security
6. **Data Residency** - Configure appropriate regions/locations
7. **Regular Reviews** - Conduct security and compliance audits

See [CLOUD_RUN_DEPLOYMENT.md](CLOUD_RUN_DEPLOYMENT.md) for detailed security configuration.

## Local Development (Optional)

For local testing and development:

### Setup

```bash
# Install dependencies
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Create service account key (for local use only)
gcloud iam service-accounts keys create service-account-key.json \
  --iam-account=healthcare-pipeline@$GCP_PROJECT_ID.iam.gserviceaccount.com

# Configure environment
cp .env.example .env
# Edit .env with your configuration
```

### Run Locally

```bash
# Test components
python test_components.py

# Run pipeline CLI
python pipeline.py

# Run Flask app locally
python app.py
# Then test: curl http://localhost:8080/health
```

### Build Docker Image Locally

```bash
docker build -t healthcare-pipeline .
docker run -p 8080:8080 \
  -e GCP_PROJECT_ID=your-project \
  -e GOOGLE_SHEETS_SPREADSHEET_ID=your-sheet-id \
  healthcare-pipeline
```

**Note:** Local development is useful for testing, but **Cloud Run is the recommended deployment** for production use.

## Troubleshooting

### Cloud Run Issues

```bash
# View logs
gcloud run services logs tail healthcare-pipeline \
  --region=us-central1 --project=$GCP_PROJECT_ID

# Check service status
gcloud run services describe healthcare-pipeline \
  --region=us-central1 --project=$GCP_PROJECT_ID
```

### Google Sheets Access Denied

- Verify sheet is shared with: `healthcare-pipeline@PROJECT_ID.iam.gserviceaccount.com`
- Check service account has Sheets API enabled
- Confirm spreadsheet ID is correct

### Pipeline Execution Fails

Check configuration:
```bash
TOKEN=$(gcloud auth print-identity-token)
curl -H "Authorization: Bearer $TOKEN" https://YOUR-SERVICE-URL/health
```

See [CLOUD_RUN_DEPLOYMENT.md](CLOUD_RUN_DEPLOYMENT.md) for detailed troubleshooting.

## Support

- **Documentation**: See [CLOUD_RUN_DEPLOYMENT.md](CLOUD_RUN_DEPLOYMENT.md) for detailed guides
- **Issues**: Create an issue in this repository
- **GCP Support**: [Google Cloud Support](https://cloud.google.com/support)
