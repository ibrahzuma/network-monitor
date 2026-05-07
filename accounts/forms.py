from django import forms
from .models import SystemSetting, User


class SystemSettingForm(forms.ModelForm):
    class Meta:
        model = SystemSetting
        fields = ['ntp_source', 'country', 'custom_ntp_server', 'timezone']
        widgets = {
            'ntp_source': forms.Select(attrs={'class': 'form-select'}),
            'country': forms.Select(attrs={'class': 'form-select'}),
            'custom_ntp_server': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. time.google.com or 10.0.0.5'}),
            'timezone': forms.Select(attrs={'class': 'form-select'}),
        }

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('ntp_source') == 'custom' and not (cleaned.get('custom_ntp_server') or '').strip():
            self.add_error('custom_ntp_server', 'Required when "Custom NTP server" is selected.')
        return cleaned


class UserCreateForm(forms.ModelForm):
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'autocomplete': 'new-password'}),
        min_length=8, required=True,
        help_text='Minimum 8 characters.',
    )

    class Meta:
        model = User
        fields = ['username', 'email', 'role', 'is_active']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control', 'autocomplete': 'off'}),
            'email':    forms.EmailInput(attrs={'class': 'form-control', 'autocomplete': 'off'}),
            'role':     forms.Select(attrs={'class': 'form-select'}),
            'is_active': forms.CheckboxInput(),
        }

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
        return user


class UserUpdateForm(forms.ModelForm):
    new_password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'autocomplete': 'new-password'}),
        required=False, min_length=8,
        help_text='Leave blank to keep the existing password.',
    )

    class Meta:
        model = User
        fields = ['username', 'email', 'role', 'is_active']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'email':    forms.EmailInput(attrs={'class': 'form-control'}),
            'role':     forms.Select(attrs={'class': 'form-select'}),
            'is_active': forms.CheckboxInput(),
        }

    def save(self, commit=True):
        user = super().save(commit=False)
        new_pwd = self.cleaned_data.get('new_password')
        if new_pwd:
            user.set_password(new_pwd)
        if commit:
            user.save()
        return user
