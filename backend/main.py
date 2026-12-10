from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import os
import shutil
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
    version="1.1.0"
)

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
    file_path = upload_directory / filename

    try:
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        chunks = extract_pdf_chunks(
            pdf_path=str(file_path),
            source_name=filename,
        )
        if not chunks:
            return {
                "success": False,
                "message": "Could not extract readable text from this PDF.",
            }

        embeddings = embed_texts([chunk["text"] for chunk in chunks])
        number_of_chunks = add_documents(chunks, embeddings)
        number_of_relationships = build_graph(chunks)

        return {
            "success": True,
            "filename": filename,
            "pages": len({chunk["page"] for chunk in chunks}),
            "chunks": number_of_chunks,
            "relationships": number_of_relationships,
            "message": f"{filename} uploaded and added to the DocuMed knowledge base.",
        }
    finally:
        await file.close()
