from django.contrib import admin

from newsletters.models import SentNewsletter


@admin.register(SentNewsletter)
class SentNewsletterAdmin(admin.ModelAdmin):
    list_display = ['user', 'kind', 'first_date', 'is_skipped', 'created_at']
    list_filter = ['kind', 'is_skipped']
    search_fields = ['user__email', 'user__first_name', 'user__last_name']
