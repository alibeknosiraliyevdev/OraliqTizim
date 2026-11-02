from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import StudentGroup, User


@admin.register(StudentGroup)
class StudentGroupAdmin(admin.ModelAdmin):
    list_display = ('name', 'teacher', 'student_count')
    search_fields = ('name',)

    @admin.display(description="Talabalar soni")
    def student_count(self, obj):
        return obj.students.count()


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('OraliqTizim', {'fields': ('role', 'lms_id', 'group')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('OraliqTizim', {'fields': ('role', 'lms_id', 'group')}),
    )
    list_display = ('username', 'lms_id', 'role', 'group', 'is_active')
    list_filter = ('role', 'group', 'is_active')
    search_fields = ('username', 'lms_id', 'first_name', 'last_name')