"""Doctor workspace. Listing eligibility stays with the directory and billing models."""
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone

from accounts.onboarding import legacy_doctor_signup, listing_plans, plan_content
from accounts.rbac import is_doctor
from billing.models import PlanRequest, Subscription
from care.models import Appointment, Notification, Review
from directory.models import Doctor, DoctorProfileCompletion
from publishing.i18n import get_lang


def doctor_menu(request):
    if hasattr(request, '_doctor_menu'):
        return request._doctor_menu
    user = request.user
    if not is_doctor(user):
        return None
    bn = get_lang(request) == 'bn'

    def tr(en, bangla):
        return bangla if bn else en

    doctor = Doctor.objects.select_related('specialty').filter(owner=user).first()
    ready = bool(doctor and Doctor.public().filter(pk=doctor.pk).exists())
    approved = bool(doctor and doctor.active and doctor.status == 'approved')
    checkout = bool(doctor and doctor.status == 'inactive' and doctor.awaiting_woo_payment())
    selected = listing_plans().filter(pk=user.onboarding_plan_id).first() if user.onboarding_plan_id else None
    if not doctor and request.session.get(f"doctor_plan_{user.pk}"):
        selected = listing_plans().filter(pk=request.session[f"doctor_plan_{user.pk}"]).first() or selected
    name = (doctor.name_bn if bn and doctor else '') or (doctor.name if doctor else user.get_full_name()) or user.username
    stage = 1
    verify = not doctor and (user.awaiting_activation or legacy_doctor_signup(user))
    if verify:
        stage = 2 if selected else 1
        status = tr('Verify email', 'ইমেইল যাচাই করুন') if selected else tr('Choose plan', 'প্ল্যান নির্বাচন')
    elif not doctor:
        if selected:
            stage = 2
        status = tr('Profile incomplete', 'প্রোফাইল অসম্পূর্ণ') if selected else tr('Choose a plan', 'প্ল্যান বেছে নিন')
    else:
        stage = 3 if checkout else 4
        status = {
            'pending': tr('Under review', 'পর্যালোচনাধীন'),
            'approved': tr('Approved', 'অনুমোদিত'),
            'rejected': tr('Rejected', 'আবেদন গৃহীত হয়নি'),
            'suspended': tr('Suspended', 'স্থগিত'),
            'inactive': tr('Inactive', 'নিষ্ক্রিয়'),
        }.get(doctor.status, doctor.status)
        if checkout:
            status = tr('Awaiting payment', 'পেমেন্টের অপেক্ষায়')
        elif doctor.status == 'pending' and doctor.review_note_type == 'correction':
            status = tr('Corrections requested', 'সংশোধন প্রয়োজন')
        elif doctor.status == 'approved' and not ready:
            status = tr('Listing inactive', 'প্রোফাইল নিষ্ক্রিয়')
        elif ready:
            stage = 5
    home = reverse('dashboard')
    links = [(home, 'grid', tr('Dashboard', 'ড্যাশবোর্ড'))]
    if doctor or selected:
        links.append((reverse('doctor-my-profile'), 'person', tr('My Profile', 'আমার প্রোফাইল')))
    if ready:
        links.extend([
            (home+'#visits', 'calendar2-check', tr('Appointments', 'অ্যাপয়েন্টমেন্ট')),
            (home+'?show=online#visits', 'camera-video', tr('Online consultations', 'অনলাইন পরামর্শ')),
            (reverse('chambers'), 'hospital', tr('Chambers & schedules', 'চেম্বার ও সময়সূচি')),
            (reverse('leave'), 'calendar-minus', tr('Leave dates', 'ছুটির দিন')),
            (doctor.get_absolute_url(), 'person-badge', tr('Public profile', 'পাবলিক প্রোফাইল')),
            ('/dashboard/profile/', 'pencil-square', tr('Edit profile', 'প্রোফাইল সম্পাদনা')),
        ])
    links += [
        (home+'#plan', 'wallet2', tr('Subscription & plan', 'সাবস্ক্রিপশন ও প্ল্যান')),
        (reverse('notification-inbox'), 'bell', tr('Notifications', 'বিজ্ঞপ্তি')),
        ('/accounts/profile/', 'person-gear', tr('Account settings', 'অ্যাকাউন্ট সেটিংস')),
        (reverse('password_change'), 'key', tr('Change password', 'পাসওয়ার্ড বদলান')),
    ]
    notes = Notification.objects.filter(user=user)
    request._doctor_menu = dict(doctor=doctor, name=name, status=status, ready=ready,
        approved=approved, verify=verify, stage=stage, selected=selected, checkout=checkout, links=links,
        unread=notes.filter(read_at__isnull=True).count())
    return request._doctor_menu


def workspace(request):
    menu = doctor_menu(request)
    doctor = menu['doctor']
    lang = get_lang(request)

    def tr(en, bn):
        return bn if lang == 'bn' else en

    steps = [(0, tr('Account created', 'অ্যাকাউন্ট তৈরি')), (1, tr('Choose plan', 'প্ল্যান নির্বাচন')),
             (2, tr('Profile & documents', 'প্রোফাইল ও নথি'))]
    if menu['verify']:
        steps.insert(2, (2, tr('Verify email', 'ইমেইল যাচাই')))
        steps[3:] = [(n + 1, title) for n, title in steps[3:]]
    if menu['checkout']:
        steps.append((3, tr('Plan payment', 'প্ল্যানের পেমেন্ট')))
    steps.append((4, tr('Admin approval', 'অ্যাডমিনের অনুমোদন')))
    ctx = dict(steps=steps, doctor=doctor, notes=Notification.objects.filter(
        user=request.user).order_by('-created')[:4])
    plan = menu['selected']
    if not doctor and plan and not menu['verify']:
        from directory.profile_completion import review_application
        from directory.profile_forms import STEPS
        draft = DoctorProfileCompletion.objects.filter(owner=request.user, doctor=None).first()
        if draft:
            _, incomplete, _ = review_application(draft, lang)
            ctx['progress'] = {'done': len(STEPS) - len(incomplete), 'total': len(STEPS)}
    if doctor:
        term = Subscription.active().filter(doctor=doctor).select_related('plan').order_by('-starts', '-pk').first()
        ctx['term'] = term
        if term:
            plan = term.plan
        else:
            ctx['expired'] = Subscription.objects.filter(doctor=doctor, expires__lte=timezone.now()).order_by('-expires').first()
            if menu['ready']:
                plan = listing_plans().filter(code='basic').first()
        ctx['checkout_link'] = PlanRequest.quoted().filter(doctor=doctor).exists()
    if plan:
        ctx['plan_info'] = plan_content(plan.code, plan, lang) if plan.code in ('basic','standard','pro') else {'title': plan.label}
    if menu['ready']:
        now = timezone.now()
        ctx['now'] = now
        today = timezone.localdate()
        active = Q(status__in=['pending', 'confirmed'])
        online = Q(consultation__in=Appointment.ONLINE_TYPES)
        filters = {
            'today': (tr('Today','আজ'), Q(start__date=today)),
            'upcoming': (tr('Upcoming','আসন্ন'), active & Q(start__gt=now)),
            'pending': (tr('Pending','অপেক্ষমাণ'), Q(status='pending')),
            'completed': (tr('Completed','সম্পন্ন'), Q(status='completed')),
            'cancelled': (tr('Cancelled','বাতিল'), Q(status='cancelled')),
            'physical': (tr('In person','চেম্বারে'), ~online),
            'online': (tr('Online','অনলাইন'), online),
        }
        rows = Appointment.objects.filter(chamber__doctor=doctor)
        stats = rows.aggregate(**{key: Count('pk', filter=f) for key, (_, f) in filters.items()},
            collected=Sum('payment__amount', filter=Q(payment__status='settled', payment__currency='BDT'), default=0))
        selected = request.GET.get('show','')
        if selected not in filters:
            selected = ''
        ctx['filters'] = [(key, label, stats[key]) for key,(label,_) in filters.items()]
        ctx['metrics'] = [(key, label, stats[key]) for key,(label,_) in filters.items()
                          if key in ('today','upcoming','pending','completed','online')]
        ctx['collected'] = stats['collected']
        ctx['selected'] = selected
        if selected:
            rows = rows.filter(filters[selected][1])
        rows = rows.select_related('chamber__hospital','payment','session').order_by(
            'start' if selected in ('today','upcoming') else '-start','pk')
        ctx['visits'] = Paginator(rows, 15).get_page(request.GET.get('page'))
        ctx['online_visits'] = [a for a in Appointment.objects.filter(
            online, chamber__doctor=doctor, status='confirmed'
        ).exclude(session__is_active=False).select_related('payment').order_by('start')[:10] if a.can_join_online]
        ctx['next_visits'] = Appointment.objects.filter(active, chamber__doctor=doctor,
            start__gte=now).select_related('chamber').order_by('start')[:5]
        ctx['chambers'] = doctor.chambers.filter(active=True).prefetch_related('schedules')
        ctx['reviews'] = Review.objects.filter(doctor=doctor).order_by('-pk')[:10]
    return render(request, 'doctor/workspace.html', ctx)
