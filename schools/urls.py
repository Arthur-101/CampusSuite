from django.urls import path
from . import views

urlpatterns = [
    # School creation and listing
    path('create/', views.school_create, name='school_create'),
    path('my-schools/', views.my_schools, name='my_schools'),
    
    # School dashboard (requires school_code)
    path('<str:school_code>/', views.school_dashboard, name='school_dashboard'),
    path('<str:school_code>/settings/', views.school_settings, name='school_settings'),
    
    # Student management
    path('<str:school_code>/students/', views.student_list, name='student_list'),
    path('<str:school_code>/students/add/', views.student_add, name='student_add'),
    path('<str:school_code>/students/import/', views.student_import, name='student_import'),
    path('<str:school_code>/students/template/', views.download_student_template, name='download_student_template'),
    path('<str:school_code>/students/<int:student_id>/', views.student_detail, name='student_detail'),
    path('<str:school_code>/students/pending/', views.pending_enrollments, name='pending_enrollments'),
    path('<str:school_code>/students/<int:student_id>/approve/', views.approve_student, name='approve_student'),
    path('<str:school_code>/students/<int:student_id>/reject/', views.reject_student, name='reject_student'),
    
    # Invite links
    path('<str:school_code>/invites/', views.invite_links, name='invite_links'),
    path('<str:school_code>/invites/create/', views.create_invite, name='create_invite'),
    path('<str:school_code>/invites/<int:invite_id>/toggle/', views.toggle_invite, name='toggle_invite'),
    
    # Timetable
    path('<str:school_code>/timetable/', views.timetable, name='timetable'),
    path('<str:school_code>/timetable/add/', views.timetable_add, name='timetable_add'),
    
    # Attendance
    path('<str:school_code>/attendance/', views.attendance_overview, name='attendance_overview'),
    path('<str:school_code>/attendance/take/', views.attendance_take, name='attendance_take'),
    path('<str:school_code>/attendance/session/<int:session_id>/', views.attendance_session, name='attendance_session'),
    path('<str:school_code>/attendance/report/', views.attendance_report, name='attendance_report'),
    path('<str:school_code>/attendance/export/<str:format>/', views.attendance_export, name='attendance_export'),
    
    # Join via invite link (no school_code prefix)
    path('join/<str:token>/', views.join_via_link, name='join_via_link'),
    
    # Self-enrollment
    path('enroll/', views.self_enroll, name='self_enroll'),
]
