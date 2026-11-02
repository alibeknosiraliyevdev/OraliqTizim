from django.shortcuts import redirect


def home(request):
    """Rolga qarab yo'naltiradi: talaba, o'qituvchi yoki admin."""
    user = request.user
    if not user.is_authenticated:
        return redirect('login')
    if user.is_superuser or user.role == 'admin':
        return redirect('admin:index')
    if user.role == 'teacher':
        return redirect('teacher_home')
    return redirect('student_home')