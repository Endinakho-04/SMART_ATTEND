from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser,Lecturer, Student, Course, Session, Attendance


class CustomUserAdmin(UserAdmin):
    model = CustomUser
    list_display = ('username', 'email', 'role', 'is_staff', 'is_active')
    list_filter = ('role', 'is_staff', 'is_active')
    fieldsets = (
        (None, {'fields': ('username', 'email', 'password', 'role', 'student_number')}),
        ('Permissions', {'fields': ('is_staff', 'is_active', 'is_superuser', 'groups', 'user_permissions')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'email', 'password1', 'password2', 'role', 'student_number', 'is_staff', 'is_active')}
         ),
    )
    search_fields = ('username', 'email')
    ordering = ('username',)
admin.site.register(CustomUser,CustomUserAdmin)
admin.site.register(Lecturer)
admin.site.register(Student)
admin.site.register(Course)
admin.site.register(Session)
admin.site.register(Attendance)
