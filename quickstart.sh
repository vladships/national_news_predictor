#!/bin/bash

echo "=================================="
echo "National News Trend Predictor"
echo "Quick Start Setup"
echo "=================================="
echo ""

# Check Python version
echo "Checking Python version..."
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "Python version: $python_version"

# Check if PostgreSQL is installed
echo ""
echo "Checking PostgreSQL..."
if command -v psql &> /dev/null; then
    echo "✓ PostgreSQL found"
else
    echo "✗ PostgreSQL not found. Please install PostgreSQL 12+"
    exit 1
fi

# Create virtual environment
echo ""
echo "Creating virtual environment..."
python3 -m venv venv
source venv/bin/activate

# Install dependencies
echo ""
echo "Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# Download spaCy model
echo ""
echo "Downloading spaCy language model..."
python -m spacy download en_core_web_sm

# Create .env file if it doesn't exist
if [ ! -f .env ]; then
    echo ""
    echo "Creating .env file..."
    cp .env.example .env
    echo "⚠ Please edit .env with your API credentials"
fi

# Create database
echo ""
echo "Setting up database..."
read -p "PostgreSQL username (default: postgres): " pg_user
pg_user=${pg_user:-postgres}

read -p "Database name (default: news_predictor): " db_name
db_name=${db_name:-news_predictor}

# Check if database exists
if psql -U "$pg_user" -lqt | cut -d \| -f 1 | grep -qw "$db_name"; then
    echo "Database $db_name already exists"
else
    createdb -U "$pg_user" "$db_name"
    echo "✓ Database created: $db_name"
fi

# Initialize database tables
echo ""
echo "Initializing database tables..."
python -c "from src.database import init_db; init_db()"
echo "✓ Database initialized"

# Create data directories
echo ""
echo "Creating data directories..."
mkdir -p data/exports
echo "✓ Directories created"

echo ""
echo "=================================="
echo "Setup Complete!"
echo "=================================="
echo ""
echo "Next steps:"
echo "1. Edit .env with your API credentials (Reddit, Twitter)"
echo "2. Run the system:"
echo "   - Full pipeline: python -m src.scheduler pipeline"
echo "   - Start scheduler: python -m src.scheduler schedule"
echo "   - Dashboard: python -m src.dashboard.app"
echo ""
echo "Or use Docker:"
echo "   docker-compose up"
echo ""
echo "For more information, see README.md"
echo ""
