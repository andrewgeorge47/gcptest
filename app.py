"""
Flask Web Service for Cloud Run

This service exposes HTTP endpoints to trigger the healthcare data pipeline.
"""

import os
import sys
import logging
from datetime import datetime
from flask import Flask, request, jsonify
import traceback

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from ingestion.sheets_ingestion import SheetsIngestion
from transformation.fhir_transformer import FHIRTransformer
from loading.bigquery_loader import BigQueryLoader

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)


class HealthcarePipeline:
    """Pipeline orchestrator for Cloud Run environment."""

    def __init__(self):
        """Initialize with environment variables."""
        self.config = {
            'gcp_project_id': os.getenv('GCP_PROJECT_ID'),
            'gcp_dataset_id': os.getenv('GCP_DATASET_ID', 'healthcare_data'),
            'gcp_table_id': os.getenv('GCP_TABLE_ID', 'patient_fhir_records'),
            'gcp_location': os.getenv('GCP_LOCATION', 'US'),
            'sheets_spreadsheet_id': os.getenv('GOOGLE_SHEETS_SPREADSHEET_ID'),
            'sheets_sheet_name': os.getenv('GOOGLE_SHEETS_SHEET_NAME', 'PatientData'),
            'batch_size': int(os.getenv('BATCH_SIZE', '100'))
        }

    def validate_config(self):
        """Validate configuration."""
        required = ['gcp_project_id', 'sheets_spreadsheet_id']
        missing = [f for f in required if not self.config.get(f)]

        if missing:
            raise ValueError(f"Missing configuration: {', '.join(missing)}")

    def run(self):
        """Execute the pipeline."""
        start_time = datetime.now()
        logger.info("="*80)
        logger.info("Starting Healthcare Data Pipeline in Cloud Run")
        logger.info("="*80)

        self.validate_config()

        stats = {
            'start_time': start_time.isoformat(),
            'rows_ingested': 0,
            'rows_transformed': 0,
            'rows_loaded': 0,
            'errors': []
        }

        try:
            # In Cloud Run, we use Application Default Credentials
            # The Cloud Run service account automatically provides credentials
            logger.info("Step 1/3: Ingesting data from Google Sheets")

            # For Cloud Run, we don't need explicit credentials file
            # The service uses the attached service account
            from google.auth import default
            credentials, project = default()

            # Use gspread with default credentials
            import gspread
            gc = gspread.authorize(credentials)

            spreadsheet = gc.open_by_key(self.config['sheets_spreadsheet_id'])
            worksheet = spreadsheet.worksheet(self.config['sheets_sheet_name'])
            raw_data = worksheet.get_all_records()

            stats['rows_ingested'] = len(raw_data)
            logger.info(f"✓ Ingested {len(raw_data)} rows from Google Sheets")

            # Step 2: Transform
            logger.info("Step 2/3: Transforming data to FHIR format")
            transformer = FHIRTransformer()
            fhir_data = transformer.transform_batch(raw_data)
            stats['rows_transformed'] = len(fhir_data)
            logger.info(f"✓ Transformed {len(fhir_data)} rows to FHIR format")

            # Step 3: Load to BigQuery
            logger.info("Step 3/3: Loading data into BigQuery")
            loader = BigQueryLoader(
                project_id=self.config['gcp_project_id'],
                dataset_id=self.config['gcp_dataset_id'],
                table_id=self.config['gcp_table_id'],
                location=self.config['gcp_location']
            )

            loader.setup_infrastructure()
            load_result = loader.load_data(fhir_data, batch_size=self.config['batch_size'])

            stats['rows_loaded'] = load_result['rows_loaded']
            stats['errors'] = load_result.get('errors', [])

            logger.info(f"✓ Loaded {load_result['rows_loaded']} rows into BigQuery")

            end_time = datetime.now()
            stats['end_time'] = end_time.isoformat()
            stats['duration_seconds'] = (end_time - start_time).total_seconds()
            stats['status'] = 'success' if not stats['errors'] else 'partial_success'

            logger.info("="*80)
            logger.info(f"Pipeline completed in {stats['duration_seconds']:.2f} seconds")
            logger.info("="*80)

            return stats

        except Exception as e:
            logger.error(f"Pipeline execution failed: {e}", exc_info=True)
            stats['status'] = 'failed'
            stats['errors'].append({
                'error': str(e),
                'traceback': traceback.format_exc()
            })
            stats['end_time'] = datetime.now().isoformat()
            return stats


@app.route('/')
def index():
    """Health check endpoint."""
    return jsonify({
        'service': 'Healthcare Data Pipeline',
        'status': 'running',
        'endpoints': {
            '/': 'Health check',
            '/health': 'Detailed health check',
            '/run': 'Trigger pipeline execution (POST)',
            '/config': 'View configuration (GET)'
        }
    })


@app.route('/health')
def health():
    """Detailed health check."""
    config_valid = True
    missing_config = []

    required = ['GCP_PROJECT_ID', 'GOOGLE_SHEETS_SPREADSHEET_ID']
    for key in required:
        if not os.getenv(key):
            config_valid = False
            missing_config.append(key)

    return jsonify({
        'status': 'healthy' if config_valid else 'degraded',
        'config_valid': config_valid,
        'missing_config': missing_config,
        'timestamp': datetime.now().isoformat()
    })


@app.route('/config')
def config():
    """View current configuration (sensitive values masked)."""
    return jsonify({
        'gcp_project_id': os.getenv('GCP_PROJECT_ID', 'NOT_SET'),
        'gcp_dataset_id': os.getenv('GCP_DATASET_ID', 'healthcare_data'),
        'gcp_table_id': os.getenv('GCP_TABLE_ID', 'patient_fhir_records'),
        'gcp_location': os.getenv('GCP_LOCATION', 'US'),
        'sheets_spreadsheet_id': os.getenv('GOOGLE_SHEETS_SPREADSHEET_ID', 'NOT_SET')[:20] + '...' if os.getenv('GOOGLE_SHEETS_SPREADSHEET_ID') else 'NOT_SET',
        'sheets_sheet_name': os.getenv('GOOGLE_SHEETS_SHEET_NAME', 'PatientData'),
        'batch_size': os.getenv('BATCH_SIZE', '100')
    })


@app.route('/run', methods=['POST'])
def run_pipeline():
    """
    Trigger pipeline execution.

    Optional JSON body parameters:
    - spreadsheet_id: Override default spreadsheet
    - sheet_name: Override default sheet name
    """
    try:
        # Get optional overrides from request
        data = request.get_json(silent=True) or {}

        # Override environment variables if provided
        if data.get('spreadsheet_id'):
            os.environ['GOOGLE_SHEETS_SPREADSHEET_ID'] = data['spreadsheet_id']
        if data.get('sheet_name'):
            os.environ['GOOGLE_SHEETS_SHEET_NAME'] = data['sheet_name']

        # Run pipeline
        pipeline = HealthcarePipeline()
        result = pipeline.run()

        # Determine HTTP status code
        status_code = 200 if result['status'] in ['success', 'partial_success'] else 500

        return jsonify(result), status_code

    except Exception as e:
        logger.error(f"Error running pipeline: {e}", exc_info=True)
        return jsonify({
            'status': 'failed',
            'error': str(e),
            'traceback': traceback.format_exc()
        }), 500


@app.route('/trigger', methods=['GET', 'POST'])
def trigger():
    """
    Alternative endpoint for triggering pipeline.
    Supports both GET and POST for Cloud Scheduler compatibility.
    """
    return run_pipeline()


if __name__ == '__main__':
    # For local testing only
    port = int(os.getenv('PORT', 8080))
    app.run(host='0.0.0.0', port=port, debug=False)
