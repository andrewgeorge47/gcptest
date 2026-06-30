"""
Google Sheets Data Ingestion Module

This module handles reading data from Google Sheets using the Google Sheets API.
"""

import os
import logging
from typing import List, Dict, Any
import gspread
from google.oauth2.service_account import Credentials
import pandas as pd

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SheetsIngestion:
    """Handle data ingestion from Google Sheets."""

    SCOPES = [
        'https://www.googleapis.com/auth/spreadsheets.readonly',
        'https://www.googleapis.com/auth/drive.readonly'
    ]

    def __init__(self, credentials_path: str):
        """
        Initialize the Google Sheets client.

        Args:
            credentials_path: Path to the service account credentials JSON file
        """
        self.credentials_path = credentials_path
        self.client = None

    def authenticate(self) -> None:
        """Authenticate with Google Sheets API using service account credentials."""
        try:
            credentials = Credentials.from_service_account_file(
                self.credentials_path,
                scopes=self.SCOPES
            )
            self.client = gspread.authorize(credentials)
            logger.info("Successfully authenticated with Google Sheets API")
        except Exception as e:
            logger.error(f"Failed to authenticate with Google Sheets API: {e}")
            raise

    def read_sheet(self, spreadsheet_id: str, sheet_name: str) -> pd.DataFrame:
        """
        Read data from a specific Google Sheet.

        Args:
            spreadsheet_id: The ID of the Google Spreadsheet
            sheet_name: The name of the specific sheet/tab to read

        Returns:
            DataFrame containing the sheet data
        """
        if not self.client:
            self.authenticate()

        try:
            logger.info(f"Reading data from spreadsheet: {spreadsheet_id}, sheet: {sheet_name}")

            # Open the spreadsheet and get the specific worksheet
            spreadsheet = self.client.open_by_key(spreadsheet_id)
            worksheet = spreadsheet.worksheet(sheet_name)

            # Get all values from the worksheet
            data = worksheet.get_all_records()

            # Convert to pandas DataFrame
            df = pd.DataFrame(data)

            logger.info(f"Successfully read {len(df)} rows from Google Sheets")
            return df

        except Exception as e:
            logger.error(f"Failed to read data from Google Sheets: {e}")
            raise

    def read_sheet_to_dict(self, spreadsheet_id: str, sheet_name: str) -> List[Dict[str, Any]]:
        """
        Read data from Google Sheet and return as list of dictionaries.

        Args:
            spreadsheet_id: The ID of the Google Spreadsheet
            sheet_name: The name of the specific sheet/tab to read

        Returns:
            List of dictionaries, each representing a row
        """
        df = self.read_sheet(spreadsheet_id, sheet_name)
        return df.to_dict('records')


def main():
    """Example usage of the SheetsIngestion class."""
    # This is for testing purposes
    credentials_path = os.getenv('GOOGLE_SHEETS_CREDENTIALS', 'credentials.json')
    spreadsheet_id = os.getenv('GOOGLE_SHEETS_SPREADSHEET_ID')
    sheet_name = os.getenv('GOOGLE_SHEETS_SHEET_NAME', 'PatientData')

    if not spreadsheet_id:
        logger.error("GOOGLE_SHEETS_SPREADSHEET_ID environment variable not set")
        return

    ingestion = SheetsIngestion(credentials_path)
    data = ingestion.read_sheet(spreadsheet_id, sheet_name)

    print(f"Retrieved {len(data)} rows")
    print(data.head())


if __name__ == "__main__":
    main()
