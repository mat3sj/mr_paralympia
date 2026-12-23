from django.urls import path

from newsletters import views

urlpatterns = [
    path('newsletters/unsubscribe/<str:token>/', views.unsubscribe, name='newsletter_unsubscribe'),
]
