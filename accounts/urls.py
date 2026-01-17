from django.urls import path
from . import views
from django.contrib.auth import views as auth_views

urlpatterns = [
  path('', views.role_based_login, name='home_login'),
  path('login/', views.role_based_login, name='role_login'),
  path('password-reset/', auth_views.PasswordResetView.as_view(), name='password_reset'),
  path('student/dashboard/', views.student_dashboard, name='student_dashboard'),
  path('lecturer/dashboard/', views.lecturer_dashboard, name='lecturer_dashboard'),
  path('course/<int:course_id>/', views.course_detail, name='course_detail'),
  path("notifications/", views.student_notifications, name="student_notifications"),
  path("reports/", views.reports_view, name="reports_view"),
  path("password-reset/", auth_views.PasswordResetView.as_view(), name="password_reset"),
  path("password-reset/done/", auth_views.PasswordResetDoneView.as_view(), name="password_reset_done"),
  path("password-reset-confirm/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(), name="password_reset_confirm"),
  path("password-reset-complete/", auth_views.PasswordResetCompleteView.as_view(), name="password_reset_complete"),
  #path('api/attendance/', views.attendance_api, name='attendance_api'),
  path('course/<int:course_id>/download/', views.download_attendance_csv, name='download_attendance_csv'),
 path('api/attendance/', views.mark_attendance, name='mark_attendance'),
 #path('api/attendance/rfid/', views.mark_attendance, name='mark_attendance'),
]