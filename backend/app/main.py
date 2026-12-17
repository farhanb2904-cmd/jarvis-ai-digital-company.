from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from .config import APP_NAME, CORS_ORIGINS
from .employees import EMPLOYEES
from . import db
from .providers import generate, ProviderError

app = FastAPI(title=APP_NAME, version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"] if CORS_ORIGINS==["*"] else CORS_ORIGINS,
                   allow_credentials=False, allow_methods=["*"], allow_headers=["*"])

@app.on_event("startup")
def startup():
    db.init_db()

class ChatRequest(BaseModel):
    employee_id: str = "ceo"
    message: str = Field(min_length=1,max_length=12000)
    allow_paid: bool = False
    provider: str = "auto"
class TaskRequest(BaseModel):
    title: str = Field(min_length=1,max_length=300)
    department: str = Field(default="General",max_length=100)
class ApprovalRequest(BaseModel):
    action: str = Field(min_length=1,max_length=200)
    details: str = Field(min_length=1,max_length=4000)
class DecisionRequest(BaseModel):
    decision: str
class SocialPostRequest(BaseModel):
    platforms: list[str] = Field(min_length=1)
    caption: str = Field(min_length=1, max_length=2200)
    media_url: str = Field(default='', max_length=2000)

@app.get("/health")
def health():
    return {"status":"ok","app":APP_NAME}
@app.get("/api/employees")
def employees():
    return EMPLOYEES
@app.post("/api/chat")
async def chat(req: ChatRequest):
    employee = next((e for e in EMPLOYEES if e["id"]==req.employee_id),None)
    if not employee: raise HTTPException(404,"Karyawan AI tidak ditemukan.")
    system = (f"Anda adalah {employee['name']}, bertugas sebagai {employee['role']} di JARVIS AI Digital Company. "
              "Jawab dalam Bahasa Indonesia kecuali diminta lain. Berikan langkah praktis. "
              "Jangan mengaku telah melakukan tindakan eksternal. Untuk pembelian, pembayaran, publikasi, "
              "pengiriman pesan, penghapusan, atau perubahan akun, siapkan rencana dan minta persetujuan manusia.")
    try:
        answer, provider = await generate([{"role":"system","content":system},{"role":"user","content":req.message}],req.allow_paid)
        return {"employee":employee["name"],"provider":provider,"answer":answer}
    except ProviderError as e: raise HTTPException(503,str(e))
    except Exception as e: raise HTTPException(502,f"Kesalahan AI: {str(e)[:250]}")
@app.get("/api/tasks")
def tasks(): return db.list_tasks()
@app.post("/api/tasks")
def add_task(req:TaskRequest): return db.create_task(req.title,req.department)
@app.get("/api/approvals")
def approvals(): return db.list_approvals()
@app.post("/api/approvals")
def add_approval(req:ApprovalRequest): return db.create_approval(req.action,req.details)
@app.post("/api/approvals/{approval_id}/decision")
def decide(approval_id:int,req:DecisionRequest):
    if req.decision not in {"approved","rejected"}: raise HTTPException(400,"Decision harus approved atau rejected.")
    result=db.decide_approval(approval_id,req.decision)
    if not result: raise HTTPException(404,"Persetujuan tidak ditemukan atau sudah diputuskan.")
    return result
