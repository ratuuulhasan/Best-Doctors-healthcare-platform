from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify

from directory.models import Department, Specialty
from .seed_bangladesh_directory import DEPARTMENTS_AND_SPECIALTIES


class Command(BaseCommand):
    help = "Add missing specialties without replacing existing records or doctor links."

    @transaction.atomic
    def handle(self, *args, **options):
        existing = {
            key for name, slug in Specialty.objects.values_list("name", "slug")
            for key in (slugify(name), slug.casefold())
        }
        aliases = {
            "medicine": "general-medicine", "dentistry": "dental",
            "pulmonology": "chest-medicine", "orthopedics": "orthopaedics",
        }
        added = 0
        for group, group_bn, entries in DEPARTMENTS_AND_SPECIALTIES:
            for name, name_bn in entries:
                slug = slugify(name)
                if slug in existing or aliases.get(slug) in existing:
                    continue
                department, _ = Department.objects.get_or_create(
                    slug=slugify(group), defaults={"name": group, "name_bn": group_bn}
                )
                _, created = Specialty.objects.get_or_create(
                    slug=slug, defaults={"name": name, "name_bn": name_bn, "department": department}
                )
                added += int(created)
        self.stdout.write(f"Specialties added: {added}")
