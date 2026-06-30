# Cloud Run Deployment Checklist

Use this checklist to deploy the Healthcare Data Pipeline to Google Cloud Run.

## Pre-Deployment

- [ ] GCP project created with billing enabled
- [ ] gcloud CLI installed and authenticated
- [ ] Google Sheet prepared with patient data
- [ ] Repository cloned locally

## Step 1: GCP Setup (10 minutes)

### Enable APIs

```bash
export GCP_PROJECT_ID="your-project-id"

gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  sheets.googleapis.com \
  bigquery.googleapis.com \
  --project=$GCP_PROJECT_ID
```

- [ ] APIs enabled successfully

### Create Service Account

```bash
gcloud iam service-accounts create healthcare-pipeline \
  --display-name="Healthcare Pipeline" \
  --project=$GCP_PROJECT_ID

gcloud projects add-iam-policy-binding $GCP_PROJECT_ID \
  --member="serviceAccount:healthcare-pipeline@${GCP_PROJECT_ID}.iam.gserviceaccount.com" \
  --role="roles/bigquery.admin"
```

- [ ] Service account created
- [ ] BigQuery admin role granted

## Step 2: Google Sheets Setup (5 minutes)

1. Create Google Sheet with patient data
   - Use schema from `data/sample_data.csv`
   - Add patient records

2. Share sheet with service account:
   ```
   healthcare-pipeline@YOUR_PROJECT_ID.iam.gserviceaccount.com
   ```
   - Grant "Viewer" access

3. Copy Spreadsheet ID from URL:
   ```
   https://docs.google.com/spreadsheets/d/SPREADSHEET_ID/edit
   ```

- [ ] Sheet created with data
- [ ] Sheet shared with service account
- [ ] Spreadsheet ID copied

## Step 3: Deploy to Cloud Run (5 minutes)

```bash
export GCP_PROJECT_ID="your-project-id"
export GOOGLE_SHEETS_SPREADSHEET_ID="your-spreadsheet-id"
export GOOGLE_SHEETS_SHEET_NAME="Sheet1"  # Your sheet name

./deploy.sh
```

- [ ] Container built successfully
- [ ] Deployed to Cloud Run
- [ ] Service URL received

## Step 4: Test Deployment (2 minutes)

### Test health endpoint

```bash
TOKEN=$(gcloud auth print-identity-token)
SERVICE_URL="your-cloud-run-url"

curl -H "Authorization: Bearer $TOKEN" $SERVICE_URL/health
```

Expected response:
```json
{
  "status": "healthy",
  "config_valid": true,
  "missing_config": []
}
```

- [ ] Health check returns "healthy"
- [ ] Configuration is valid

### Trigger pipeline

```bash
curl -X POST -H "Authorization: Bearer $TOKEN" $SERVICE_URL/run
```

Expected response:
```json
{
  "status": "success",
  "rows_ingested": X,
  "rows_transformed": X,
  "rows_loaded": X
}
```

- [ ] Pipeline executes successfully
- [ ] Data loaded into BigQuery

## Step 5: Verify in BigQuery (2 minutes)

```bash
bq query --use_legacy_sql=false \
  "SELECT * FROM \`${GCP_PROJECT_ID}.healthcare_data.patient_fhir_records\` LIMIT 5"
```

- [ ] Dataset created
- [ ] Table created
- [ ] FHIR data visible in BigQuery

## Optional: Set Up Scheduled Execution

To run automatically (e.g., daily at 2 AM):

```bash
export GCP_PROJECT_ID="your-project-id"
export SCHEDULE="0 2 * * *"

gcloud services enable cloudscheduler.googleapis.com --project=$GCP_PROJECT_ID

./setup_scheduler.sh
```

- [ ] Cloud Scheduler job created
- [ ] Schedule configured
- [ ] Tested manual trigger

## Post-Deployment

### Monitoring

- [ ] View logs: Cloud Console → Cloud Run → healthcare-pipeline → Logs
- [ ] Set up alerts for failures
- [ ] Monitor costs in Billing dashboard

### Security

- [ ] Verify service is NOT publicly accessible
- [ ] Confirm service account has minimal permissions
- [ ] Review audit logs are enabled

### Documentation

- [ ] Document service URL for team
- [ ] Share authentication instructions
- [ ] Update any runbooks

## Common Issues

### Build Fails

**Error**: `permission denied`

**Solution**:
```bash
gcloud auth configure-docker
gcloud projects add-iam-policy-binding $GCP_PROJECT_ID \
  --member="serviceAccount:YOUR-PROJECT-NUMBER@cloudbuild.gserviceaccount.com" \
  --role="roles/run.admin"
```

### Deployment Fails

**Error**: `Service account does not exist`

**Solution**: Verify service account was created:
```bash
gcloud iam service-accounts list --project=$GCP_PROJECT_ID
```

### Pipeline Fails

**Error**: `Sheets access denied`

**Solution**:
1. Verify sheet is shared with service account
2. Check exact email: `healthcare-pipeline@PROJECT_ID.iam.gserviceaccount.com`
3. Confirm "Viewer" permissions

### No Data in BigQuery

**Error**: Pipeline runs but no data appears

**Solution**:
1. Check Cloud Run logs for errors
2. Verify spreadsheet ID is correct
3. Confirm sheet name matches configuration

## Rollback Plan

If issues occur after deployment:

```bash
# List revisions
gcloud run revisions list \
  --service=healthcare-pipeline \
  --region=us-central1 \
  --project=$GCP_PROJECT_ID

# Rollback to previous revision
gcloud run services update-traffic healthcare-pipeline \
  --to-revisions=PREVIOUS_REVISION=100 \
  --region=us-central1 \
  --project=$GCP_PROJECT_ID
```

## Success Criteria

✅ All items checked above
✅ Pipeline executes without errors
✅ FHIR data appears in BigQuery
✅ Scheduled execution working (if configured)
✅ Team can trigger pipeline via API

## Next Steps

- [ ] Set up automated testing
- [ ] Configure CI/CD with Cloud Build triggers
- [ ] Implement data validation
- [ ] Add monitoring dashboards
- [ ] Document operational procedures

## Resources

- Full Documentation: [CLOUD_RUN_DEPLOYMENT.md](CLOUD_RUN_DEPLOYMENT.md)
- Quick Start: [QUICKSTART.md](QUICKSTART.md)
- Main README: [README.md](README.md)

## Support

Need help? Check:
1. [CLOUD_RUN_DEPLOYMENT.md](CLOUD_RUN_DEPLOYMENT.md) troubleshooting section
2. Cloud Run logs: `gcloud run services logs tail healthcare-pipeline`
3. Create an issue in this repository
