#!/bin/bash

# Retify Frontend Setup Script

echo "🚀 Setting up Retify Frontend..."

# Check Node version
node_version=$(node --version 2>&1)
echo "Node version: $node_version"

# Install dependencies
echo "📥 Installing dependencies..."
npm install

echo "✅ Setup complete!"
echo ""
echo "Next steps:"
echo "1. Make sure backend is running on http://localhost:8000"
echo "2. Run development server: npm run dev"
echo "3. Open http://localhost:3000 in your browser"

