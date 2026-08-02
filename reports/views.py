import pdfplumber
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.conf import settings
from .models import PFEReport


@login_required
def upload_report(request):
    if request.user.role != 'student':
        return redirect('dashboard_student')
    
    if request.method == 'POST':
        title = request.POST.get('title')
        pdf = request.FILES.get('pdf_file')
        
        if not pdf or not pdf.name.endswith('.pdf'):
            return render(request, 'dashboards/student.html', {
                'user': request.user,
                'error': 'Veuillez uploader un fichier PDF'
            })
        
        # Save report
        report = PFEReport.objects.create(
            student=request.user,
            title=title,
            pdf_file=pdf,
            status='uploaded'
        )
        
        # Extract text and count pages
        try:
            with pdfplumber.open(report.pdf_file.path) as pdf_doc:
                report.page_count = len(pdf_doc.pages)
                
                # Extract all text
                full_text = ""
                for page in pdf_doc.pages:
                    text = page.extract_text()
                    if text:
                        full_text += text + "\n\n"
                
                report.extracted_text = full_text
                report.save()
                
        except Exception as e:
            report.delete()
            return render(request, 'dashboards/student.html', {
                'user': request.user,
                'error': f'Erreur lors de l\'extraction: {str(e)}'
            })
        
        return redirect('dashboard_student')
    
    return redirect('dashboard_student')


@login_required
def my_reports(request):
    reports = request.user.reports.order_by('-uploaded_at')
    return render(request, 'my_reports.html', {
        'user': request.user,
        'reports': reports
    })