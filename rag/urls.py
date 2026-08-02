from django.urls import path
from . import views

urlpatterns = [
    # Admin page — list all RAG documents
    path('', views.rag_index, name='rag_index'),

    # Admin — trigger indexing of all pending documents
    path('index/', views.index_documents, name='rag_index_documents'),

    # Admin — add a new RAG document
    path('add/', views.add_rag_document, name='rag_add_document'),

    # API — retrieve documents based on similarity (used by n8n)
    path('api/query/', views.rag_query_api, name='rag_query_api'),
]
