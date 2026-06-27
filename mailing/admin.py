from django.contrib import admin
from .models import Recipient, Message, Mailing, MailingAttempt


@admin.register(Recipient)
class RecipientAdmin(admin.ModelAdmin):
    list_display = ('email', 'full_name', 'created_at')
    search_fields = ('email', 'full_name')
    list_filter = ('created_at',)


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('subject', 'created_at')
    search_fields = ('subject', 'body')


@admin.register(Mailing)
class MailingAdmin(admin.ModelAdmin):
    list_display = ('id', 'message', 'status', 'start_time', 'end_time', 'is_active')
    list_filter = ('status', 'is_active', 'start_time')
    search_fields = ('message__subject',)
    filter_horizontal = ('recipients',)
    readonly_fields = ('status',)


@admin.register(MailingAttempt)
class MailingAttemptAdmin(admin.ModelAdmin):
    list_display = ('id', 'mailing', 'recipient', 'status', 'attempt_time')
    list_filter = ('status', 'attempt_time')
    search_fields = ('recipient__email',)