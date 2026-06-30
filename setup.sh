#!/bin/bash

# Healthcare Data Pipeline Setup Script
# This script helps set up the development environment

set -e

echo "=========================================="
echo "Healthcare Data Pipeline - Setup"
echo "=========================================="
echo ""

# Check Python version
echo "Checking Python version..."
python3 --version

# Create virtual environment
if [ ! -d "venv" ]; then
    echo ""
    echo "Creating virtual environment..."
    python3 -m venv venv
    echo "✓ Virtual environment created"
else
    echo "✓ Virtual environment already exists"
fi

# Activate virtual environment
echo ""
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo ""
echo "Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt
echo "✓ Dependencies installed"

# Create .env file if it doesn't exist
if [ ! -f ".env" ]; then
    echo ""
    echo "Creating .env file from template..."
    cp .env.example .env
    echo "✓ .env file created - please update with your values"
    echo ""
    echo "IMPORTANT: Edit .env file with your configuration:"
    echo "  - GCP_PROJECT_ID"
    echo "  - GOOGLE_SHEETS_SPREADSHEET_ID"
    echo "  - Path to service account credentials"
else
    echo "✓ .env file already exists"
fi

echo ""
echo "=========================================="
echo "Setup Complete!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Configure GCP service account (see README.md)"
echo "2. Update .env file with your configuration"
echo "3. Create and share a Google Sheet"
echo "4. Run: python pipeline.py --dry-run"
echo "5. Run: python pipeline.py"
echo ""
echo "To activate the virtual environment in the future:"
echo "  source venv/bin/activate"
echo ""
