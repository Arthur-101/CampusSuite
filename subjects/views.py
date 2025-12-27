from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.db.models import Q, Count
from django.views.decorators.http import require_POST
from rooms.models import Room, RoomMembership
from .models import Subject, SubjectModerator, FileUpload, FileAttachment, Comment, PostReaction, CommentLike
from .forms import SubjectForm, SubjectSettingsForm, FileUploadForm, FileEditForm, CommentForm


def check_room_membership(user, room):
    """Check if user is a member of the room"""
    return RoomMembership.objects.filter(room=room, user=user).exists()


def get_membership(user, room):
    """Get user's membership in the room"""
    try:
        return RoomMembership.objects.get(room=room, user=user)
    except RoomMembership.DoesNotExist:
        return None


def get_membership_role(user, room):
    """Get user's role in the room"""
    membership = get_membership(user, room)
    return membership.role if membership else None


@login_required
def subject_create(request, room_id):
    """Create a new subject in a room"""
    room = get_object_or_404(Room, room_id=room_id)
    
    if not check_room_membership(request.user, room):
        messages.error(request, 'You must be a member of this room.')
        return redirect('room_join', room_id=room_id)
    
    role = get_membership_role(request.user, room)
    if role not in ['admin', 'moderator']:
        messages.error(request, 'Only admins and moderators can create subjects.')
        return redirect('room_detail', room_id=room_id)
    
    if request.method == 'POST':
        form = SubjectForm(request.POST)
        if form.is_valid():
            subject = form.save(commit=False)
            subject.room = room
            subject.created_by = request.user
            subject.save()
            messages.success(request, f'Subject "{subject.name}" created!')
            return redirect('room_detail', room_id=room_id)
    else:
        form = SubjectForm()
    
    return render(request, 'subjects/subject_create.html', {
        'form': form,
        'room': room,
    })


@login_required
def subject_detail(request, room_id, subject_id):
    """View subject with all files"""
    room = get_object_or_404(Room, room_id=room_id)
    subject = get_object_or_404(Subject, id=subject_id, room=room)
    
    if not check_room_membership(request.user, room):
        messages.error(request, 'You must be a member of this room.')
        return redirect('room_join', room_id=room_id)
    
    membership = get_membership(request.user, room)
    role = membership.role if membership else None
    
    # Get files (hide 'hidden' files from non-admins)
    files = subject.files.all()
    if role not in ['admin', 'moderator']:
        files = files.filter(is_hidden=False)
    
    # Search filter
    search = request.GET.get('q', '')
    if search:
        files = files.filter(Q(title__icontains=search) | Q(description__icontains=search))
    
    # Can user upload?
    can_upload = subject.can_user_upload(request.user, membership) if membership else False
    
    return render(request, 'subjects/subject_detail.html', {
        'room': room,
        'subject': subject,
        'files': files,
        'role': role,
        'search': search,
        'can_upload': can_upload,
    })


@login_required
def subject_settings(request, room_id, subject_id):
    """Edit subject settings"""
    room = get_object_or_404(Room, room_id=room_id)
    subject = get_object_or_404(Subject, id=subject_id, room=room)
    
    role = get_membership_role(request.user, room)
    if role not in ['admin', 'moderator']:
        messages.error(request, 'Only admins can edit subject settings.')
        return redirect('subject_detail', room_id=room_id, subject_id=subject_id)
    
    if request.method == 'POST':
        form = SubjectSettingsForm(request.POST, instance=subject)
        if form.is_valid():
            form.save()
            messages.success(request, 'Subject settings updated!')
            return redirect('subject_detail', room_id=room_id, subject_id=subject_id)
    else:
        form = SubjectSettingsForm(instance=subject)
    
    return render(request, 'subjects/subject_settings.html', {
        'form': form,
        'room': room,
        'subject': subject,
    })


@login_required
def subject_delete(request, room_id, subject_id):
    """Delete a subject"""
    room = get_object_or_404(Room, room_id=room_id)
    subject = get_object_or_404(Subject, id=subject_id, room=room)
    
    role = get_membership_role(request.user, room)
    if role != 'admin':
        messages.error(request, 'Only admins can delete subjects.')
        return redirect('room_detail', room_id=room_id)
    
    if request.method == 'POST':
        subject_name = subject.name
        subject.delete()
        messages.success(request, f'Subject "{subject_name}" deleted.')
        return redirect('room_detail', room_id=room_id)
    
    return render(request, 'subjects/subject_delete_confirm.html', {
        'room': room,
        'subject': subject,
    })


@login_required
def file_upload(request, room_id, subject_id):
    """Create content with multiple files in a subject"""
    room = get_object_or_404(Room, room_id=room_id)
    subject = get_object_or_404(Subject, id=subject_id, room=room)
    
    membership = get_membership(request.user, room)
    if not membership:
        messages.error(request, 'You must be a member of this room.')
        return redirect('room_join', room_id=room_id)
    
    # Check upload permissions
    if not subject.can_user_upload(request.user, membership):
        messages.error(request, 'You do not have permission to create content in this subject.')
        return redirect('subject_detail', room_id=room_id, subject_id=subject_id)
    
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '').strip()
        files = request.FILES.getlist('files')
        
        if not title:
            messages.error(request, 'Title is required.')
            return render(request, 'subjects/file_upload.html', {
                'form': FileUploadForm(),
                'room': room,
                'subject': subject,
            })
        
        # Limit to 10 files max
        files = files[:10]
        
        # Create a single post
        post = FileUpload(
            subject=subject,
            title=title,
            description=description,
            file_type='text' if not files else 'other',
            uploaded_by=request.user
        )
        post.save()
        
        # Create attachments for each file
        if files:
            for uploaded_file in files:
                attachment = FileAttachment(
                    post=post,
                    file=uploaded_file
                )
                attachment.save()
            
            # Update post file_type based on first attachment
            first_att = post.attachments.first()
            if first_att:
                post.file_type = first_att.file_type
                post.save()
            
            messages.success(request, f'Created "{title}" with {len(files)} file(s)!')
        else:
            messages.success(request, f'Created "{title}"!')
        
        return redirect('subject_detail', room_id=room_id, subject_id=subject_id)
    else:
        form = FileUploadForm()
    
    return render(request, 'subjects/file_upload.html', {
        'form': form,
        'room': room,
        'subject': subject,
    })


@login_required
def file_detail(request, room_id, subject_id, file_id):
    """View file with comments"""
    room = get_object_or_404(Room, room_id=room_id)
    subject = get_object_or_404(Subject, id=subject_id, room=room)
    file_obj = get_object_or_404(FileUpload, id=file_id, subject=subject)
    
    if not check_room_membership(request.user, room):
        messages.error(request, 'You must be a member of this room.')
        return redirect('room_join', room_id=room_id)
    
    role = get_membership_role(request.user, room)
    
    # Get pinned comments first
    pinned_comments = file_obj.comments.filter(parent=None, is_pinned=True).prefetch_related(
        'replies__replies__user', 'replies__user', 'user', 'likes'
    ).order_by('-pinned_at')
    
    # Get all comments with all nested replies, sorted: user's own first, then by likes (excluding pinned)
    from django.db.models import Case, When, Value, IntegerField
    comments = file_obj.comments.filter(parent=None, is_pinned=False).prefetch_related(
        'replies__replies__user', 'replies__user', 'user', 'likes'
    ).annotate(
        total_likes=Count('likes'),
        is_own=Case(
            When(user=request.user, then=Value(0)),
            default=Value(1),
            output_field=IntegerField()
        )
    ).order_by('is_own', '-total_likes', 'created_at')
    
    # Get reaction data for the post
    reactions = file_obj.reactions.values('emoji').annotate(count=Count('id')).order_by('-count')
    reaction_data = {r['emoji']: r['count'] for r in reactions}
    
    # Get users who reacted with each emoji
    reaction_users = {}
    for emoji in reaction_data.keys():
        users = file_obj.reactions.filter(emoji=emoji).values_list('user__username', flat=True)[:5]
        reaction_users[emoji] = list(users)
    
    # User's own reactions
    user_reactions = list(file_obj.reactions.filter(user=request.user).values_list('emoji', flat=True))
    
    # User's liked comments
    user_liked_comments = list(CommentLike.objects.filter(
        comment__file=file_obj, user=request.user
    ).values_list('comment_id', flat=True))
    
    # Badge data
    post_author_id = file_obj.uploaded_by.id
    subject_mod_ids = list(SubjectModerator.objects.filter(subject=subject).values_list('user_id', flat=True))
    is_user_subject_mod = request.user.id in subject_mod_ids
    
    # Handle comment submission
    if request.method == 'POST':
        form = CommentForm(request.POST, request.FILES)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.file = file_obj
            comment.user = request.user
            
            # Handle reply to any comment (nested)
            parent_id = request.POST.get('parent_id')
            if parent_id:
                comment.parent = get_object_or_404(Comment, id=parent_id)
            
            comment.save()
            messages.success(request, 'Comment added!')
            return redirect('file_detail', room_id=room_id, subject_id=subject_id, file_id=file_id)
    else:
        form = CommentForm()
    
    return render(request, 'subjects/file_detail.html', {
        'room': room,
        'subject': subject,
        'file': file_obj,
        'pinned_comments': pinned_comments,
        'comments': comments,
        'form': form,
        'role': role,
        'reactions': reaction_data,
        'reaction_users': reaction_users,
        'user_reactions': user_reactions,
        'user_liked_comments': user_liked_comments,
        'emoji_choices': PostReaction.EMOJI_CHOICES,
        # Badge data
        'post_author_id': post_author_id,
        'subject_mod_ids': subject_mod_ids,
        'is_user_subject_mod': is_user_subject_mod,
    })


@login_required
def file_edit(request, room_id, subject_id, file_id):
    """Edit file details"""
    room = get_object_or_404(Room, room_id=room_id)
    subject = get_object_or_404(Subject, id=subject_id, room=room)
    file_obj = get_object_or_404(FileUpload, id=file_id, subject=subject)
    
    role = get_membership_role(request.user, room)
    
    # Only uploader or admins can edit
    if file_obj.uploaded_by != request.user and role not in ['admin', 'moderator']:
        messages.error(request, 'You can only edit your own files.')
        return redirect('file_detail', room_id=room_id, subject_id=subject_id, file_id=file_id)
    
    if request.method == 'POST':
        form = FileEditForm(request.POST, instance=file_obj)
        if form.is_valid():
            form.save()
            messages.success(request, 'File updated!')
            return redirect('file_detail', room_id=room_id, subject_id=subject_id, file_id=file_id)
    else:
        form = FileEditForm(instance=file_obj)
    
    return render(request, 'subjects/file_edit.html', {
        'form': form,
        'room': room,
        'subject': subject,
        'file': file_obj,
    })


@login_required
def file_delete(request, room_id, subject_id, file_id):
    """Delete a file"""
    room = get_object_or_404(Room, room_id=room_id)
    subject = get_object_or_404(Subject, id=subject_id, room=room)
    file_obj = get_object_or_404(FileUpload, id=file_id, subject=subject)
    
    role = get_membership_role(request.user, room)
    
    # Only uploader or admins can delete
    if file_obj.uploaded_by != request.user and role not in ['admin', 'moderator']:
        messages.error(request, 'You can only delete your own files.')
        return redirect('file_detail', room_id=room_id, subject_id=subject_id, file_id=file_id)
    
    if request.method == 'POST':
        file_title = file_obj.title
        file_obj.file.delete()  # Delete actual file
        file_obj.delete()
        messages.success(request, f'File "{file_title}" deleted.')
        return redirect('subject_detail', room_id=room_id, subject_id=subject_id)
    
    return render(request, 'subjects/file_delete_confirm.html', {
        'room': room,
        'subject': subject,
        'file': file_obj,
    })


@login_required
def file_toggle_hide(request, room_id, subject_id, file_id):
    """Toggle file visibility (hide/show)"""
    room = get_object_or_404(Room, room_id=room_id)
    subject = get_object_or_404(Subject, id=subject_id, room=room)
    file_obj = get_object_or_404(FileUpload, id=file_id, subject=subject)
    
    role = get_membership_role(request.user, room)
    
    if role not in ['admin', 'moderator']:
        messages.error(request, 'Only admins can hide/show files.')
        return redirect('file_detail', room_id=room_id, subject_id=subject_id, file_id=file_id)
    
    if request.method == 'POST':
        file_obj.is_hidden = not file_obj.is_hidden
        file_obj.save()
        status = 'hidden' if file_obj.is_hidden else 'visible'
        messages.success(request, f'File is now {status}.')
    
    return redirect('file_detail', room_id=room_id, subject_id=subject_id, file_id=file_id)


@login_required
@require_POST
def react_to_post(request, room_id, subject_id, file_id):
    """Add or remove reaction to a post"""
    room = get_object_or_404(Room, room_id=room_id)
    file_obj = get_object_or_404(FileUpload, id=file_id, subject__room=room)
    
    emoji = request.POST.get('emoji')
    if not emoji:
        return JsonResponse({'error': 'No emoji provided'}, status=400)
    
    # Check if reaction already exists
    existing = PostReaction.objects.filter(file=file_obj, user=request.user, emoji=emoji).first()
    
    if existing:
        existing.delete()
        action = 'removed'
    else:
        PostReaction.objects.create(file=file_obj, user=request.user, emoji=emoji)
        action = 'added'
    
    # Get updated reaction counts
    reactions = file_obj.reactions.values('emoji').annotate(count=Count('id')).order_by('-count')
    reaction_data = {r['emoji']: r['count'] for r in reactions}
    
    # Get users who reacted with each emoji
    reaction_users = {}
    for emoji_choice in [r['emoji'] for r in reactions]:
        users = file_obj.reactions.filter(emoji=emoji_choice).values_list('user__username', flat=True)[:10]
        reaction_users[emoji_choice] = list(users)
    
    return JsonResponse({
        'action': action,
        'reactions': reaction_data,
        'reaction_users': reaction_users,
        'user_reactions': list(file_obj.reactions.filter(user=request.user).values_list('emoji', flat=True))
    })


@login_required
@require_POST
def toggle_comment_like(request, room_id, subject_id, file_id, comment_id):
    """Toggle like on a comment"""
    room = get_object_or_404(Room, room_id=room_id)
    comment = get_object_or_404(Comment, id=comment_id, file__subject__room=room)
    
    # Check if like already exists
    existing = CommentLike.objects.filter(comment=comment, user=request.user).first()
    
    if existing:
        existing.delete()
        liked = False
    else:
        CommentLike.objects.create(comment=comment, user=request.user)
        liked = True
    
    return JsonResponse({
        'liked': liked,
        'like_count': comment.likes.count(),
        'liked_by': list(comment.likes.values_list('user__username', flat=True)[:10])
    })


@login_required
@require_POST
def edit_comment(request, room_id, subject_id, file_id, comment_id):
    """Edit a comment - author, subject mod, or room admin only"""
    room = get_object_or_404(Room, room_id=room_id)
    subject = get_object_or_404(Subject, id=subject_id, room=room)
    comment = get_object_or_404(Comment, id=comment_id, file__subject=subject)
    
    role = get_membership_role(request.user, room)
    is_subject_mod = SubjectModerator.objects.filter(subject=subject, user=request.user).exists()
    
    # Can edit: author, subject mod, or room admin
    can_edit = (
        comment.user == request.user or 
        is_subject_mod or 
        role == 'admin'
    )
    
    if not can_edit:
        return JsonResponse({'error': 'You cannot edit this comment'}, status=403)
    
    new_content = request.POST.get('content', '').strip()
    if not new_content:
        return JsonResponse({'error': 'Content cannot be empty'}, status=400)
    
    comment.content = new_content
    comment.is_edited = True
    comment.save()
    
    return JsonResponse({'success': True, 'content': comment.content})


@login_required
@require_POST
def delete_comment(request, room_id, subject_id, file_id, comment_id):
    """Soft delete a comment - author, subject mod (for members only), or room admin"""
    room = get_object_or_404(Room, room_id=room_id)
    subject = get_object_or_404(Subject, id=subject_id, room=room)
    comment = get_object_or_404(Comment, id=comment_id, file__subject=subject)
    
    role = get_membership_role(request.user, room)
    is_subject_mod = SubjectModerator.objects.filter(subject=subject, user=request.user).exists()
    
    # Check comment author's role
    comment_author_role = get_membership_role(comment.user, room)
    comment_author_is_mod = SubjectModerator.objects.filter(subject=subject, user=comment.user).exists()
    comment_author_is_admin = comment_author_role == 'admin'
    
    # Determine who can delete
    if comment.user == request.user:
        # User can always delete their own comment
        deleted_by = 'user'
    elif role == 'admin':
        # Admin can delete any comment
        deleted_by = 'admin'
    elif is_subject_mod:
        # Mod can only delete comments from regular members (not other mods or admins)
        if comment_author_is_admin or comment_author_is_mod:
            return JsonResponse({'error': 'Mods cannot delete comments from admins or other mods'}, status=403)
        deleted_by = 'mod'
    else:
        return JsonResponse({'error': 'You cannot delete this comment'}, status=403)
    
    comment.is_deleted = True
    comment.deleted_by = deleted_by
    comment.content = ''
    comment.image = None
    # Auto-unpin when deleting
    comment.is_pinned = False
    comment.pinned_by = None
    comment.pinned_at = None
    comment.save()
    
    return JsonResponse({'success': True, 'deleted_by': deleted_by})


@login_required
@require_POST
def toggle_pin_comment(request, room_id, subject_id, file_id, comment_id):
    """Pin or unpin a comment - author, subject mod, or room admin only"""
    from django.utils import timezone
    
    room = get_object_or_404(Room, room_id=room_id)
    subject = get_object_or_404(Subject, id=subject_id, room=room)
    file_obj = get_object_or_404(FileUpload, id=file_id, subject=subject)
    comment = get_object_or_404(Comment, id=comment_id, file=file_obj)
    
    role = get_membership_role(request.user, room)
    is_subject_mod = SubjectModerator.objects.filter(subject=subject, user=request.user).exists()
    
    # Can pin: post author, subject mod, or room admin
    can_pin = (
        file_obj.uploaded_by == request.user or 
        is_subject_mod or 
        role == 'admin'
    )
    
    if not can_pin:
        return JsonResponse({'error': 'You cannot pin comments'}, status=403)
    
    # Cannot pin deleted comments
    if comment.is_deleted:
        return JsonResponse({'error': 'Cannot pin deleted comments'}, status=400)
    
    if comment.is_pinned:
        # Unpin the comment
        comment.is_pinned = False
        comment.pinned_by = None
        comment.pinned_at = None
        comment.save()
        return JsonResponse({'success': True, 'action': 'unpinned'})
    else:
        # Check pin limit (max 2 pinned comments per post)
        pinned_count = file_obj.comments.filter(is_pinned=True).count()
        if pinned_count >= 2:
            return JsonResponse({'error': 'Maximum 2 comments can be pinned per post'}, status=400)
        
        # Pin the comment
        comment.is_pinned = True
        comment.pinned_by = request.user
        comment.pinned_at = timezone.now()
        comment.save()
        return JsonResponse({'success': True, 'action': 'pinned'})


@login_required
@require_POST
def add_comment(request, room_id, subject_id, file_id):
    """Add a comment or reply via AJAX"""
    from django.template.loader import render_to_string
    
    room = get_object_or_404(Room, room_id=room_id)
    subject = get_object_or_404(Subject, id=subject_id, room=room)
    file_obj = get_object_or_404(FileUpload, id=file_id, subject=subject)
    
    if not check_room_membership(request.user, room):
        return JsonResponse({'error': 'You must be a member of this room.'}, status=403)
    
    content = request.POST.get('content', '').strip()
    parent_id = request.POST.get('parent_id')
    image = request.FILES.get('image')
    
    if not content and not image:
        return JsonResponse({'error': 'Comment cannot be empty.'}, status=400)
    
    # Create the comment
    comment = Comment.objects.create(
        file=file_obj,
        user=request.user,
        content=content,
        parent_id=parent_id if parent_id else None,
        image=image
    )
    
    # Get context data for rendering
    role = get_membership_role(request.user, room)
    post_author_id = file_obj.uploaded_by.id
    subject_mod_ids = list(SubjectModerator.objects.filter(subject=subject).values_list('user_id', flat=True))
    is_user_subject_mod = request.user.id in subject_mod_ids
    user_liked_comments = []
    
    # Render the comment HTML
    html = render_to_string('subjects/_comment.html', {
        'comment': comment,
        'depth': 1 if parent_id else 0,
        'user': request.user,
        'role': role,
        'file': file_obj,
        'post_author_id': post_author_id,
        'subject_mod_ids': subject_mod_ids,
        'is_user_subject_mod': is_user_subject_mod,
        'user_liked_comments': user_liked_comments,
    }, request=request)
    
    return JsonResponse({
        'success': True,
        'html': html,
        'comment_id': comment.id,
        'parent_id': parent_id
    })
