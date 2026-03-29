"""
URL configuration for socialdistribution project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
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
from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path
from django.views.generic import RedirectView
from authors.views import register
from entries.views import stream_page

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="login", permanent=False)),
    path('admin/', admin.site.urls),
    path("accounts/register/", register, name="register"),
    path("accounts/", include("django.contrib.auth.urls")),
    path('api/', include('authors.urls')),
    path('api/', include('entries.api_urls')),
    path('api/', include('interactions.urls')),
    path('api/', include('follows.api_urls')),
    path('', include('authors.web_urls')),
    path('', include('follows.web_urls')),
    path("entries/", include("entries.urls")),
    path("stream/", stream_page, name="stream-page"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
