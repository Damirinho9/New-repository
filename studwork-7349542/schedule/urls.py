from django.urls import path
from . import views
urlpatterns=[path('',views.index,name='index'),path('generate/',views.create,name='create'),path('timetable/<int:pk>/',views.detail,name='detail'),path('lesson/<int:pk>/move/',views.edit,name='edit'),path('timetable/<int:pk>/export/',views.export,name='export')]
