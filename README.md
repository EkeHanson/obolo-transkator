# Obolo Translator

Obolo Translator is a FastAPI web application for translating text between English and Obolo. It includes user authentication, saved translation history, responsive UI, in-app notifications, loading states, and placeholder voice/video upload workflows.

## Features

- English-to-Obolo translation through Hugging Face
- User registration and login with JWT authentication
- Persistent per-user translation history
- Collapsible chat history sidebar
- Responsive desktop and mobile interface
- Accessible modal notifications and loading indicators
- SQLite database support for local and Railway deployments
- Voice and video upload endpoints prepared for future processing

## Tech Stack

- **Backend:** FastAPI, Uvicorn
- **Database:** SQLite, SQLAlchemy
- **Authentication:** JWT, Passlib, bcrypt
- **Translation API:** Hugging Face Inference API
- **Frontend:** HTML, CSS, JavaScript
- **Deployment:** Railway

## Project Structure

```text
obolo-translator/
├── main.py
├── requirements.txt
├── railway.toml
├── Procfile
├── runtime.txt
├── .env.example
├── static/
│   ├── index.html
│   ├── style.css
│   ├── script.js
│   ├── logo.png
│   └── favicon.png
```

## Local Setup

### 1. Clone the repository

```bash
git clone https://github.com/EkeHanson/obolo-transkator.git
cd obolo-translator
```

### 2. Create and activate a virtual environment

Windows:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

Then update `.env`:

```env
SECRET_KEY=replace-with-a-long-random-secret
HF_TOKEN=replace-with-your-hugging-face-token
HF_INFERENCE_URL=https://router.huggingface.co/hf-inference/models/GoogleCalc/obolo-ai-translation
DATABASE_PATH=./obolo.db
```

Generate a secure secret with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### 5. Start the application

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Open <http://localhost:8000>.

## Environment Variables

| Variable | Required | Description |
| --- | --- | --- |
| `SECRET_KEY` | Yes | Secret used to sign JWT authentication tokens |
| `HF_TOKEN` | Yes | Hugging Face API token used for translation requests |
| `HF_INFERENCE_URL` | No | Hugging Face inference endpoint |
| `DATABASE_PATH` | No | SQLite database path. Defaults to `./obolo.db` locally and `/data/obolo.db` on Railway |

Never commit `.env` or expose your API tokens in source code.

## Railway Deployment

### 1. Push the project to GitHub

```bash
git init
git add .
git commit -m "Prepare Obolo Translator for deployment"
git branch -M main
git remote add origin <your-github-repository-url>
git push -u origin main
```

### 2. Create a Railway project

1. Create a new project in Railway.
2. Select **Deploy from GitHub repo**.
3. Choose the Obolo Translator repository.

Railway reads `railway.toml` and starts the app with:

```bash
uvicorn main:app --host 0.0.0.0 --port $PORT
```

### 3. Configure variables

Add these variables in the Railway service:

```text
SECRET_KEY=<long random secret>
HF_TOKEN=<your Hugging Face token>
HF_INFERENCE_URL=https://router.huggingface.co/hf-inference/models/GoogleCalc/obolo-ai-translation
DATABASE_PATH=/data/obolo.db
```

### 4. Add persistent storage

1. Add a volume to the Railway service.
2. Mount it at `/data`.
3. Redeploy the service.

The mounted database persists across deployments and restarts.

### 5. Generate a public domain

In the service's **Networking** settings, select **Generate Domain**. Railway will provide a public URL for the application.

## API Routes

| Method | Route | Authentication | Description |
| --- | --- | --- | --- |
| `GET` | `/` | No | Serves the web application |
| `POST` | `/api/register` | No | Creates a user account |
| `POST` | `/api/login` | No | Returns a JWT access token |
| `POST` | `/api/translate` | Optional | Translates text |
| `GET` | `/api/history` | Required | Returns the user's translation history |
| `POST` | `/api/voice` | Required | Receives a voice upload |
| `POST` | `/api/video` | Required | Receives a video upload |

## Development Notes

- Obolo-to-English translation is currently a placeholder.
- Voice and video endpoints currently acknowledge uploads but do not process media.
- SQLite is suitable for this application's current workload. A managed database should be considered if the app needs horizontal scaling or high concurrent writes.
- The local database is ignored by Git and should not be committed.

## License

Add your preferred license here before publishing the project.
