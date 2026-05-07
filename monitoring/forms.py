from django import forms
from .models import Sensor, SensorType, MaintenanceWindow, CustomCheck
from .utils import SENSOR_CHECKS


class SensorForm(forms.ModelForm):
    class Meta:
        model = Sensor
        fields = ['name', 'device', 'sensor_type', 'port', 'frequency', 'is_active', 'paused_until',
                  'use_custom_thresholds', 'threshold_direction', 'warning_threshold', 'down_threshold',
                  'snmp_oid', 'snmp_community', 'custom_check']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Ping Check'}),
            'device': forms.Select(attrs={'class': 'form-select'}),
            'port': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 65535, 'placeholder': 'Optional · uses sensor-type default if blank'}),
            'frequency': forms.NumberInput(attrs={'class': 'form-control', 'min': 10}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'paused_until': forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'}),
            'use_custom_thresholds': forms.CheckboxInput(),
            'threshold_direction': forms.Select(attrs={'class': 'form-select'}),
            'warning_threshold': forms.NumberInput(attrs={'class': 'form-control', 'step': 'any', 'placeholder': 'e.g. 80 (above → warning)'}),
            'down_threshold': forms.NumberInput(attrs={'class': 'form-control', 'step': 'any', 'placeholder': 'e.g. 95 (above → down)'}),
            'snmp_oid': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 1.3.6.1.2.1.1.1.0 — SNMP_GET only'}),
            'snmp_community': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'public — SNMP_GET only'}),
            'custom_check': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        types = SensorType.objects.all().order_by('category', 'label')
        choices = [(t.code, f'{t.label}  ·  {t.get_category_display()}') for t in types]
        self.fields['sensor_type'] = forms.ChoiceField(
            choices=choices,
            widget=forms.Select(attrs={'class': 'form-select'}),
            label='Sensor type',
        )


class SensorTypeForm(forms.ModelForm):
    class Meta:
        model = SensorType
        fields = ['code', 'label', 'category', 'default_port', 'check_handler', 'description']
        widgets = {
            'code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. my_health_check'}),
            'label': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. My Health Check'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'default_port': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 65535, 'placeholder': 'Optional'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Build dropdown labelled with the type's full label (so users can see what each handler does)
        builtins = SensorType.objects.filter(is_builtin=True).order_by('category', 'label')
        choices = [('', '— same as code (advanced) —')]
        for t in builtins:
            choices.append((t.code, f'{t.code}  ·  {t.label}'))
        # Add any registered handlers without a matching SensorType (defensive)
        seen = {c[0] for c in choices}
        for k in sorted(SENSOR_CHECKS):
            if k not in seen:
                choices.append((k, k))
        self.fields['check_handler'] = forms.ChoiceField(
            choices=choices, required=False,
            widget=forms.Select(attrs={'class': 'form-select'}),
            label='Backing check handler',
            help_text='Pick the engine that drives this type. Required for custom types unless your code already matches a built-in handler.',
        )

    def clean_code(self):
        code = self.cleaned_data['code'].strip()
        # Lock builtin codes from being changed when editing
        if self.instance.pk and self.instance.is_builtin and code != self.instance.code:
            raise forms.ValidationError('Built-in sensor types cannot have their code changed.')
        return code

    def clean(self):
        cleaned = super().clean()
        # The effective handler must resolve to a registered check function,
        # otherwise the resulting sensors will perpetually return 'unknown'.
        handler = cleaned.get('check_handler') or cleaned.get('code')
        if handler and handler not in SENSOR_CHECKS:
            self.add_error(
                'check_handler',
                f'"{handler}" is not a registered check function — sensors of this type would never run. '
                f'Pick a handler from the dropdown.'
            )
        return cleaned


class CustomCheckForm(forms.ModelForm):
    class Meta:
        model = CustomCheck
        fields = ['name', 'description', 'enabled', 'code']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. external_api_health'}),
            'description': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'What this check does'}),
            'enabled': forms.CheckboxInput(),
            'code': forms.Textarea(attrs={'class': 'form-control', 'rows': 18, 'spellcheck': 'false', 'style': 'font-family: JetBrains Mono, monospace; font-size: 12px;'}),
        }


class MaintenanceWindowForm(forms.ModelForm):
    class Meta:
        model = MaintenanceWindow
        fields = ['title', 'reason', 'starts_at', 'ends_at', 'device', 'sensor', 'suppress_checks']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. DB cluster patch window'}),
            'reason': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Optional notes'}),
            'starts_at': forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'}),
            'ends_at': forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'}),
            'device': forms.Select(attrs={'class': 'form-select'}),
            'sensor': forms.Select(attrs={'class': 'form-select'}),
            'suppress_checks': forms.CheckboxInput(),
        }

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('starts_at') and cleaned.get('ends_at'):
            if cleaned['starts_at'] >= cleaned['ends_at']:
                self.add_error('ends_at', 'End must be after start.')
        if not (cleaned.get('device') or cleaned.get('sensor')):
            raise forms.ValidationError('Pick a device or a sensor (or both) for the window to apply to.')
        return cleaned
