import json
import requests
from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from django.conf import settings
from django.utils import timezone

from reports.models import PFEReport
from .models import AIAnalysis


def prepare_report_sample(text):
    if not text:
        return ""
    if len(text) <= 12000:
        return text

    # Extract clean text chunks from start, middle, and end without artificial headers
    start_chunk = text[:3500]

    # Search for technical sections in the middle
    lower_text = text.lower()
    middle_chunks = []
    keywords = ['conception', 'architecture', 'diagramme', 'uml', 'sadt', 'implémentation', 'réalisation']

    for kw in keywords:
        pos = lower_text.find(kw, 3500)
        if pos != -1:
            middle_chunks.append(text[pos:pos+2000])
            if len("\n".join(middle_chunks)) >= 5000:
                break

    if not middle_chunks:
        mid_point = len(text) // 2
        middle_chunks.append(text[mid_point:mid_point+4000])

    end_chunk = text[-2500:]

    return start_chunk + "\n\n" + "\n\n".join(middle_chunks) + "\n\n" + end_chunk


@login_required
def trigger_analysis(request, report_id):
    """
    Student triggers analysis on their report.
    Django sends the extracted text to n8n webhook.
    """
    report = get_object_or_404(PFEReport, id=report_id, student=request.user)

    if report.status == 'analyzing':
        return JsonResponse({'error': 'Analyse déjà en cours'}, status=400)

    if not report.extracted_text:
        return JsonResponse({'error': 'Aucun texte extrait du rapport'}, status=400)

    # Mark report as being analyzed
    report.status = 'analyzing'
    report.save()

    # Prepare smart representative sample of the full report
    sampled_text = prepare_report_sample(report.extracted_text)

    # Send to n8n
    try:
        payload = {
            'report_id': report.id,
            'title': report.title,
            'text': sampled_text,
            'callback_url': settings.DJANGO_CALLBACK_URL,
        }
        response = requests.post(
            settings.N8N_WEBHOOK_URL,
            json=payload,
            timeout=10
        )
        if response.status_code != 200:
            report.status = 'uploaded'
            report.save()
            return JsonResponse({'error': f'n8n a retourné une erreur (code {response.status_code}). Vérifiez que le workflow est activé.'}, status=500)

        return JsonResponse({'status': 'Analyse lancée', 'report_id': report.id})

    except requests.exceptions.RequestException as e:
        # If n8n is unreachable, reset status
        report.status = 'uploaded'
        report.save()
        return JsonResponse({'error': f'Impossible de contacter n8n: {str(e)}'}, status=500)


def normalize_score(score):
    """Safely convert any value to a float clamped between 0 and 20."""
    if score is None:
        return 0.0
    try:
        val = float(score)
        if val > 20:
            val = val / 5.0
        return round(min(20.0, max(0.0, val)), 1)
    except (ValueError, TypeError):
        return 0.0


@csrf_exempt
def webhook_result(request):
    """
    n8n calls this endpoint when Mistral analysis is done.
    Receives JSON with scores and feedback, saves to AIAnalysis.
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'POST only'}, status=405)

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    report_id = data.get('report_id')
    if not report_id:
        return JsonResponse({'error': 'report_id missing'}, status=400)

    report = get_object_or_404(PFEReport, id=report_id)

    # Normalize all sub-scores safely to 0-20
    s_score = normalize_score(data.get('structure_score'))
    c_score = normalize_score(data.get('content_score'))
    u_score = normalize_score(data.get('conception_score'))
    w_score = normalize_score(data.get('writing_score'))

    # --- Evidence-Based Fair Score Floors ---
    # Inspect ACTUAL report text keywords, NOT Mistral's hallucinated array
    raw_text = (report.extracted_text or "").lower()
    spelling = int(data.get('spelling_error_count', 0) or 0)

    # Check for real academic structure markers in the actual text
    has_intro = 'introduction' in raw_text or 'cadre' in raw_text
    has_conclusion = 'conclusion' in raw_text or 'perspectives' in raw_text
    has_toc = 'table des matières' in raw_text or 'sommaire' in raw_text or 'contents' in raw_text
    
    is_valid_academic_report = (has_intro and has_conclusion) or (has_toc and has_intro)

    if is_valid_academic_report:
        # Guarantee fair grades for real academic reports
        if s_score < 14.0:
            s_score = 14.0
        if c_score < 13.0:
            c_score = 13.0
        if u_score < 13.0:
            u_score = 13.0
        if w_score < 13.0:
            w_score = 13.0

        if spelling <= 2 and w_score < 15.0:
            w_score = 15.0
    else:
        # Non-academic / fake reports: DO NOT apply score floors!
        # If text lacks academic markers, keep low scores (clamped <= 5.0)
        s_score = min(s_score, 5.0)
        c_score = min(c_score, 5.0)
        u_score = min(u_score, 5.0)
        w_score = min(w_score, 5.0)

    # Calculate exact mathematical average for global_score
    g_score = round((s_score + c_score + u_score + w_score) / 4, 1)

    # Create or update the AIAnalysis record
    analysis, created = AIAnalysis.objects.update_or_create(
        report=report,
        defaults={
            'structure_score':    s_score,
            'content_score':      c_score,
            'conception_score':   u_score,
            'writing_score':      w_score,
            'global_score':       g_score,
            'structure_feedback': data.get('structure_feedback', ''),
            'content_feedback':   data.get('content_feedback', ''),
            'conception_feedback':data.get('conception_feedback', ''),
            'writing_feedback':   data.get('writing_feedback', ''),
            'missing_sections':   data.get('missing_sections', []),
            'detected_sections':  data.get('detected_sections', []),
            'auto_summary':       data.get('auto_summary', ''),
            'spelling_error_count': data.get('spelling_error_count', 0),
            'recommendations':    data.get('recommendations', []),
            'raw_response':       data,
        }
    )

    # Mark report as analyzed
    report.status = 'analyzed'
    report.analyzed_at = timezone.now()
    report.save()

    return JsonResponse({'status': 'ok', 'analysis_id': analysis.id})


@login_required
def check_status(request, report_id):
    """
    JSON API for frontend to poll report analysis status.
    """
    report = get_object_or_404(PFEReport, id=report_id, student=request.user)
    return JsonResponse({
        'status': report.status,
        'analyzed_at': report.analyzed_at.strftime('%Y-%m-%d %H:%M') if report.analyzed_at else None
    })


@login_required
def analysis_result(request, report_id):
    """
    Display the AIAnalysis results for a given report.
    """
    report = get_object_or_404(PFEReport, id=report_id, student=request.user)
    analysis = getattr(report, 'ai_analysis', None)

    return render(request, 'analysis/result.html', {
        'report': report,
        'analysis': analysis,
    })
