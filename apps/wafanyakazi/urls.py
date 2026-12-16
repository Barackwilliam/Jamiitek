from django.urls import path

from . import views

urlpatterns = [
    path('manage/wafanyakazi/', views.dashboard, name='wafanyakazi_dashboard'),
    path('manage/wafanyakazi/endesha/', views.run_now, name='wafanyakazi_run'),
    path('manage/wafanyakazi/mtihani/', views.exam, name='wafanyakazi_exam'),
    path('manage/wafanyakazi/maamuzi/', views.decisions_now, name='wafanyakazi_maamuzi'),
    path('manage/wafanyakazi/kitabu/', views.kitabu, name='wafanyakazi_kitabu'),
    path('manage/wafanyakazi/miradi/', views.miradi, name='wafanyakazi_miradi'),
    path('manage/wafanyakazi/miradi/mpya/', views.mradi, name='wafanyakazi_mradi_mpya'),
    path('manage/wafanyakazi/miradi/<int:pk>/', views.mradi, name='wafanyakazi_mradi'),
    path('manage/wafanyakazi/masomo/', views.masomo, name='wafanyakazi_masomo'),
    path('manage/seo/', views.seo_report, name='wafanyakazi_seo'),
    path('manage/wafanyakazi/kazi/<int:pk>/<str:action>/', views.task_action, name='wafanyakazi_action'),
    path('tasks/wafanyakazi/', views.cron, name='wafanyakazi_cron'),
    path('wafanyakazi/api/hali/', views.api_status, name='wafanyakazi_api_status'),
    path('wafanyakazi/api/kazi/<int:pk>/idhinisha/', views.api_approve, name='wafanyakazi_api_approve'),
    path('wafanyakazi/api/kazi/<int:pk>/kataa/', views.api_reject, name='wafanyakazi_api_reject'),
    path('wafanyakazi/api/endesha/', views.api_run, name='wafanyakazi_api_run'),
]
