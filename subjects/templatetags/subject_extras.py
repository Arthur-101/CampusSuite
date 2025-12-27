from django import template
from rooms.models import RoomMembership

register = template.Library()


@register.filter
def get_item(dictionary, key):
    """Get an item from a dictionary by key in Django templates"""
    if dictionary is None:
        return None
    return dictionary.get(key)


@register.filter
def get_user_role(user, room):
    """Get a user's role in a room for badge display"""
    if not user or not room:
        return None
    try:
        membership = RoomMembership.objects.get(user=user, room=room)
        return membership.role
    except RoomMembership.DoesNotExist:
        return None
