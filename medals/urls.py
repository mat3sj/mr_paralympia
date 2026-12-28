from django.urls import path

from medals import views

urlpatterns = [
    path('medals/', views.medal_list, name='medal_list'),
]
