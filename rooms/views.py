from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from .models import Room, RoomMembership
from .forms import RoomCreateForm, RoomJoinForm, RoomEditForm, RoomChangePasswordForm
from subjects.models import Subject


def home(request):
    """Home page - landing for guests, rooms list for logged-in users"""
    # Show landing page for unauthenticated users
    if not request.user.is_authenticated:
        return render(request, 'landing.html')
    
    rooms = Room.objects.all().select_related('created_by', 'community')
    
    # Filter by My Rooms
    filter_type = request.GET.get('filter', 'all')
    search_query = request.GET.get('q', '')
    
    # Get user's joined rooms
    user_room_ids = list(RoomMembership.objects.filter(user=request.user).values_list('room_id', flat=True))
    
    if filter_type == 'my':
        rooms = rooms.filter(id__in=user_room_ids)
    
    # Search by name or ID
    if search_query:
        rooms = rooms.filter(Q(name__icontains=search_query) | Q(room_id__icontains=search_query))
    
    return render(request, 'home.html', {
        'rooms': rooms,
        'filter_type': filter_type,
        'search_query': search_query,
        'user_room_ids': user_room_ids,
    })


@login_required
def room_create(request):
    """Create a new room (requires login)"""
    if request.method == 'POST':
        form = RoomCreateForm(request.POST)
        if form.is_valid():
            room = form.save(commit=False)
            room.created_by = request.user
            room.set_password(form.cleaned_data['password'])
            room.save()
            
            # Auto-join creator as admin
            RoomMembership.objects.create(
                room=room,
                user=request.user,
                role='admin'
            )
            
            messages.success(request, f'Room created! Share this ID: {room.room_id}')
            return redirect('room_detail', room_id=room.room_id)
    else:
        form = RoomCreateForm()
    
    return render(request, 'rooms/room_create.html', {'form': form})


def room_join(request, room_id):
    """Join a room with ID and password"""
    room = get_object_or_404(Room, room_id=room_id)
    
    # Check if user is already a member
    if request.user.is_authenticated:
        if RoomMembership.objects.filter(room=room, user=request.user).exists():
            return redirect('room_detail', room_id=room.room_id)
    
    if request.method == 'POST':
        if not request.user.is_authenticated:
            messages.info(request, 'Please login to join this room.')
            return redirect('login')
        
        form = RoomJoinForm(request.POST)
        if form.is_valid():
            password = form.cleaned_data['password']
            if room.check_password(password):
                RoomMembership.objects.create(
                    room=room,
                    user=request.user,
                    role='member'
                )
                messages.success(request, f'You have joined {room.name}!')
                return redirect('room_detail', room_id=room.room_id)
            else:
                messages.error(request, 'Incorrect password.')
    else:
        form = RoomJoinForm()
    
    return render(request, 'rooms/room_join.html', {'room': room, 'form': form})


@login_required
def room_detail(request, room_id):
    """View room details (requires membership or login)"""
    room = get_object_or_404(Room, room_id=room_id)
    
    # Check membership
    is_member = RoomMembership.objects.filter(room=room, user=request.user).exists()
    if not is_member:
        messages.info(request, 'You need to join this room first.')
        return redirect('room_join', room_id=room.room_id)
    
    membership = RoomMembership.objects.get(room=room, user=request.user)
    
    # Order members: admin first, then moderator, then member
    from django.db.models import Case, When, Value, IntegerField
    members = room.memberships.select_related('user').annotate(
        role_order=Case(
            When(role='admin', then=Value(0)),
            When(role='moderator', then=Value(1)),
            default=Value(2),
            output_field=IntegerField()
        )
    ).order_by('role_order', 'user__username')
    
    subjects = room.subjects.filter(is_archived=False)
    
    # Subject search
    subject_search = request.GET.get('q', '')
    if subject_search:
        subjects = subjects.filter(Q(name__icontains=subject_search) | Q(description__icontains=subject_search))
    
    return render(request, 'rooms/room_detail.html', {
        'room': room,
        'membership': membership,
        'members': members,
        'subjects': subjects,
        'subject_search': subject_search,
    })


@login_required
def room_settings(request, room_id):
    """Room settings page - admin only"""
    room = get_object_or_404(Room, room_id=room_id)
    
    # Check admin permission
    try:
        membership = RoomMembership.objects.get(room=room, user=request.user)
    except RoomMembership.DoesNotExist:
        messages.error(request, 'You are not a member of this room.')
        return redirect('home')
    
    if membership.role != 'admin':
        messages.error(request, 'Only room admins can access settings.')
        return redirect('room_detail', room_id=room.room_id)
    
    # Get archived subjects
    archived_subjects = room.subjects.filter(is_archived=True)
    
    # Handle room edit form
    if request.method == 'POST' and 'edit_room' in request.POST:
        edit_form = RoomEditForm(request.POST, instance=room)
        if edit_form.is_valid():
            edit_form.save()
            messages.success(request, 'Room settings updated successfully!')
            return redirect('room_settings', room_id=room.room_id)
    else:
        edit_form = RoomEditForm(instance=room)
    
    password_form = RoomChangePasswordForm()
    
    return render(request, 'rooms/room_settings.html', {
        'room': room,
        'membership': membership,
        'edit_form': edit_form,
        'password_form': password_form,
        'archived_subjects': archived_subjects,
    })


@login_required
def room_change_password(request, room_id):
    """Change room password - admin only"""
    room = get_object_or_404(Room, room_id=room_id)
    
    # Check admin permission
    try:
        membership = RoomMembership.objects.get(room=room, user=request.user)
    except RoomMembership.DoesNotExist:
        messages.error(request, 'You are not a member of this room.')
        return redirect('home')
    
    if membership.role != 'admin':
        messages.error(request, 'Only room admins can change the password.')
        return redirect('room_detail', room_id=room.room_id)
    
    if request.method == 'POST':
        form = RoomChangePasswordForm(request.POST)
        if form.is_valid():
            current_password = form.cleaned_data['current_password']
            new_password = form.cleaned_data['new_password']
            
            if room.check_password(current_password):
                room.set_password(new_password)
                room.save()
                messages.success(request, 'Room password changed successfully!')
            else:
                messages.error(request, 'Current password is incorrect.')
        else:
            for error in form.non_field_errors():
                messages.error(request, error)
    
    return redirect('room_settings', room_id=room.room_id)


@login_required
def room_unarchive_subject(request, room_id, subject_id):
    """Unarchive a subject - admin only"""
    room = get_object_or_404(Room, room_id=room_id)
    subject = get_object_or_404(Subject, id=subject_id, room=room)
    
    # Check admin permission
    try:
        membership = RoomMembership.objects.get(room=room, user=request.user)
    except RoomMembership.DoesNotExist:
        messages.error(request, 'You are not a member of this room.')
        return redirect('home')
    
    if membership.role != 'admin':
        messages.error(request, 'Only room admins can unarchive subjects.')
        return redirect('room_detail', room_id=room.room_id)
    
    if request.method == 'POST':
        subject.is_archived = False
        subject.save()
        messages.success(request, f'Subject "{subject.name}" has been restored!')
    
    return redirect('room_settings', room_id=room.room_id)


@login_required
def room_manage_member(request, room_id, user_id):
    """Manage member role - admin only"""
    room = get_object_or_404(Room, room_id=room_id)
    
    # Check admin permission
    try:
        my_membership = RoomMembership.objects.get(room=room, user=request.user)
    except RoomMembership.DoesNotExist:
        messages.error(request, 'You are not a member of this room.')
        return redirect('home')
    
    if my_membership.role != 'admin':
        messages.error(request, 'Only room admins can manage members.')
        return redirect('room_detail', room_id=room.room_id)
    
    # Get target member
    from django.contrib.auth.models import User
    target_user = get_object_or_404(User, id=user_id)
    
    try:
        target_membership = RoomMembership.objects.get(room=room, user=target_user)
    except RoomMembership.DoesNotExist:
        messages.error(request, 'User is not a member of this room.')
        return redirect('room_detail', room_id=room.room_id)
    
    # Cannot modify room creator
    if target_user == room.created_by:
        messages.error(request, 'Cannot modify the room creator.')
        return redirect('room_detail', room_id=room.room_id)
    
    # Cannot modify self
    if target_user == request.user:
        messages.error(request, 'Cannot modify your own role.')
        return redirect('room_detail', room_id=room.room_id)
    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'promote_admin':
            target_membership.role = 'admin'
            target_membership.save()
            messages.success(request, f'{target_user.username} is now an admin.')
        
        elif action == 'assign_mod':
            # Sync subject moderator assignments (add checked, remove unchecked)
            from subjects.models import SubjectModerator, Subject
            subject_ids = request.POST.getlist('subjects')
            subject_ids_int = [int(sid) for sid in subject_ids]
            
            # Get all subjects in this room
            room_subjects = Subject.objects.filter(room=room)
            
            # Remove moderator entries for unchecked subjects
            SubjectModerator.objects.filter(
                user=target_user, 
                subject__room=room
            ).exclude(subject_id__in=subject_ids_int).delete()
            
            # Add moderator entries for checked subjects
            for subject_id in subject_ids_int:
                subject = Subject.objects.filter(id=subject_id, room=room).first()
                if subject:
                    SubjectModerator.objects.get_or_create(
                        subject=subject,
                        user=target_user,
                        defaults={'assigned_by': request.user}
                    )
            
            # Update role based on remaining moderator entries
            remaining_mods = SubjectModerator.objects.filter(user=target_user, subject__room=room).exists()
            if remaining_mods:
                if target_membership.role != 'admin':
                    target_membership.role = 'moderator'
                    target_membership.save()
                messages.success(request, f'{target_user.username} moderator assignments updated.')
            else:
                # No more moderator assignments, demote to member if was moderator
                if target_membership.role == 'moderator':
                    target_membership.role = 'member'
                    target_membership.save()
                messages.success(request, f'{target_user.username} is no longer a moderator for any subject.')
        
        elif action == 'demote':
            # Remove subject moderator entries
            from subjects.models import SubjectModerator
            SubjectModerator.objects.filter(user=target_user, subject__room=room).delete()
            target_membership.role = 'member'
            target_membership.save()
            messages.success(request, f'{target_user.username} is now a regular member.')
    
    return redirect('room_detail', room_id=room.room_id)


@login_required
def room_kick_member(request, room_id, user_id):
    """Kick member from room - admin or moderator (for members only)"""
    room = get_object_or_404(Room, room_id=room_id)
    
    # Check permission
    try:
        my_membership = RoomMembership.objects.get(room=room, user=request.user)
    except RoomMembership.DoesNotExist:
        messages.error(request, 'You are not a member of this room.')
        return redirect('home')
    
    # Get target member
    from django.contrib.auth.models import User
    target_user = get_object_or_404(User, id=user_id)
    
    try:
        target_membership = RoomMembership.objects.get(room=room, user=target_user)
    except RoomMembership.DoesNotExist:
        messages.error(request, 'User is not a member of this room.')
        return redirect('room_detail', room_id=room.room_id)
    
    # Cannot kick room creator
    if target_user == room.created_by:
        messages.error(request, 'Cannot kick the room creator.')
        return redirect('room_detail', room_id=room.room_id)
    
    # Cannot kick self
    if target_user == request.user:
        messages.error(request, 'Cannot kick yourself.')
        return redirect('room_detail', room_id=room.room_id)
    
    # Check permissions
    is_admin = my_membership.role == 'admin'
    is_mod = my_membership.role == 'moderator'
    target_is_admin = target_membership.role == 'admin'
    target_is_mod = target_membership.role == 'moderator'
    
    if is_admin:
        # Admin can kick anyone (except creator - already checked)
        pass
    elif is_mod:
        # Mod can only kick regular members
        if target_is_admin or target_is_mod:
            messages.error(request, 'Moderators can only kick regular members.')
            return redirect('room_detail', room_id=room.room_id)
    else:
        messages.error(request, 'Only admins and moderators can kick members.')
        return redirect('room_detail', room_id=room.room_id)
    
    if request.method == 'POST':
        # Also remove subject moderator entries
        from subjects.models import SubjectModerator
        SubjectModerator.objects.filter(user=target_user, subject__room=room).delete()
        target_membership.delete()
        messages.success(request, f'{target_user.username} has been removed from the room.')
    
    return redirect('room_detail', room_id=room.room_id)


@login_required
def get_user_moderated_subjects(request, room_id, user_id):
    """AJAX endpoint to get subjects a user moderates in this room"""
    from django.http import JsonResponse
    from subjects.models import SubjectModerator
    
    room = get_object_or_404(Room, room_id=room_id)
    
    # Check admin permission
    try:
        my_membership = RoomMembership.objects.get(room=room, user=request.user)
    except RoomMembership.DoesNotExist:
        return JsonResponse({'error': 'Not a member'}, status=403)
    
    if my_membership.role != 'admin':
        return JsonResponse({'error': 'Admin only'}, status=403)
    
    # Get subjects the user moderates
    moderated_subject_ids = list(
        SubjectModerator.objects.filter(
            user_id=user_id, 
            subject__room=room
        ).values_list('subject_id', flat=True)
    )
    
    return JsonResponse({'subject_ids': moderated_subject_ids})
