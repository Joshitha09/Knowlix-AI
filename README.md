# Knowlix AI – An AI-Powered Multi-Agent RAG Platform for Smart Document Retrieval

Knowlix AI is a full-stack, production-grade document intelligence platform that allows users to upload documents (PDF, DOCX, TXT), process and vectorize them into user-isolated ChromaDB collections, and perform document-grounded question answering using a 7-agent LangGraph workflow powered by Google Gemini.

---

## Architecture Overview

```
                        +----------------------------+
                        |      Next.js Frontend      |
                        | (React, TS, Tailwind CSS)  |
                        +--------------+-------------+
                                       |
                                       | HTTP / REST API (Bearer Token)
                                       v
                        +----------------------------+
                        |       FastAPI Backend      |
                        +--------------+-------------+
                                       |
        +------------------------------+------------------------------+
        |                              |                              |
        v                              v                              v
+---------------+             +-----------------+           +-------------------+
| Supabase Auth |             |    ChromaDB     |           |   Google Gemini   |
|   & Postgres  |             | Vector Storage  |           |     API (LLM)     |
+---------------+             +-----------------+           +-------------------+
```

### 7-Agent LangGraph Multi-Agent RAG Pipeline
```
[ User Query ]
      ↓
Agent 1: Query Understanding Agent (Extracts intent & keywords)
      ↓
Agent 2: Planner Agent (Formulates retrieval strategy & top-k)
      ↓
Agent 3: Retriever Agent (Executes user-isolated metadata search in ChromaDB)
      ↓
Agent 4: Re-ranking / Evidence Agent (Filters relevant evidence chunks)
      ↓
Agent 5: Reasoning Agent (Synthesizes evidence across chunks/docs)
      ↓
Agent 6: Validation Agent (Performs hallucination & grounding check)
      ↓
Agent 7: Response Agent (Generates response with page citations)
```

---

## Core Technology Stack

- **Frontend**: Next.js 14, React 18, TypeScript, Tailwind CSS, Lucide Icons, Supabase JS Client.
- **Backend**: Python 3.11+, FastAPI, Pydantic v2, PyJWT.
- **Authentication**: Supabase Auth (JWT validation & session persistence).
- **Database**: Supabase PostgreSQL with Row Level Security (RLS).
- **Vector Database**: ChromaDB (Persisted locally with user-level metadata isolation).
- **LLM & Embeddings**: Google Gemini API (`gemini-1.5-flash` & Gemini Embeddings / SentenceTransformers).
- **Orchestration**: LangGraph, LangChain.
- **Document Processing**: PyMuPDF (`fitz`) for PDF, `python-docx` for DOCX, standard UTF-8 processing for TXT.

---

## Prerequisites

- Python 3.11+
- Node.js 18+ and `npm`
- (Optional) Supabase Project & Google Gemini API Key

---

## Environment Configuration

### 1. Backend Environment Setup (`backend/.env`)
Copy `backend/.env.example` to `backend/.env`:
```env
SUPABASE_URL=https://your-supabase-project.supabase.co
SUPABASE_ANON_KEY=your-supabase-anon-key
SUPABASE_SERVICE_ROLE_KEY=your-supabase-service-role-key
DATABASE_URL=postgresql://postgres:password@db.your-supabase-project.supabase.co:5432/postgres
GEMINI_API_KEY=your-google-gemini-api-key
CHROMA_PERSIST_DIRECTORY=./data/chroma
TOP_K=5
SIMILARITY_THRESHOLD=0.3
DEV_MODE=false
```

### 2. Frontend Environment Setup (`frontend/.env.local`)
Copy `frontend/.env.example` to `frontend/.env.local`:
```env
NEXT_PUBLIC_SUPABASE_URL=https://your-supabase-project.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=your-supabase-anon-key
NEXT_PUBLIC_API_URL=http://localhost:8000/api
```

---

## Database Migration & Supabase Setup

1. Log into your [Supabase Dashboard](https://supabase.com).
2. Open the **SQL Editor**.
3. Copy and run the migration script located at:
   `supabase/migrations/20260908000000_initial_schema.sql`
4. This script creates the `profiles`, `documents`, `document_chunks`, `conversations`, and `messages` tables, enables Row Level Security (RLS), adds indices, and sets up storage bucket policies.

---

## Running the Application Locally (No Docker Required)

### Step 1: Start the Backend (FastAPI)
```bash
# Navigate to backend folder
cd knowlix-ai/backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# macOS/Linux:
# source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run FastAPI server
uvicorn app.main:app --reload --port 8000
```
Backend will be live at:
- API Server: `http://localhost:8000`
- Interactive Swagger Docs: `http://localhost:8000/docs`

### Step 2: Start the Frontend (Next.js)
Open a new terminal window:
```bash
# Navigate to frontend folder
cd knowlix-ai/frontend

# Install dependencies
npm install

# Start Next.js development server
npm run dev
```
Frontend will be live at:
- Web App: `http://localhost:3000`

---

## End-to-End User Flow & Usage Guide

1. **Homepage (`/`)**: Overview of Knowlix AI, key features, and multi-agent RAG workflow. Click **Register** or **Login**.
2. **Registration (`/register`)**: Create a new user account via Supabase Auth.
3. **Login (`/login`)**: Authenticate to obtain a Supabase session JWT.
4. **Dashboard (`/index`)**:
   - Drag & drop or select a PDF, DOCX, or TXT file.
   - Click **Upload Document**.
   - Monitor live progress breakdown: `UPLOADING` -> `PROCESSING` -> `EMBEDDING` -> `INDEXING` -> `COMPLETED`.
5. **Ask Questions**:
   - Enter natural-language queries such as: *"What are the key findings in this document?"* or *"Compare deadlock conditions across the uploaded files."*
   - Observe the 7-agent execution pipeline log and read the grounded answer complete with clickable source citations (e.g. `Operating_Systems.pdf — Page 42`).
6. **Library (`/documents`)**: View uploaded documents, inspect chunk counts, or delete documents along with their ChromaDB vectors.
7. **Profile (`/profile`)**: Inspect user account metadata and sign out.

---

## Testing

Run backend tests using pytest:
```bash
cd backend
pytest app/tests/test_api.py -v
```

---

## Security & Isolation

- **User Authorization**: Vector retrieval in ChromaDB is strictly scoped with metadata filters (`user_id = authenticated_user_id`). Vectors belonging to other users are never queried.
- **Untrusted Document Guard**: Uploaded document content is strictly treated as passive data. System prompts prevent prompt injection attacks inside documents from overriding LLM system instructions.
- **Backend-Only Secrets**: Google Gemini API key and Supabase Service Role Key are maintained strictly server-side.
