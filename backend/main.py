from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import os
import tempfile
import uuid
from pathlib import Path

from backend.rag.pipeline import create_rag_prompt
from backend.rag.generation import generate_answer
from backend.rag.pdf_processor import extract_pdf_chunks
from backend.rag.embeddings import embed_texts
from backend.rag.vectorstore import add_documents
from backend.graph_rag.graph_builder import build_graph
from backend.graph_rag.graph_pipeline import graph_answer
from backend.graph_rag.graph_store import get_graph


app = FastAPI(
    title="DocuMed RAG API",
    description="Medical document question answering system",
    version="1.2.0",
)

MAX_UPLOAD_BYTES = 15 * 1024 * 1024
EMBEDDING_BATCH_SIZE = 16

FRONTEND_URLS = [
    item.strip()
    for item in os.getenv("FRONTEND_URL", "http://localhost:5173").split(",")
    if item.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(dict.fromkeys([
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        *FRONTEND_URLS,
    ])),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class QuestionRequest(BaseModel):
    question: str


class GraphQuestionRequest(BaseModel):
    question: str


@app.get("/")
def root():
    return {"message": "DocuMed RAG API is running"}


@app.get("/health")
def health():
    return {
        "status": "ok",
        "generation_provider": os.getenv("GENERATION_PROVIDER", "groq"),
    }


@app.post("/ask")
def ask_question(request: QuestionRequest):
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    result = create_rag_prompt(question)
    if not result["documents"]:
        return {
            "question": question,
            "answer": "I could not find this information in the provided documents.",
            "sources": [],
        }

    answer = generate_answer(result["prompt"])
    sources = []
    for metadata, distance, document in zip(
        result["metadata"], result["distances"], result["documents"]
    ):
        sources.append({
            "source": metadata["source"],
            "page": metadata["page"],
            "similarity": round(1 - float(distance), 4),
            "chunk": document,
        })

    return {"question": question, "answer": answer, "sources": sources}


@app.post("/graph-ask")
def graph_ask(request: GraphQuestionRequest):
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    result = graph_answer(question)
    return {
        "question": question,
        "answer": result["answer"],
        "sources": result.get("graph_context", []),
    }


@app.get("/graph")
def get_knowledge_graph():
    graph = get_graph()
    nodes = [{"id": str(node), "label": str(node)} for node in graph.nodes]
    edges = [
        {
            "source": str(source),
            "target": str(target),
            "label": str(data.get("relationship", "related")),
        }
        for source, target, data in graph.edges(data=True)
    ]
    return {"nodes": nodes, "edges": edges}


@app.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):
    filename = Path(file.filename or "").name
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    upload_directory = Path("data/uploads")
    upload_directory.mkdir(parents=True, exist_ok=True)
    temp_path = None
    total_bytes = 0
    upload_id = uuid.uuid4().hex

    try:
        # Stream the upload to disk instead of copying the complete request
        # body into another in-memory buffer.
        with tempfile.NamedTemporaryFile(
            mode="wb",
            suffix=".pdf",
            prefix="documed_",
            dir=upload_directory,
            delete=False,
        ) as temp_file:
            temp_path = Path(temp_file.name)
            while True:
                block = await file.read(1024 * 1024)
                if not block:
                    break
                total_bytes += len(block)
                if total_bytes > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail="PDF is too large. Maximum upload size is 15 MB.",
                    )
                temp_file.write(block)

        print(
            f"Upload received: {filename} ({total_bytes} bytes). Extracting PDF.",
            flush=True,
        )
        chunks = extract_pdf_chunks(
            pdf_path=str(temp_path),
            source_name=filename,
        )
        if not chunks:
            return {
                "success": False,
                "message": "Could not extract readable text from this PDF.",
            }

        print(f"PDF extraction complete: {len(chunks)} chunks.", flush=True)

        number_of_chunks = 0
        for start in range(0, len(chunks), EMBEDDING_BATCH_SIZE):
            batch = chunks[start:start + EMBEDDING_BATCH_SIZE]
            texts = [chunk["text"] for chunk in batch]
            print(
                f"Embedding and storing chunks {start + 1}-"
                f"{start + len(batch)} of {len(chunks)}.",
                flush=True,
            )
            embeddings = embed_texts(texts, batch_size=EMBEDDING_BATCH_SIZE)
            number_of_chunks += add_documents(
                batch,
                embeddings,
                document_id_prefix=f"{upload_id}_{start}",
            )
            del texts, embeddings, batch

        print("Vector indexing complete. Building knowledge graph.", flush=True)
        number_of_relationships = build_graph(chunks)
        page_count = len({chunk["page"] for chunk in chunks})
        del chunks

        print(
            f"Upload complete: {filename}; chunks={number_of_chunks}; "
            f"relationships={number_of_relationships}.",
            flush=True,
        )
        return {
            "success": True,
            "filename": filename,
            "pages": page_count,
            "chunks": number_of_chunks,
            "relationships": number_of_relationships,
            "message": f"{filename} uploaded and added to the DocuMed knowledge base.",
        }
    except HTTPException:
        raise
    except Exception as exc:
        print(f"PDF upload failed for {filename}: {type(exc).__name__}: {exc}", flush=True)
        raise HTTPException(
            status_code=500,
            detail=f"PDF processing failed: {type(exc).__name__}. Check backend logs.",
        ) from exc
    finally:
        await file.close()
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
