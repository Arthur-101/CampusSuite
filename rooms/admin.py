from django.contrib import admin
from .models import Community, Room, RoomMembership


@admin.register(Community)
class CommunityAdmin(admin.ModelAdmin):
    list_display = ['name', 'unique_id', 'created_by', 'requires_registration', 'created_at']
    list_filter = ['requires_registration', 'created_at']
    search_fields = ['name', 'unique_id']
    readonly_fields = ['unique_id', 'created_at', 'updated_at']


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ['name', 'room_id', 'created_by', 'community', 'requires_school_registration', 'member_count', 'created_at']
    list_filter = ['requires_school_registration', 'community', 'created_at']
    search_fields = ['name', 'room_id']
    readonly_fields = ['room_id', 'created_at', 'updated_at']
    
    def member_count(self, obj):
        return obj.member_count
    member_count.short_description = 'Members'


@admin.register(RoomMembership)
class RoomMembershipAdmin(admin.ModelAdmin):
    list_display = ['user', 'room', 'role', 'joined_at']
    list_filter = ['role', 'joined_at']
    search_fields = ['user__username', 'room__name']
