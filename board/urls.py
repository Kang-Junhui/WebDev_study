from django.urls import path
from . import views

app_name = 'board'

urlpatterns = [
    path('', views.index, name='index'),
    path('write/', views.write, name='write'),
    path('detail/<int:post_id>/', views.detail, name='detail'),
    path('edit/<int:post_id>/', views.edit, name='edit'),
    path('vote/<int:post_id>/', views.vote_survey, name='vote'),
    path('delete/<int:post_id>/', views.delete_post, name='delete'),
]