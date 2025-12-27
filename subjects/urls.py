from django.urls import path
from . import views

urlpatterns = [
    path('room/<str:room_id>/subject/create/', views.subject_create, name='subject_create'),
    path('room/<str:room_id>/subject/<int:subject_id>/', views.subject_detail, name='subject_detail'),
    path('room/<str:room_id>/subject/<int:subject_id>/settings/', views.subject_settings, name='subject_settings'),
    path('room/<str:room_id>/subject/<int:subject_id>/delete/', views.subject_delete, name='subject_delete'),
    path('room/<str:room_id>/subject/<int:subject_id>/upload/', views.file_upload, name='file_upload'),
    path('room/<str:room_id>/subject/<int:subject_id>/file/<int:file_id>/', views.file_detail, name='file_detail'),
    path('room/<str:room_id>/subject/<int:subject_id>/file/<int:file_id>/edit/', views.file_edit, name='file_edit'),
    path('room/<str:room_id>/subject/<int:subject_id>/file/<int:file_id>/delete/', views.file_delete, name='file_delete'),
    path('room/<str:room_id>/subject/<int:subject_id>/file/<int:file_id>/toggle-hide/', views.file_toggle_hide, name='file_toggle_hide'),
    # Reactions and Likes
    path('room/<str:room_id>/subject/<int:subject_id>/file/<int:file_id>/react/', views.react_to_post, name='react_to_post'),
    path('room/<str:room_id>/subject/<int:subject_id>/file/<int:file_id>/comment/<int:comment_id>/like/', views.toggle_comment_like, name='toggle_comment_like'),
    # Comment Edit/Delete/Pin
    path('room/<str:room_id>/subject/<int:subject_id>/file/<int:file_id>/comment/<int:comment_id>/edit/', views.edit_comment, name='edit_comment'),
    path('room/<str:room_id>/subject/<int:subject_id>/file/<int:file_id>/comment/<int:comment_id>/delete/', views.delete_comment, name='delete_comment'),
    path('room/<str:room_id>/subject/<int:subject_id>/file/<int:file_id>/comment/<int:comment_id>/pin/', views.toggle_pin_comment, name='toggle_pin_comment'),
    # AJAX comment
    path('room/<str:room_id>/subject/<int:subject_id>/file/<int:file_id>/comment/add/', views.add_comment, name='add_comment'),
]

