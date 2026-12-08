from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "CommerceIQ administration"
admin.site.site_title = "CommerceIQ admin"

handler403 = "analytics.views.error_403"
handler404 = "analytics.views.error_404"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("analytics.urls")),
]
