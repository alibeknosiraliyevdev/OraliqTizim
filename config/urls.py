"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from apps.base.views import home
from django.contrib.auth.views import LoginView
from apps.accounts.views import profile_settings, SafeLogoutView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/login/', LoginView.as_view(redirect_authenticated_user=True), name='login'),
    path('accounts/', include('django.contrib.auth.urls')),
    path('accounts/profile/', profile_settings, name='profile_settings'),
    path('accounts/logout/', SafeLogoutView.as_view(), name='logout'),
    path('student/', include('apps.exams.urls')),
    path('teacher/questions/', include('apps.bank.teacher_urls')),
    path('teacher/', include('apps.exams.teacher_urls')),
    path('', home, name='home'),
]