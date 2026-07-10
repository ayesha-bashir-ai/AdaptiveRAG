import traceback

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings
from backend.models.schemas import AskRequest, AskResponse, UploadResponse
from backend.rag.ingest import ingest_pdf, save_upload_to_disk
from backend.rag.self_correction import answer_question

app = FastAPI(
    title="Self-Correcting RAG API",
    description="A RAG system that grades its own retrieval and falls back to live web search when the PDF knowledge base is insufficient.",
    version="1.0.0",
)

# Streamlit runs on a different port, so allow local CORS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok", "llm_provider": settings.LLM_PROVIDER}


@app.post("/upload", response_model=UploadResponse)
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only .pdf files are supported.")

    contents = await file.read()
    path = save_upload_to_disk(contents, file.filename)

    try:
        n_chunks = ingest_pdf(path, file.filename)
    except Exception as e:
        traceback.print_exc()  # full stack trace printed to the uvicorn terminal
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {e}")

    return UploadResponse(
        filename=file.filename,
        chunks_indexed=n_chunks,
        message=f"Indexed {n_chunks} chunks from {file.filename}.",
    )


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest):
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    try:
        result = answer_question(
            request.question,
            k=request.retrieval_k,
            threshold=request.relevance_threshold,
        )
    except Exception as e:
        traceback.print_exc()  # full stack trace printed to the uvicorn terminal
        raise HTTPException(status_code=500, detail=f"Failed to answer question: {e}")

    return AskResponse(**result)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host=settings.BACKEND_HOST, port=settings.BACKEND_PORT, reload=True)
