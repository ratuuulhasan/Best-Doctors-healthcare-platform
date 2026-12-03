from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from billing.permissions import doctor_rights
from .models import Doctor, ProfileEntry


class EntryForm(forms.ModelForm):
    class Meta:
        model = ProfileEntry
        fields = ("kind", "name", "name_bn", "description", "description_bn", "year", "chamber", "fee", "url")


@login_required
def entries(request, pk=None):
    doctor = get_object_or_404(Doctor, owner=request.user, status="approved", active=True)
    entry = get_object_or_404(ProfileEntry, doctor=doctor, pk=pk) if pk else ProfileEntry(doctor=doctor)
    form = EntryForm(request.POST if request.method == "POST" else None, instance=entry)
    form.fields["chamber"].queryset = doctor.chambers.filter(active=True)
    if "enhanced_profile" not in doctor_rights(doctor):
        form.fields["kind"].choices = [(k,v) for k,v in ProfileEntry.Kind.choices if k not in ("video","procedure")]
        if entry.kind in ("video","procedure"):
            raise PermissionDenied
    if form.is_valid():
        change = form.save(commit=False)
        change.published = False
        change.save()
        return redirect("owner-entries")
    return render(request, "directory/owner_entries.html", {"form":form, "entries":doctor.profile_entries.all()})
