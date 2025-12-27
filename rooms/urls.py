from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('room/create/', views.room_create, name='room_create'),
    path('room/<str:room_id>/join/', views.room_join, name='room_join'),
    path('room/<str:room_id>/', views.room_detail, name='room_detail'),
    path('room/<str:room_id>/settings/', views.room_settings, name='room_settings'),
    path('room/<str:room_id>/settings/change-password/', views.room_change_password, name='room_change_password'),
    path('room/<str:room_id>/settings/unarchive/<int:subject_id>/', views.room_unarchive_subject, name='room_unarchive_subject'),
    path('room/<str:room_id>/member/<int:user_id>/manage/', views.room_manage_member, name='room_manage_member'),
    path('room/<str:room_id>/member/<int:user_id>/kick/', views.room_kick_member, name='room_kick_member'),
    path('room/<str:room_id>/member/<int:user_id>/moderated-subjects/', views.get_user_moderated_subjects, name='get_user_moderated_subjects'),
]
