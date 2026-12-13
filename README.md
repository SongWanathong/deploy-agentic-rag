# deploy-agentic-rag

Full-stack Agentic RAG workbench ต่อยอดจาก Session 3 สู่สถาปัตยกรรมระดับ Production (FastAPI + PydanticAI + Docling + PostgreSQL `pgvector` + FlashRank + Langfuse + Next.js).

## Stack หลัก

- **Backend:** Python (`uv`), FastAPI (async + SSE streaming)
- **Orchestrator:** PydanticAI (`search_chunks` + `get_document_overview` + Structured Citations)
- **PDF Parser:** Docling (แปลง PDF เป็น Markdown พร้อมคงเลขหน้าและโครงสร้างหัวข้อ)
- **Database & Hybrid Search:** PostgreSQL + `pgvector` (HNSW cosine + `tsvector` GIN รวมคะแนนด้วย RRF)
- **Reranker:** FlashRank
- **Observability & Eval:** Langfuse
- **Frontend:** Next.js 15 (App Router, BFF Route Handlers, React 19, `clsx`, Vercel AI SDK)

## Roadmap 4 ขั้นตอน

1. **Phase 1 (End-to-End Streaming):** รัน PostgreSQL, Backend, Frontend แยก session ด้วย HttpOnly cookie + CSRF และ stream คำตอบแบบ SSE
2. **Phase 2 (Hybrid Search + Rerank + Citation):** อัปโหลด PDF ผ่าน Docling เก็บลง `pgvector` ค้นหาแบบ Hybrid (BM25 + vector RRF) แล้ว rerank ด้วย FlashRank พร้อมแสดงป้ายอ้างอิง `[p. N]`
3. **Phase 3 (Agentic RAG):** Agent เลือกเรียก `search_chunks` สำหรับคำถามเฉพาะเรื่อง หรือ `get_document_overview` สำหรับคำถามภาพรวม เช่น `"What is this paper about?"`
4. **Phase 4 (Observability, Eval & Deploy):** ติดตาม trace/cost ผ่าน Langfuse, รัน `evals/run_eval.py` วัดผล แล้ว deploy ขึ้น Google Cloud Run หรือ Fly.io

## การรันแบบ Local (Development)

1. คัดลอกไฟล์ตั้งค่าและใส่ `OPENAI_API_KEY`:
   ```bash
   cp .env.example .env
   ```

2. รัน PostgreSQL (`pgvector`) ผ่าน Docker:
   ```bash
   docker compose up -d postgres
   ```

3. รัน Backend (ฟังเฉพาะ `127.0.0.1`):
   ```bash
   cd backend
   uv sync
   uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```

4. รัน Frontend (BFF + UI):
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
   เปิด `http://localhost:3000` เพื่อทดลองอัปโหลดไฟล์ PDF และสนทนา

## การรันทั้งระบบด้วย Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

## การ Deploy ขึ้น Google Cloud Run (Phase 4)

- สร้าง managed PostgreSQL (`pgvector`) เช่น Cloud SQL, Supabase หรือ Neon
- ตั้งค่า Secrets บน Cloud Run (`OPENAI_API_KEY`, `DATABASE_URL`, `SESSION_SECRET`, `FRONTEND_ORIGIN`, `ENV=production`)
- Build และ deploy `backend/Dockerfile` ก่อน จากนั้นนำ URL ของ backend ไปตั้งใน `BACKEND_URL` ของ `frontend/Dockerfile`
