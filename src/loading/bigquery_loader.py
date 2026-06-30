"""
BigQuery Loader Module

This module handles loading FHIR-formatted data into Google BigQuery.
"""

import logging
from typing import List, Dict, Any
import json
from datetime import datetime
from google.cloud import bigquery
from google.cloud.exceptions import NotFound

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BigQueryLoader:
    """Handle loading data into BigQuery."""

    def __init__(self, project_id: str, dataset_id: str, table_id: str, location: str = "US"):
        """
        Initialize the BigQuery client.

        Args:
            project_id: GCP project ID
            dataset_id: BigQuery dataset ID
            table_id: BigQuery table ID
            location: BigQuery dataset location (default: US)
        """
        self.project_id = project_id
        self.dataset_id = dataset_id
        self.table_id = table_id
        self.location = location
        self.client = bigquery.Client(project=project_id)
        self.table_ref = f"{project_id}.{dataset_id}.{table_id}"

    def create_dataset(self) -> None:
        """Create the BigQuery dataset if it doesn't exist."""
        dataset_ref = f"{self.project_id}.{self.dataset_id}"

        try:
            self.client.get_dataset(dataset_ref)
            logger.info(f"Dataset {dataset_ref} already exists")
        except NotFound:
            dataset = bigquery.Dataset(dataset_ref)
            dataset.location = self.location
            dataset = self.client.create_dataset(dataset, timeout=30)
            logger.info(f"Created dataset {dataset_ref}")

    def create_table(self) -> None:
        """Create the BigQuery table with FHIR schema if it doesn't exist."""
        schema = [
            bigquery.SchemaField("patient_id", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("ingestion_timestamp", "TIMESTAMP", mode="REQUIRED"),
            bigquery.SchemaField("patient_resource", "JSON", mode="NULLABLE"),
            bigquery.SchemaField("encounter_resource", "JSON", mode="NULLABLE"),
            bigquery.SchemaField("condition_resource", "JSON", mode="NULLABLE"),
            bigquery.SchemaField("source_data", "JSON", mode="NULLABLE"),
        ]

        try:
            self.client.get_table(self.table_ref)
            logger.info(f"Table {self.table_ref} already exists")
        except NotFound:
            table = bigquery.Table(self.table_ref, schema=schema)
            table = self.client.create_table(table)
            logger.info(f"Created table {self.table_ref}")

    def setup_infrastructure(self) -> None:
        """Create dataset and table if they don't exist."""
        self.create_dataset()
        self.create_table()

    def load_data(self, fhir_data: List[Dict[str, Any]], batch_size: int = 500) -> Dict[str, Any]:
        """
        Load FHIR data into BigQuery.

        Args:
            fhir_data: List of dictionaries containing FHIR resources
            batch_size: Number of rows to insert per batch

        Returns:
            Dictionary containing load statistics
        """
        if not fhir_data:
            logger.warning("No data to load")
            return {"rows_loaded": 0, "errors": []}

        # Prepare rows for insertion
        rows_to_insert = []
        # Get current timestamp in ISO format (BigQuery compatible)
        timestamp = datetime.utcnow().isoformat()

        for item in fhir_data:
            row = {
                "patient_id": item.get('patient_id'),
                "ingestion_timestamp": timestamp,
                "patient_resource": json.dumps(item.get('patient')),
                "encounter_resource": json.dumps(item.get('encounter')),
                "condition_resource": json.dumps(item.get('condition')),
                "source_data": json.dumps(item.get('source_data')),
            }
            rows_to_insert.append(row)

        # Insert data in batches
        errors = []
        total_loaded = 0

        for i in range(0, len(rows_to_insert), batch_size):
            batch = rows_to_insert[i:i + batch_size]

            try:
                error_list = self.client.insert_rows_json(self.table_ref, batch)

                if error_list:
                    logger.error(f"Errors inserting batch {i // batch_size + 1}: {error_list}")
                    errors.extend(error_list)
                else:
                    total_loaded += len(batch)
                    logger.info(f"Successfully inserted batch {i // batch_size + 1} ({len(batch)} rows)")

            except Exception as e:
                logger.error(f"Exception inserting batch {i // batch_size + 1}: {e}")
                errors.append({"error": str(e), "batch": i // batch_size + 1})

        logger.info(f"Total rows loaded: {total_loaded} of {len(rows_to_insert)}")

        return {
            "rows_loaded": total_loaded,
            "total_rows": len(rows_to_insert),
            "errors": errors
        }

    def query_patient_data(self, patient_id: str = None) -> List[Dict[str, Any]]:
        """
        Query patient data from BigQuery.

        Args:
            patient_id: Optional patient ID to filter by

        Returns:
            List of query results
        """
        if patient_id:
            query = f"""
                SELECT *
                FROM `{self.table_ref}`
                WHERE patient_id = @patient_id
                ORDER BY ingestion_timestamp DESC
            """
            job_config = bigquery.QueryJobConfig(
                query_parameters=[
                    bigquery.ScalarQueryParameter("patient_id", "STRING", patient_id)
                ]
            )
        else:
            query = f"""
                SELECT *
                FROM `{self.table_ref}`
                ORDER BY ingestion_timestamp DESC
                LIMIT 100
            """
            job_config = None

        try:
            query_job = self.client.query(query, job_config=job_config)
            results = query_job.result()

            return [dict(row) for row in results]

        except Exception as e:
            logger.error(f"Error querying data: {e}")
            raise


def main():
    """Example usage of the BigQueryLoader class."""
    import os

    project_id = os.getenv('GCP_PROJECT_ID')
    dataset_id = os.getenv('GCP_DATASET_ID', 'healthcare_data')
    table_id = os.getenv('GCP_TABLE_ID', 'patient_fhir_records')

    if not project_id:
        logger.error("GCP_PROJECT_ID environment variable not set")
        return

    loader = BigQueryLoader(project_id, dataset_id, table_id)

    # Setup infrastructure
    loader.setup_infrastructure()
    logger.info("BigQuery infrastructure setup complete")

    # Example: Query data
    results = loader.query_patient_data()
    logger.info(f"Found {len(results)} records")


if __name__ == "__main__":
    main()
