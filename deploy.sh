#!/bin/bash

# Cloud Run Deployment Script for Healthcare Data Pipeline

set -e

echo "=========================================="
echo "Healthcare Pipeline - Cloud Run Deployment"
echo "=========================================="
echo ""

# Check if required environment variables are set
if [ -z "$GCP_PROJECT_ID" ]; then
    echo "Error: GCP_PROJECT_ID environment variable not set"
    echo "Usage: export GCP_PROJECT_ID=your-project-id"
    exit 1
fi

# Configuration
SERVICE_NAME="${SERVICE_NAME:-healthcare-pipeline}"
REGION="${REGION:-us-central1}"
IMAGE_NAME="gcr.io/${GCP_PROJECT_ID}/${SERVICE_NAME}"
SERVICE_ACCOUNT="${SERVICE_ACCOUNT:-healthcare-pipeline@${GCP_PROJECT_ID}.iam.gserviceaccount.com}"

# Required environment variables for the Cloud Run service
if [ -z "$GOOGLE_SHEETS_SPREADSHEET_ID" ]; then
    echo "Error: GOOGLE_SHEETS_SPREADSHEET_ID environment variable not set"
    echo "This is required for the service to function"
    exit 1
fi

echo "Configuration:"
echo "  Project ID: $GCP_PROJECT_ID"
echo "  Service Name: $SERVICE_NAME"
echo "  Region: $REGION"
echo "  Image: $IMAGE_NAME"
echo "  Service Account: $SERVICE_ACCOUNT"
echo ""

# Step 1: Build the container image
echo "Step 1: Building container image..."
gcloud builds submit --tag $IMAGE_NAME --project $GCP_PROJECT_ID
echo "✓ Container image built successfully"
echo ""

# Step 2: Deploy to Cloud Run
echo "Step 2: Deploying to Cloud Run..."
gcloud run deploy $SERVICE_NAME \
    --image $IMAGE_NAME \
    --platform managed \
    --region $REGION \
    --project $GCP_PROJECT_ID \
    --service-account $SERVICE_ACCOUNT \
    --set-env-vars "GCP_PROJECT_ID=${GCP_PROJECT_ID}" \
    --set-env-vars "GCP_DATASET_ID=${GCP_DATASET_ID:-healthcare_data}" \
    --set-env-vars "GCP_TABLE_ID=${GCP_TABLE_ID:-patient_fhir_records}" \
    --set-env-vars "GCP_LOCATION=${GCP_LOCATION:-US}" \
    --set-env-vars "GOOGLE_SHEETS_SPREADSHEET_ID=${GOOGLE_SHEETS_SPREADSHEET_ID}" \
    --set-env-vars "GOOGLE_SHEETS_SHEET_NAME=${GOOGLE_SHEETS_SHEET_NAME:-PatientData}" \
    --set-env-vars "BATCH_SIZE=${BATCH_SIZE:-100}" \
    --memory 1Gi \
    --timeout 600 \
    --max-instances 10 \
    --no-allow-unauthenticated

echo "✓ Service deployed successfully"
echo ""

# Step 3: Get the service URL
SERVICE_URL=$(gcloud run services describe $SERVICE_NAME \
    --platform managed \
    --region $REGION \
    --project $GCP_PROJECT_ID \
    --format 'value(status.url)')

echo "=========================================="
echo "Deployment Complete!"
echo "=========================================="
echo ""
echo "Service URL: $SERVICE_URL"
echo ""
echo "To test the service:"
echo "  curl -H \"Authorization: Bearer \$(gcloud auth print-identity-token)\" $SERVICE_URL"
echo ""
echo "To trigger the pipeline:"
echo "  curl -X POST -H \"Authorization: Bearer \$(gcloud auth print-identity-token)\" $SERVICE_URL/run"
echo ""
echo "To set up Cloud Scheduler (optional):"
echo "  ./setup_scheduler.sh"
echo ""
