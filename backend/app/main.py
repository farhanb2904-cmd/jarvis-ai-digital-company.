import secrets
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from .config import APP_NAME, CORS_ORIGINS, API_ACCESS_KEY
from .employees import EMPLOYEES
from . import db
from .providers import generate, ProviderError

app = FastAPI(title=APP_NAME, version="0.2.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"] if CORS_ORIGINS==["*"] else CORS_ORIGINS,
                   allow_credentials=False, allow_methods=["*"], allow_headers=["*"])

@app.middleware("http")
async def protect_api(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        if not API_ACCESS_KEY:
            return __import__("starlette.responses", fromlist=["JSONResponse"]).JSONResponse(
                {"detail":"Backend belum dikonfigurasi: API_ACCESS_KEY wajib diatur."}, status_code=503)
        supplied = request.headers.get("authorization", "")
        expected = "Bearer " + API_ACCESS_KEY
        if not secrets.compare_digest(supplied, expected):
            return __import__("starlette.responses", fromlist=["JSONResponse"]).JSONResponse(
                {"detail":"Akses ditolak. Periksa Kunci Akses Backend di Pengaturan JARVIS."}, status_code=401)
    return await call_next(request)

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
    return {"status":"ok","app":APP_NAME,"version":"0.2.0"}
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
        answer, provider = await generate([{"role":"system","content":system},{"role":"user","content":req.message}],req.allow_paid,req.provider)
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
@app.get("/api/social/platforms")
def social_platforms():
    return [{"id":"youtube","name":"YouTube","status":"Belum tersambung","note":"Memerlukan OAuth dan YouTube Data API."},
            {"id":"tiktok","name":"TikTok","status":"Belum tersambung","note":"Memerlukan izin Content Posting API."},
            {"id":"instagram","name":"Instagram","status":"Belum tersambung","note":"Memerlukan akun profesional dan izin Meta."},
            {"id":"facebook","name":"Facebook","status":"Belum tersambung","note":"Memerlukan Page Access Token dan izin Meta."}]
@app.post("/api/social/posts")
def create_social_post(req:SocialPostRequest):
    allowed={"youtube","tiktok","instagram","facebook"}
    if not set(req.platforms).issubset(allowed): raise HTTPException(400,"Platform tidak didukung.")
    return db.create_social_post(req.platforms,req.caption,req.media_url)
@app.get("/api/social/posts")
def social_posts(): return db.list_social_posts()
@app.post("/api/social/posts/{post_id}/decision")
def social_decision(post_id:int,req:DecisionRequest):
    if req.decision not in {"approved","rejected"}: raise HTTPException(400,"Decision harus approved atau rejected.")
    result=db.decide_social_post(post_id,req.decision)
    if not result: raise HTTPException(404,"Draft tidak ditemukan atau sudah diputuskan.")
    return result
