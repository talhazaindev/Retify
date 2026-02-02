# Retify Quick Start Guide

## 🚀 Get Started in 5 Minutes

### Step 1: Backend Setup

```bash
cd backend
./setup.sh
# Or manually:
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Step 2: Configure Environment

Edit `backend/.env` and add your Groq API key:
```env
GROQ_API_KEY=your_key_here
```

### Step 3: Initialize Database

```bash
cd backend
source venv/bin/activate
python3 -c "from app.database.connection import init_db; init_db()"
```

### Step 4: Start Backend

```bash
python run.py
```

Backend will run on `http://localhost:8000`

### Step 5: Frontend Setup

```bash
cd frontend
./setup.sh
# Or manually:
npm install
```

### Step 6: Start Frontend

```bash
npm run dev
```

Frontend will run on `http://localhost:3000`

## 📝 Test the System

1. **Open the app**: `http://localhost:3000`
2. **Upload a file**: Go to Upload tab, select a CSV/Excel/PDF file
3. **Monitor progress**: Check Jobs tab to see processing status
4. **Review schema**: Go to Schema Review tab (after job completes)
5. **Ask questions**: Use Insights tab to ask natural language questions

## 🧪 Test with Sample Data

The `dataset/` folder contains sample files:
- CSV files in `dataset/csv/`
- Excel files in `dataset/excel/`
- PDF files in `dataset/pdf/`
- JSON files in `dataset/json/`
- Images in `dataset/images/`

Try uploading `dataset/csv/pos_sales_messy_1.csv` to see the system in action!

## 🔍 Verify Installation

### Backend Health Check
```bash
curl http://localhost:8000/health
```

### API Documentation
Visit `http://localhost:8000/docs` for interactive API documentation.

## ⚠️ Troubleshooting

### Backend Issues

**Import errors:**
- Make sure virtual environment is activated
- Run `pip install -r requirements.txt` again

**Database errors:**
- Ensure `data/` directory exists
- Run database initialization: `python3 -c "from app.database.connection import init_db; init_db()"`

**Groq API errors:**
- Verify `GROQ_API_KEY` is set in `.env`
- Check API key is valid

### Frontend Issues

**Module not found:**
- Run `npm install` again
- Delete `node_modules` and reinstall

**API connection errors:**
- Verify backend is running on port 8000
- Check CORS settings in backend config

## 📚 Next Steps

1. Read the [README.md](README.md) for detailed documentation
2. Check [ARCHITECTURE.md](ARCHITECTURE.md) for system design
3. Explore the codebase to understand the implementation
4. Customize for your specific use case

## 🎯 Example Workflow

1. **Upload**: Upload `pos_sales_messy_1.csv`
2. **Process**: System automatically:
   - Ingests the CSV
   - Detects schema using LLM
   - Standardizes fields
   - Matches entities
   - Profiles data
   - Stores in warehouse
3. **Query**: Ask "What are the top products by sales?"
4. **Insight**: Get SQL query, results, and narration

Enjoy using Retify! 🎉

