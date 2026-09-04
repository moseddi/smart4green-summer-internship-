from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.conf import settings
from django.urls import reverse
import secrets
from django.core.paginator import Paginator
from django.db.models import Q

from .models import User


ROLE_REDIRECT = {
    'admin': '/users/dashboard/admin/',
    'professor': '/users/dashboard/professor/',
    'student': '/users/dashboard/student/',
}


def landing_page(request):
    """Public landing page shown at /"""
    if request.user.is_authenticated:
        return redirect(ROLE_REDIRECT.get(request.user.role, '/users/dashboard/student/'))
    return render(request, 'landing.html')


def login_view(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        user = authenticate(request, username=email, password=password)
        if user:
            login(request, user)
            return redirect(ROLE_REDIRECT.get(user.role, '/'))
        return render(request, 'login.html', {'error': 'Identifiants invalides'})
    return render(request, 'login.html')


def register_view(request):
    if request.method == 'POST':
        full_name = request.POST.get('full_name')
        email = request.POST.get('email')
        password = request.POST.get('password')
        password_confirm = request.POST.get('password_confirm')
        field_of_study = request.POST.get('field_of_study', 'informatique')

        if password != password_confirm:
            return render(request, 'register.html', {'error': 'Les mots de passe ne correspondent pas'})

        if User.objects.filter(email=email).exists():
            return render(request, 'register.html', {'error': 'Cet email est déjà utilisé'})

        User.objects.create_user(
            email=email,
            password=password,
            full_name=full_name,
            role='student',
            field_of_study=field_of_study
        )
        return redirect('login')

    return render(request, 'register.html')


def logout_view(request):
    logout(request)
    return redirect('login')


from django.views.decorators.cache import never_cache


@never_cache
@login_required
def dashboard_student(request):
    return render(request, 'dashboards/student.html', {
        'user': request.user,
        'reports': request.user.reports.order_by('-uploaded_at')
    })


@login_required
def dashboard_professor(request):
    if request.user.role not in ['professor', 'admin']:
        return redirect('dashboard_student')

    from reports.models import PFEReport
    from analysis.models import AIAnalysis
    from django.db.models import Avg

    selected_domain = request.GET.get('domain', 'all')
    selected_type = request.GET.get('type', 'pfe')
    selected_scope = request.GET.get('scope', 'mine')

    from django.db.models import Q

    reports = PFEReport.objects.all()

    # Scope filter: Show reports assigned to this professor or unassigned
    if selected_scope == 'mine' and request.user.role == 'professor':
        reports = reports.filter(Q(supervisor=request.user) | Q(supervisor__isnull=True))

    if selected_type and selected_type != 'all':
        reports = reports.filter(report_type=selected_type)

    if selected_domain and selected_domain != 'all':
        reports = reports.filter(domain=selected_domain)

    reports = reports.order_by('-uploaded_at')

    total_students = User.objects.filter(role='student').count()
    my_students_count = PFEReport.objects.filter(supervisor=request.user).values('student').distinct().count()
    total_analyzed = PFEReport.objects.filter(status='analyzed').count()
    avg_score = AIAnalysis.objects.aggregate(Avg('global_score'))['global_score__avg']

    return render(request, 'dashboards/professor.html', {
        'user': request.user,
        'reports': reports,
        'selected_domain': selected_domain,
        'selected_type': selected_type,
        'selected_scope': selected_scope,
        'total_students': total_students,
        'my_students_count': my_students_count,
        'total_analyzed': total_analyzed,
        'avg_score': round(avg_score, 1) if avg_score else 0.0,
    })


@login_required
def dashboard_admin(request):
    return render(request, 'dashboards/admin.html', {
        'user': request.user,
        'professor_count': User.objects.filter(role='professor').count(),
        'student_count': User.objects.filter(role='student').count(),
        'professors': User.objects.filter(role='professor').order_by('-created_at'),
        'students': User.objects.filter(role='student').order_by('-created_at'),
    })


@login_required
def create_professor(request):
    if request.user.role != 'admin':
        return redirect('dashboard_admin')
    
    if request.method == 'POST':
        email = request.POST.get('email')
        full_name = request.POST.get('full_name')
        
        if User.objects.filter(email=email).exists():
            return render(request, 'dashboards/admin.html', {
                'user': request.user,
                'professor_count': User.objects.filter(role='professor').count(),
                'student_count': User.objects.filter(role='student').count(),
                'professors': User.objects.filter(role='professor').order_by('-created_at'),
                'students': User.objects.filter(role='student').order_by('-created_at'),
                'error': 'Email déjà utilisé'
            })
        
        temp_password = secrets.token_urlsafe(8)
        
        User.objects.create_user(
            email=email,
            password=temp_password,
            full_name=full_name,
            role='professor'
        )
        
        try:
            send_mail(
                subject='Votre compte PFE Analyser',
                message=f'Bonjour {full_name},\n\n'
                        f'Votre compte professeur a été créé.\n\n'
                        f'Email: {email}\n'
                        f'Mot de passe temporaire: {temp_password}\n\n'
                        f'Connectez-vous: http://127.0.0.1:8000/users/login/\n'
                        f'Cliquez "Mot de passe oublié" pour changer votre mot de passe.',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )
        except:
            pass
        
        return render(request, 'dashboards/admin.html', {
            'user': request.user,
            'professor_count': User.objects.filter(role='professor').count(),
            'student_count': User.objects.filter(role='student').count(),
            'professors': User.objects.filter(role='professor').order_by('-created_at'),
            'students': User.objects.filter(role='student').order_by('-created_at'),
            'success': f'Professeur créé. Email envoyé à {email}'
        })
    
    return redirect('dashboard_admin')




@login_required
def dashboard_admin(request):
    # Search
    search_query = request.GET.get('search', '')
    
    professors = User.objects.filter(role='professor')
    students = User.objects.filter(role='student')
    
    if search_query:
        professors = professors.filter(
            Q(full_name__icontains=search_query) | 
            Q(email__icontains=search_query)
        )
        students = students.filter(
            Q(full_name__icontains=search_query) | 
            Q(email__icontains=search_query)
        )
    
    # Pagination
    prof_page = request.GET.get('prof_page', 1)
    stud_page = request.GET.get('stud_page', 1)
    
    prof_paginator = Paginator(professors, 10)  # 10 per page
    stud_paginator = Paginator(students, 10)
    
    professors_page = prof_paginator.get_page(prof_page)
    students_page = stud_paginator.get_page(stud_page)
    
    return render(request, 'dashboards/admin.html', {
        'user': request.user,
        'professor_count': User.objects.filter(role='professor').count(),
        'student_count': User.objects.filter(role='student').count(),
        'professors': professors_page,
        'students': students_page,
        'search_query': search_query,
    })