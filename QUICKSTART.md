# Quick Start Guide

This guide will help you get the pipeline running in under 10 minutes.

## Step 1: Setup Environment (2 minutes)

```bash
# Run the setup script
./setup.sh

# Activate virtual environment
source venv/bin/activate
```

## Step 2: Configure GCP Service Account (3 minutes)

```bash
# Set your project ID
export PROJECT_ID="your-gcp-project-id"

# Create service account
gcloud iam service-accounts create healthcare-pipeline \
    --display-name="Healthcare Pipeline Service Account"

# Grant BigQuery admin role
gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:healthcare-pipeline@$PROJECT_ID.iam.gserviceaccount.com" \
    --role="roles/bigquery.admin"

# Create and download key
gcloud iam service-accounts keys create service-account-key.json \
    --iam-account=healthcare-pipeline@$PROJECT_ID.iam.gserviceaccount.com

# Enable APIs
gcloud services enable sheets.googleapis.com bigquery.googleapis.com
```

## Step 3: Create Google Sheet (2 minutes)

1. Create a new Google Sheet
2. Add headers from `data/sample_data.csv`:
   ```
   patient_id, first_name, last_name, date_of_birth, gender, phone, email, diagnosis_code, diagnosis_description, encounter_date, practitioner_name
   ```
3. Add some sample data rows
4. Share with: `healthcare-pipeline@YOUR_PROJECT_ID.iam.gserviceaccount.com`
5. Copy the spreadsheet ID from URL

## Step 4: Configure Environment Variables (1 minute)

Edit `.env` file:

```bash
GCP_PROJECT_ID=your-gcp-project-id
GCP_DATASET_ID=healthcare_data
GCP_TABLE_ID=patient_fhir_records
GOOGLE_APPLICATION_CREDENTIALS=./service-account-key.json

GOOGLE_SHEETS_SPREADSHEET_ID=paste-your-spreadsheet-id-here
GOOGLE_SHEETS_SHEET_NAME=Sheet1
GOOGLE_SHEETS_CREDENTIALS=./service-account-key.json
```

## Step 5: Run Pipeline (1 minute)

```bash
# Test configuration
python pipeline.py --dry-run

# Run the pipeline
python pipeline.py
```

## Step 6: Verify Data in BigQuery

```bash
# Query your data
bq query --use_legacy_sql=false \
  "SELECT * FROM \`$PROJECT_ID.healthcare_data.patient_fhir_records\` LIMIT 5"
```

Or visit BigQuery Console:
https://console.cloud.google.com/bigquery

## Troubleshooting

### "Authentication failed"
- Check service account key path in `.env`
- Verify file `service-account-key.json` exists

### "Permission denied on Google Sheets"
- Verify sheet is shared with service account email
- Check sheet permissions (Viewer access is sufficient)

### "BigQuery dataset not found"
- The pipeline creates it automatically on first run
- Verify GCP project ID is correct

## Next Steps

- Review the full [README.md](README.md) for detailed information
- Explore FHIR resources in BigQuery
- Customize the data transformation logic
- Add more patient data to your Google Sheet
