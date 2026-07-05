import os
import sys
import re
import math
import json
import argparse
from typing import List, Dict, Any

# Ensure src is in python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.utils.parser import parse_resume, extract_metadata

class LocalVectorStore:
    """
    A lightweight, zero-dependency TF-IDF cosine similarity vector store fallback.
    Saves index to local_store.json in data/db directory.
    """
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.file_path = os.path.join(db_path, "local_store.json")
        os.makedirs(db_path, exist_ok=True)
        self.data = self._load()

    def _load(self) -> dict:
        if os.path.exists(self.file_path):
            try:
                with open(self.file_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {"documents": {}}
        return {"documents": {}}

    def _save(self):
        with open(self.file_path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2)

    def _tokenize(self, text: str) -> List[str]:
        return re.findall(r'\b\w+\b', text.lower())

    def _get_tf(self, tokens: List[str]) -> Dict[str, float]:
        tf = {}
        for token in tokens:
            tf[token] = tf.get(token, 0) + 1
        length = sum(val * val for val in tf.values())
        length = math.sqrt(length) if length > 0 else 1.0
        return {k: v / length for k, v in tf.items()}

    def add(self, ids: List[str], documents: List[str], metadatas: List[dict]):
        for doc_id, doc, meta in zip(ids, documents, metadatas):
            tokens = self._tokenize(doc)
            tf = self._get_tf(tokens)
            # Add metadata skills to doc content to boost keyword indexing
            skills_text = " ".join(meta.get("skills", []))
            boosted_tokens = tokens + self._tokenize(skills_text) * 2  # boost skills
            boosted_tf = self._get_tf(boosted_tokens)
            
            self.data["documents"][doc_id] = {
                "document": doc,
                "metadata": meta,
                "tf": boosted_tf
            }
        self._save()

    def query(self, query_text: str, n_results: int = 5) -> List[dict]:
        query_tokens = self._tokenize(query_text)
        query_tf = self._get_tf(query_tokens)
        
        results = []
        for doc_id, doc_data in self.data["documents"].items():
            doc_tf = doc_data["tf"]
            score = 0.0
            for token, q_val in query_tf.items():
                if token in doc_tf:
                    score += q_val * doc_tf[token]
            
            results.append({
                "id": doc_id,
                "document": doc_data["document"],
                "metadata": doc_data["metadata"],
                "score": score
            })
            
        # Sort by score descending
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:n_results]


class ChromaVectorStore:
    """
    Standard ChromaDB implementation.
    """
    def __init__(self, db_path: str):
        import chromadb
        self.client = chromadb.PersistentClient(path=db_path)
        self.collection = self.client.get_or_create_collection(
            name="candidate_resumes"
        )

    def add(self, ids: List[str], documents: List[str], metadatas: List[dict]):
        # ChromaDB metadatas cannot contain list values (e.g. skills: list)
        # We must serialize the skills list to a string
        cleaned_metadatas = []
        for meta in metadatas:
            cleaned_meta = meta.copy()
            if "skills" in cleaned_meta and isinstance(cleaned_meta["skills"], list):
                cleaned_meta["skills"] = ", ".join(cleaned_meta["skills"])
            cleaned_metadatas.append(cleaned_meta)
            
        self.collection.add(
            documents=documents,
            metadatas=cleaned_metadatas,
            ids=ids
        )

    def query(self, query_text: str, n_results: int = 5) -> List[dict]:
        results = self.collection.query(
            query_texts=[query_text],
            n_results=n_results
        )
        
        formatted_results = []
        if results and "documents" in results and results["documents"]:
            docs = results["documents"][0]
            metas = results["metadatas"][0] if "metadatas" in results else [{}]*len(docs)
            ids = results["ids"][0]
            # Chroma returns distances; we convert to similarity score
            distances = results["distances"][0] if "distances" in results else [0.0]*len(docs)
            
            for doc_id, doc, meta, dist in zip(ids, docs, metas, distances):
                # Unserialize skills if needed
                cleaned_meta = meta.copy()
                if "skills" in cleaned_meta and isinstance(cleaned_meta["skills"], str):
                    cleaned_meta["skills"] = [s.strip() for s in cleaned_meta["skills"].split(",") if s.strip()]
                    
                formatted_results.append({
                    "id": doc_id,
                    "document": doc,
                    "metadata": cleaned_meta,
                    "score": 1.0 / (1.0 + dist)  # convert distance to similarity score
                })
        return formatted_results


def get_vector_store(db_path: str = "data/db"):
    """
    Exposes unified vector store API. Gracefully falls back to LocalVectorStore
    if ChromaDB is not installed, cannot be imported, or fails to initialize.
    """
    try:
        import chromadb
        # Attempt initialization
        store = ChromaVectorStore(db_path)
        print("[VectorStore] Successfully initialized persistent ChromaDB.")
        return store
    except Exception as e:
        print(f"[VectorStore] ChromaDB initialization failed/unavailable: {e}. Falling back to Local TF-IDF Store.")
        return LocalVectorStore(db_path)


def ingest_resumes(resumes_dir: str = "data/resumes", db_path: str = "data/db"):
    """
    Iterates through resumes directory, parses documents, extracts metadata,
    and populates vector store.
    """
    if not os.path.exists(resumes_dir):
        print(f"Resumes directory not found at: {resumes_dir}. Creating it.")
        os.makedirs(resumes_dir, exist_ok=True)
        return
        
    store = get_vector_store(db_path)
    
    ids = []
    documents = []
    metadatas = []
    
    files = [f for f in os.listdir(resumes_dir) if f.endswith(('.pdf', '.txt', '.md'))]
    if not files:
        print("No readable resume files found in data/resumes/ to ingest.")
        return
        
    for index, filename in enumerate(files):
        file_path = os.path.join(resumes_dir, filename)
        doc_id = f"candidate_{index + 1:03d}"
        
        try:
            print(f"Ingesting: {filename} ({doc_id})...")
            text = parse_resume(file_path)
            meta = extract_metadata(text)
            meta["file_path"] = file_path
            
            ids.append(doc_id)
            documents.append(text)
            metadatas.append(meta)
        except Exception as e:
            print(f"Failed parsing {filename}: {e}")
            
    if ids:
        store.add(ids=ids, documents=documents, metadatas=metadatas)
        print(f"Successfully ingested {len(ids)} candidates into vector database.")
    else:
        print("No documents were successfully prepared for ingestion.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Vector Store CLI Tool")
    parser.add_argument("--ingest", action="store_true", help="Ingest all resumes in data/resumes/")
    parser.add_argument("--query", type=str, help="Run semantic search query against index")
    parser.add_argument("--db", type=str, default="data/db", help="Path to DB files")
    parser.add_argument("--resumes", type=str, default="data/resumes", help="Path to resumes folder")
    
    args = parser.parse_args()
    
    if args.ingest:
        ingest_resumes(resumes_dir=args.resumes, db_path=args.db)
        
    if args.query:
        store = get_vector_store(args.db)
        matches = store.query(args.query, n_results=3)
        print(f"\n--- Search results for: '{args.query}' ---")
        for match in matches:
            print(f"\nID: {match['id']}")
            print(f"Name: {match['metadata'].get('name', 'Unknown')}")
            print(f"Email: {match['metadata'].get('email', 'N/A')}")
            print(f"Skills: {match['metadata'].get('skills', [])}")
            print(f"Score: {match['score']:.4f}")
            print("-" * 40)
