import pdfplumber
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from .models import RAGDocument
from .services import get_rag_service


@login_required
def rag_index(request):
    """
    Admin view — list all RAG documents and their indexing status.
    """
    if request.user.role != 'admin':
        return redirect('dashboard_student')

    documents = RAGDocument.objects.all().order_by('-uploaded_at')
    return render(request, 'rag/index.html', {'documents': documents})


@login_required
@require_POST
def index_documents(request):
    """
    Admin triggers re-indexing of all unindexed RAG documents into ChromaDB.
    """
    if request.user.role != 'admin':
        return JsonResponse({'error': 'Permission refusée'}, status=403)

    try:
        rag = get_rag_service()
        count = rag.index_from_db()
        return JsonResponse({'status': 'ok', 'indexed': count})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
@require_POST
def add_rag_document(request):
    """
    Admin adds a new RAG reference document manually or via PDF upload.
    """
    if request.user.role != 'admin':
        return JsonResponse({'error': 'Permission refusée'}, status=403)

    title    = request.POST.get('title', '').strip()
    doc_type = request.POST.get('doc_type', '').strip()
    content  = request.POST.get('content', '').strip()
    pdf_file = request.FILES.get('pdf_file')

    # If a PDF file is uploaded, extract its text using pdfplumber
    if pdf_file:
        try:
            with pdfplumber.open(pdf_file) as pdf:
                pages_text = []
                for page in pdf.pages:
                    extracted = page.extract_text()
                    if extracted:
                        pages_text.append(extracted)
                pdf_text = "\n\n".join(pages_text).strip()
                if not content:
                    content = pdf_text
                else:
                    content = content + "\n\n" + pdf_text
        except Exception as e:
            return JsonResponse({'error': f'Erreur lors de la lecture du PDF: {str(e)}'}, status=400)

        if not title:
            title = pdf_file.name.replace('.pdf', '').replace('_', ' ').capitalize()

    if not title or not doc_type or not content:
        return JsonResponse({'error': 'Veuillez saisir un titre, un type et soit du texte soit un fichier PDF valide.'}, status=400)

    doc = RAGDocument.objects.create(
        title=title,
        doc_type=doc_type,
        content=content,
        chroma_indexed=False,
    )

    # Index immediately
    try:
        rag = get_rag_service()
        rag.add_document(
            doc_id=str(doc.id),
            text=doc.content,
            metadata={"type": doc.doc_type, "title": doc.title}
        )
        doc.chroma_indexed = True
        doc.save()
    except Exception as e:
        return JsonResponse({'error': f'Sauvegardé mais non indexé: {str(e)}'}, status=500)

    return JsonResponse({'status': 'ok', 'doc_id': doc.id})


def rag_query_api(request):
    """
    API endpoint for n8n to query ChromaDB for relevant context.
    Usage: GET /rag/api/query/?q=UML+requirements&n=3
    """
    query_text = request.GET.get('q', '').strip()
    n_results = int(request.GET.get('n', 3))

    if not query_text:
        return JsonResponse({'error': 'Le paramètre de recherche q est requis'}, status=400)

    try:
        rag = get_rag_service()
        chunks = rag.query(query_text, n_results=n_results)
        return JsonResponse({
            'query': query_text,
            'results': chunks
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

