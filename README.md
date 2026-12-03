# 🎓 PFE Analyser — Sovereign AI Evaluation Platform for Engineering Reports

**PFE Analyser** is a local-first, privacy-preserving web platform designed to help engineering students (e.g., ESPRIT PFE and internship reports) automatically evaluate their PDF reports against academic formatting guidelines and official grading rubrics before final submission.

Built with **Django (Jinja2)**, **PostgreSQL**, **ChromaDB**, **n8n**, and **Ollama (`mistral`)**, the entire evaluation pipeline runs locally with zero external cloud LLM API calls.

---

## ✨ Key Features

- **Role-Based Portals (`users`)**:
  - **Student**: Register/login by email, upload PDF reports (`PFE` or `Stage`), select report domain (`informatique`, `genie_industriel`, `mecanique`, `autre`), trigger asynchronous AI analysis, and track version-over-version score progression (`score_delta`).
  - **Professor**: Filter and monitor supervised/unsupervised student reports by scope, type, and domain, with global KPIs and detailed AI evaluations.
  - **Admin**: Manage users, create professor accounts (with automated temporary password emails), and administer the RAG vector knowledge base.
- **Automated PDF Extraction (`reports`)**:
  - Extracts page count and full text on upload using `pdfplumber`.
- **Asynchronous AI Orchestration (`analysis` + `n8n` + `Ollama`)**:
  - Smart report sampling (`prepare_report_sample`) extracts representative start, technical middle (keyword-targeted), and conclusion sections when reports exceed `12,000` characters.
  - Dispatches analysis jobs asynchronously via an **n8n** webhook (`:5678`) with frontend status polling every 4 seconds.
  - Runs local LLM inference via **Ollama** (`mistral` on `:11434/api/chat`).
- **Multi-Criteria Evaluation & Guardrails (`analysis`)**:
  - Scores 4 core dimensions out of `/20`: **Structure**, **Conception (UML/Design)**, **Content**, and **Writing** (plus spelling error count/details, detected & missing sections, key recommendations, and an automatic summary).
  - Applies deterministic post-processing rules in Django: score normalization (`0–20`), academic structure marker verification, fair score floors for valid academic reports, `<= 5.0` score caps for non-academic PDFs, and mathematical `global_score` averaging.
- **RAG Knowledge Base (`rag`)**:
  - Embeds official ESPRIT structure plans, formatting rules, and grading rubrics using `all-MiniLM-L6-v2` (`sentence-transformers`) into a persistent **ChromaDB** collection (`pfe_knowledge`).
  - Admin UI at `/rag/` to upload new PDFs or text rules and sync them into ChromaDB, plus a JSON retrieval endpoint (`GET /rag/api/query/`) used by n8n.
- **SHA-256 Chained Audit Trail (`AuditTrail`)**:
  - Appends a cryptographic SHA-256 hash block (`hash` + `previous_hash`) to PostgreSQL whenever an analysis completes (`ANALYSIS_COMPLETED`).

---

## 🏗️ System Architecture

```mermaid
flowchart TB
    subgraph Client["🌐 Client (Browser)"]
        UI["Student / Professor / Admin UI\n(Jinja2 + Bootstrap 5)"]
    end

    subgraph Django["🐍 Django Backend (:8000)"]
        Users["users app\nAuth & Dashboards"]
        Reports["reports app\nPDF Upload + pdfplumber"]
        Analysis["analysis app\nSampling, Guardrails & AuditTrail"]
        RAG["rag app\nRAGService (all-MiniLM-L6-v2)"]
    end

    subgraph Storage["💾 Local Persistence"]
        PG[("PostgreSQL\nUsers, Reports, AIAnalysis, AuditTrail, RAGDocument")]
        Chroma[("ChromaDB (chroma_db/)\npfe_knowledge vectors")]
        Media[("Media Storage\nUploaded PDFs")]
    end

    subgraph AI["🤖 Local AI & Orchestration"]
        N8N["n8n Workflow (:5678)\n/webhook/pfe-analysis"]
        Ollama["Ollama Server (:11434)\nModel: mistral"]
    end

    UI <-->|"HTTP / Polling (4s)"| Users & Reports & Analysis & RAG
    Users & Reports & Analysis & RAG <--> PG
    Reports --> Media
    RAG <--> Chroma

    Analysis -->|"1. POST sampled text + domain"| N8N
    N8N -->|"2. GET /rag/api/query/?q=...&n=3"| RAG
    N8N -->|"3. Prompt + RAG context"| Ollama
    Ollama -->|"4. Structured JSON"| N8N
    N8N -->|"5. POST /analysis/webhook/result/"| Analysis
```

### Evaluation Pipeline Flow

```mermaid
sequenceDiagram
    actor Student
    participant Django as Django (:8000)
    participant N8N as n8n (:5678)
    participant RAG as ChromaDB (/rag/api/query/)
    participant Ollama as Ollama - mistral (:11434)
    participant DB as PostgreSQL

    Student->>Django: Upload PDF (/reports/upload/)
    Django->>Django: Extract text & pages (pdfplumber)
    Student->>Django: Trigger analysis + domain (/analysis/trigger/<id>/)
    Django->>N8N: POST {report_id, title, text, field_of_study, previous_analysis, callback_url}
    N8N->>RAG: GET /rag/api/query/?q=...&n=3
    RAG-->>N8N: Top-k reference guidelines
    N8N->>Ollama: Generate structured JSON evaluation
    Ollama-->>N8N: Scores, feedback, sections, spelling, summary
    N8N->>Django: POST /analysis/webhook/result/
    Django->>Django: Normalize scores, apply academic guardrails & score_delta
    Django->>DB: Save AIAnalysis & append SHA-256 AuditTrail block
    Student->>Django: Poll /analysis/status/<id>/ -> View /analysis/result/<id>/
```

---

## 🛠️ Tech Stack

| Layer | Technology | Role |
| :--- | :--- | :--- |
| **Backend & Templates** | Python, Django, Jinja2 | Web framework, MVT routing, auth, business logic |
| **Database** | PostgreSQL | Relational storage (`User`, `PFEReport`, `AIAnalysis`, `AuditTrail`, `RAGDocument`) |
| **PDF Parsing** | `pdfplumber` | Page count & text extraction from uploaded PDFs |
| **Vector Store (RAG)** | ChromaDB (`PersistentClient`) | Local vector persistence in `chroma_db/` |
| **Embeddings** | `sentence-transformers` (`all-MiniLM-L6-v2`) | Dense vector encoding for RAG retrieval |
| **Orchestration** | n8n (`:5678`) | Asynchronous workflow orchestrator |
| **Local LLM** | Ollama (`mistral` on `:11434`) | Local inference engine |
| **Frontend** | HTML5, CSS3, Bootstrap 5, FontAwesome | Responsive dashboards & analysis UI |

---

## 📁 Project Structure

```text
pfe_analyser/
├── config/                 # Django settings, URLs, Jinja2 environment, WSGI/ASGI
├── users/                  # Custom email User model, login/register, password reset, dashboards
├── reports/                # PFEReport model, PDF upload, pdfplumber extraction, delete
├── analysis/               # AIAnalysis & AuditTrail (SHA-256), n8n trigger, webhook & guardrails
├── rag/                    # RAGDocument model, RAGService (ChromaDB + MiniLM), admin UI & query API
├── templates/              # Jinja2 templates (landing, auth, dashboards, analysis result, RAG admin)
├── test_files/             # Sample PFE/stage PDFs and reference grading rubric PDF
├── populate_rag.py         # Script to seed ESPRIT guidelines & sync ChromaDB
├── manage.py               # Django CLI entrypoint
└── README.md
```

---

## 🌐 Main Routes

| App | Endpoint | Description |
| :--- | :--- | :--- |
| **Landing** | `/` | Public landing page (redirects authenticated users by role) |
| **Users** | `/users/login/`, `/users/register/`, `/users/logout/` | Email-based authentication & student registration |
| **Dashboards** | `/users/dashboard/{student,professor,admin}/` | Role-specific portals |
| **Reports** | `/reports/upload/`, `/reports/delete/<id>/` | Upload & extract PDF, delete report |
| **Analysis** | `/analysis/trigger/<id>/` | Send sampled report to n8n webhook |
| **Analysis** | `/analysis/status/<id>/`, `/analysis/result/<id>/` | AJAX polling & evaluation results page |
| **Analysis** | `/analysis/webhook/result/` | Callback endpoint receiving n8n/Mistral JSON |
| **RAG** | `/rag/`, `/rag/add/`, `/rag/index/` | Admin knowledge base management |
| **RAG API** | `/rag/api/query/?q=...&n=3` | Similarity search endpoint for n8n |

---

## 🚀 Local Setup & Installation

### 1. Prerequisites
- **Python 3.10+** (or Conda environment)
- **PostgreSQL**
- **Ollama** with the `mistral` model pulled:
  ```bash
  ollama pull mistral
  ollama serve
  ```
- **n8n** running locally on `http://localhost:5678` with an active webhook workflow at `/webhook/pfe-analysis`

### 2. Clone & Configure Environment
```bash
git clone <your-repo-url>
cd pfe_analyser
```

Create a `.env` file at the project root:
```env
SECRET_KEY=your-django-secret-key
DEBUG=True
DB_NAME=pfe_analyser
DB_USER=postgres
DB_PASSWORD=your-postgres-password
DB_HOST=localhost
DB_PORT=5432
```

### 3. Install Dependencies & Run Migrations
```bash
pip install django psycopg2-binary python-decouple pdfplumber chromadb sentence-transformers requests jinja2
python manage.py migrate
```

### 4. Seed the RAG Knowledge Base
Populate the 3 ESPRIT reference documents (`grading`, `mistakes`, `structure`) and index them into ChromaDB:
```bash
python populate_rag.py
```

### 5. Create an Admin User & Start the Server
```bash
python manage.py createsuperuser
python manage.py runserver
```
Access the app at `http://127.0.0.1:8000/`.

---

## ⚠️ Known Limitations & Future Improvements
- **n8n Workflow Export**: The n8n workflow and LLM prompt live inside the local n8n instance and should be exported as JSON for full reproducibility.
- **RAG Chunking & Filtering**: Reference documents are currently indexed whole without token chunking or metadata `where` filters at query time.
- **Audit Trail Verification**: `AuditTrail` computes and stores a chained SHA-256 hash on `ANALYSIS_COMPLETED`, and would benefit from a dedicated chain-verification endpoint/UI.
- **Automated Testing**: Unit and integration tests (`*/tests.py`) and benchmark comparisons against professor ground-truth grades remain to be implemented.
