# Retify - Retail Data Unification Platform

A full-stack retail data ingestion, cleaning, LLM interpretation, standardization, entity matching, warehouse, and NLP insights system with advanced multi-dataset relationship detection and unified processing pipeline.

## 🎯 Overview

Retify is a production-ready platform that accepts ANY retail data format (CSV/Excel/PDF/Image/JSON/SQL/API/ERP), extracts and cleans it, reconstructs schema using LLM, performs entity matching, ensures data quality, detects relationships across multiple datasets, creates unified datasets, and allows natural-language retail insights with SQL generation. The platform includes GDPR/HIPAA compliance mode for sensitive data processing.

## ✨ Features

### 1. Multi-Format Ingestion
- **CSV/Excel**: Automatic encoding detection, multi-sheet support
- **PDF**: Table extraction with Tabula, text extraction with PyMuPDF
- **Images**: OCR with EasyOCR for receipts and scanned documents
- **JSON**: Nested structure flattening
- **SQL**: Dump file parsing
- **Text/ERP Logs**: Structured log parsing

### 2. AI-Powered Schema Detection
- LLM-based field meaning detection using Groq (optional, compliance mode available)
- Local schema detection fallback (GDPR/HIPAA compliant)
- Automatic datatype inference
- Unit parsing (currency, weight, volume)
- Confidence scoring
- Caching for repeated structures
- Semantic domain detection across multiple datasets

### 3. Data Standardization
- Canonical field mapping (sku, product_name, brand, size, quantity, price, etc.)
- Data type conversion
- Currency normalization
- Size/weight parsing
- Text cleaning

### 4. Entity Matching
- FAISS-based similarity matching
- Golden record creation for:
  - Products
  - SKUs
  - Customers
  - Stores
  - Vendors
  - Categories

### 5. Comprehensive Data Quality Diagnosis
- **Multi-Category Issue Detection**:
  - Schema Issues (missing fields, type mismatches)
  - Compliance Issues (GDPR/HIPAA violations)
  - Profiling Issues (statistical anomalies)
  - Normalization Issues (format inconsistencies)
  - Domain Issues (semantic domain detection)
  - Entity Resolution Issues (duplicate entities)
  - Pattern Issues (format violations)
  - Constraint Issues (referential integrity)
  - SPC Issues (statistical process control)
- **GDPR/HIPAA Compliance Mode**: Local-only detection (no LLM) for sensitive data
- **Statistical Profiling**: Nulls, outliers, distributions
- **Quality Scoring**: Multi-dimensional quality assessment

### 6. Cross-Dataset Relationship Detection
- **Semantic Relationship Discovery**: Uses embedding models to identify semantically similar fields across datasets
- **Relationship Types**:
  - **Equivalence**: Fields representing the same concept (e.g., `invoice_id`, `receipt_id`, `purchase_id`)
  - **Foreign Key**: Referential relationships between datasets
- **Multi-Dimensional Similarity**: Combines semantic name, value semantic, data overlap, statistical compatibility, and pattern matching
- **Embedding-Based Matching**: SentenceTransformer models for field similarity
- **Compliance-Safe**: No LLM used, all processing local

### 7. Unsupervised Evaluation System
- **Schema Evaluation**: Confidence distribution, canonical coherence, schema coverage, domain alignment
- **Domain Evaluation**: Embedding coherence, silhouette score, domain coverage, Davies-Bouldin index
- **Relationship Evaluation**: Confidence distribution, relationship coverage, alignment quality
- **Entity Resolution Evaluation**: Entity coherence, resolution consistency, entity coverage, cross-file alignment
- **Composite Evaluation**: Unified assessment combining all evaluation types with stability scores
- **Automatic Integration**: Evaluations run automatically during processing pipeline
- **API Access**: Manual evaluation triggers via dedicated endpoints
- **Frontend Visualization**: Real-time evaluation metrics display

### 8. Ultimate Processing Pipeline (5-Phase System)
- **Phase 1: Relationship-Driven Deterministic Fixes**
  - Cross-file value propagation (FK-based missing value filling)
  - Format harmonization (date, phone, currency standardization)
  - Constraint validation (referential integrity, uniqueness)
  
- **Phase 2: Statistical & Embedding-Based Fixes**
  - Contextual statistical imputation (relationship-based aggregated filling)
  - Embedding-based taxonomy correction (semantic similarity matching)
  - Embedding-based entity deduplication (cross-file entity clustering)
  
- **Phase 3: ML-Enhanced Cleaning**
  - Anomaly detection (Isolation Forest, frequency-based, contextual)
  - Pattern learning & application (automatic format pattern extraction)
  - Intelligent transformation engine (type corrections, semantic normalizations)
  
- **Phase 4: Unified Dataset Creation**
  - Schema merger (common fields + unique fields)
  - Data merger (relationship-driven joins)
  - Conflict resolver (duplicate removal, column conflicts)
  - Multi-format export (CSV, Excel, JSON, Parquet)
  
- **Phase 5: Validation & Quality Reporting**
  - 6-dimensional quality validation (Completeness, Consistency, Validity, Uniqueness, Accuracy, Overall)
  - Before/after metrics comparison
  - Multi-format report generation (Summary TXT, Detailed TXT, JSON)
  - Visualization data preparation (Radar, Bar, Pie, Gauge charts)

### 9. Unified Warehouse
- DuckDB storage (MVP)
- PostgreSQL support (optional)
- Standardized tables
- Golden master tables
- Versioning

### 9. NLP Insights
- Natural language question answering
- Automatic SQL generation
- Query execution
- Insight narration
- Visualization suggestions

## 🏗️ Architecture

```
Retify/
├── backend/                 # FastAPI backend
│   ├── app/
│   │   ├── api/            # API routes
│   │   ├── core/           # Config, logging, exceptions
│   │   ├── database/       # Database connections
│   │   ├── models/         # Data models
│   │   └── services/       # Business logic
│   │       ├── ingestion/  # File handlers
│   │       ├── llm/        # Groq client, embeddings
│   │       ├── standardization/  # Data mapping
│   │       ├── entity_matching/ # FAISS matching
│   │       ├── data_quality/    # Profiling & diagnosis
│   │       ├── relationships/   # Cross-dataset relationship detection
│   │       ├── semantic/        # Domain detection & master schema
│   │       ├── evaluation/      # Unsupervised evaluation system
│   │       ├── warehouse/       # DuckDB storage
│   │       ├── processing/      # Main pipeline
│   │       │   ├── phase_1_relationship_driven/  # Deterministic fixes
│   │       │   ├── phase_2_statistical/          # Statistical & embedding fixes
│   │       │   ├── phase_3_ml_enhanced/          # ML-enhanced cleaning
│   │       │   ├── phase_4_unified_dataset/       # Dataset unification
│   │       │   └── phase_5_validation_reporting/ # Validation & reports
│   │       └── insights/        # NLP insights
│   ├── requirements.txt
│   └── run.py
├── frontend/               # React frontend
│   ├── src/
│   │   ├── components/    # React components
│   │   │   ├── DiagnosisResults.jsx
│   │   │   ├── RelationshipDetector.jsx
│   │   │   ├── ProcessingConfigPage.jsx
│   │   │   ├── QualityDashboard.jsx
│   │   │   └── ...
│   │   ├── pages/         # Page components
│   │   │   └── PipelinePage.jsx  # Main pipeline orchestration
│   │   └── App.jsx
│   └── package.json
├── data/
│   ├── uploads/           # Uploaded files
│   ├── exports/           # Unified dataset exports
│   ├── reports/           # Quality reports
│   ├── models/            # Cached embedding models
│   └── warehouse.db       # DuckDB warehouse
└── dataset/               # Sample data files
```

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- Groq API key
- (Optional) Redis for Celery

### Backend Setup

1. **Navigate to backend directory:**
```bash
cd backend
```

2. **Create virtual environment:**
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install dependencies:**
```bash
pip install -r requirements.txt
```

4. **Set up environment variables:**
```bash
cp .env.example .env
# Edit .env and add your GROQ_API_KEY
```

5. **Initialize database:**
```bash
python -c "from app.database.connection import init_db; init_db()"
```

6. **Run the server:**
```bash
python run.py
```

The API will be available at `http://localhost:8000`

**Note:** On first run, the embedding model (`sentence-transformers/all-mpnet-base-v2`) will be automatically downloaded and cached in `data/models/`. This may take a few minutes depending on your internet connection.

### Frontend Setup

1. **Navigate to frontend directory:**
```bash
cd frontend
```

2. **Install dependencies:**
```bash
npm install
```

3. **Run development server:**
```bash
npm run dev
```

The frontend will be available at `http://localhost:3000`

## 📖 API Documentation

Once the backend is running, visit:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

### Key Endpoints

**Job Management:**
- `POST /api/jobs/upload` - Upload a file for processing
- `GET /api/jobs` - List all jobs
- `GET /api/jobs/{job_id}` - Get job status

**Diagnosis & Relationships:**
- `POST /api/jobs/diagnose` - Diagnose data quality issues (GDPR/HIPAA compliant)
- `POST /api/jobs/{job_id}/relationships` - Detect relationships between datasets
- `GET /api/jobs/{job_id}/relationships` - Get detected relationships

**Processing Pipeline:**
- `POST /api/jobs/process_ultimate` - Execute full 5-phase ultimate processing
- `POST /api/jobs/process_with_categories` - Process with selected issue categories
- `POST /api/jobs/process_phase2` - Execute Phase 2 only
- `POST /api/jobs/process_phase3` - Execute Phase 3 only
- `POST /api/jobs/process_phase4` - Execute Phase 4 only
- `POST /api/jobs/process_phase5` - Execute Phase 5 only

**Downloads:**
- `GET /api/downloads/{filename}` - Download unified dataset files or quality reports
- `GET /api/download/{job_id}` - Download processed data from warehouse

**Insights & Schema:**
- `POST /api/insights` - Generate NLP insight
- `GET /api/schema/{job_id}` - Get schema detection

**Semantic Domain:**
- `POST /api/semantic/discover-domains` - Discover semantic domains across datasets
- `GET /api/semantic/master-schema` - Get unified master schema

**Evaluation:**
- `POST /api/evaluation/schema/{job_id}` - Evaluate schema matching
- `POST /api/evaluation/domain` - Evaluate domain discovery
- `POST /api/evaluation/relationship` - Evaluate relationship detection
- `POST /api/evaluation/entity-resolution` - Evaluate entity resolution
- `POST /api/evaluation/composite` - Get composite evaluation

## 🧪 Testing

Run tests:
```bash
cd backend
pytest
```

For evaluation system testing, see `EVALUATION_TESTING_GUIDE.md`

## 📚 Additional Documentation

### Stage Guides
- **DIAGNOSIS_Guide.md**: Detailed explanation of diagnosis stage - issue extraction, approaches, and evaluation metrics
- **RELATIONSHIP_Guide.md**: Detailed explanation of relationship detection - extraction methods, approaches, and evaluation metrics
- **PROCESSING_Guide.md**: Detailed explanation of processing stage - issue resolution strategies for each issue type and evaluation metrics
- **RESULTS_Guide.md**: Detailed explanation of results stage - metric definitions (score, stability, completeness, consistency, validity, uniqueness, accuracy) and evaluation methodology

### Evaluation Documentation
- **EVALUATION_SYSTEM_DOCUMENTATION.md**: Comprehensive evaluation metrics documentation
- **EVALUATION_TESTING_GUIDE.md**: Testing procedures for evaluation system
- **EVALUATION_IMPLEMENTATION_SUMMARY.md**: Complete implementation details

## 📝 Environment Variables

```env
# Groq API Configuration
GROQ_API_KEY=your_groq_api_key_here

# Database Configuration
DATABASE_URL=duckdb:///./data/warehouse.db

# Redis Configuration (for Celery)
REDIS_URL=redis://localhost:6379/0

# Application Configuration
APP_NAME=Retify
DEBUG=false
LOG_LEVEL=INFO

# File Upload Configuration
MAX_UPLOAD_SIZE=104857600  # 100MB
UPLOAD_DIR=./data/uploads

# Output Directories
EXPORT_DIR=./data/exports      # Unified dataset exports
REPORT_DIR=./data/reports      # Quality reports

# Model Configuration
EMBEDDING_MODEL=sentence-transformers/all-mpnet-base-v2
MODEL_CACHE_DIR=./data/models
FAISS_INDEX_PATH=./data/faiss_indexes

# Compliance Mode (default: true for GDPR/HIPAA compliance)
COMPLIANCE_MODE=true  # Set to false to enable LLM in diagnosis stage
```

## 🔧 Development

### Code Structure

- **Modular Services**: Each service is self-contained
- **Clean Architecture**: Separation of concerns
- **Type Hints**: Full type annotation
- **Structured Logging**: JSON logs with context
- **Error Handling**: Custom exceptions with retry logic

### Adding New File Handlers

1. Create handler in `app/services/ingestion/`
2. Inherit from `BaseIngestionHandler`
3. Implement `can_handle()` and `ingest()` methods
4. Register in `IngestionManager`

### Adding New Entity Types

1. Update `FAISSMatcher` entity types
2. Add canonical field definitions in `StandardizationMapper`
3. Update warehouse schema

## 🔄 Processing Pipeline Workflow

The Retify platform follows a **10-stage pipeline** for comprehensive data processing:

1. **Upload Stage**: Upload one or more data files (CSV, Excel, JSON, PDF, Images, SQL, etc.) via drag-and-drop interface. Files are automatically parsed and stored. **Domain Discovery** is automatically triggered after upload to discover semantic domains across datasets and create a unified master schema.

2. **Diagnosis Stage**: Automatic detection of data quality issues across 9 categories using specialized detectors (SchemaMatcher, ComplianceChecker, DataProfiler, PatternDetector, EntityResolver, TaxonomyValidator, AdvancedPatternDetector, ConstraintDiscovery, SPCAnalyzer). Issues are aggregated using ensemble methods to eliminate duplicates. **Schema Evaluation** runs automatically to assess schema matching quality. See `DIAGNOSIS_Guide.md` for detailed methodology.

3. **Relationships Stage**: Semantic relationship detection between fields across datasets using multi-dimensional similarity analysis (semantic embeddings, fuzzy matching, statistical compatibility, data overlap, pattern matching). Detects equivalence and foreign key relationships. **Relationship Evaluation** runs automatically. See `RELATIONSHIP_Guide.md` for detailed methodology.

4. **Preview Fields Stage**: Review unified schema and field transformations before processing. Shows field mappings (source → canonical), data type transformations, sample values before/after, and relationships for each field. Generates JSON schema preview of the unified dataset structure.

5. **Configure Stage**: Select which issue categories to resolve and choose processing mode (Phase 1 only, Phase 1+2, Full, or Ultimate 5-phase). Categories include: missing_values, format_issues, constraint_issues, taxonomy_issues, duplicate_entities, anomaly_detection, pattern_issues, transformation_issues.

6. **Processing Stage**: Execute 5-phase ultimate processing pipeline with real-time progress tracking. See `PROCESSING_Guide.md` for detailed fix strategies. **Entity Resolution Evaluation** runs automatically during Phase 2.

7. **Results Stage**: View quality assessment with 5-dimensional quality scores (Completeness, Consistency, Validity, Uniqueness, Accuracy), before/after metrics comparison, improvements achieved, and evaluation results. See `RESULTS_Guide.md` for metric explanations.

8. **Quality Results Stage**: Comprehensive quality dashboard with overall quality grade (A+, A, B+, etc.), dimension scores visualization, composite evaluation combining all evaluation types, stability scores, and downloadable reports.

9. **Download Stage**: Download cleaned unified datasets (CSV, Excel, JSON formats) and quality reports (Summary TXT, Detailed TXT, JSON formats with visualization data).

### Processing Phases Explained

**Phase 1 - Relationship-Driven Deterministic Fixes:**
- Cross-file value propagation using foreign key relationships
- Format harmonization (dates, phones, currencies)
- Constraint validation and repair

**Phase 2 - Statistical & Embedding-Based Fixes:**
- Contextual statistical imputation
- Embedding-based taxonomy correction
- Cross-file entity deduplication

**Phase 3 - ML-Enhanced Cleaning:**
- Isolation Forest anomaly detection
- Automatic pattern learning and enforcement
- Intelligent type corrections and semantic normalizations

**Phase 4 - Unified Dataset Creation:**
- Schema merger (common + unique fields)
- Relationship-driven data merging
- Conflict resolution and duplicate removal
- Multi-format export (CSV, Excel, JSON)

**Phase 5 - Validation & Reporting:**
- 6-dimensional quality validation
- Before/after metrics comparison
- Multi-format report generation
- Visualization data preparation
- Composite evaluation (combines all evaluation types)

## 📊 Data Flow & Pipeline Stages

### Complete Pipeline Flow

1. **Upload** → Multiple files uploaded via API or drag-and-drop interface
   - Files parsed by appropriate handlers (CSV, Excel, JSON, PDF, Images, SQL, Text, API, ERP)
   - Automatic encoding detection for text files
   - Multi-sheet support for Excel files
   - OCR processing for image files (receipts, scanned documents)
   - **Domain Discovery**: Automatically triggered after upload to discover semantic domains across datasets and create unified master schema with domain mappings

2. **Ingestion** → Files parsed by appropriate handlers:
   - CSV: Automatic delimiter and encoding detection
   - Excel: Multi-sheet extraction with header detection
   - JSON: Nested structure flattening
   - PDF: Table extraction (Tabula) and text extraction (PyMuPDF)
   - Images: OCR with EasyOCR for receipts and scanned documents
   - SQL: Dump file parsing
   - Text/ERP Logs: Structured log parsing

3. **Diagnosis** → Comprehensive data quality issue detection:
   - **9 Issue Categories**: Schema Issues, Compliance Issues, Profiling Issues, Normalization Issues, Domain Issues, Entity Resolution Issues, Pattern Issues, Constraint Issues, SPC Issues
   - **Specialized Detectors**: Each category uses dedicated detectors (SchemaMatcher, ComplianceChecker, DataProfiler, PatternDetector, EntityResolver, TaxonomyValidator, AdvancedPatternDetector, ConstraintDiscovery, SPCAnalyzer)
   - **Ensemble Aggregation**: Issues are deduplicated and consolidated using semantic similarity (message keywords, example overlap)
   - **GDPR/HIPAA Compliance Mode**: Local-only detection (no LLM) for sensitive data
   - **Schema Evaluation**: Automatic evaluation of schema matching quality (confidence distribution, canonical coherence, schema coverage, domain alignment)
   - See `DIAGNOSIS_Guide.md` for detailed methodology

4. **Domain Discovery** (Automatic, integrated into upload flow):
   - Semantic domain discovery across multiple files using embedding-based clustering
   - Automatic domain grouping of semantically similar fields
   - Master schema creation with domain mappings
   - **Domain Evaluation**: Automatic evaluation using embedding coherence, silhouette score, domain coverage, Davies-Bouldin index

5. **Relationship Detection** → Cross-dataset semantic relationship discovery:
   - **Three-Phase Pipeline**: Field profiling → Embedding generation → Comprehensive similarity calculation
   - **Multi-Dimensional Similarity**: Combines semantic name (30%), value semantic (25%), data overlap (20%), statistical compatibility (15%), pattern matching (10%)
   - **Relationship Types**: Equivalence (same concept fields) and Foreign Key (referential relationships)
   - **Embedding-Based Matching**: SentenceTransformer models (`all-mpnet-base-v2`) for field similarity
   - **Compliance-Safe**: No LLM used, all processing local
   - **Relationship Evaluation**: Automatic evaluation (confidence distribution, relationship coverage, alignment quality)
   - See `RELATIONSHIP_Guide.md` for detailed methodology

6. **Preview Fields** → Review unified schema and field transformations:
   - Field mappings (source field → canonical field)
   - Data type transformations (before → after)
   - Sample values preview (before → after)
   - Relationship information for each field
   - JSON schema generation for unified dataset structure
   - Transformation confidence scores

7. **Configure Processing** → Select issue categories to resolve:
   - Choose from: missing_values, format_issues, constraint_issues, taxonomy_issues, duplicate_entities, anomaly_detection, pattern_issues, transformation_issues
   - Select processing mode: Phase 1 only, Phase 1+2, Full (1+2+3), Complete (1+2+3+4), or Ultimate (all 5 phases)
   - Preview estimated fixes and processing time

8. **Ultimate Processing** → 5-phase automated cleaning:
   - **Phase 1**: Relationship-driven deterministic fixes (cross-file value propagation, format harmonization, constraint validation)
   - **Phase 2**: Statistical & embedding-based fixes (contextual imputation, taxonomy correction, entity deduplication) - includes **Entity Resolution Evaluation**
   - **Phase 3**: ML-enhanced cleaning (Isolation Forest anomaly detection, pattern learning, intelligent transformations)
   - **Phase 4**: Unified dataset creation (schema merger, relationship-driven data merging, conflict resolution, multi-format export)
   - **Phase 5**: Validation & quality reporting (6-dimensional quality validation, before/after metrics, composite evaluation)
   - See `PROCESSING_Guide.md` for detailed fix strategies

9. **Results** → Quality assessment dashboard:
   - Overall quality score and grade (A+, A, B+, B, C+, C, D)
   - 5-dimensional quality scores (Completeness, Consistency, Validity, Uniqueness, Accuracy)
   - Before/after metrics comparison
   - Improvements achieved statistics
   - See `RESULTS_Guide.md` for metric explanations

10. **Quality Results** → Comprehensive evaluation dashboard:
    - Composite evaluation combining all evaluation types (schema, domain, relationship, entity resolution)
    - Stability scores (coefficient of variation across datasets)
    - Component-level evaluation scores and grades
    - Visualization data for charts (Radar, Bar, Pie, Gauge)

11. **Download** → Download cleaned unified datasets and quality reports:
    - Unified dataset files (CSV, Excel, JSON formats)
    - Quality reports (Summary TXT, Detailed TXT, JSON with visualization data)

12. **Warehouse** → Processed data stored in DuckDB for analytics and insights

13. **Insights** → NLP queries generate SQL and insights using Groq LLM (optional)

## 📦 Output Files

After processing, the platform generates the following outputs:

### Unified Dataset Files (in `data/exports/`)
- **CSV Format**: `unified_dataset_jobs_{job_ids}_{timestamp}.csv`
- **Excel Format**: `unified_dataset_jobs_{job_ids}_{timestamp}.xlsx`
- **JSON Format**: `unified_dataset_jobs_{job_ids}_{timestamp}.json`

### Quality Reports (in `data/reports/`)
- **Summary Report**: `quality_summary_jobs_{job_ids}_{timestamp}.txt`
  - Overall quality assessment
  - Quality dimensions scores
  - Before/after comparison
  - Improvements achieved
  
- **Detailed Report**: `quality_detailed_jobs_{job_ids}_{timestamp}.txt`
  - Comprehensive quality analysis
  - Processing statistics by phase
  - Field-level quality metrics
  
- **JSON Report**: `quality_report_jobs_{job_ids}_{timestamp}.json`
  - Machine-readable format
  - Complete metrics and validation results
  - Visualization data

All files are accessible via the `/api/downloads/{filename}` endpoint.

## 🎨 Frontend Features

- **Landing Page**: Branded introduction
- **Upload Interface**: Drag-and-drop multi-file upload
- **Diagnosis Results**: Comprehensive issue detection display with categorized results
- **Relationship Detection**: Visual display of detected relationships between datasets
- **Preview Fields**: Review unified schema and field mappings
- **Processing Configuration**: Select issue categories to resolve
- **Ultimate Processing UI**: Real-time progress tracking for 5-phase processing
- **Quality Dashboard**: 
  - Overall quality assessment with grading (A+, A, B+, etc.)
  - Quality dimensions visualization (Completeness, Consistency, Validity, Uniqueness, Accuracy)
  - Before/after metrics comparison
  - Improvements achieved statistics
  - Download interface for unified datasets and quality reports
- **Job Queue**: Real-time job status and progress
- **NLP Insights**: Natural language query interface

## 🔒 Security & Compliance

- **GDPR/HIPAA Compliance Mode**: 
  - Local-only data processing (no external LLM calls)
  - Compliance-safe diagnosis stage
  - Optional LLM usage only for fix suggestions (with user approval)
- Environment variables for secrets
- CORS configuration
- File size limits
- Input validation
- SQL injection prevention (parameterized queries)
- Secure file handling and storage

## 🧹 Fresh Start / Cleanup

To start fresh and remove all cached models, embeddings, FAISS indexes, and data:

```bash
cd backend
python delete_records.py --all --yes
```

This will remove:
- All job records and warehouse data
- All uploaded, processed, and output files
- All FAISS indexes (entity matching indexes)
- All model cache (embedding models will be re-downloaded on next use)
- Schema detection cache

**To remove only models and embeddings:**
```bash
python delete_records.py --models-only --yes
```

**Note:** After removing models, they will be automatically re-downloaded the next time you process data that requires embeddings.

## 📦 Production Deployment

1. Set `DEBUG=false`
2. Configure proper `SECRET_KEY`
3. Set up PostgreSQL (optional)
4. Configure Redis for Celery
5. Set up reverse proxy (nginx)
6. Enable HTTPS
7. Configure monitoring and logging

## 🤝 Contributing

1. Follow PEP 8 style guide
2. Write tests for new features
3. Update documentation
4. Use type hints
5. Follow clean architecture principles

## 📄 License

MIT License

## 🛠️ Technology Stack

### Backend Stack

**Web Framework:**
- **FastAPI 0.104.1**: Modern, fast web framework for building APIs with automatic OpenAPI documentation
- **Uvicorn**: ASGI server for running FastAPI applications
- **Pydantic 2.5.0**: Data validation using Python type annotations

**Database & ORM:**
- **SQLModel 0.0.14**: SQL database ORM built on SQLAlchemy with Pydantic integration
- **DuckDB**: In-process analytical database for warehouse storage (primary)
- **PostgreSQL** (optional): Production database support via psycopg2-binary
- **SQLite**: Job metadata and state storage

**Data Processing:**
- **Pandas 2.1.3**: Data manipulation and analysis
- **NumPy 1.26.2**: Numerical computing
- **SciPy 1.11.4**: Scientific computing and statistical functions
- **Openpyxl 3.1.2**: Excel file reading/writing
- **Xlrd 2.0.1**: Legacy Excel file support

**Machine Learning & AI:**
- **Scikit-learn ≥1.3.0**: ML algorithms (Isolation Forest for anomaly detection, clustering, statistical analysis)
- **FAISS-CPU**: Facebook AI Similarity Search for efficient similarity matching and entity resolution
- **SentenceTransformers ≥2.3.0**: Embedding models for semantic similarity (default: `all-mpnet-base-v2`, 768 dimensions)
- **HuggingFace Hub ≥0.20.0**: Model downloading and caching
- **PyTorch ≥2.0.0**: Deep learning framework for transformers

**LLM Integration:**
- **Groq 0.4.1**: LLM API for schema detection and SQL generation (optional, compliance mode available)
- **OpenAI 1.3.7**: Alternative LLM provider support

**PDF & OCR:**
- **PyMuPDF 1.23.8**: PDF text extraction
- **Tabula-py 2.9.0**: PDF table extraction
- **EasyOCR 1.7.0**: OCR for image files (receipts, scanned documents)
- **Pytesseract 0.3.10**: Alternative OCR engine
- **Pillow 10.1.0**: Image processing

**Utilities:**
- **RapidFuzz ≥3.0.0**: Fast string matching and fuzzy search
- **Tenacity 8.2.3**: Retry logic for API calls
- **Structlog 23.2.0**: Structured logging with JSON output
- **Python-dotenv 1.0.0**: Environment variable management
- **Aiofiles 23.2.1**: Async file operations
- **Httpx 0.25.2**: HTTP client for API calls

**Task Queue (Optional):**
- **Celery 5.3.4**: Distributed task queue for background processing
- **Redis 5.0.1**: Message broker for Celery

### Frontend Stack

**Core Framework:**
- **React 18.2.0**: UI library for building interactive interfaces
- **React Router DOM 6.20.0**: Client-side routing and navigation
- **Vite 5.0.8**: Fast build tool and development server

**UI & Styling:**
- **Tailwind CSS 3.3.6**: Utility-first CSS framework for styling
- **PostCSS 8.4.32**: CSS processing
- **Autoprefixer 10.4.16**: Automatic vendor prefixing

**Data Visualization:**
- **Recharts 2.10.3**: Composable charting library built on D3.js
  - Radar charts for quality dimensions
  - Bar charts for metrics comparison
  - Pie charts for distribution
  - Gauge charts for scores

**Icons & UI Components:**
- **Lucide React 0.294.0**: Modern icon library

**HTTP Client:**
- **Axios 1.6.2**: Promise-based HTTP client for API communication

**Development Tools:**
- **ESLint 8.55.0**: JavaScript/JSX linting
- **TypeScript Types**: Type definitions for React and React DOM

### Architecture Patterns

**Backend Patterns:**
- **Service Layer Pattern**: Business logic separated from API routes
- **Strategy Pattern**: Ingestion handlers (BaseIngestionHandler with multiple implementations)
- **Factory Pattern**: Ingestion manager selects appropriate handler
- **Coordinator Pattern**: Phase coordinators orchestrate processing
- **Repository Pattern**: Database access through SQLModel
- **Dependency Injection**: FastAPI's Depends for clean dependency management

**Frontend Patterns:**
- **Component-Based Architecture**: Reusable React components
- **State Management**: React hooks (useState, useEffect) with session storage persistence
- **Route-Based Navigation**: React Router for multi-stage pipeline navigation
- **Error Boundaries**: Error handling for component failures

**Data Processing Patterns:**
- **Pipeline Pattern**: Sequential processing phases with data flow
- **Ensemble Methods**: Multiple detectors combined for issue aggregation
- **Multi-Dimensional Similarity**: Weighted combination of multiple signals
- **Bootstrap Sampling**: Stability calculation using resampling

## 🙏 Acknowledgments

- **FastAPI** for the modern, fast web framework
- **Groq** for LLM API (optional, compliance mode available)
- **DuckDB** for in-process analytical database
- **FAISS** for efficient similarity search and entity resolution
- **SentenceTransformers** for embedding-based relationship detection and semantic analysis
- **React & Vite** for modern frontend development
- **Pandas & NumPy** for data manipulation and numerical computing
- **Scikit-learn** for ML algorithms (Isolation Forest, clustering, statistical analysis)
- **Recharts** for data visualization
- **Tailwind CSS** for utility-first styling
- **Openpyxl** for Excel file handling
- **EasyOCR & PyMuPDF** for OCR and PDF processing

