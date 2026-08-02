from django.urls import path
from . import views

urlpatterns = [
    # Student triggers analysis on their report
    path('trigger/<int:report_id>/', views.trigger_analysis, name='trigger_analysis'),

    # n8n posts results back here
    path('webhook/result/', views.webhook_result, name='analysis_webhook_result'),

    # Student views their analysis results
    path('result/<int:report_id>/', views.analysis_result, name='analysis_result'),

    # AJAX status check
    path('status/<int:report_id>/', views.check_status, name='analysis_status'),
]
