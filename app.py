import os
import re
import json
from datetime import datetime, date
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

from flask import Flask, render_template, redirect, url_for, flash, request, jsonify
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from config import Config
from document_tools import extract_text, split_text, retrieve_relevant_chunks
from ai_service import generate_text, ai_is_configured

app = Flask(__name__)
app.config.from_object(Config)
Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message_category = "info"


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    documents = db.relationship("Document", backref="owner", lazy=True, cascade="all, delete-orphan")
    quiz_attempts = db.relationship("QuizAttempt", backref="student", lazy=True, cascade="all, delete-orphan")
    study_tasks = db.relationship("StudyTask", backref="student", lazy=True, cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Document(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    stored_name = db.Column(db.String(255), nullable=False)
    file_type = db.Column(db.String(20), nullable=False)
    extracted_text = db.Column(db.Text, nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)


class QuizAttempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    topic = db.Column(db.String(255), default="General")
    score = db.Column(db.Integer, nullable=False)
    total = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class StudyTask(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    due_date = db.Column(db.Date, nullable=True)
    completed = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


ALLOWED_EXTENSIONS = {"pdf", "txt", "docx", "pptx"}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def user_documents():
    return Document.query.filter_by(user_id=current_user.id).order_by(Document.uploaded_at.desc()).all()


@app.context_processor
def inject_globals():
    return {"ai_ready": ai_is_configured(), "current_year": datetime.now().year}


@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if not name or not email or not password:
            flash("Please complete all required fields.", "error")
        elif len(password) < 8:
            flash("Use a password with at least 8 characters.", "error")
        elif password != confirm:
            flash("Passwords do not match.", "error")
        elif User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "error")
        else:
            user = User(name=name, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            flash("Your account is ready. Welcome to AI StudyMate!", "success")
            return redirect(url_for("dashboard"))
    return render_template("auth.html", mode="register")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user, remember=bool(request.form.get("remember")))
            return redirect(request.args.get("next") or url_for("dashboard"))
        flash("Email or password is incorrect.", "error")
    return render_template("auth.html", mode="login")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "success")
    return redirect(url_for("index"))


@app.route("/dashboard")
@login_required
def dashboard():
    docs = user_documents()
    attempts = QuizAttempt.query.filter_by(user_id=current_user.id).order_by(QuizAttempt.created_at.desc()).limit(5).all()
    tasks = StudyTask.query.filter_by(user_id=current_user.id).order_by(StudyTask.due_date.asc()).limit(5).all()
    all_attempts = QuizAttempt.query.filter_by(user_id=current_user.id).all()
    avg = round(sum((a.score / a.total * 100) for a in all_attempts if a.total) / len(all_attempts), 1) if all_attempts else 0
    return render_template("dashboard.html", docs=docs, attempts=attempts, tasks=tasks, avg=avg)


@app.route("/documents", methods=["GET", "POST"])
@login_required
def documents():
    if request.method == "POST":
        file = request.files.get("file")
        if not file or not file.filename:
            flash("Choose a file to upload.", "error")
            return redirect(url_for("documents"))
        if not allowed_file(file.filename):
            flash("Supported formats: PDF, DOCX, PPTX and TXT.", "error")
            return redirect(url_for("documents"))
        original = secure_filename(file.filename)
        ext = original.rsplit(".", 1)[1].lower()
        stored = f"user_{current_user.id}_{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}.{ext}"
        path = os.path.join(app.config["UPLOAD_FOLDER"], stored)
        file.save(path)
        try:
            content = extract_text(path, ext)
            if not content.strip():
                raise ValueError("No readable text was found in this file.")
            doc = Document(user_id=current_user.id, filename=original, stored_name=stored,
                           file_type=ext, extracted_text=content[:app.config["MAX_EXTRACTED_CHARS"]])
            db.session.add(doc)
            db.session.commit()
            flash(f"{original} was uploaded and processed.", "success")
        except Exception as exc:
            if os.path.exists(path):
                os.remove(path)
            flash(f"Could not process this file: {exc}", "error")
        return redirect(url_for("documents"))
    return render_template("documents.html", docs=user_documents())


@app.route("/documents/<int:doc_id>/delete", methods=["POST"])
@login_required
def delete_document(doc_id):
    doc = Document.query.filter_by(id=doc_id, user_id=current_user.id).first_or_404()
    path = os.path.join(app.config["UPLOAD_FOLDER"], doc.stored_name)
    if os.path.exists(path):
        os.remove(path)
    db.session.delete(doc)
    db.session.commit()
    flash("Document deleted.", "success")
    return redirect(url_for("documents"))


@app.route("/chat")
@login_required
def chat():
    return render_template("chat.html", docs=user_documents())


@app.route("/api/chat", methods=["POST"])
@login_required
def api_chat():
    payload = request.get_json(silent=True) or {}
    question = (payload.get("question") or "").strip()
    doc_id = payload.get("document_id")
    if not question:
        return jsonify({"error": "Enter a question first."}), 400
    query = Document.query.filter_by(user_id=current_user.id)
    if doc_id:
        query = query.filter_by(id=doc_id)
    docs = query.all()
    if not docs:
        return jsonify({"error": "Upload a study document before asking questions."}), 400
    chunks = []
    for doc in docs:
        for chunk in split_text(doc.extracted_text):
            chunks.append({"text": chunk, "source": doc.filename})
    relevant = retrieve_relevant_chunks(question, chunks, top_k=5)
    context = "\n\n".join(f"Source: {x['source']}\n{x['text']}" for x in relevant)
    prompt = f"""You are AI StudyMate, a careful study assistant. Answer using the supplied study material.
If the material does not contain the answer, say so clearly and optionally add a short general explanation labelled as additional context.
Keep the explanation student-friendly. Cite source filenames and page numbers only if page numbers are supplied.
STUDY MATERIAL:
{context}

STUDENT QUESTION: {question}"""
    try:
        answer = generate_text(prompt)
        sources = list(dict.fromkeys(x["source"] for x in relevant))
        return jsonify({"answer": answer, "sources": sources})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 503


@app.route("/api/generate", methods=["POST"])
@login_required
def api_generate():
    payload = request.get_json(silent=True) or {}
    kind = payload.get("kind", "summary")
    doc_id = payload.get("document_id")
    doc = Document.query.filter_by(id=doc_id, user_id=current_user.id).first() if doc_id else None
    if not doc:
        return jsonify({"error": "Select one of your uploaded documents."}), 400

    prompts = {
        "summary": "Create a clear, structured study summary with headings, key definitions and important takeaways.",
        "mcq": "Create 10 multiple-choice questions from this material. Return valid JSON only as an array of objects with keys question, options (array of 4 strings), answer (exact option text), and explanation.",
        "flashcards": "Create 12 concise flashcards. Return valid JSON only as an array of objects with keys front and back.",
        "viva": "Create 12 viva questions with concise model answers. Return valid JSON only as an array of objects with keys question and answer.",
        "paper": "Analyze this previous question paper or study material. Identify recurring themes if evidence exists, high-priority topics, question patterns, and a practical revision strategy. Do not invent frequency counts."
    }
    if kind not in prompts:
        return jsonify({"error": "Unsupported generation type."}), 400
    prompt = f"""You are an expert, student-friendly tutor.
{prompts[kind]}
Use only the content below. If information is missing, say so.
DOCUMENT: {doc.filename}
CONTENT:
{doc.extracted_text[:22000]}"""
    try:
        result = generate_text(prompt)
        if kind in {"mcq", "flashcards", "viva"}:
            cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", result.strip(), flags=re.I)
            try:
                result = json.loads(cleaned)
            except json.JSONDecodeError:
                pass
        return jsonify({"result": result, "kind": kind, "document": doc.filename})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 503


@app.route("/practice")
@login_required
def practice():
    return render_template("practice.html", docs=user_documents())


@app.route("/api/quiz/submit", methods=["POST"])
@login_required
def submit_quiz():
    payload = request.get_json(silent=True) or {}
    score = payload.get("score")
    total = payload.get("total")
    topic = (payload.get("topic") or "General")[:255]
    if not isinstance(score, int) or not isinstance(total, int) or total < 1 or score < 0 or score > total:
        return jsonify({"error": "Invalid quiz score."}), 400
    attempt = QuizAttempt(user_id=current_user.id, topic=topic, score=score, total=total)
    db.session.add(attempt)
    db.session.commit()
    return jsonify({"saved": True})


@app.route("/planner", methods=["GET", "POST"])
@login_required
def planner():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        due = request.form.get("due_date", "").strip()
        if title:
            due_date = date.fromisoformat(due) if due else None
            db.session.add(StudyTask(user_id=current_user.id, title=title, due_date=due_date))
            db.session.commit()
            flash("Study task added.", "success")
        return redirect(url_for("planner"))
    tasks = StudyTask.query.filter_by(user_id=current_user.id).order_by(StudyTask.completed.asc(), StudyTask.due_date.asc()).all()
    return render_template("planner.html", tasks=tasks)


@app.route("/planner/<int:task_id>/toggle", methods=["POST"])
@login_required
def toggle_task(task_id):
    task = StudyTask.query.filter_by(id=task_id, user_id=current_user.id).first_or_404()
    task.completed = not task.completed
    db.session.commit()
    return redirect(url_for("planner"))


@app.route("/planner/<int:task_id>/delete", methods=["POST"])
@login_required
def delete_task(task_id):
    task = StudyTask.query.filter_by(id=task_id, user_id=current_user.id).first_or_404()
    db.session.delete(task)
    db.session.commit()
    return redirect(url_for("planner"))


@app.route("/analytics")
@login_required
def analytics():
    attempts = QuizAttempt.query.filter_by(user_id=current_user.id).order_by(QuizAttempt.created_at.asc()).all()
    labels = [a.created_at.strftime("%d %b") for a in attempts]
    scores = [round(a.score / a.total * 100, 1) for a in attempts if a.total]
    topics = {}
    for a in attempts:
        if a.total:
            topics.setdefault(a.topic, []).append(a.score / a.total * 100)
    weak_topics = sorted([(k, round(sum(v) / len(v), 1)) for k, v in topics.items()], key=lambda x: x[1])[:5]
    return render_template("analytics.html", labels=json.dumps(labels), scores=json.dumps(scores), weak_topics=weak_topics, attempts=attempts)


@app.errorhandler(413)
def too_large(_):
    flash("File is too large. Maximum upload size is 20 MB.", "error")
    return redirect(url_for("documents"))


with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true", host="0.0.0.0", port=int(os.getenv("PORT", 5000)))
