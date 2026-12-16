from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from accounts.emails import send_approval_email
from accounts.models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    ordering = ['-date_joined']
    list_display = ['email', 'first_name', 'last_name', 'birth_year', 'is_approved', 'date_joined']
    list_filter = ['is_approved', 'is_staff', 'is_active']
    search_fields = ['email', 'first_name', 'last_name']
    actions = ['approve']
    fieldsets = [
        (None, {'fields': ['email', 'password']}),
        ('Profile', {'fields': ['first_name', 'last_name', 'nickname', 'birth_year', 'hometown', 'job', 'hobbies', 'photo', 'language']}),
        ('Contact', {'fields': ['contact_method', 'phone']}),
        ('Access', {'fields': ['is_approved', 'is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions']}),
        ('Dates', {'fields': ['last_login', 'date_joined']}),
    ]
    add_fieldsets = [
        (None, {'classes': ['wide'], 'fields': ['email', 'password1', 'password2']}),
    ]

    @admin.action(description='Approve selected users')
    def approve(self, request, queryset):
        users = list(queryset.filter(is_approved=False))
        for user in users:
            user.is_approved = True
            user.save(update_fields=['is_approved'])
            send_approval_email(user)
        self.message_user(request, f'Users approved: {len(users)}.')
