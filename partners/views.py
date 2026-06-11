from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _

from .forms import PartnerForm
from .models import Partner


@login_required
def partner_list(request):
    partners = Partner.objects.all()
    return render(request, 'partners/partner_list.html', {'partners': partners})


@login_required
def partner_create(request):
    form = PartnerForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, _('Partner saved successfully.'))
        return redirect('partner_list')
    return render(request, 'form.html', {'form': form, 'title': _('Add Partner')})


@login_required
def partner_edit(request, pk):
    partner = get_object_or_404(Partner, pk=pk)
    form = PartnerForm(request.POST or None, instance=partner)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, _('Partner updated successfully.'))
        return redirect('partner_list')
    return render(request, 'form.html', {'form': form, 'title': _('Edit Partner')})


@login_required
def partner_delete(request, pk):
    partner = get_object_or_404(Partner, pk=pk)
    if request.method == 'POST':
        try:
            partner.delete()
            messages.success(request, _('Partner deleted successfully.'))
        except ProtectedError:
            partner.is_active = False
            partner.save(update_fields=['is_active'])
            messages.warning(request, _('Partner could not be deleted because it is linked to other records. It has been deactivated instead.'))
        return redirect('partner_list')
    return render(request, 'form.html', {'title': _('Delete Partner?'), 'is_delete': True})

# Create your views here.
