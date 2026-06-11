from django import forms
from django.utils.translation import gettext_lazy as _

from .models import Partner


class PartnerForm(forms.ModelForm):
    class Meta:
        model = Partner
        fields = ['name', 'phone', 'address', 'type', 'notes', 'is_active']
        labels = {
            'name': _('Name'),
            'phone': _('Phone'),
            'address': _('Address'),
            'type': _('Type'),
            'notes': _('Notes'),
            'is_active': _('Active'),
        }
