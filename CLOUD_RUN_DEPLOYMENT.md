# Cloud Run Deployment Guide

This guide walks you through deploying the Healthcare Data Pipeline to Google Cloud Run.

## Overview

The pipeline runs as a containerized Flask web service on Cloud Run with:
- HTTP endpoints to trigger pipeline execution
- Automatic authentication using Cloud Run service account
- Scheduled execution via Cloud Scheduler (optional)
- Secure handling of PHI data within GCP

## Architecture

```
Cloud Scheduler → Cloud Run Service → Google Sheets API
                       ↓
                  FHIR Transform
                       ↓
                   BigQuery
```

## Prerequisites

1. **GCP Project with billing enabled**
2. **gcloud CLI installed and configured**
   ```bash
   gcloud auth login
   gcloud config set project YOUR_PROJECT_ID
   ```
3. **Required APIs enabled**
4. **Service account created**
5. **Google Sheet prepared with patient data**

## Quick Deployment (5 Steps)

### Step 1: Enable Required APIs

```bash
export GCP_PROJECT_ID="your-project-id"

gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  sheets.googleapis.com \
  bigquery.googleapis.com \
  cloudscheduler.googleapis.com \
  --project=$GCP_PROJECT_ID
```

### Step 2: Create Service Account

```bash
# Create service account
gcloud iam service-accounts create healthcare-pipeline \
  --display-name="Healthcare Pipeline Service Account" \
  --project=$GCP_PROJECT_ID

# Grant BigQuery Admin role
gcloud projects add-iam-policy-binding $GCP_PROJECT_ID \
  --member="serviceAccount:healthcare-pipeline@${GCP_PROJECT_ID}.iam.gserviceaccount.com" \
  --role="roles/bigquery.admin"

# Grant Sheets API access (needed to read sheets)
gcloud projects add-iam-policy-binding $GCP_PROJECT_ID \
  --member="serviceAccount:healthcare-pipeline@${GCP_PROJECT_ID}.iam.gserviceaccount.com" \
  --role="roles/browser"
```

### Step 3: Prepare Google Sheet

1. Create a Google Sheet with patient data (see `data/sample_data.csv` for schema)
2. Share the sheet with your service account:
   ```
   healthcare-pipeline@YOUR_PROJECT_ID.iam.gserviceaccount.com
   ```
3. Grant **Viewer** access
4. Copy the Spreadsheet ID from the URL:
   ```
   https://docs.google.com/spreadsheets/d/SPREADSHEET_ID/edit
   ```

### Step 4: Deploy to Cloud Run

```bash
# Set required environment variables
export GCP_PROJECT_ID="your-project-id"
export GOOGLE_SHEETS_SPREADSHEET_ID="your-spreadsheet-id"
export GOOGLE_SHEETS_SHEET_NAME="Sheet1"  # Or your sheet name

# Optional: customize deployment
export GCP_DATASET_ID="healthcare_data"
export GCP_TABLE_ID="patient_fhir_records"
export REGION="us-central1"

# Deploy
./deploy.sh
```

The script will:
- Build a Docker container
- Push it to Google Container Registry
- Deploy to Cloud Run with proper configuration
- Output the service URL

### Step 5: Test the Deployment

```bash
# Get authentication token
TOKEN=$(gcloud auth print-identity-token)

# Health check
curl -H "Authorization: Bearer $TOKEN" \
  https://healthcare-pipeline-XXXX-uc.a.run.app/health

# Trigger the pipeline
curl -X POST -H "Authorization: Bearer $TOKEN" \
  https://healthcare-pipeline-XXXX-uc.a.run.app/run
```

## Optional: Set Up Scheduled Execution

To run the pipeline automatically (e.g., daily at 2 AM):

```bash
export GCP_PROJECT_ID="your-project-id"
export SCHEDULE="0 2 * * *"  # Cron format: daily at 2 AM

./setup_scheduler.sh
```

This creates a Cloud Scheduler job that automatically triggers the pipeline.

## API Endpoints

The Cloud Run service exposes these endpoints:

### GET /
Health check and API documentation
```bash
curl -H "Authorization: Bearer $TOKEN" $SERVICE_URL/
```

### GET /health
Detailed health check with configuration validation
```bash
curl -H "Authorization: Bearer $TOKEN" $SERVICE_URL/health
```

### GET /config
View current configuration (sensitive values masked)
```bash
curl -H "Authorization: Bearer $TOKEN" $SERVICE_URL/config
```

### POST /run
Trigger pipeline execution

```bash
curl -X POST \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"spreadsheet_id": "optional-override"}' \
  $SERVICE_URL/run
```

Response:
```json
{
  "status": "success",
  "start_time": "2024-01-15T10:00:00",
  "end_time": "2024-01-15T10:01:30",
  "duration_seconds": 90.5,
  "rows_ingested": 100,
  "rows_transformed": 100,
  "rows_loaded": 100,
  "errors": []
}
```

### POST /trigger
Alternative endpoint (same as /run, supports GET for Cloud Scheduler)

## Environment Variables

Cloud Run environment variables are set during deployment:

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| GCP_PROJECT_ID | Yes | - | GCP project ID |
| GOOGLE_SHEETS_SPREADSHEET_ID | Yes | - | Google Sheets ID |
| GOOGLE_SHEETS_SHEET_NAME | No | PatientData | Sheet name/tab |
| GCP_DATASET_ID | No | healthcare_data | BigQuery dataset |
| GCP_TABLE_ID | No | patient_fhir_records | BigQuery table |
| GCP_LOCATION | No | US | BigQuery location |
| BATCH_SIZE | No | 100 | Batch size for loading |

To update environment variables:

```bash
gcloud run services update healthcare-pipeline \
  --region us-central1 \
  --update-env-vars "GOOGLE_SHEETS_SHEET_NAME=NewSheetName" \
  --project=$GCP_PROJECT_ID
```

## Monitoring and Logging

### View Logs

```bash
gcloud logs read \
  --project=$GCP_PROJECT_ID \
  --limit=50 \
  --format=json \
  "resource.type=cloud_run_revision AND resource.labels.service_name=healthcare-pipeline"
```

Or use Cloud Console:
https://console.cloud.google.com/run

### View Metrics

Monitor in Cloud Console:
- Request count
- Request latency
- Error rate
- Container CPU/Memory usage

### Set Up Alerts

Create alerts for:
- Pipeline execution failures
- High error rates
- Unusual latency

## CI/CD with Cloud Build

Automated deployment on git push:

### Step 1: Connect Repository

```bash
# Link your GitHub/GitLab repo to Cloud Build
# Via Cloud Console: Cloud Build → Triggers → Connect Repository
```

### Step 2: Create Build Trigger

```bash
gcloud builds triggers create github \
  --name="healthcare-pipeline-deploy" \
  --repo-name="gcptest" \
  --repo-owner="YOUR_GITHUB_USERNAME" \
  --branch-pattern="^main$" \
  --build-config="cloudbuild.yaml" \
  --project=$GCP_PROJECT_ID
```

Now every push to `main` automatically deploys to Cloud Run.

## Security Best Practices

### 1. Authentication
- Service requires authentication (--no-allow-unauthenticated)
- Use Cloud IAM for access control
- Cloud Scheduler uses service account with minimal permissions

### 2. Service Account Permissions
Follow principle of least privilege:
```bash
# Only grant necessary roles
- roles/bigquery.admin (for dataset/table management)
- roles/browser (for Sheets API access)
```

### 3. Network Security
```bash
# Optional: Use VPC connector for private network access
gcloud run services update healthcare-pipeline \
  --vpc-connector=your-vpc-connector \
  --vpc-egress=private-ranges-only \
  --region=us-central1
```

### 4. Secrets Management
For sensitive data, use Secret Manager:

```bash
# Store secret
echo -n "sensitive-value" | \
  gcloud secrets create my-secret --data-file=- --project=$GCP_PROJECT_ID

# Grant access to service account
gcloud secrets add-iam-policy-binding my-secret \
  --member="serviceAccount:healthcare-pipeline@${GCP_PROJECT_ID}.iam.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor"

# Mount in Cloud Run
gcloud run services update healthcare-pipeline \
  --update-secrets=/secrets/my-secret=my-secret:latest \
  --region=us-central1
```

### 5. Audit Logging
Enable for compliance:
```bash
# Cloud Audit Logs are enabled by default for Cloud Run
# View in Cloud Console: Logging → Logs Explorer
```

## Troubleshooting

### Build Fails

```bash
# Check Cloud Build logs
gcloud builds list --project=$GCP_PROJECT_ID --limit=5

# View specific build
gcloud builds describe BUILD_ID --project=$GCP_PROJECT_ID
```

### Service Not Starting

```bash
# Check service logs
gcloud run services logs read healthcare-pipeline \
  --region=us-central1 \
  --project=$GCP_PROJECT_ID

# Check service status
gcloud run services describe healthcare-pipeline \
  --region=us-central1 \
  --project=$GCP_PROJECT_ID
```

### Authentication Errors

```bash
# Verify service account exists
gcloud iam service-accounts list --project=$GCP_PROJECT_ID

# Check service account permissions
gcloud projects get-iam-policy $GCP_PROJECT_ID \
  --flatten="bindings[].members" \
  --format='table(bindings.role)' \
  --filter="bindings.members:healthcare-pipeline@"
```

### Pipeline Execution Fails

```bash
# Call health endpoint to check configuration
TOKEN=$(gcloud auth print-identity-token)
curl -H "Authorization: Bearer $TOKEN" \
  https://YOUR-SERVICE-URL/health

# Check detailed logs during execution
gcloud run services logs tail healthcare-pipeline \
  --region=us-central1 \
  --project=$GCP_PROJECT_ID
```

### Google Sheets Access Denied

- Verify sheet is shared with service account email
- Check service account has necessary API access
- Confirm Sheets API is enabled in project

## Cost Optimization

Cloud Run pricing is based on:
- Request count
- CPU/Memory usage
- Execution time

Optimization tips:

1. **Use appropriate resources**
   ```bash
   # Default is 1GB memory, 1 vCPU
   # Adjust if needed
   gcloud run services update healthcare-pipeline \
     --memory=512Mi \
     --cpu=1
   ```

2. **Set max instances**
   ```bash
   # Prevent runaway costs
   gcloud run services update healthcare-pipeline \
     --max-instances=10
   ```

3. **Use minimum instances for warm starts** (if needed)
   ```bash
   # Costs more but reduces cold starts
   gcloud run services update healthcare-pipeline \
     --min-instances=1
   ```

4. **Monitor usage**
   - Review Cloud Run pricing dashboard
   - Set up billing alerts

## Compliance Considerations

For HIPAA compliance:

1. **Sign BAA with Google Cloud**
2. **Enable audit logging**
3. **Use VPC Service Controls** (for additional security)
4. **Implement access controls** (Cloud IAM)
5. **Regular security reviews**
6. **Data encryption** (default at rest, in transit)

## Rollback

If deployment fails or has issues:

```bash
# List revisions
gcloud run revisions list \
  --service=healthcare-pipeline \
  --region=us-central1 \
  --project=$GCP_PROJECT_ID

# Rollback to previous revision
gcloud run services update-traffic healthcare-pipeline \
  --to-revisions=REVISION_NAME=100 \
  --region=us-central1 \
  --project=$GCP_PROJECT_ID
```

## Clean Up

To delete all resources:

```bash
# Delete Cloud Run service
gcloud run services delete healthcare-pipeline \
  --region=us-central1 \
  --project=$GCP_PROJECT_ID

# Delete Cloud Scheduler job
gcloud scheduler jobs delete healthcare-pipeline-daily \
  --location=us-central1 \
  --project=$GCP_PROJECT_ID

# Delete service account
gcloud iam service-accounts delete \
  healthcare-pipeline@${GCP_PROJECT_ID}.iam.gserviceaccount.com \
  --project=$GCP_PROJECT_ID

# Delete BigQuery dataset (WARNING: deletes all data)
bq rm -r -f -d ${GCP_PROJECT_ID}:healthcare_data
```

## Additional Resources

- [Cloud Run Documentation](https://cloud.google.com/run/docs)
- [Cloud Scheduler Documentation](https://cloud.google.com/scheduler/docs)
- [HIPAA Compliance on GCP](https://cloud.google.com/security/compliance/hipaa)
- [BigQuery FHIR Functions](https://cloud.google.com/bigquery/docs/fhir-functions)

## Support

For issues or questions, check the logs first:
```bash
gcloud run services logs tail healthcare-pipeline --region=us-central1
```

For GCP-specific issues, consult [Google Cloud Support](https://cloud.google.com/support).
