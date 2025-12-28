from django.contrib import admin
from .models import (
    School, SchoolAdmin, StudentProfile, StudentEnrollment,
    InviteLink, Timetable, AttendanceSession, AttendanceRecord, Notification
)


@admin.register(School)
class SchoolAdminModel(admin.ModelAdmin):
    list_display = ['name', 'school_code', 'student_count', 'teacher_count', 'is_verified', 'created_at']
    list_filter = ['is_verified', 'created_at']
    search_fields = ['name', 'school_code', 'contact_email']
    readonly_fields = ['school_code', 'created_at', 'updated_at']


@admin.register(SchoolAdmin)
class SchoolAdminRoleAdmin(admin.ModelAdmin):
    list_display = ['user', 'school', 'role', 'assigned_at']
    list_filter = ['role', 'school']
    search_fields = ['user__username', 'school__name']


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'school', 'admission_number', 'class_name', 'section', 'is_approved', 'is_active']
    list_filter = ['school', 'class_name', 'section', 'is_approved', 'is_active']
    search_fields = ['user__username', 'admission_number', 'roll_number']


@admin.register(StudentEnrollment)
class StudentEnrollmentAdmin(admin.ModelAdmin):
    list_display = ['student', 'room', 'enrolled_at']
    list_filter = ['room', 'enrolled_at']


@admin.register(InviteLink)
class InviteLinkAdmin(admin.ModelAdmin):
    list_display = ['school', 'role', 'token', 'uses', 'max_uses', 'is_active', 'expires_at']
    list_filter = ['school', 'role', 'is_active']
    readonly_fields = ['token', 'uses']


@admin.register(Timetable)
class TimetableAdmin(admin.ModelAdmin):
    list_display = ['name', 'school', 'weekday', 'start_time', 'end_time', 'is_active']
    list_filter = ['school', 'weekday', 'is_active']


@admin.register(AttendanceSession)
class AttendanceSessionAdmin(admin.ModelAdmin):
    list_display = ['school', 'session_type', 'date', 'started_by', 'present_count', 'absent_count']
    list_filter = ['school', 'session_type', 'date']


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ['student', 'session', 'status', 'marked_at', 'marked_by']
    list_filter = ['status', 'session__date']


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ['user', 'notification_type', 'title', 'is_read', 'created_at']
    list_filter = ['notification_type', 'is_read', 'created_at']
    search_fields = ['user__username', 'title']
