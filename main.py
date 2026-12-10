from fastapi import FastAPI, HTTPException, Depends, UploadFile, File
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordRequestForm, HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, ForeignKey
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from passlib.context import CryptContext
from jose import JWTError, jwt
from datetime import datetime, timedelta
from typing import Optional
import os, httpx
import logging
import asyncio
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

# --- CONFIGURATION ---
SECRET_KEY = os.environ.get("SECRET_KEY")
if not SECRET_KEY:
    if os.environ.get("RAILWAY_ENVIRONMENT"):
        raise RuntimeError("SECRET_KEY must be configured in Railway.")
    SECRET_KEY = "local-development-only-secret"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours
HF_INFERENCE_URL = os.environ.get(
    "HF_INFERENCE_URL",
    "https://router.huggingface.co/hf-inference/models/GoogleCalc/obolo-ai-translation",
)

# --- DATABASE SETUP ---
database_path = Path(os.environ.get("DATABASE_PATH", "/data/obolo.db" if os.environ.get("RAILWAY_ENVIRONMENT") else "./obolo.db"))
database_path.parent.mkdir(parents=True, exist_ok=True)
SQLALCHEMY_DATABASE_URL = f"sqlite:///{database_path}"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    hashed_password = Column(String)

class ChatHistory(Base):
    __tablename__ = "history"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    source_text = Column(String)
    translated_text = Column(String)
    source_lang = Column(String)
    target_lang = Column(String)
    timestamp = Column(String, default=lambda: datetime.utcnow().isoformat())

Base.metadata.create_all(bind=engine)

# --- SECURITY SETUP ---
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
# Use HTTPBearer instead of OAuth2PasswordBearer for optional auth
security = HTTPBearer(auto_error=False)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Strict dependency for protected routes (History, Voice, Video)
def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)):
    if not credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")
    token = credentials.credentials
    credentials_exception = HTTPException(status_code=401, detail="Could not validate credentials")
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        raise credentials_exception
    return user

# Optional dependency for Text Translation (Guests allowed)
def get_current_user_optional(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security), db: Session = Depends(get_db)):
    if not credentials:
        return None
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            return None
        user = db.query(User).filter(User.username == username).first()
        return user
    except JWTError:
        return None

# --- API SETUP ---
app = FastAPI(title="Obolo Translator API")
app.mount("/static", StaticFiles(directory="static"), name="static")

class UserCreate(BaseModel):
    username: str
    password: str

class TranslateRequest(BaseModel):
    text: str
    source_lang: str
    target_lang: str

@app.get("/")
async def read_index():
    return FileResponse("static/index.html")

# --- AUTHENTICATION ROUTES ---
@app.post("/api/register")
def register(user: UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.username == user.username).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Username already registered")
    hashed_pw = pwd_context.hash(user.password)
    new_user = User(username=user.username, hashed_password=hashed_pw)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {"message": "User created successfully"}

@app.post("/api/login")
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == form_data.username).first()
    if not user or not pwd_context.verify(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    
    access_token = jwt.encode({"sub": user.username, "exp": datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)}, SECRET_KEY, algorithm=ALGORITHM)
    return {"access_token": access_token, "token_type": "bearer"}

# --- TRANSLATION ROUTES ---
@app.post("/api/translate")
async def translate(
    req: TranslateRequest, 
    db: Session = Depends(get_db), 
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty.")

    translation = ""
    
    # English to Obolo
    if req.source_lang == "en" and req.target_lang == "obolo":
        hf_token = os.environ.get("HF_TOKEN")
        if not hf_token:
            raise HTTPException(status_code=500, detail="Server configuration error: Missing Hugging Face token.")
        
        async with httpx.AsyncClient() as client:
            for attempt in range(3):
                try:
                    response = await client.post(
                        HF_INFERENCE_URL,
                        headers={"Authorization": f"Bearer {hf_token}"},
                        json={"inputs": req.text},
                        timeout=30.0,
                    )
                    data = response.json()

                    if isinstance(data, dict) and "error" in data:
                        error_message = str(data["error"])
                        if "loading" in error_message.lower():
                            raise HTTPException(
                                status_code=503,
                                detail="AI model is warming up. Please try again in a few seconds.",
                            )
                        raise HTTPException(
                            status_code=response.status_code if response.status_code >= 400 else 502,
                            detail="The translation service could not process this request.",
                        )

                    if isinstance(data, list) and data:
                        translation = data[0].get("generated_text", "")
                    elif isinstance(data, dict):
                        translation = data.get("generated_text", data.get("translation_text", ""))
                    else:
                        translation = ""

                    if not translation:
                        raise HTTPException(
                            status_code=502,
                            detail="The translation service returned an empty result.",
                        )
                    break

                except httpx.TimeoutException:
                    if attempt == 2:
                        raise HTTPException(
                            status_code=504,
                            detail="Translation request timed out. Please try again.",
                        )
                except httpx.RequestError as e:
                    if attempt == 2:
                        logger.warning(
                            "Translation service connection failed after retries (%s): %s",
                            type(e).__name__,
                            str(e),
                        )
                        raise HTTPException(
                            status_code=503,
                            detail="The translation service is temporarily unavailable. Please check your internet connection and try again.",
                        ) from e
                except HTTPException:
                    raise
                except Exception as e:
                    logger.exception("Unexpected translation failure")
                    raise HTTPException(
                        status_code=500,
                        detail="We could not complete your translation. Please try again.",
                    ) from e

                await asyncio.sleep(1)
    
    # Obolo to English (Placeholder)
    elif req.source_lang == "obolo" and req.target_lang == "en":
        translation = "[Obolo to English translation is currently in development. Stay tuned!]"

    else:
        raise HTTPException(status_code=400, detail="Unsupported language pair.")

    # Save to history ONLY if user is logged in
    if current_user:
        history = ChatHistory(
            user_id=current_user.id,
            source_text=req.text,
            translated_text=translation,
            source_lang=req.source_lang,
            target_lang=req.target_lang
        )
        db.add(history)
        db.commit()

    return {"translation": translation}

# --- HISTORY & MEDIA ROUTES (Require Login) ---
@app.get("/api/history")
def get_history(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    history = db.query(ChatHistory).filter(ChatHistory.user_id == current_user.id).order_by(ChatHistory.id.desc()).all()
    return history

@app.post("/api/voice")
async def process_voice(file: UploadFile = File(...), current_user: User = Depends(get_current_user)):
    return {"message": f"Voice file {file.filename} received. Processing coming soon."}

@app.post("/api/video")
async def process_video(file: UploadFile = File(...), current_user: User = Depends(get_current_user)):
    return {"message": f"Video file {file.filename} received. Processing coming soon."}