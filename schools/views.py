from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.db.models import Q, Count
from django.utils import timezone
from django.core.paginator import Paginator

from .models import (
    School, SchoolAdmin, StudentProfile, StudentEnrollment,
    InviteLink, Timetable, AttendanceSession, AttendanceRecord, Notification
)
from rooms.models import Room, RoomMembership


def get_school_and_check_permission(request, school_code, allowed_roles=None):
    """Helper to get school and verify user has permission"""
    school = get_object_or_404(School, school_code=school_code)
    
    if allowed_roles is None:
        allowed_roles = ['owner', 'admin', 'teacher']
    
    admin_role = SchoolAdmin.objects.filter(
        school=school, user=request.user, role__in=allowed_roles
    ).first()
    
    if not admin_role:
        return school, None
    
    return school, admin_role


# ============================================
# School Creation and Listing
# ============================================

@login_required
def school_create(request):
    """Create a new school"""
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        description = request.POST.get('description', '').strip()
        contact_email = request.POST.get('contact_email', '').strip()
        contact_phone = request.POST.get('contact_phone', '').strip()
        address = request.POST.get('address', '').strip()
        
        if not name:
            messages.error(request, 'School name is required.')
            return render(request, 'schools/create.html')
        
        # Create school
        school = School.objects.create(
            name=name,
            description=description,
            contact_email=contact_email,
            contact_phone=contact_phone,
            address=address,
            created_by=request.user
        )
        
        # Make creator the owner
        SchoolAdmin.objects.create(
            school=school,
            user=request.user,
            role='owner'
        )
        
        messages.success(request, f'School "{school.name}" created successfully! Code: {school.school_code}')
        return redirect('school_dashboard', school_code=school.school_code)
    
    return render(request, 'schools/create.html')


@login_required
def my_schools(request):
    """List schools the user administers or is a student of"""
    # Schools where user is admin/teacher
    admin_roles = SchoolAdmin.objects.filter(user=request.user).select_related('school')
    
    # Schools where user is a student
    student_profile = StudentProfile.objects.filter(user=request.user).select_related('school').first()
    
    return render(request, 'schools/my_schools.html', {
        'admin_roles': admin_roles,
        'student_profile': student_profile,
    })


# ============================================
# School Dashboard
# ============================================

@login_required
def school_dashboard(request, school_code):
    """Main school dashboard"""
    school, admin_role = get_school_and_check_permission(request, school_code)
    
    if not admin_role:
        # Check if user is a student
        student = StudentProfile.objects.filter(user=request.user, school=school).first()
        if student:
            return render(request, 'schools/student_dashboard.html', {
                'school': school,
                'student': student,
            })
        messages.error(request, 'You do not have access to this school.')
        return redirect('home')
    
    # Get stats
    total_students = school.students.filter(is_active=True, is_approved=True).count()
    pending_students = school.students.filter(is_approved=False).count()
    total_rooms = school.rooms.count()
    total_teachers = school.admins.filter(role__in=['teacher', 'admin', 'owner']).count()
    
    # Recent attendance sessions
    recent_sessions = AttendanceSession.objects.filter(school=school).order_by('-date')[:5]
    
    # Pending enrollments
    pending_enrollments = school.students.filter(is_approved=False)[:5]
    
    return render(request, 'schools/dashboard.html', {
        'school': school,
        'admin_role': admin_role,
        'total_students': total_students,
        'pending_students': pending_students,
        'total_rooms': total_rooms,
        'total_teachers': total_teachers,
        'recent_sessions': recent_sessions,
        'pending_enrollments': pending_enrollments,
    })


@login_required
def school_settings(request, school_code):
    """School settings - owner only"""
    school, admin_role = get_school_and_check_permission(request, school_code, ['owner'])
    
    if not admin_role:
        messages.error(request, 'Only school owners can access settings.')
        return redirect('school_dashboard', school_code=school_code)
    
    if request.method == 'POST':
        school.name = request.POST.get('name', school.name).strip()
        school.description = request.POST.get('description', '').strip()
        school.contact_email = request.POST.get('contact_email', '').strip()
        school.contact_phone = request.POST.get('contact_phone', '').strip()
        school.address = request.POST.get('address', '').strip()
        
        if 'logo' in request.FILES:
            school.logo = request.FILES['logo']
        
        school.save()
        messages.success(request, 'School settings updated.')
        return redirect('school_settings', school_code=school_code)
    
    return render(request, 'schools/settings.html', {
        'school': school,
        'admin_role': admin_role,
    })


# ============================================
# Student Management
# ============================================

@login_required
def student_list(request, school_code):
    """List all students in school"""
    school, admin_role = get_school_and_check_permission(request, school_code)
    
    if not admin_role:
        messages.error(request, 'You do not have access to this school.')
        return redirect('home')
    
    students = school.students.filter(is_approved=True).select_related('user')
    
    # Filters
    class_filter = request.GET.get('class', '')
    section_filter = request.GET.get('section', '')
    search = request.GET.get('q', '')
    
    if class_filter:
        students = students.filter(class_name=class_filter)
    if section_filter:
        students = students.filter(section=section_filter)
    if search:
        students = students.filter(
            Q(user__username__icontains=search) |
            Q(admission_number__icontains=search) |
            Q(roll_number__icontains=search)
        )
    
    # Get unique classes and sections for filter dropdowns
    classes = school.students.values_list('class_name', flat=True).distinct()
    sections = school.students.values_list('section', flat=True).distinct()
    
    # Pagination
    paginator = Paginator(students, 25)
    page = request.GET.get('page', 1)
    students = paginator.get_page(page)
    
    return render(request, 'schools/student_list.html', {
        'school': school,
        'admin_role': admin_role,
        'students': students,
        'classes': classes,
        'sections': sections,
        'class_filter': class_filter,
        'section_filter': section_filter,
        'search': search,
    })


@login_required
def student_add(request, school_code):
    """Add students via file upload or manual spreadsheet entry"""
    school, admin_role = get_school_and_check_permission(request, school_code, ['owner', 'admin'])
    
    if not admin_role:
        messages.error(request, 'You do not have permission to add students.')
        return redirect('school_dashboard', school_code=school_code)
    
    import_results = None
    
    if request.method == 'POST':
        action = request.POST.get('action', '')
        from django.contrib.auth.models import User
        
        if action == 'import':
            # Handle file upload
            import_results = process_student_import(request, school)
        
        elif action == 'manual':
            # Handle manual spreadsheet entry
            import_results = process_manual_entry(request, school)
        
        if import_results and import_results['success'] > 0:
            messages.success(request, f'{import_results["success"]} student(s) added successfully.')
        if import_results and import_results['errors']:
            messages.warning(request, f'{len(import_results["errors"])} error(s) occurred during import.')
    
    return render(request, 'schools/student_add.html', {
        'school': school,
        'admin_role': admin_role,
        'import_results': import_results,
    })


def process_student_import(request, school):
    """Process CSV or Excel file upload"""
    import csv
    import io
    from django.contrib.auth.models import User
    
    results = {'success': 0, 'errors': []}
    
    if 'file' not in request.FILES:
        results['errors'].append('No file uploaded.')
        return results
    
    uploaded_file = request.FILES['file']
    filename = uploaded_file.name.lower()
    
    try:
        if filename.endswith('.csv'):
            # Process CSV
            decoded = uploaded_file.read().decode('utf-8-sig')
            reader = csv.DictReader(io.StringIO(decoded))
            rows = list(reader)
        elif filename.endswith(('.xlsx', '.xls')):
            # Process Excel
            import openpyxl
            wb = openpyxl.load_workbook(uploaded_file)
            ws = wb.active
            headers = [cell.value for cell in ws[1]]
            rows = []
            for row in ws.iter_rows(min_row=2, values_only=True):
                if any(row):  # Skip empty rows
                    rows.append(dict(zip(headers, row)))
        else:
            results['errors'].append('Unsupported file format. Use CSV or Excel.')
            return results
        
        for i, row in enumerate(rows, start=2):
            try:
                username = str(row.get('username', '') or '').strip()
                admission = str(row.get('admission_number', '') or '').strip()
                roll = str(row.get('roll_number', '') or '').strip()
                class_name = str(row.get('class', '') or '').strip()
                section = str(row.get('section', '') or '').strip()
                
                if not username or not admission or not class_name:
                    results['errors'].append(f'Row {i}: Missing required fields (username, admission_number, class).')
                    continue
                
                try:
                    user = User.objects.get(username=username)
                except User.DoesNotExist:
                    results['errors'].append(f'Row {i}: User "{username}" not found.')
                    continue
                
                if hasattr(user, 'student_profile'):
                    results['errors'].append(f'Row {i}: User "{username}" is already a student.')
                    continue
                
                StudentProfile.objects.create(
                    user=user,
                    school=school,
                    admission_number=admission,
                    roll_number=roll,
                    class_name=class_name,
                    section=section,
                    is_approved=True,
                    approved_by=request.user,
                    approved_at=timezone.now()
                )
                results['success'] += 1
                
            except Exception as e:
                results['errors'].append(f'Row {i}: {str(e)}')
    
    except Exception as e:
        results['errors'].append(f'Error reading file: {str(e)}')
    
    return results


def process_manual_entry(request, school):
    """Process manual spreadsheet entry"""
    from django.contrib.auth.models import User
    
    results = {'success': 0, 'errors': []}
    
    # Find all rows by looking for username fields
    row_num = 1
    while True:
        username = request.POST.get(f'username_{row_num}', '').strip()
        admission = request.POST.get(f'admission_{row_num}', '').strip()
        roll = request.POST.get(f'roll_{row_num}', '').strip()
        class_name = request.POST.get(f'class_{row_num}', '').strip()
        section = request.POST.get(f'section_{row_num}', '').strip()
        
        if not username and not admission:
            # Check if there are more rows
            next_username = request.POST.get(f'username_{row_num + 1}', '').strip()
            if not next_username:
                break
            row_num += 1
            continue
        
        if not username or not admission or not class_name:
            if username:  # Only report error if partially filled
                results['errors'].append(f'Row {row_num}: Missing required fields.')
            row_num += 1
            continue
        
        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            results['errors'].append(f'Row {row_num}: User "{username}" not found.')
            row_num += 1
            continue
        
        if hasattr(user, 'student_profile'):
            results['errors'].append(f'Row {row_num}: User "{username}" is already a student.')
            row_num += 1
            continue
        
        try:
            StudentProfile.objects.create(
                user=user,
                school=school,
                admission_number=admission,
                roll_number=roll,
                class_name=class_name,
                section=section,
                is_approved=True,
                approved_by=request.user,
                approved_at=timezone.now()
            )
            results['success'] += 1
        except Exception as e:
            results['errors'].append(f'Row {row_num}: {str(e)}')
        
        row_num += 1
    
    return results


@login_required
def download_student_template(request, school_code):
    """Download CSV or Excel template for student import"""
    school, admin_role = get_school_and_check_permission(request, school_code, ['owner', 'admin'])
    
    if not admin_role:
        return HttpResponse('Permission denied', status=403)
    
    file_format = request.GET.get('format', 'csv')
    
    # Column order: admission_number (primary), username, class, section, roll_number
    headers = ['admission_number', 'username', 'class', 'section', 'roll_number']
    
    if file_format == 'csv':
        import csv
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="student_import_template.csv"'
        
        writer = csv.writer(response)
        writer.writerow(headers)
        # Empty template - no sample data
        
        return response
    
    elif file_format == 'xlsx':
        import openpyxl
        from openpyxl.styles import Font, PatternFill
        import io
        
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Students"
        
        # Headers with styling
        header_fill = PatternFill(start_color='4F81BD', end_color='4F81BD', fill_type='solid')
        header_font = Font(bold=True, color='FFFFFF')
        
        for col, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.fill = header_fill
            cell.font = header_font
        
        # Empty template - no sample data
        
        # Adjust column widths
        ws.column_dimensions['A'].width = 18  # admission_number
        ws.column_dimensions['B'].width = 20  # username
        ws.column_dimensions['C'].width = 12  # class
        ws.column_dimensions['D'].width = 10  # section
        ws.column_dimensions['E'].width = 12  # roll_number
        
        # Save to response
        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        
        response = HttpResponse(
            output.read(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = f'attachment; filename="student_import_template.xlsx"'
        return response
    
    return HttpResponse('Unsupported format', status=400)


@login_required
def student_import(request, school_code):
    """Bulk import students from CSV"""
    school, admin_role = get_school_and_check_permission(request, school_code, ['owner', 'admin'])
    
    if not admin_role:
        messages.error(request, 'You do not have permission to import students.')
        return redirect('school_dashboard', school_code=school_code)
    
    # TODO: Implement CSV import
    return render(request, 'schools/student_import.html', {
        'school': school,
        'admin_role': admin_role,
    })


@login_required
def student_detail(request, school_code, student_id):
    """View student details"""
    school, admin_role = get_school_and_check_permission(request, school_code)
    
    if not admin_role:
        messages.error(request, 'You do not have access to this school.')
        return redirect('home')
    
    student = get_object_or_404(StudentProfile, id=student_id, school=school)
    
    # Get attendance records
    attendance = AttendanceRecord.objects.filter(student=student).select_related('session')[:20]
    
    return render(request, 'schools/student_detail.html', {
        'school': school,
        'admin_role': admin_role,
        'student': student,
        'attendance': attendance,
    })


@login_required
def pending_enrollments(request, school_code):
    """View pending student enrollments for approval"""
    school, admin_role = get_school_and_check_permission(request, school_code, ['owner', 'admin'])
    
    if not admin_role:
        messages.error(request, 'You do not have permission to manage enrollments.')
        return redirect('school_dashboard', school_code=school_code)
    
    pending = school.students.filter(is_approved=False).select_related('user')
    
    return render(request, 'schools/pending_enrollments.html', {
        'school': school,
        'admin_role': admin_role,
        'pending': pending,
    })


@login_required
def approve_student(request, school_code, student_id):
    """Approve a pending student enrollment"""
    school, admin_role = get_school_and_check_permission(request, school_code, ['owner', 'admin'])
    
    if not admin_role:
        messages.error(request, 'You do not have permission to approve students.')
        return redirect('school_dashboard', school_code=school_code)
    
    student = get_object_or_404(StudentProfile, id=student_id, school=school, is_approved=False)
    student.is_approved = True
    student.approved_by = request.user
    student.approved_at = timezone.now()
    student.save()
    
    # Send notification
    Notification.objects.create(
        user=student.user,
        notification_type='enrollment_approved',
        title='Enrollment Approved',
        message=f'Your enrollment at {school.name} has been approved!',
        link=f'/school/{school.school_code}/'
    )
    
    messages.success(request, f'Student "{student.user.username}" approved.')
    return redirect('pending_enrollments', school_code=school_code)


@login_required
def reject_student(request, school_code, student_id):
    """Reject a pending student enrollment"""
    school, admin_role = get_school_and_check_permission(request, school_code, ['owner', 'admin'])
    
    if not admin_role:
        messages.error(request, 'You do not have permission to reject students.')
        return redirect('school_dashboard', school_code=school_code)
    
    student = get_object_or_404(StudentProfile, id=student_id, school=school, is_approved=False)
    
    # Send notification before deleting
    Notification.objects.create(
        user=student.user,
        notification_type='enrollment_rejected',
        title='Enrollment Rejected',
        message=f'Your enrollment request at {school.name} was not approved.',
    )
    
    student.delete()
    
    messages.success(request, 'Enrollment request rejected.')
    return redirect('pending_enrollments', school_code=school_code)


# ============================================
# Invite Links
# ============================================

@login_required
def invite_links(request, school_code):
    """Manage invite links"""
    school, admin_role = get_school_and_check_permission(request, school_code, ['owner', 'admin'])
    
    if not admin_role:
        messages.error(request, 'You do not have permission to manage invites.')
        return redirect('school_dashboard', school_code=school_code)
    
    invites = school.invite_links.all()
    
    return render(request, 'schools/invite_links.html', {
        'school': school,
        'admin_role': admin_role,
        'invites': invites,
    })


@login_required
def create_invite(request, school_code):
    """Create a new invite link"""
    school, admin_role = get_school_and_check_permission(request, school_code, ['owner', 'admin'])
    
    if not admin_role:
        messages.error(request, 'You do not have permission to create invites.')
        return redirect('school_dashboard', school_code=school_code)
    
    if request.method == 'POST':
        role = request.POST.get('role', 'student')
        max_uses = int(request.POST.get('max_uses', 0))
        target_class = request.POST.get('target_class', '').strip()
        target_section = request.POST.get('target_section', '').strip()
        
        invite = InviteLink.objects.create(
            school=school,
            role=role,
            max_uses=max_uses,
            target_class=target_class,
            target_section=target_section,
            created_by=request.user
        )
        
        messages.success(request, f'Invite link created: {request.build_absolute_uri(invite.get_url())}')
        return redirect('invite_links', school_code=school_code)
    
    return render(request, 'schools/create_invite.html', {
        'school': school,
        'admin_role': admin_role,
    })


@login_required
def toggle_invite(request, school_code, invite_id):
    """Toggle invite link active status"""
    school, admin_role = get_school_and_check_permission(request, school_code, ['owner', 'admin'])
    
    if not admin_role:
        return JsonResponse({'error': 'Permission denied'}, status=403)
    
    invite = get_object_or_404(InviteLink, id=invite_id, school=school)
    invite.is_active = not invite.is_active
    invite.save()
    
    return JsonResponse({'success': True, 'is_active': invite.is_active})


# ============================================
# Join via Invite Link
# ============================================

@login_required
def join_via_link(request, token):
    """Join a school via invite link"""
    invite = get_object_or_404(InviteLink, token=token)
    
    if not invite.is_valid:
        messages.error(request, 'This invite link is no longer valid.')
        return redirect('home')
    
    # Check if user already has a student profile
    if invite.role == 'student' and hasattr(request.user, 'student_profile'):
        messages.error(request, 'You are already a student at another school.')
        return redirect('home')
    
    if request.method == 'POST':
        if invite.role == 'student':
            admission_number = request.POST.get('admission_number', '').strip()
            roll_number = request.POST.get('roll_number', '').strip()
            class_name = request.POST.get('class_name', invite.target_class).strip()
            section = request.POST.get('section', invite.target_section).strip()
            
            if not admission_number or not class_name:
                messages.error(request, 'Admission number and class are required.')
                return render(request, 'schools/join_invite.html', {'invite': invite})
            
            StudentProfile.objects.create(
                user=request.user,
                school=invite.school,
                admission_number=admission_number,
                roll_number=roll_number,
                class_name=class_name,
                section=section,
                is_approved=True,  # Auto-approved via invite
            )
            
            messages.success(request, f'You have joined {invite.school.name} as a student!')
        
        elif invite.role == 'teacher':
            # Check if already an admin
            if SchoolAdmin.objects.filter(school=invite.school, user=request.user).exists():
                messages.error(request, 'You are already a member of this school.')
                return redirect('school_dashboard', school_code=invite.school.school_code)
            
            SchoolAdmin.objects.create(
                school=invite.school,
                user=request.user,
                role='teacher'
            )
            
            messages.success(request, f'You have joined {invite.school.name} as a teacher!')
        
        # Increment uses
        invite.uses += 1
        invite.save()
        
        return redirect('school_dashboard', school_code=invite.school.school_code)
    
    return render(request, 'schools/join_invite.html', {
        'invite': invite,
    })


# ============================================
# Self Enrollment
# ============================================

@login_required
def self_enroll(request):
    """Self-enroll in a school by code"""
    if request.method == 'POST':
        school_code = request.POST.get('school_code', '').strip().upper()
        admission_number = request.POST.get('admission_number', '').strip()
        class_name = request.POST.get('class_name', '').strip()
        section = request.POST.get('section', '').strip()
        
        try:
            school = School.objects.get(school_code=school_code)
        except School.DoesNotExist:
            messages.error(request, 'School not found. Please check the code.')
            return render(request, 'schools/self_enroll.html')
        
        # Check if already a student
        if hasattr(request.user, 'student_profile'):
            messages.error(request, 'You are already a student at another school.')
            return render(request, 'schools/self_enroll.html')
        
        # Create pending enrollment
        StudentProfile.objects.create(
            user=request.user,
            school=school,
            admission_number=admission_number,
            class_name=class_name,
            section=section,
            is_approved=False  # Pending approval
        )
        
        # Notify school admins
        admins = SchoolAdmin.objects.filter(school=school, role__in=['owner', 'admin'])
        for admin in admins:
            Notification.objects.create(
                user=admin.user,
                notification_type='enrollment_request',
                title='New Enrollment Request',
                message=f'{request.user.username} has requested to join {school.name}.',
                link=f'/school/{school.school_code}/students/pending/'
            )
        
        messages.success(request, 'Enrollment request submitted. Waiting for approval.')
        return redirect('home')
    
    return render(request, 'schools/self_enroll.html')


# ============================================
# Timetable (Placeholder)
# ============================================

@login_required
def timetable(request, school_code):
    """View school timetable"""
    school, admin_role = get_school_and_check_permission(request, school_code)
    
    if not admin_role:
        messages.error(request, 'You do not have access to this school.')
        return redirect('home')
    
    timetables = school.timetables.filter(is_active=True)
    
    return render(request, 'schools/timetable.html', {
        'school': school,
        'admin_role': admin_role,
        'timetables': timetables,
    })


@login_required
def timetable_add(request, school_code):
    """Add timetable entry"""
    school, admin_role = get_school_and_check_permission(request, school_code, ['owner', 'admin'])
    
    if not admin_role:
        messages.error(request, 'You do not have permission to modify timetable.')
        return redirect('school_dashboard', school_code=school_code)
    
    # TODO: Implement timetable creation
    return render(request, 'schools/timetable_add.html', {
        'school': school,
        'admin_role': admin_role,
    })


# ============================================
# Attendance (Placeholder)
# ============================================

@login_required
def attendance_overview(request, school_code):
    """Attendance overview"""
    school, admin_role = get_school_and_check_permission(request, school_code)
    
    if not admin_role:
        messages.error(request, 'You do not have access to this school.')
        return redirect('home')
    
    sessions = AttendanceSession.objects.filter(school=school).order_by('-date')[:20]
    
    return render(request, 'schools/attendance_overview.html', {
        'school': school,
        'admin_role': admin_role,
        'sessions': sessions,
    })


@login_required
def attendance_take(request, school_code):
    """Start taking attendance"""
    school, admin_role = get_school_and_check_permission(request, school_code)
    
    if not admin_role:
        messages.error(request, 'You do not have permission to take attendance.')
        return redirect('school_dashboard', school_code=school_code)
    
    if request.method == 'POST':
        session_type = request.POST.get('session_type', 'room')
        room_id = request.POST.get('room_id')
        subject_id = request.POST.get('subject_id')
        date = request.POST.get('date', timezone.now().date())
        
        session = AttendanceSession.objects.create(
            school=school,
            session_type=session_type,
            room_id=room_id if room_id else None,
            subject_id=subject_id if subject_id else None,
            date=date,
            started_by=request.user
        )
        
        return redirect('attendance_session', school_code=school_code, session_id=session.id)
    
    rooms = school.rooms.all()
    
    return render(request, 'schools/attendance_take.html', {
        'school': school,
        'admin_role': admin_role,
        'rooms': rooms,
    })


@login_required
def attendance_session(request, school_code, session_id):
    """Mark attendance for a session"""
    school, admin_role = get_school_and_check_permission(request, school_code)
    
    if not admin_role:
        messages.error(request, 'You do not have permission to mark attendance.')
        return redirect('school_dashboard', school_code=school_code)
    
    session = get_object_or_404(AttendanceSession, id=session_id, school=school)
    
    # Get students - either from room enrollment or all school students
    if session.room:
        enrollments = StudentEnrollment.objects.filter(room=session.room)
        students = [e.student for e in enrollments]
    else:
        students = list(school.students.filter(is_approved=True, is_active=True))
    
    if request.method == 'POST':
        for student in students:
            status = request.POST.get(f'status_{student.id}', 'A')
            notes = request.POST.get(f'notes_{student.id}', '')
            
            AttendanceRecord.objects.update_or_create(
                session=session,
                student=student,
                defaults={
                    'status': status,
                    'notes': notes,
                    'marked_by': request.user
                }
            )
        
        messages.success(request, 'Attendance saved successfully.')
        return redirect('attendance_overview', school_code=school_code)
    
    # Get existing records
    existing_records = {r.student_id: r for r in session.records.all()}
    
    return render(request, 'schools/attendance_session.html', {
        'school': school,
        'admin_role': admin_role,
        'session': session,
        'students': students,
        'existing_records': existing_records,
    })


@login_required
def attendance_report(request, school_code):
    """Generate attendance report"""
    school, admin_role = get_school_and_check_permission(request, school_code)
    
    if not admin_role:
        messages.error(request, 'You do not have access to this school.')
        return redirect('home')
    
    # TODO: Implement report generation
    return render(request, 'schools/attendance_report.html', {
        'school': school,
        'admin_role': admin_role,
    })


@login_required
def attendance_export(request, school_code, format):
    """Export attendance data"""
    school, admin_role = get_school_and_check_permission(request, school_code)
    
    if not admin_role:
        return HttpResponse('Permission denied', status=403)
    
    # TODO: Implement export in various formats
    if format == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="attendance_{school_code}.csv"'
        return response
    
    return HttpResponse('Format not supported', status=400)
