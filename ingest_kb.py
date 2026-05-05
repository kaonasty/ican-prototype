# 01_ingest_kb.py
# Compatible: chromadb==0.6.3, sentence-transformers==3.4.1, Python 3.11/3.12

import os
from pathlib import Path
import pandas as pd
import fitz
from docx import Document
from pptx import Presentation
import chromadb
from sentence_transformers import SentenceTransformer

RCA_DIR       = Path("./data/rca_docs")
CHROMA_DIR    = "./chroma_db"
COLLECTION    = "rca_knowledge"
CHUNK_SIZE    = 500
CHUNK_OVERLAP = 80
EMBED_MODEL   = "paraphrase-multilingual-MiniLM-L12-v2"

print(f"Loading embedding model: {EMBED_MODEL}")
model = SentenceTransformer(EMBED_MODEL)

# chromadb 0.6.3: no embedding_function=None needed
client = chromadb.PersistentClient(path=CHROMA_DIR)
col = client.get_or_create_collection(name=COLLECTION)

def extract_text(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in (".xlsx", ".xls"):
        try:
            xf = pd.ExcelFile(path)
            texts = []
            for sheet in xf.sheet_names:
                df = pd.read_excel(xf, sheet_name=sheet).dropna(how="all")
                texts.append(f"[Sheet: {sheet}]\n{df.to_string(index=False)}")
            return "\n\n".join(texts)
        except Exception as e:
            print(f"  Warning: {path.name}: {e}"); return ""
    elif ext == ".pdf":
        try:
            doc = fitz.open(str(path))
            return "\n".join(page.get_text() for page in doc)
        except Exception as e:
            print(f"  Warning: {path.name}: {e}"); return ""
    elif ext in (".docx", ".doc"):
        try:
            doc = Document(str(path))
            return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        except Exception as e:
            print(f"  Warning: {path.name}: {e}"); return ""
    elif ext in (".md", ".txt"):
        try:
            return path.read_text(encoding="utf-8")
        except Exception as e:
            print(f"  Warning: {path.name}: {e}"); return ""
    elif ext in (".pptx", ".ppt"):
        try:
            prs = Presentation(str(path))
            texts = []
            for i, slide in enumerate(prs.slides):
                slide_texts = []
                #extract all text shapes
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text.strip():
                        slide_texts.append(shape.text.strip())
                #extract speaker notes
                if slide.has_notes_slide:
                    notes = slide.notes_slide.notes_text_frame.text.strip()
                    if notes:
                        slide_texts.append(f"[Speaker Notes]\n{notes}")
                if slide_texts:
                    texts.append(f"[Slide {i+1}] " + " ".join(slide_texts))
            return "\n\n".join(texts)
        except Exception as e:
            print(f"  Warning: {path.name}: {e}"); return ""
    else:
        print(f"  Skipping: {path.name}"); return ""

def chunk_text(text: str):
    words = text.split()
    if not words:
        return []
    chunks, step = [], CHUNK_SIZE - CHUNK_OVERLAP
    for i in range(0, len(words), step):
        chunk = " ".join(words[i : i + CHUNK_SIZE])
        if chunk.strip():
            chunks.append(chunk)
        if i + CHUNK_SIZE >= len(words):
            break
    return chunks

if not RCA_DIR.exists():
    print(f"ERROR: {RCA_DIR} not found"); exit(1)

rca_files = [f for f in RCA_DIR.iterdir() if f.is_file()]
print(f"\nFound {len(rca_files)} files in {RCA_DIR}")

all_ids, all_docs, all_embeddings, all_metas = [], [], [], []
skipped = 0

for f in rca_files:
    print(f"  Processing: {f.name}")
    text = extract_text(f)
    if not text.strip():
        skipped += 1; continue
    chunks = chunk_text(text)
    if not chunks:
        skipped += 1; continue
    embeddings = model.encode(chunks, show_progress_bar=False).tolist()
    for i, (chunk, emb) in enumerate(zip(chunks, embeddings)):
        all_ids.append(f"{f.stem}_chunk_{i}")
        all_docs.append(chunk)
        all_embeddings.append(emb)
        all_metas.append({"source": f.name, "chunk_index": i, "file_type": f.suffix.lower()})
    print(f"    → {len(chunks)} chunks")

if all_ids:
    for i in range(0, len(all_ids), 500):
        col.add(
            ids=all_ids[i:i+500],
            documents=all_docs[i:i+500],
            embeddings=all_embeddings[i:i+500],
            metadatas=all_metas[i:i+500],
        )
    print(f"\n✓ Ingested {len(all_ids)} chunks | Skipped {skipped} files")
else:
    print("\nNo chunks ingested.")

# Quick test
print("\n── Retrieval test ──")
test_emb = model.encode(["APN throughput drop GGSN fault"]).tolist()
results = col.query(query_embeddings=test_emb, n_results=min(3, len(all_ids)))
for i, (doc, meta) in enumerate(zip(results["documents"][0], results["metadatas"][0])):
    print(f"  Result {i+1} [{meta['source']}]: {doc[:150]}...")
print("\n✓ KB ready. Run agent.py next.")