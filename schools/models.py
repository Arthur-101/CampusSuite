from django.db import models
from django.contrib.auth.models import User
from django.utils.crypto import get_random_string


class School(models.Model):
    """Registered school or organization"""
    name = models.CharField(max_length=255)
    school_code = models.CharField(max_length=20, unique=True, editable=False)
    logo = models.ImageField(upload_to='schools/logos/', blank=True)
    address = models.TextField(blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=20, blank=True)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_schools')
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.school_code:
            # Generate unique school code (e.g., "SCH" + 5 random chars)
            self.school_code = 'SCH' + get_random_string(5).upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.school_code})"

    @property
    def student_count(self):
        return self.students.filter(is_active=True, is_approved=True).count()

    @property
    def teacher_count(self):
        return self.admins.filter(role__in=['teacher', 'admin', 'owner']).count()


class SchoolAdmin(models.Model):
    """Administrators and teachers of a school - auto room-admins for school rooms"""
    ROLE_CHOICES = [
        ('owner', 'Owner'),      # Full control, can add other admins
        ('admin', 'Admin'),      # Can manage students, rooms, attendance
        ('teacher', 'Teacher'),  # Can view students, manage attendance
    ]
    
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='admins')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='school_admin_roles')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    assigned_at = models.DateTimeField(auto_now_add=True)
    assigned_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='assigned_school_admins'
    )

    class Meta:
        unique_together = ['school', 'user']
        ordering = ['role', 'assigned_at']

    def __str__(self):
        return f"{self.user.username} - {self.get_role_display()} at {self.school.name}"


class StudentProfile(models.Model):
    """Student registration within a school - one per user (can only be in ONE school)"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='student_profile')
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='students')
    admission_number = models.CharField(max_length=50)
    roll_number = models.CharField(max_length=50, blank=True)
    class_name = models.CharField(max_length=50)  # e.g., "Class 10"
    section = models.CharField(max_length=10, blank=True)  # e.g., "A"
    
    # For self-enrollment with approval
    is_approved = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    
    enrollment_date = models.DateField(auto_now_add=True)
    approved_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='approved_students'
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ['school', 'admission_number']
        ordering = ['class_name', 'section', 'roll_number']

    def __str__(self):
        return f"{self.user.username} - {self.admission_number} ({self.school.name})"


class StudentEnrollment(models.Model):
    """Links students to specific rooms they're enrolled in"""
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='enrollments')
    room = models.ForeignKey('rooms.Room', on_delete=models.CASCADE, related_name='student_enrollments')
    enrolled_at = models.DateTimeField(auto_now_add=True)
    enrolled_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        unique_together = ['student', 'room']
        ordering = ['-enrolled_at']

    def __str__(self):
        return f"{self.student.user.username} enrolled in {self.room.name}"


class InviteLink(models.Model):
    """Invite links for joining a school as teacher or student"""
    ROLE_CHOICES = [
        ('teacher', 'Teacher'),
        ('student', 'Student'),
    ]
    
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='invite_links')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    token = models.CharField(max_length=32, unique=True, editable=False)
    
    # Optional: specify class/section for student invites
    target_class = models.CharField(max_length=50, blank=True)
    target_section = models.CharField(max_length=10, blank=True)
    
    # Usage limits
    max_uses = models.IntegerField(default=0)  # 0 = unlimited
    uses = models.IntegerField(default=0)
    expires_at = models.DateTimeField(null=True, blank=True)
    
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_invite_links')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.token:
            self.token = get_random_string(32)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Invite to {self.school.name} as {self.role}"

    @property
    def is_valid(self):
        """Check if link is still usable"""
        from django.utils import timezone
        
        if not self.is_active:
            return False
        if self.max_uses > 0 and self.uses >= self.max_uses:
            return False
        if self.expires_at and timezone.now() > self.expires_at:
            return False
        return True

    def get_url(self):
        """Generate the full invite URL"""
        from django.urls import reverse
        return reverse('join_via_link', kwargs={'token': self.token})


# ============================================
# Timetable & Attendance Models
# ============================================

class Timetable(models.Model):
    """Repeatable weekly schedule for classes/subjects"""
    WEEKDAY_CHOICES = [
        (0, 'Monday'),
        (1, 'Tuesday'),
        (2, 'Wednesday'),
        (3, 'Thursday'),
        (4, 'Friday'),
        (5, 'Saturday'),
        (6, 'Sunday'),
    ]
    
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='timetables')
    name = models.CharField(max_length=100)  # e.g., "Class 10A - Math"
    
    # Can be linked to a subject or room
    subject = models.ForeignKey(
        'subjects.Subject', on_delete=models.CASCADE, 
        null=True, blank=True, related_name='timetable_slots'
    )
    room = models.ForeignKey(
        'rooms.Room', on_delete=models.CASCADE,
        null=True, blank=True, related_name='timetable_slots'
    )
    
    weekday = models.IntegerField(choices=WEEKDAY_CHOICES)
    start_time = models.TimeField()
    end_time = models.TimeField()
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['weekday', 'start_time']

    def __str__(self):
        return f"{self.name} - {self.get_weekday_display()} {self.start_time}-{self.end_time}"


class AttendanceSession(models.Model):
    """An attendance-taking session - can be per-subject or per-room (per-day)"""
    SESSION_TYPE_CHOICES = [
        ('subject', 'Per Subject'),
        ('room', 'Per Room/Day'),
    ]
    
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='attendance_sessions')
    session_type = models.CharField(max_length=20, choices=SESSION_TYPE_CHOICES)
    
    # One of these should be set based on session_type
    subject = models.ForeignKey(
        'subjects.Subject', on_delete=models.CASCADE,
        null=True, blank=True, related_name='attendance_sessions'
    )
    room = models.ForeignKey(
        'rooms.Room', on_delete=models.CASCADE,
        null=True, blank=True, related_name='attendance_sessions'
    )
    
    # Date and optional timetable reference
    date = models.DateField()
    timetable = models.ForeignKey(
        Timetable, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='generated_sessions'
    )
    
    started_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='started_sessions')
    created_at = models.DateTimeField(auto_now_add=True)
    
    # Optional notes for the session
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-date', '-created_at']

    def __str__(self):
        target = self.subject or self.room
        return f"Attendance for {target} on {self.date}"

    @property
    def present_count(self):
        return self.records.filter(status='P').count()

    @property
    def absent_count(self):
        return self.records.filter(status='A').count()

    @property
    def leave_count(self):
        return self.records.filter(status='L').count()


class AttendanceRecord(models.Model):
    """Individual attendance record - P (Present), A (Absent), L (Leave)"""
    STATUS_CHOICES = [
        ('P', 'Present'),
        ('A', 'Absent'),
        ('L', 'Leave'),
    ]
    
    session = models.ForeignKey(AttendanceSession, on_delete=models.CASCADE, related_name='records')
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='attendance_records')
    status = models.CharField(max_length=1, choices=STATUS_CHOICES, default='A')
    
    marked_at = models.DateTimeField(auto_now=True)
    marked_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='marked_attendance')
    notes = models.TextField(blank=True)

    class Meta:
        unique_together = ['session', 'student']
        ordering = ['student__roll_number', 'student__user__username']

    def __str__(self):
        return f"{self.student.user.username} - {self.get_status_display()}"


# ============================================
# Notifications
# ============================================

class Notification(models.Model):
    """In-app notifications for users"""
    TYPE_CHOICES = [
        ('enrollment_request', 'Enrollment Request'),
        ('enrollment_approved', 'Enrollment Approved'),
        ('enrollment_rejected', 'Enrollment Rejected'),
        ('attendance_marked', 'Attendance Marked'),
        ('new_announcement', 'New Announcement'),
        ('invite_used', 'Invite Link Used'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    notification_type = models.CharField(max_length=50, choices=TYPE_CHOICES)
    title = models.CharField(max_length=255)
    message = models.TextField()
    link = models.CharField(max_length=500, blank=True)  # Relative URL
    
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} - {self.user.username}"
