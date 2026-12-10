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
import os
import logging
from pathlib import Path
from dotenv import load_dotenv

# --- MACHINE LEARNING IMPORTS ---
import torch
from transformers import M2M100ForConditionalGeneration, M2M100Tokenizer
import json

load_dotenv()
logger = logging.getLogger(__name__)

# --- CONFIGURATION ---
SECRET_KEY = os.environ.get("SECRET_KEY")
if not SECRET_KEY:
    if os.environ.get("RAILWAY_ENVIRONMENT"):
        raise RuntimeError("SECRET_KEY must be configured in Railway.")
    SECRET_KEY = "local-development-only-secret"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24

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
security = HTTPBearer(auto_error=False)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)):
    if not credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")
    token = credentials.credentials
    credentials_exception = HTTPException(status_code=401, detail="Could not validate credentials")
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None: raise credentials_exception
    except JWTError:
        raise credentials_exception
    user = db.query(User).filter(User.username == username).first()
    if user is None: raise credentials_exception
    return user

def get_current_user_optional(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security), db: Session = Depends(get_db)):
    if not credentials: return None
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None: return None
        return db.query(User).filter(User.username == username).first()
    except JWTError:
        return None

# --- LOCAL AI SETUP (LOAD ON STARTUP) ---
app = FastAPI(title="Obolo Translator API")
app.mount("/static", StaticFiles(directory="static"), name="static")

class UserCreate(BaseModel):
    username: str
    password: str

class TranslateRequest(BaseModel):
    text: str
    source_lang: str
    target_lang: str

# Global variables for model and dictionary
model = None
tokenizer = None
dictionary = {}

@app.on_event("startup")
async def load_ai_and_dictionary():
    global model, tokenizer, dictionary
    logger.info("Loading Obolo dictionary...")
    try:
        # If you downloaded the dictionary locally, load it here.
        # Otherwise, this is a small fallback dictionary based on your test.
        dict_path = Path("obolo_dictionary_master.json")
        if dict_path.exists():
            with open(dict_path, "r", encoding="utf-8") as f:
                dictionary = json.load(f)
        else:
            dictionary = {"morning": "owelegwe", "god": "awaji", "good": "ibi"}
        logger.info(f"Dictionary loaded with {len(dictionary)} words.")
    except Exception as e:
        logger.error(f"Failed to load dictionary: {e}")

    logger.info("Loading Obolo AI Model (this may take a minute)...")
    try:
        model_name = "GoogleCalc/obolo-ai-translation"
        # Load tokenizer and model from Hugging Face directly into RAM
        tokenizer = M2M100Tokenizer.from_pretrained(model_name)
        model = M2M100ForConditionalGeneration.from_pretrained(model_name)
        logger.info("AI Model loaded successfully!")
    except Exception as e:
        logger.error(f"Failed to load AI model: {e}")
        # The server will still start, but AI translations will fail gracefully

@app.get("/")
async def read_index():
    return FileResponse("static/index.html")

# --- AUTHENTICATION ROUTES ---
@app.post("/api/register")
def register(user: UserCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == user.username).first():
        raise HTTPException(status_code=400, detail="Username already registered")
    hashed_pw = pwd_context.hash(user.password)
    db.add(User(username=user.username, hashed_password=hashed_pw))
    db.commit()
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
        text_lower = req.text.strip().lower()
        
        # 1. DICTIONARY LOOKUP FIRST (Instant & Accurate)
        if text_lower in dictionary:
            translation = dictionary[text_lower]
            logger.info(f"Dictionary hit: {text_lower} -> {translation}")
            
        # 2. AI FALLBACK (For sentences)
        else:
            if not model or not tokenizer:
                raise HTTPException(status_code=503, detail="AI Model is currently loading or unavailable. Please try again in a few moments.")
            
            try:
                # Tokenize and generate
                tokenizer.src_lang = "en"
                encoded_en = tokenizer(req.text, return_tensors="pt")
                
                # The Obolo model uses a specific language code (often 'tiv' or a custom code depending on how it was trained)
                # We force the target language token.
                generated_tokens = model.generate(
                    **encoded_en, 
                    forced_bos_token_id=tokenizer.get_lang_id("tiv"), # Fallback to a valid M2M lang token if custom doesn't exist
                    max_length=100
                )
                translation = tokenizer.batch_decode(generated_tokens, skip_special_tokens=True)[0]
                logger.info(f"AI Translation: {req.text} -> {translation}")
                
            except Exception as e:
                logger.error(f"AI Inference Error: {e}")
                raise HTTPException(status_code=500, detail="AI failed to generate a translation.")

    # Obolo to English (Placeholder - requires reverse dictionary)
    elif req.source_lang == "obolo" and req.target_lang == "en":
        # You can reverse the dictionary here
        reverse_dict = {v.lower(): k for k, v in dictionary.items()}
        if req.text.strip().lower() in reverse_dict:
             translation = reverse_dict[req.text.strip().lower()]
        else:
             translation = "[Obolo to English AI translation is currently in development]"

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
    return db.query(ChatHistory).filter(ChatHistory.user_id == current_user.id).order_by(ChatHistory.id.desc()).all()

@app.post("/api/voice")
async def process_voice(file: UploadFile = File(...), current_user: User = Depends(get_current_user)):
    return {"message": f"Voice file {file.filename} received. Processing coming soon."}

@app.post("/api/video")
async def process_video(file: UploadFile = File(...), current_user: User = Depends(get_current_user)):
    return {"message": f"Video file {file.filename} received. Processing coming soon."}