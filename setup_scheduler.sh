#!/bin/bash

# Set up Cloud Scheduler to trigger the pipeline periodically

set -e

echo "=========================================="
echo "Setting up Cloud Scheduler"
echo "=========================================="
echo ""

# Check required variables
if [ -z "$GCP_PROJECT_ID" ]; then
    echo "Error: GCP_PROJECT_ID environment variable not set"
    exit 1
fi

SERVICE_NAME="${SERVICE_NAME:-healthcare-pipeline}"
REGION="${REGION:-us-central1}"
SCHEDULER_LOCATION="${SCHEDULER_LOCATION:-us-central1}"
JOB_NAME="${JOB_NAME:-healthcare-pipeline-daily}"
SCHEDULE="${SCHEDULE:-0 2 * * *}"  # Default: 2 AM daily

echo "Configuration:"
echo "  Project: $GCP_PROJECT_ID"
echo "  Service: $SERVICE_NAME"
echo "  Region: $REGION"
echo "  Job Name: $JOB_NAME"
echo "  Schedule: $SCHEDULE (cron format)"
echo ""

# Get the Cloud Run service URL
SERVICE_URL=$(gcloud run services describe $SERVICE_NAME \
    --platform managed \
    --region $REGION \
    --project $GCP_PROJECT_ID \
    --format 'value(status.url)')

if [ -z "$SERVICE_URL" ]; then
    echo "Error: Could not find Cloud Run service $SERVICE_NAME"
    echo "Please deploy the service first using ./deploy.sh"
    exit 1
fi

echo "Service URL: $SERVICE_URL"
echo ""

# Create a service account for Cloud Scheduler if it doesn't exist
SCHEDULER_SA="scheduler-invoker@${GCP_PROJECT_ID}.iam.gserviceaccount.com"

echo "Creating service account for Cloud Scheduler..."
gcloud iam service-accounts create scheduler-invoker \
    --display-name="Cloud Scheduler Invoker" \
    --project=$GCP_PROJECT_ID 2>/dev/null || echo "Service account already exists"

# Grant Cloud Run Invoker role
echo "Granting Cloud Run Invoker role..."
gcloud run services add-iam-policy-binding $SERVICE_NAME \
    --member="serviceAccount:${SCHEDULER_SA}" \
    --role="roles/run.invoker" \
    --region=$REGION \
    --project=$GCP_PROJECT_ID

# Create Cloud Scheduler job
echo ""
echo "Creating Cloud Scheduler job..."
gcloud scheduler jobs create http $JOB_NAME \
    --location=$SCHEDULER_LOCATION \
    --schedule="$SCHEDULE" \
    --uri="${SERVICE_URL}/trigger" \
    --http-method=POST \
    --oidc-service-account-email=$SCHEDULER_SA \
    --project=$GCP_PROJECT_ID \
    --time-zone="America/New_York" \
    --description="Trigger healthcare data pipeline" \
    2>/dev/null || \
gcloud scheduler jobs update http $JOB_NAME \
    --location=$SCHEDULER_LOCATION \
    --schedule="$SCHEDULE" \
    --uri="${SERVICE_URL}/trigger" \
    --http-method=POST \
    --oidc-service-account-email=$SCHEDULER_SA \
    --project=$GCP_PROJECT_ID \
    --time-zone="America/New_York" \
    --description="Trigger healthcare data pipeline"

echo ""
echo "=========================================="
echo "Cloud Scheduler Setup Complete!"
echo "=========================================="
echo ""
echo "Job Details:"
echo "  Name: $JOB_NAME"
echo "  Schedule: $SCHEDULE"
echo "  Target: ${SERVICE_URL}/trigger"
echo ""
echo "To manually trigger the job:"
echo "  gcloud scheduler jobs run $JOB_NAME --location=$SCHEDULER_LOCATION --project=$GCP_PROJECT_ID"
echo ""
echo "To view job details:"
echo "  gcloud scheduler jobs describe $JOB_NAME --location=$SCHEDULER_LOCATION --project=$GCP_PROJECT_ID"
echo ""
echo "To pause the job:"
echo "  gcloud scheduler jobs pause $JOB_NAME --location=$SCHEDULER_LOCATION --project=$GCP_PROJECT_ID"
echo ""
