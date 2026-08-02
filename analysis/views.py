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

    # Send to n8n
    try:
        payload = {
            'report_id': report.id,
            'title': report.title,
            'text': report.extracted_text,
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

    # Create or update the AIAnalysis record
    analysis, created = AIAnalysis.objects.update_or_create(
        report=report,
        defaults={
            'structure_score':    data.get('structure_score'),
            'content_score':      data.get('content_score'),
            'conception_score':   data.get('conception_score'),
            'writing_score':      data.get('writing_score'),
            'global_score':       data.get('global_score'),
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
