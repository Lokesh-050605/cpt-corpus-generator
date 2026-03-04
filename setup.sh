#!/bin/bash

# CPT Data Collector - Setup Script
# This script sets up the complete environment for the CPT data collection system

echo "================================================"
echo "CPT Data Collector - Setup Script"
echo "================================================"
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check Python version
echo "Checking Python version..."
python_version=$(python3 --version 2>&1 | awk '{print $2}')
required_version="3.8"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]; then 
    echo -e "${RED}Error: Python 3.8 or higher is required${NC}"
    echo "Current version: $python_version"
    exit 1
fi

echo -e "${GREEN}✓ Python version OK: $python_version${NC}"
echo ""

# Create virtual environment
echo "Creating virtual environment..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo -e "${GREEN}✓ Virtual environment created${NC}"
else
    echo -e "${YELLOW}! Virtual environment already exists${NC}"
fi
echo ""

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate
echo -e "${GREEN}✓ Virtual environment activated${NC}"
echo ""

# Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip --quiet
echo -e "${GREEN}✓ Pip upgraded${NC}"
echo ""

# Install requirements
echo "Installing Python packages..."
echo "This may take a few minutes..."
pip install -r requirements.txt --quiet

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ All packages installed successfully${NC}"
else
    echo -e "${RED}✗ Error installing packages${NC}"
    exit 1
fi
echo ""

# Download NLTK data
echo "Downloading NLTK data..."
python3 << EOF
import nltk
import ssl

# Handle SSL certificate issues
try:
    _create_unverified_https_context = ssl._create_unverified_context
except AttributeError:
    pass
else:
    ssl._create_default_https_context = _create_unverified_https_context

# Download required NLTK data
nltk.download('punkt', quiet=True)
nltk.download('stopwords', quiet=True)
print("NLTK data downloaded successfully")
EOF

echo -e "${GREEN}✓ NLTK data downloaded${NC}"
echo ""

# Create .env file if it doesn't exist
if [ ! -f ".env" ]; then
    echo "Creating .env file..."
    cp .env.example .env
    echo -e "${YELLOW}! Please edit .env file and add your GOOGLE_API_KEY${NC}"
    echo ""
else
    echo -e "${YELLOW}! .env file already exists${NC}"
    echo ""
fi

# Create necessary directories
echo "Creating project directories..."
mkdir -p data/input
mkdir -p data/output
mkdir -p data/cache
mkdir -p logs
echo -e "${GREEN}✓ Directories created${NC}"
echo ""

# Setup complete
echo "================================================"
echo -e "${GREEN}Setup Complete!${NC}"
echo "================================================"
echo ""
echo "Next steps:"
echo "1. Edit .env file and add your GOOGLE_API_KEY"
echo "   Get it from: https://makersuite.google.com/app/apikey"
echo ""
echo "2. Place your documents in: data/input/"
echo "   Supported formats: PDF, DOCX, TXT, MD, HTML"
echo ""
echo "3. Run the system:"
echo "   source venv/bin/activate"
echo "   python3 main.py \"Your SLM requirements here\""
echo ""
echo "================================================"
