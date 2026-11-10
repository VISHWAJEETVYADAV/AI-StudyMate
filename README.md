# AI StudyMate — AI-Powered Personal Learning Assistant

A Flask-based study platform with accounts, document uploads, document-grounded AI chat, summaries, MCQ/flashcard/viva generation, a study planner and learning analytics.

## Features

- Student registration, login, logout and protected pages
- Upload PDF, TXT, DOCX and PPTX study materials
- Extract document text and retrieve relevant passages for AI chat
- Generate summaries, MCQs, flashcards, viva questions and paper analysis
- Save quiz scores and view progress analytics
- Create, complete and delete study tasks
- Responsive dashboard and mobile-friendly navigation

## Requirements

- Python 3.10+
- A Google Gemini API key for AI features
- SQLite locally (included) or a configured production database

## Run locally (Windows PowerShell)

```powershell
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env` and set `GEMINI_API_KEY` and a strong `SECRET_KEY`.

```powershell
python app.py
```

Open http://127.0.0.1:5000

## Run locally (macOS/Linux)

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env, then:
python app.py
```

## AI setup

Create a Gemini API key in Google AI Studio. Put it in `.env` as `GEMINI_API_KEY`. Never commit `.env` or expose the key in frontend JavaScript.

## Database

The default database is SQLite (`studymate.db`). To use MySQL, install the included PyMySQL driver and set:

```text
DATABASE_URL=mysql+pymysql://USER:PASSWORD@HOST:3306/DATABASE
```

Use a managed database for production. Back up the database regularly.

## Deployment (Render)

1. Push this folder to a GitHub repository.
2. In Render, create a new Web Service and connect the repository.
3. Render can use the included `render.yaml`, or set:
   - Build command: `pip install -r requirements.txt`
   - Start command: `gunicorn app:app`
4. Add environment variables:
   - `SECRET_KEY`: a long random value
   - `GEMINI_API_KEY`: your private Gemini API key
   - `DATABASE_URL`: production database connection string, if using an external database
5. Deploy and test registration, login, uploads and AI generation.

### Important production notes

- The included Render free web service uses an ephemeral filesystem. Uploaded documents and SQLite data may be lost when the instance restarts or redeploys. For a real public launch, use persistent object storage for uploads and a managed persistent database.
- Do not rely on SQLite for multi-instance production deployments.
- Add rate limiting, email verification, password reset delivery, malware scanning and privacy/retention controls before accepting public users.
- Configure HTTPS through your hosting provider.
- Keep API keys in host environment variables, never in source code.
- This starter includes login and password hashing, but not email-based password reset or Google OAuth yet.

## Project structure

```text
ai_studymate/
├── app.py
├── config.py
├── ai_service.py
├── document_tools.py
├── requirements.txt
├── templates/
├── static/
└── uploads/
```
