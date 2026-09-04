from django.db import models
from users.models import User


class PFEReport(models.Model):
    REPORT_TYPES = (
        ('pfe', 'Rapport PFE'),
        ('stage', 'Rapport de Stage'),
    )
    STATUS = (
        ('uploaded', 'Uploadé'),
        ('analyzing', 'En analyse'),
        ('analyzed', 'Analysé'),
    )
    DOMAINS = (
        ('informatique', 'Informatique / Développement logiciel'),
        ('genie_industriel', 'Génie Industriel / Électronique'),
        ('mecanique', 'Mécanique / Génie mécanique'),
        ('autre', 'Autre domaine'),
    )

    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reports')
    title = models.CharField(max_length=500)
    report_type = models.CharField(max_length=20, choices=REPORT_TYPES, default='pfe')
    domain = models.CharField(max_length=50, choices=DOMAINS, default='informatique')
    description = models.TextField(blank=True, null=True)
    pdf_file = models.FileField(upload_to='reports/pdfs/%Y/%m/')
    extracted_text = models.TextField(blank=True, null=True)
    page_count = models.IntegerField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default='uploaded')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    analyzed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.title