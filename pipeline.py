"""
Main Pipeline Script

This script orchestrates the complete data pipeline:
1. Ingest data from Google Sheets
2. Transform data to FHIR format
3. Load data into BigQuery
"""

import os
import sys
import logging
import argparse
from datetime import datetime
from dotenv import load_dotenv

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


class HealthcarePipeline:
    """Main pipeline orchestrator for healthcare data processing."""

    def __init__(self, config: dict = None):
        """
        Initialize the pipeline with configuration.

        Args:
            config: Optional configuration dictionary
        """
        self.config = config or self._load_config_from_env()
        self.stats = {
            'start_time': None,
            'end_time': None,
            'rows_ingested': 0,
            'rows_transformed': 0,
            'rows_loaded': 0,
            'errors': []
        }

    def _load_config_from_env(self) -> dict:
        """Load configuration from environment variables."""
        load_dotenv()

        return {
            'gcp_project_id': os.getenv('GCP_PROJECT_ID'),
            'gcp_dataset_id': os.getenv('GCP_DATASET_ID', 'healthcare_data'),
            'gcp_table_id': os.getenv('GCP_TABLE_ID', 'patient_fhir_records'),
            'gcp_location': os.getenv('GCP_LOCATION', 'US'),
            'sheets_spreadsheet_id': os.getenv('GOOGLE_SHEETS_SPREADSHEET_ID'),
            'sheets_sheet_name': os.getenv('GOOGLE_SHEETS_SHEET_NAME', 'PatientData'),
            'sheets_credentials': os.getenv('GOOGLE_SHEETS_CREDENTIALS'),
            'batch_size': int(os.getenv('BATCH_SIZE', '100'))
        }

    def validate_config(self) -> bool:
        """
        Validate that all required configuration is present.

        Returns:
            True if configuration is valid, False otherwise
        """
        required_fields = [
            'gcp_project_id',
            'sheets_spreadsheet_id',
            'sheets_credentials'
        ]

        missing_fields = [field for field in required_fields if not self.config.get(field)]

        if missing_fields:
            logger.error(f"Missing required configuration: {', '.join(missing_fields)}")
            return False

        return True

    def run(self) -> dict:
        """
        Execute the complete pipeline.

        Returns:
            Dictionary containing pipeline execution statistics
        """
        self.stats['start_time'] = datetime.now()
        logger.info("=" * 80)
        logger.info("Starting Healthcare Data Pipeline")
        logger.info("=" * 80)

        if not self.validate_config():
            logger.error("Pipeline execution aborted due to invalid configuration")
            return self.stats

        try:
            # Step 1: Ingest data from Google Sheets
            logger.info("Step 1/3: Ingesting data from Google Sheets")
            ingestion = SheetsIngestion(self.config['sheets_credentials'])
            raw_data = ingestion.read_sheet_to_dict(
                self.config['sheets_spreadsheet_id'],
                self.config['sheets_sheet_name']
            )
            self.stats['rows_ingested'] = len(raw_data)
            logger.info(f"✓ Ingested {len(raw_data)} rows from Google Sheets")

            # Step 2: Transform data to FHIR format
            logger.info("Step 2/3: Transforming data to FHIR format")
            transformer = FHIRTransformer()
            fhir_data = transformer.transform_batch(raw_data)
            self.stats['rows_transformed'] = len(fhir_data)
            logger.info(f"✓ Transformed {len(fhir_data)} rows to FHIR format")

            # Step 3: Load data into BigQuery
            logger.info("Step 3/3: Loading data into BigQuery")
            loader = BigQueryLoader(
                project_id=self.config['gcp_project_id'],
                dataset_id=self.config['gcp_dataset_id'],
                table_id=self.config['gcp_table_id'],
                location=self.config['gcp_location']
            )

            # Setup BigQuery infrastructure
            loader.setup_infrastructure()

            # Load data
            load_result = loader.load_data(fhir_data, batch_size=self.config['batch_size'])
            self.stats['rows_loaded'] = load_result['rows_loaded']
            self.stats['errors'] = load_result.get('errors', [])

            logger.info(f"✓ Loaded {load_result['rows_loaded']} rows into BigQuery")

            # Pipeline completed
            self.stats['end_time'] = datetime.now()
            duration = (self.stats['end_time'] - self.stats['start_time']).total_seconds()

            logger.info("=" * 80)
            logger.info("Pipeline Execution Summary")
            logger.info("=" * 80)
            logger.info(f"Duration: {duration:.2f} seconds")
            logger.info(f"Rows Ingested: {self.stats['rows_ingested']}")
            logger.info(f"Rows Transformed: {self.stats['rows_transformed']}")
            logger.info(f"Rows Loaded: {self.stats['rows_loaded']}")
            logger.info(f"Errors: {len(self.stats['errors'])}")
            logger.info("=" * 80)

            if self.stats['errors']:
                logger.warning("Pipeline completed with errors. Check logs for details.")
            else:
                logger.info("✓ Pipeline completed successfully!")

        except Exception as e:
            logger.error(f"Pipeline execution failed: {e}", exc_info=True)
            self.stats['errors'].append({'error': str(e), 'type': 'pipeline_error'})
            self.stats['end_time'] = datetime.now()

        return self.stats


def main():
    """Main entry point for the pipeline."""
    parser = argparse.ArgumentParser(
        description='Healthcare Data Pipeline: Google Sheets → FHIR → BigQuery'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Validate configuration without executing pipeline'
    )

    args = parser.parse_args()

    pipeline = HealthcarePipeline()

    if args.dry_run:
        logger.info("Running in DRY RUN mode - validating configuration only")
        if pipeline.validate_config():
            logger.info("✓ Configuration is valid")
            return 0
        else:
            logger.error("✗ Configuration is invalid")
            return 1

    # Run the pipeline
    stats = pipeline.run()

    # Return exit code based on success
    if stats['errors']:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
