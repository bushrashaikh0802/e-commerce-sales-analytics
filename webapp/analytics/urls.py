from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("login/", auth_views.LoginView.as_view(template_name="analytics/login.html", redirect_authenticated_user=True), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),

    path("", views.overview, name="overview"),
    path("dashboard/", views.dashboard_app, name="dashboard_app"),

    path("datasets/", views.dataset_list, name="dataset_list"),
    path("datasets/upload/", views.dataset_upload, name="dataset_upload"),
    path("datasets/<int:pk>/", views.dataset_detail, name="dataset_detail"),
    path("datasets/<int:pk>/explore/", views.explore, name="explore"),
    path("datasets/<int:pk>/download.<str:fmt>", views.dataset_download, name="dataset_download"),
    path("datasets/<int:pk>/activate/", views.dataset_activate, name="dataset_activate"),
    path("datasets/<int:pk>/delete/", views.dataset_delete, name="dataset_delete"),

    path("reports/", views.report_list, name="report_list"),
    path("reports/new/", views.report_new, name="report_new"),
    path("reports/<int:pk>/", views.report_detail, name="report_detail"),
    path("reports/<int:pk>/download.<str:fmt>", views.report_download, name="report_download"),
    path("reports/<int:pk>/delete/", views.report_delete, name="report_delete"),

    path("automation/", views.automation, name="automation"),
    path("automation/<int:pk>/<str:action>/", views.schedule_action, name="schedule_action"),

    path("users/", views.users, name="users"),
    path("users/<int:pk>/<str:action>/", views.user_action, name="user_action"),

    path("api/datasets/<int:pk>/overview/", views.api_overview, name="api_overview"),
    path("api/datasets/<int:pk>/periods/", views.api_periods, name="api_periods"),
    path("api/datasets/<int:pk>/drill/", views.api_drill, name="api_drill"),
    path("api/datasets/<int:pk>/analytics/", views.api_analytics, name="api_analytics"),
    path("api/datasets/<int:pk>/insights/", views.api_insights, name="api_insights"),
    path("export/<int:pk>/<str:fmt>/", views.quick_export, name="quick_export"),
]
