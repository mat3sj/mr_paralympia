from django.urls import path

from challenges import api, views

urlpatterns = [
    path('', views.home, name='home'),
    path('day/', views.day, name='day'),
    path('day/<str:date_text>/', views.day, name='day'),
    path('board/', views.board, name='board'),
    path('players/<int:user_id>/', views.player, name='player'),
    path('join/', views.join, name='join'),
    path('exercises/', views.exercises, name='exercises'),
    path('stats/', views.stats, name='stats'),
    path('participants/', views.manage_participants, name='manage_participants'),
    path('api/sync/', api.sync, name='api_sync'),
]
