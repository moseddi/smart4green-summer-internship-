from django.db import models
from reports.models import PFEReport
from users.models import User


class AIAnalysis(models.Model):
    report = models.OneToOneField(PFEReport, on_delete=models.CASCADE, related_name='ai_analysis')
    structure_score = models.FloatField(null=True, blank=True)
    content_score = models.FloatField(null=True, blank=True)
    conception_score = models.FloatField(null=True, blank=True)
    writing_score = models.FloatField(null=True, blank=True)
    global_score = models.FloatField(null=True, blank=True)
    structure_feedback = models.TextField(blank=True, null=True)
    content_feedback = models.TextField(blank=True, null=True)
    conception_feedback = models.TextField(blank=True, null=True)
    writing_feedback = models.TextField(blank=True, null=True)
    missing_sections = models.JSONField(default=list)
    detected_sections = models.JSONField(default=list)
    auto_summary = models.TextField(blank=True, null=True)
    spelling_error_count = models.IntegerField(default=0)
    spelling_details = models.JSONField(default=list)
    recommendations = models.JSONField(default=list)
    previous_score = models.FloatField(null=True, blank=True)
    score_delta = models.FloatField(null=True, blank=True)
    raw_response = models.JSONField(null=True, blank=True)
    analyzed_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Analysis — {self.report.title}"


import hashlib
import json

class AuditTrail(models.Model):
    action = models.CharField(max_length=255)
    performed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    target_model = models.CharField(max_length=100)
    target_id = models.IntegerField()
    data = models.JSONField(null=True, blank=True)
    hash = models.CharField(max_length=255)
    previous_hash = models.CharField(max_length=255, default='0')
    timestamp = models.DateTimeField(auto_now_add=True)

    @classmethod
    def log_event(cls, action, user, target_model, target_id, data=None):
        """Creates a chained SHA-256 hash block linked to the previous block"""
        last_event = cls.objects.order_by('-id').first()
        prev_hash = last_event.hash if last_event else '0'

        payload_str = f"{action}:{user.id if user else 'system'}:{target_model}:{target_id}:{json.dumps(data or {}, sort_keys=True)}:{prev_hash}"
        current_hash = hashlib.sha256(payload_str.encode('utf-8')).hexdigest()

        return cls.objects.create(
            action=action,
            performed_by=user,
            target_model=target_model,
            target_id=target_id,
            data=data,
            hash=current_hash,
            previous_hash=prev_hash
        )

    def __str__(self):
        return f"{self.action} — {self.timestamp}"