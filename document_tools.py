import re
from pathlib import Path


def extract_text(path, extension):
    extension = extension.lower()
    if extension == "pdf":
        import fitz
        doc = fitz.open(path)
        return "\n\n".join(page.get_text("text") for page in doc)
    if extension == "txt":
        return Path(path).read_text(encoding="utf-8", errors="ignore")
    if extension == "docx":
        from docx import Document
        doc = Document(path)
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text for cell in row.cells))
        return "\n".join(parts)
    if extension == "pptx":
        from pptx import Presentation
        presentation = Presentation(path)
        slides = []
        for index, slide in enumerate(presentation.slides, 1):
            bits = [shape.text for shape in slide.shapes if getattr(shape, "has_text_frame", False) and shape.text.strip()]
            slides.append(f"Slide {index}\n" + "\n".join(bits))
        return "\n\n".join(slides)
    raise ValueError("Unsupported document format.")


def split_text(text, chunk_size=1100, overlap=180):
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = min(len(text), start + chunk_size)
        if end < len(text):
            boundary = text.rfind(". ", start, end)
            if boundary > start + chunk_size // 2:
                end = boundary + 1
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def retrieve_relevant_chunks(question, chunks, top_k=5):
    if not chunks:
        return []
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity
        corpus = [question] + [item["text"] for item in chunks]
        matrix = TfidfVectorizer(stop_words="english").fit_transform(corpus)
        scores = cosine_similarity(matrix[0:1], matrix[1:]).flatten()
        ranked = sorted(zip(scores, chunks), key=lambda pair: pair[0], reverse=True)
        return [item for score, item in ranked[:top_k] if score > 0]
    except ValueError:
        return chunks[:top_k]
