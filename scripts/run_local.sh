#!/bin/bash
# Local development startup script for AirFlow

set -e

echo "========================================="
echo "AirFlow Local Development Setup"
echo "========================================="

# Check if Python 3.11+ is available
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 not found. Please install Python 3.11 or higher."
    exit 1
fi

PYTHON_VERSION=$(python3 --version | cut -d' ' -f2 | cut -d'.' -f1,2)
echo "Found Python $PYTHON_VERSION"

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
else
    echo "Virtual environment already exists."
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

# Copy .env.example to .env if it doesn't exist
if [ ! -f ".env" ]; then
    echo "Creating .env file from .env.example..."
    cp .env.example .env
    echo "Please edit .env if you want to use real API credentials."
fi

# Create necessary directories
echo "Creating data and models directories..."
mkdir -p backend/data backend/models

echo ""
echo "========================================="
echo "Setup complete!"
echo "========================================="
echo ""
echo "To start the server:"
echo "  python backend/app.py"
echo ""
echo "Or run with this script:"
echo "  $0 --run"
echo ""
echo "Then open http://localhost:5000 in your browser"
echo "========================================="

# If --run flag is provided, start the server
if [ "$1" == "--run" ]; then
    echo ""
    echo "Starting AirFlow server..."
    python backend/app.py
fi
