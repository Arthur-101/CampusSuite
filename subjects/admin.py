from django.contrib import admin
from .models import Subject, FileUpload, Comment


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ['name', 'room', 'created_by', 'file_count', 'created_at']
    list_filter = ['room', 'created_at']
    search_fields = ['name', 'room__name']


@admin.register(FileUpload)
class FileUploadAdmin(admin.ModelAdmin):
    list_display = ['title', 'subject', 'file_type', 'file_size_display', 'uploaded_by', 'uploaded_at']
    list_filter = ['file_type', 'uploaded_at']
    search_fields = ['title', 'subject__name']


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ['user', 'file', 'content_preview', 'parent', 'created_at']
    list_filter = ['created_at']
    search_fields = ['content', 'user__username']

    def content_preview(self, obj):
        return obj.content[:50] + '...' if len(obj.content) > 50 else obj.content
    content_preview.short_description = 'Content'
