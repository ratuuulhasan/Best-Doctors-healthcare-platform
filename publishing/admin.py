from django.contrib import admin
from django.db.models import Sum
from .ads import Advertisement, AdvertisementDay
from .models import Article, Category, Contact, NavigationLink, Setting, Subscriber


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "published", "updated")
    list_filter = ("kind", "published", "category")
    search_fields = ("name", "name_bn", "slug", "body")


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "subject", "created")
    search_fields = ("name", "email", "subject", "message")
    readonly_fields = ("name", "email", "phone", "subject", "message", "created")


admin.site.register([Category, Subscriber, Setting, NavigationLink])


@admin.register(Advertisement)
class AdvertisementAdmin(admin.ModelAdmin):
    list_display = ("title", "advertiser", "placement", "active", "starts", "ends", "priority", "impressions", "clicks")
    list_filter = ("active", "placement")
    search_fields = ("title", "title_bn", "advertiser")
    readonly_fields = ("impressions", "clicks")

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            total_impressions=Sum("daily__impressions", default=0),
            total_clicks=Sum("daily__clicks", default=0),
        )

    @admin.display(ordering="total_impressions", description="Served impressions")
    def impressions(self, obj):
        return getattr(obj, "total_impressions", 0)

    @admin.display(ordering="total_clicks", description="Destination clicks")
    def clicks(self, obj):
        return getattr(obj, "total_clicks", 0)


@admin.register(AdvertisementDay)
class AdvertisementDayAdmin(admin.ModelAdmin):
    list_display = ("day", "advertisement", "impressions", "clicks")
    list_select_related = ("advertisement",)
    list_filter = ("advertisement__placement", "day")
    ordering = ("-day",)
    readonly_fields = ("advertisement", "day", "impressions", "clicks")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
