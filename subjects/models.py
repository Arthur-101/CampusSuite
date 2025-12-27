from django.db import models
from django.contrib.auth.models import User
from rooms.models import Room
from .utils import convert_image_to_webp


class Subject(models.Model):
    """Subject/topic within a room"""
    UPLOAD_PERMISSION_CHOICES = [
        ('all', 'All'),
        ('mod', 'Admin and Mod only'),
        ('admin', 'Admin only'),
    ]
    
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name='subjects')
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_subjects')
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Settings
    upload_permission = models.CharField(
        max_length=10, 
        choices=UPLOAD_PERMISSION_CHOICES, 
        default='all',
        help_text="Who can upload files to this subject"
    )
    allow_comments = models.BooleanField(default=True)
    is_archived = models.BooleanField(default=False)

    class Meta:
        ordering = ['order', 'created_at']
        unique_together = ['room', 'name']

    def __str__(self):
        return f"{self.name} ({self.room.name})"

    @property
    def file_count(self):
        return self.files.filter(is_hidden=False).count()

    def can_user_upload(self, user, membership):
        """Check if user can upload files based on subject settings"""
        if self.upload_permission == 'all':
            return True
        elif self.upload_permission == 'mod':
            return membership.role in ['admin', 'moderator']
        elif self.upload_permission == 'admin':
            return membership.role == 'admin'
        return False


class SubjectModerator(models.Model):
    """Moderators for a specific subject (assigned by room admin)"""
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='moderators')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='moderated_subjects')
    assigned_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='assigned_mods')
    assigned_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['subject', 'user']
    
    def __str__(self):
        return f"{self.user.username} moderates {self.subject.name}"


class FileUpload(models.Model):
    """Uploaded file/media within a subject"""
    FILE_TYPES = [
        ('text', 'Text Post'),  # For text-only posts
        ('document', 'Document'),
        ('image', 'Image'),
        ('video', 'Video'),
        ('audio', 'Audio'),
        ('other', 'Other'),
    ]
    
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='files')
    file = models.FileField(upload_to='uploads/%Y/%m/', blank=True, null=True)  # Optional
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    file_type = models.CharField(max_length=20, choices=FILE_TYPES, default='text')
    file_size = models.PositiveIntegerField(default=0)  # Size in bytes
    uploaded_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='uploaded_files')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Visibility & Status
    is_hidden = models.BooleanField(default=False)
    is_pinned = models.BooleanField(default=False)

    class Meta:
        ordering = ['-uploaded_at']  # Newest first

    def save(self, *args, **kwargs):
        # Convert images to WebP for storage optimization
        if self.file and not self.pk:
            ext = self.file.name.lower().split('.')[-1]
            
            # Convert PNG/JPG to WebP
            if ext in ['jpg', 'jpeg', 'png']:
                self.file = convert_image_to_webp(self.file)
                self.file_type = 'image'
            # Auto-detect other file types from extension
            elif ext in ['gif', 'webp', 'svg']:
                self.file_type = 'image'
            elif ext in ['mp4', 'webm', 'mov', 'avi', 'mkv']:
                self.file_type = 'video'
            elif ext in ['mp3', 'wav', 'ogg', 'm4a']:
                self.file_type = 'audio'
            elif ext in ['pdf', 'doc', 'docx', 'txt', 'ppt', 'pptx', 'xls', 'xlsx']:
                self.file_type = 'document'
            
            # Store file size
            if hasattr(self.file, 'size'):
                self.file_size = self.file.size
        
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    @property
    def comment_count(self):
        return self.comments.count()

    @property
    def file_size_display(self):
        """Human-readable file size"""
        size = self.file_size
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} TB"
    
    @property
    def file_extension(self):
        return self.file.name.split('.')[-1].lower() if self.file else ''
    
    def can_view_inline(self):
        """Check if file can be viewed inline (without download)"""
        viewable_extensions = ['pdf', 'jpg', 'jpeg', 'png', 'gif', 'webp', 'svg', 
                               'mp4', 'webm', 'mp3', 'wav', 'ogg', 'txt']
        return self.file_extension in viewable_extensions
    
    @property
    def all_attachments(self):
        """Get all attachments for this post"""
        return self.attachments.all()
    
    @property
    def attachment_count(self):
        """Count of attachments"""
        return self.attachments.count()
    
    @property
    def total_size(self):
        """Total size of all attachments"""
        return sum(att.file_size for att in self.attachments.all())
    
    @property
    def total_size_display(self):
        """Human-readable total size"""
        size = self.total_size
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} TB"
    
    @property
    def primary_file_type(self):
        """Get the primary file type for display (from first attachment or post type)"""
        if self.file:
            return self.file_type
        first_att = self.attachments.first()
        if first_att:
            return first_att.file_type
        return self.file_type


class FileAttachment(models.Model):
    """Individual file attachment for a post"""
    FILE_TYPES = [
        ('document', 'Document'),
        ('image', 'Image'),
        ('video', 'Video'),
        ('audio', 'Audio'),
        ('other', 'Other'),
    ]
    
    post = models.ForeignKey(FileUpload, on_delete=models.CASCADE, related_name='attachments')
    file = models.FileField(upload_to='uploads/%Y/%m/')
    file_type = models.CharField(max_length=20, choices=FILE_TYPES, default='other')
    file_size = models.PositiveIntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['uploaded_at']
    
    def save(self, *args, **kwargs):
        if self.file and not self.pk:
            ext = self.file.name.lower().split('.')[-1]
            
            # Convert PNG/JPG to WebP
            if ext in ['jpg', 'jpeg', 'png']:
                self.file = convert_image_to_webp(self.file)
                self.file_type = 'image'
            elif ext in ['gif', 'webp', 'svg']:
                self.file_type = 'image'
            elif ext in ['mp4', 'webm', 'mov', 'avi', 'mkv']:
                self.file_type = 'video'
            elif ext in ['mp3', 'wav', 'ogg', 'm4a']:
                self.file_type = 'audio'
            elif ext in ['pdf', 'doc', 'docx', 'txt', 'ppt', 'pptx', 'xls', 'xlsx']:
                self.file_type = 'document'
            
            if hasattr(self.file, 'size'):
                self.file_size = self.file.size
        
        super().save(*args, **kwargs)
    
    @property
    def file_extension(self):
        return self.file.name.split('.')[-1].lower() if self.file else ''
    
    @property
    def file_size_display(self):
        size = self.file_size
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} TB"


class Comment(models.Model):
    """Comments on uploaded files"""
    file = models.ForeignKey(FileUpload, on_delete=models.CASCADE, related_name='comments')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='file_comments')
    content = models.TextField(blank=True)  # Made optional since image can be the comment
    image = models.ImageField(upload_to='comment_images/%Y/%m/', blank=True, null=True)
    parent = models.ForeignKey(
        'self', 
        on_delete=models.CASCADE, 
        null=True, 
        blank=True,
        related_name='replies'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_edited = models.BooleanField(default=False)
    
    # Soft delete
    is_deleted = models.BooleanField(default=False)
    deleted_by = models.CharField(max_length=20, blank=True)  # 'user', 'admin', 'mod'
    
    # Pinned comments
    is_pinned = models.BooleanField(default=False)
    pinned_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='pinned_comments'
    )
    pinned_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"{self.user.username}: {self.content[:50] if self.content else '[Image]'}"

    @property
    def reply_count(self):
        return self.replies.count()
    
    @property 
    def depth(self):
        """Calculate reply depth for nested display"""
        if not self.parent:
            return 0
        return self.parent.depth + 1
    
    @property
    def like_count(self):
        return self.likes.count()
    
    def save(self, *args, **kwargs):
        # Convert comment images to WebP for storage optimization
        if self.image and not self.pk:
            ext = self.image.name.lower().split('.')[-1] if self.image.name else ''
            if ext in ['jpg', 'jpeg', 'png']:
                self.image = convert_image_to_webp(self.image)
        super().save(*args, **kwargs)


class PostReaction(models.Model):
    """Emoji reactions on posts/files"""
    EMOJI_CHOICES = [
        ('👍', 'Thumbs Up'),
        ('👎', 'Thumbs Down'),
        ('❤️', 'Heart'),
        ('😂', 'Laugh'),
        ('😮', 'Wow'),
        ('😢', 'Sad'),
        ('😭', 'Cry'),
        ('🔥', 'Fire'),
        ('🤯', 'Exploding Head'),
    ]
    
    file = models.ForeignKey(FileUpload, on_delete=models.CASCADE, related_name='reactions')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='post_reactions')
    emoji = models.CharField(max_length=4, choices=EMOJI_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['file', 'user', 'emoji']  # User can react with same emoji only once
    
    def __str__(self):
        return f"{self.user.username} reacted {self.emoji} on {self.file.title}"


class CommentLike(models.Model):
    """Likes on comments"""
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, related_name='likes')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='comment_likes')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['comment', 'user']  # One like per user per comment
    
    def __str__(self):
        return f"{self.user.username} liked comment by {self.comment.user.username}"
