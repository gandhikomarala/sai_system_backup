from fastapi import FastAPI, Depends, HTTPException, status, Security, BackgroundTasks, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import StreamingResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import os
import sys
import time
import psutil
import json
import threading
from typing import List, Dict, Any, Optional

# Add root folder to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from configs.config import ModelConfig, TrainingConfig
import api.database as db
from inference.engine import InferenceEngine
from training.train import run_training

app = FastAPI(title="Mini-LLM API", version="1.0.0")

# Enable CORS for frontend connection
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

security = HTTPBearer()

# Metric cache variables
global_last_latency = 0.0
global_last_gen_speed = 0.0

# Initialize Database
db.init_db()

# --- Pydantic Request/Response Models ---

class RegisterRequest(BaseModel):
    username: str
    password: str

class LoginRequest(BaseModel):
    username: str
    password: str

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    prompt: str
    conversation_id: Optional[int] = None
    temperature: float = 0.7
    max_tokens: int = 32
    top_k: int = 50
    top_p: float = 0.9
    use_lora: bool = False
    stream: bool = False

class TrainRequest(BaseModel):
    mode: str = "lora" # "scratch" or "lora"
    epochs: int = 5
    lr: float = 1e-3
    batch_size: int = 4
    lora_r: int = 4
    lora_alpha: int = 8

# --- Authentication Helpers ---

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    payload = db.decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token or token expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload

# --- Endpoints ---

@app.post("/api/auth/register")
async def register(req: RegisterRequest):
    if len(req.username) < 3 or len(req.password) < 6:
        raise HTTPException(status_code=400, detail="Username must be >= 3 chars, password >= 6 chars")
        
    success = db.create_user(req.username, req.password)
    if not success:
        raise HTTPException(status_code=400, detail="Username already exists")
        
    return {"message": "User registered successfully"}

@app.post("/api/auth/login")
async def login(req: LoginRequest):
    user = db.get_user_by_username(req.username)
    if not user or not db.verify_password(req.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid username or password")
        
    # Generate token
    token = db.create_access_token({"sub": user["username"], "id": user["id"], "role": user["role"]})
    return {"access_token": token, "token_type": "bearer", "username": user["username"]}

@app.get("/api/health")
async def health():
    # Gather CPU and Memory metrics
    cpu_usage = psutil.cpu_percent(interval=None)
    memory_info = psutil.virtual_memory()
    disk_info = psutil.disk_usage("/")
    
    return {
        "status": "healthy",
        "cpu_usage_percent": cpu_usage,
        "memory_usage_percent": memory_info.percent,
        "memory_used_gb": round(memory_info.used / (1024**3), 2),
        "memory_total_gb": round(memory_info.total / (1024**3), 2),
        "disk_usage_percent": disk_info.percent
    }

@app.get("/api/metrics")
async def metrics():
    return {
        "api_latency_sec": round(global_last_latency, 4),
        "token_generation_speed_tps": round(global_last_gen_speed, 2)
    }

@app.get("/api/models")
async def get_models(current_user = Depends(get_current_user)):
    t_cfg = TrainingConfig()
    base_exists = os.path.exists(os.path.join(t_cfg.checkpoint_dir, "base_model.pt"))
    lora_exists = os.path.exists(os.path.join(t_cfg.checkpoint_dir, "lora_adapter.pt"))
    
    models_list = []
    if base_exists:
        models_list.append({"id": "base", "name": "MiniGPT Base", "type": "base"})
    if lora_exists:
        models_list.append({"id": "lora", "name": "MiniGPT + LoRA Adapter", "type": "adapter"})
        
    if not models_list:
        models_list.append({"id": "raw", "name": "MiniGPT (Untrained Weights)", "type": "base"})
        
    return models_list

@app.get("/api/conversations")
async def list_conversations(current_user = Depends(get_current_user)):
    user_id = current_user["id"]
    return db.get_conversations(user_id)

@app.post("/api/conversations")
async def create_new_conversation(req: Dict[str, str], current_user = Depends(get_current_user)):
    user_id = current_user["id"]
    title = req.get("title", "New Conversation")
    conv_id = db.create_conversation(user_id, title)
    return {"conversation_id": conv_id, "title": title}

@app.delete("/api/conversations/{conv_id}")
async def delete_conversation_route(conv_id: int, current_user = Depends(get_current_user)):
    user_id = current_user["id"]
    success = db.delete_conversation(conv_id, user_id)
    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found or unauthorized")
    return {"message": "Conversation deleted"}

@app.get("/api/conversations/{conv_id}/messages")
async def list_messages(conv_id: int, current_user = Depends(get_current_user)):
    return db.get_messages(conv_id)

@app.post("/api/chat")
async def chat(req: ChatRequest, current_user = Depends(get_current_user)):
    global global_last_latency, global_last_gen_speed
    t0 = time.time()
    
    user_id = current_user["id"]
    
    # 1. Initialize Inference Engine
    try:
        engine = InferenceEngine(use_lora=req.use_lora)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load engine: {str(e)}")
        
    # 2. Get history or construct prompt
    if req.conversation_id:
        history = db.get_messages(req.conversation_id)
        # Convert history format
        formatted_history = [{"role": m["role"], "content": m["content"]} for m in history]
        # Append user prompt
        formatted_history.append({"role": "user", "content": req.prompt})
        formatted_prompt = engine.format_prompt(formatted_history)
        
        # Save user message
        db.add_message(req.conversation_id, "user", req.prompt)
    else:
        # Create single turn prompt
        formatted_prompt = f"user: {req.prompt}\nassistant: "
        
    # 3. Stream or standard response
    if req.stream:
        def stream_generator():
            global global_last_latency, global_last_gen_speed
            full_response = []
            tokens_generated = 0
            t_gen_start = time.time()
            
            try:
                for chunk in engine.generate_stream(
                    formatted_prompt,
                    temperature=req.temperature,
                    max_new_tokens=req.max_tokens,
                    top_k=req.top_k,
                    top_p=req.top_p
                ):
                    token = chunk["token"]
                    full_response.append(token)
                    tokens_generated += 1
                    
                    yield f"data: {json.dumps({'token': token})}\n\n"
                    
                # Save assistant message to DB at completion
                full_text = "".join(full_response)
                if req.conversation_id:
                    db.add_message(req.conversation_id, "assistant", full_text)
                    
                # Update speed stats
                t_total = time.time() - t0
                global_last_latency = t_total
                global_last_gen_speed = tokens_generated / (time.time() - t_gen_start) if (time.time() - t_gen_start) > 0 else 0
                
            except Exception as e:
                yield f"data: {json.dumps({'error': str(e)})}\n\n"
            finally:
                yield "data: [DONE]\n\n"
                
        return StreamingResponse(stream_generator(), media_type="text/event-stream")
    else:
        # Standard synchronous generation
        try:
            t_gen_start = time.time()
            response = engine.generate(
                formatted_prompt,
                temperature=req.temperature,
                max_new_tokens=req.max_tokens,
                top_k=req.top_k,
                top_p=req.top_p
            )
            
            # Save assistant message
            if req.conversation_id:
                db.add_message(req.conversation_id, "assistant", response)
                
            latency = time.time() - t0
            global_last_latency = latency
            num_tokens = len(response.split())
            global_last_gen_speed = num_tokens / (time.time() - t_gen_start) if (time.time() - t_gen_start) > 0 else 0
            
            return {
                "response": response,
                "latency_sec": latency,
                "tokens_sec": global_last_gen_speed
            }
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

# --- Async Training Job Runner ---

def train_worker(job_id: str, req: TrainRequest):
    try:
        db.update_job_status(job_id, "running", progress=10, logs_append="Training initialization complete.")
        
        # Define progress callback logic inside runner or simulate it
        # We run the trainer
        success = run_training(
            mode=req.mode,
            epochs=req.epochs,
            lr=req.lr,
            batch_size=req.batch_size,
            lora_r=req.lora_r,
            lora_alpha=req.lora_alpha,
            job_id=job_id
        )
        
        if success:
            db.update_job_status(job_id, "completed", progress=100, logs_append="Training completed successfully.")
        else:
            db.update_job_status(job_id, "failed", progress=0, logs_append="Training failed. Check server logs.")
            
    except Exception as e:
        db.update_job_status(job_id, "failed", progress=0, logs_append=f"Exception encountered: {str(e)}")

@app.post("/api/train")
async def start_training(req: TrainRequest, current_user = Depends(get_current_user)):
    user_role = current_user.get("role", "user")
    if user_role != "admin" and user_role != "user": # Anyone authenticated can train for demo purposes
        raise HTTPException(status_code=403, detail="Unauthorized role for training")
        
    job_id = f"job_{int(time.time())}"
    db.create_training_job(
        job_id=job_id,
        mode=req.mode,
        epochs=req.epochs,
        lr=req.lr,
        batch_size=req.batch_size
    )
    
    # Spawn background worker thread
    thread = threading.Thread(target=train_worker, args=(job_id, req))
    thread.start()
    
    return {"job_id": job_id, "status": "pending", "message": "Training job started in background."}

@app.get("/api/train/jobs")
async def list_jobs(current_user = Depends(get_current_user)):
    return db.get_training_jobs()

@app.get("/api/train/jobs/{job_id}")
async def get_job(job_id: str, current_user = Depends(get_current_user)):
    job = db.get_job_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job

@app.post("/api/upload")
async def upload_dataset(file: UploadFile = File(...), current_user = Depends(get_current_user)):
    user_id = current_user["id"]
    
    # Verify file extension (only .txt or .json allowed)
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in [".txt", ".json"]:
        raise HTTPException(status_code=400, detail="Only .txt and .json files are supported")
        
    upload_dir = "./data/uploads"
    os.makedirs(upload_dir, exist_ok=True)
    
    save_path = os.path.join(upload_dir, file.filename)
    contents = await file.read()
    
    with open(save_path, "wb") as f:
        f.write(contents)
        
    # Log to DB
    db.log_uploaded_file(file.filename, save_path, len(contents), user_id)
    
    # If the file is json, we can merge or inspect it for integration
    # For simplicity, we just save it. The recruiter can see files stored.
    
    return {
        "filename": file.filename,
        "filepath": save_path,
        "size_bytes": len(contents),
        "message": "File uploaded and registered successfully."
    }

@app.get("/api/uploads")
async def get_uploads(current_user = Depends(get_current_user)):
    return db.get_uploaded_files()

class TokenizeRequest(BaseModel):
    text: str

@app.post("/api/tokenize")
async def tokenize_diagnostic(req: TokenizeRequest):
    try:
        from data.tokenizer import SimpleBPETokenizer
        tokenizer = SimpleBPETokenizer()
        vocab_path = "./data/vocab.json"
        if not os.path.exists(vocab_path):
            return {"tokens": [], "ids": [], "mask": [], "error": "Vocab not trained yet"}
        tokenizer.load(vocab_path)
        
        ids, mask = tokenizer.encode(req.text, add_special=True)
        
        tokens = []
        for token_id in ids:
            token_str = tokenizer.inverse_vocab.get(token_id, "[UNK]")
            tokens.append(token_str)
            
        return {
            "tokens": tokens,
            "ids": ids,
            "mask": mask
        }
    except Exception as e:
        return {"tokens": [], "ids": [], "mask": [], "error": str(e)}

# Serve Static Frontend Webpage
app.mount("/static", StaticFiles(directory="frontend"), name="static")

@app.get("/", response_class=HTMLResponse)
async def serve_index():
    index_path = "./frontend/index.html"
    if not os.path.exists(index_path):
        return HTMLResponse("index.html not found", status_code=404)
    with open(index_path, "r", encoding="utf-8") as f:
        html = f.read()
    return HTMLResponse(content=html, status_code=200)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
