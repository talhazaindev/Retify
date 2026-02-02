#!/bin/bash

# Retify Backend Setup Script

echo "🚀 Setting up Retify Backend..."

# Check Python version
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "Python version: $python_version"

# Create virtual environment
echo "📦 Creating virtual environment..."
python3 -m venv venv

# Activate virtual environment
echo "🔌 Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "⬆️  Upgrading pip..."
pip install --upgrade pip

# Install dependencies
echo "📥 Installing dependencies..."
pip install -r requirements.txt

# Create data directories
echo "📁 Creating data directories..."
mkdir -p data/uploads
mkdir -p data/processed
mkdir -p data/output
mkdir -p data/faiss_indexes

# Copy .env.example to .env if it doesn't exist
if [ ! -f .env ]; then
    echo "📝 Creating .env file..."
    cp .env.example .env
    echo "⚠️  Please edit .env and add your GROQ_API_KEY"
fi

# Initialize database
echo "🗄️  Initializing database..."
python3 -c "from app.database.connection import init_db; init_db()"

echo "✅ Setup complete!"
echo ""
echo "Next steps:"
echo "1. Edit .env and add your GROQ_API_KEY"
echo "2. Activate virtual environment: source venv/bin/activate"
echo "3. Run the server: python run.py"

