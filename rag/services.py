import chromadb
from sentence_transformers import SentenceTransformer

class RAGService:
    def __init__(self):
        self.client = chromadb.PersistentClient(path="chroma_db/")  # ✅ persists to disk
        self.collection = self.client.get_or_create_collection("pfe_knowledge")
        self.encoder = SentenceTransformer('all-MiniLM-L6-v2')

    def add_document(self, doc_id, text, metadata=None):
        embedding = self.encoder.encode(text).tolist()
        # ✅ upsert avoids crash if same ID added twice
        self.collection.upsert(
            ids=[doc_id],
            embeddings=[embedding],
            documents=[text],
            metadatas=[metadata or {}]
        )

    def index_from_db(self):
        """Read RAGDocuments from Django DB and index unindexed ones"""
        from rag.models import RAGDocument
        docs = RAGDocument.objects.filter(is_active=True, chroma_indexed=False)
        for doc in docs:
            self.add_document(
                doc_id=str(doc.id),
                text=doc.content,
                metadata={"type": doc.doc_type, "title": doc.title}
            )
            doc.chroma_indexed = True
            doc.save()
        return docs.count()

    def query(self, question, n_results=3):
        count = self.collection.count()
        if count == 0:
            return []

        # Cap n_results to the total number of items in the collection
        actual_n = min(n_results, count)

        embedding = self.encoder.encode(question).tolist()
        results = self.collection.query(
            query_embeddings=[embedding],
            n_results=actual_n
        )
        return results['documents'][0] if results['documents'] else []


# ✅ Singleton — model loads only ONCE
_rag_service_instance = None

def get_rag_service():
    global _rag_service_instance
    if _rag_service_instance is None:
        _rag_service_instance = RAGService()
    return _rag_service_instance