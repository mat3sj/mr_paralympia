from django.contrib import admin

from medals.models import Award


@admin.register(Award)
class AwardAdmin(admin.ModelAdmin):
    list_display = ['participant', 'medal_name', 'level', 'awarded_on', 'emailed_at', 'is_revoked']
    list_editable = ['is_revoked']
    list_filter = ['participant__challenge', 'is_revoked', 'medal_key']
    list_select_related = ['participant__user', 'participant__challenge']
    search_fields = ['participant__user__first_name', 'participant__user__last_name', 'participant__user__nickname']

    @admin.display(description='medal', ordering='medal_key')
    def medal_name(self, award):
        return award.title if award.medal else award.medal_key
