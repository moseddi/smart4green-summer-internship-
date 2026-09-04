from django.urls import path
from . import views

urlpatterns = [
    path('upload/', views.upload_report, name='upload_report'),
    path('my-reports/', views.my_reports, name='my_reports'),
    path('delete/<int:report_id>/', views.delete_report, name='delete_report'),
]