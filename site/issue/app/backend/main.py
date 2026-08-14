from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from document_processor import DocumentProcessor
from chat_engine import generate_chat_response

app = FastAPI(title="Context-Aware Chat API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

processor = DocumentProcessor()


class ChatRequest(BaseModel):
    doc_id: str
    section_id: str
    query: str


@app.get("/api/documents")
def list_documents():
    return processor.get_documents()


@app.get("/api/documents/{doc_id}")
def get_document(doc_id: str):
    doc = processor.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@app.get("/api/documents/{doc_id}/context/{section_id}")
def get_context(doc_id: str, section_id: str):
    ctx = processor.get_section_context(doc_id, section_id)
    if not ctx:
        raise HTTPException(status_code=404, detail="Section not found")
    return ctx


@app.post("/api/chat")
def chat(req: ChatRequest):
    context = processor.get_section_context(req.doc_id, req.section_id)
    response = generate_chat_response(req.query, context)
    return {"reply": response, "context_used": context}
