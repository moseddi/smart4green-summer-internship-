from django.db import models


class RAGDocument(models.Model):
    DOC_TYPES = (
        ('structure', 'Structure Requirements'),
        ('grading', 'Grading Grid'),
        ('conception', 'Conception Requirements'),
        ('mistakes', 'Common Mistakes'),
    )

    title = models.CharField(max_length=255)
    doc_type = models.CharField(max_length=20, choices=DOC_TYPES)
    content = models.TextField()
    is_active = models.BooleanField(default=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    chroma_indexed = models.BooleanField(default=False)

    def __str__(self):
        return self.title