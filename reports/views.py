from django.shortcuts import redirect, render, get_object_or_404
from .forms import ReportForm, AssignOfficerForm, RejectReportForm, VerificationForm
from .models import Report, ReportUpdate, Notification
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.db.models import Count
from accounts.decorators import admin_required
from django.db.models import Count, Prefetch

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
    reports = request.user.reports.prefetch_related(
        Prefetch(
            'updates',
            queryset=ReportUpdate.objects.filter(
                comment__isnull=False
            ).exclude(
                comment=''
            ).order_by('-created_at'),
            to_attr='commented_updates'
        )
    )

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
    form = AssignOfficerForm(instance=report)
    reject_form = RejectReportForm(instance=report)
    verification_form = VerificationForm()

    if request.method == 'POST':

        action = request.POST.get('action')
        print("POST ACTION:", action)

        if action == 'assign':
            form = AssignOfficerForm(request.POST, instance=report)

            if form.is_valid():

                if report.status != 'under_review':
                    form.add_error(
                        'assigned_officer',
                        'Only reports under review can be assigned.'
                    )

                else:
                    report = form.save(commit=False)
                    report.status = 'assigned'
                    report.save()
                    print("ASSIGNMENT BRANCH REACHED")
                    Notification.objects.create(
                        recipient=report.reporter,
                        report=report,
                        message=f'Your report "{report.title}" has been assigned to a Field Officer.'
                    )

                    ReportUpdate.objects.create(
                        report=report,
                        status='assigned',
                        changed_by=request.user
                    )
                    print("NOTIFICATION CREATED")
                    return redirect(
                        'report_details',
                        report_id=report.id
                    )

        elif action == 'reject':
            form = RejectReportForm(request.POST, instance=report)

            if form.is_valid():

                if report.status != 'under_review':
                    form.add_error(
                        'rejection_reason',
                        'Only reports under review can be rejected.'
                    )

                else:
                    report = form.save(commit=False)
                    report.status = 'rejected'
                    report.save()

                    Notification.objects.create(
                        recipient=report.reporter,
                        report=report,
                        message=f'Your report "{report.title}" has been rejected. Reason: {report.rejection_reason}'
                    )

                    ReportUpdate.objects.create(
                        report=report,
                        status='rejected',
                        changed_by=request.user
                    )

                    return redirect(
                        'report_details',
                        report_id=report.id
                    )
        elif action == 'verify':
            print("VERIFICATION POST:", request.POST)
            verification_form = VerificationForm(request.POST)
            
            print("POST DATA:", request.POST)
            print("FORM VALID:", verification_form.is_valid())
            print("FORM ERRORS:", verification_form.errors)

            if verification_form.is_valid():

                if report.status != 'pending_verification':
                    verification_form.add_error(
                        'verification_choice',
                        'Only reports pending verification can be reviewed.'
                    )

                else:
                    selected_action = verification_form.cleaned_data['verification_choice']
                    comment = verification_form.cleaned_data.get('comment', '').strip()
                    if selected_action == 'resolve':
                        report.status = 'resolved'

                    elif selected_action == 'return':
                        report.status = 'in_progress'

                    report.save()

                    if selected_action == 'return':
                        Notification.objects.create(
                            recipient=report.reporter,
                            report=report,
                            message=f'Further work is required on your report "{report.title}". Please check the administrator\'s comment.'
                        )

                    if selected_action == 'resolve':
                        Notification.objects.create(
                            recipient=report.reporter,
                            report=report,
                            message=f'Your report "{report.title}" has been resolved.'
                        )
                    ReportUpdate.objects.create(
                        report=report,
                        status=report.status,
                        changed_by=request.user,
                        comment=comment
                    )

                    return redirect(
                        'report_details',
                        report_id=report.id
                    )

    else:
        form = AssignOfficerForm(instance=report)
        reject_form = RejectReportForm(instance=report)
        
    return render(
        request,
        'reports/report_details.html',
        {
            'report': report,
            'form': form,
            'reject_form': reject_form,
            'verification_form': verification_form,
        }
    )

@login_required
def notifications(request):
    user_notifications = Notification.objects.filter(
        recipient=request.user
    )

    unread_count = user_notifications.filter(
        is_read=False
    ).count()

    return render(
        request,
        'reports/notifications.html',
        {
            'notifications': user_notifications,
            'unread_count': unread_count,
        }
    )

@login_required
@require_POST
def mark_notification_read(request, notification_id):

    notification = get_object_or_404(
        Notification,
        id=notification_id,
        recipient=request.user
    )

    notification.is_read = True
    notification.save()

    return redirect('notifications')