from django import forms
from .models import NotificationSetting


class NotificationSettingForm(forms.ModelForm):
    class Meta:
        model = NotificationSetting
        fields = ['name', 'channel_type', 'email', 'webhook_url', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Optional label e.g. "On-call Slack"'}),
            'channel_type': forms.Select(attrs={'class': 'form-select'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'admin@example.com'}),
            'webhook_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://hooks.slack.com/services/... or any HTTPS endpoint'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def clean(self):
        cleaned = super().clean()
        ch = cleaned.get('channel_type')
        if ch == 'email' and not cleaned.get('email'):
            self.add_error('email', 'Required for the Email channel.')
        if ch in ('slack', 'webhook') and not cleaned.get('webhook_url'):
            self.add_error('webhook_url', f'Required for the {ch.title()} channel.')
        return cleaned
