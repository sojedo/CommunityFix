from django import forms
from .models import Report
from django.contrib.auth import get_user_model

class ReportForm(forms.ModelForm):
    class Meta:
        model = Report
        fields = [
            'title',
            'description',
            'location',
            'category',
            'image',
        ]
class AssignOfficerForm(forms.ModelForm):

    class Meta:
        model = Report
        fields = ['assigned_officer']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        User = get_user_model()

        self.fields['assigned_officer'].queryset = User.objects.filter(
            role='officer'
        )
class RejectReportForm(forms.ModelForm):

    class Meta:
        model = Report
        fields = ['rejection_reason']

    def clean_rejection_reason(self):
        reason = self.cleaned_data.get('rejection_reason')

        if not reason or not reason.strip():
            raise forms.ValidationError(
                'A rejection reason is required.'
            )

        return reason

class VerificationForm(forms.Form):

    ACTION_CHOICES = [
        ('resolve', 'Approve Resolution'),
        ('return', 'Request Further Work'),
    ]

    verification_choice = forms.ChoiceField(
        choices=ACTION_CHOICES,
        widget=forms.RadioSelect
    )

    comment = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'rows': 3}),
        label='Reason for requesting further work'
    )

    def clean(self):
        cleaned_data = super().clean()

        choice = cleaned_data.get('verification_choice')
        comment = cleaned_data.get('comment', '').strip()

        if choice == 'return' and not comment:
            self.add_error(
                'comment',
                'Please explain what further work is required.'
            )

        return cleaned_data