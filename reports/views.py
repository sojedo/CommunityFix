from django.shortcuts import redirect, render, get_object_or_404
from .forms import ReportForm
from .models import Report, ReportUpdate
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.db.models import Count
from accounts.decorators import admin_required

@login_required
def submit_report(request):

    if request.method == 'POST':
        form = ReportForm(request.POST, request.FILES)

        if form.is_valid():
            report = form.save(commit=False)
            report.reporter = request.user
            report.save()
            
            print("CREATING REPORT HISTORY")

            ReportUpdate.objects.create(
                report=report,
                status=report.status,
                changed_by=request.user
            )
            return redirect('submit_report')

    else:
        form = ReportForm()

    return render(
        request,
        'reports/submit_report.html',
        {'form': form}
    )

@login_required
def my_reports(request):
    reports = request.user.reports.all()
    
    return render(
    request,
    'reports/my_reports.html',
    {'reports': reports}
)

@login_required
def officer_reports(request):
    reports = Report.objects.filter(
        assigned_officer=request.user,
        status__in=['assigned', 'in_progress']
    )
    return render(
        request,
        'reports/officer_reports.html',
        {'reports': reports}
    )

@login_required
@require_POST
def update_report_status(request, report_id):
    report = get_object_or_404(
        Report,
        id=report_id,
        assigned_officer=request.user
    )

    if report.status == 'assigned':
        report.status = 'in_progress'
        report.save()
        
        ReportUpdate.objects.create(
        report=report,
        status=report.status,
        changed_by=request.user
    )

    elif report.status == 'in_progress':
        report.status = 'pending_verification'
        report.save()
        
        ReportUpdate.objects.create(
        report=report,
        status=report.status,
        changed_by=request.user
    )

    return redirect('officer_reports')

@admin_required
def admin_dashboard(request):

    total_reports = Report.objects.count()
    reports = Report.objects.select_related(
        'category',
        'reporter',
        'assigned_officer'
    ).order_by('-date_reported')
    status = request.GET.get('status')

    if status:
        reports = reports.filter(status=status)

    submitted_reports = Report.objects.filter(
        status='submitted'
    ).count()

    pending_verification = Report.objects.filter(
        status='pending_verification'
    ).count()

    resolved_reports = Report.objects.filter(
        status='resolved'
    ).count()

    return render(
        request,
        'reports/admin_dashboard.html',
        {
            'total_reports': total_reports,
            'submitted_reports': submitted_reports,
            'pending_verification': pending_verification,
            'resolved_reports': resolved_reports,
            'reports': reports,
        }
    )
@admin_required
def report_details(request, report_id):

    report = get_object_or_404(
        Report.objects.select_related(
            'category',
            'reporter',
            'assigned_officer'
        ).prefetch_related(
            'updates__changed_by'
        ),
        id=report_id
    )

    return render(
        request,
        'reports/report_details.html',
        {'report': report}
    )