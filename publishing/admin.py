from django.contrib import admin
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.html import format_html
from .models import Article, Category, Contact, NavigationLink, Setting, Subscriber, WebsiteNotice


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


class PublicationFilter(admin.SimpleListFilter):
    title = "Publication status"
    parameter_name = "publication"

    def lookups(self, request, model_admin):
        return [(key, key) for key in WebsiteNotice.states()]

    def queryset(self, request, queryset):
        condition = WebsiteNotice.states().get(self.value())
        return queryset.filter(condition) if condition else queryset


@admin.register(WebsiteNotice)
class NoticeAdmin(admin.ModelAdmin):
    list_display = ("title", "kind", "status", "priority", "publish_at", "expires_at", "created_by")
    list_filter = (PublicationFilter, "kind")
    list_select_related = ("created_by",)
    search_fields = ("title", "title_bn", "message", "message_bn")
    readonly_fields = ("preview", "created_by", "created_at", "updated_at")
    actions = ("publish", "unpublish")
    save_on_top = True

    class Media:
        css = {"all": ("footer.css", "vendor/bootstrap-icons.min.css")}

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    @admin.display(description="Saved preview · English / বাংলা")
    def preview(self, obj):
        if not obj.pk:
            return "Save an inactive notice and continue editing to preview it."
        return format_html("{}{}", *(render_to_string("publishing/notice.html", {
            "notice": obj, "lang": lang, "preview": True,
        }) for lang in ("en", "bn")))

    @admin.action(permissions=["change"], description="Publish now (except expired notices)")
    def publish(self, request, queryset):
        now = timezone.now()
        count = queryset.exclude(expires_at__lte=now).update(active=True, publish_at=now, updated_at=now)
        self.message_user(request, f"Published {count} notices.")

    @admin.action(permissions=["change"], description="Unpublish")
    def unpublish(self, request, queryset):
        count = queryset.update(active=False, updated_at=timezone.now())
        self.message_user(request, f"Unpublished {count} notices.")
