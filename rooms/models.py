from django.db import models
from django.contrib.auth.models import User
from django.utils.crypto import get_random_string
import hashlib


class Community(models.Model):
    """Container for multiple rooms (schools/institutes)"""
    name = models.CharField(max_length=255)
    unique_id = models.CharField(max_length=20, unique=True, editable=False)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_communities')
    requires_registration = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "Communities"
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.unique_id:
            self.unique_id = get_random_string(8).upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Room(models.Model):
    """Collaborative room for file sharing - works for both school and non-school"""
    name = models.CharField(max_length=255)
    room_id = models.CharField(max_length=20, unique=True, editable=False)
    password_hash = models.CharField(max_length=128)
    description = models.TextField(blank=True)
    community = models.ForeignKey(
        Community, 
        on_delete=models.CASCADE, 
        null=True, 
        blank=True,
        related_name='rooms'
    )
    # Link to school for school-managed rooms
    school = models.ForeignKey(
        'schools.School',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='rooms',
        help_text="If set, this is a school-managed room"
    )
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_rooms')
    requires_school_registration = models.BooleanField(
        default=False,
        help_text="If True, only registered school students can join"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.room_id:
            self.room_id = get_random_string(8).upper()
        super().save(*args, **kwargs)

    def set_password(self, raw_password):
        """Hash and set the room password"""
        self.password_hash = hashlib.sha256(raw_password.encode()).hexdigest()

    def check_password(self, raw_password):
        """Verify the room password"""
        return self.password_hash == hashlib.sha256(raw_password.encode()).hexdigest()

    @property
    def member_count(self):
        return self.memberships.count()

    def __str__(self):
        return f"{self.name} ({self.room_id})"


class RoomMembership(models.Model):
    """Tracks who has joined which room"""
    ROLE_CHOICES = [
        ('member', 'Member'),
        ('moderator', 'Moderator'),
        ('admin', 'Admin'),
    ]
    
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name='memberships')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='room_memberships')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='member')
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['room', 'user']
        ordering = ['-joined_at']

    def __str__(self):
        return f"{self.user.username} in {self.room.name}"
