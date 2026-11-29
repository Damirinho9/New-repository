from django.contrib import admin
from .models import Teacher,StudyGroup,Subject,Room,Slot,Unavailable,Plan,Timetable,Lesson
class ReferenceAdmin(admin.ModelAdmin):
 def has_add_permission(self,request):return not Timetable.objects.exists() and super().has_add_permission(request)
 def has_change_permission(self,request,obj=None):return not Timetable.objects.exists() and super().has_change_permission(request,obj)
 def has_delete_permission(self,request,obj=None):return not Timetable.objects.exists() and super().has_delete_permission(request,obj)
for m in (Teacher,StudyGroup,Subject,Room,Slot,Unavailable,Plan):admin.site.register(m,ReferenceAdmin)
@admin.register(Timetable)
class TimetableAdmin(admin.ModelAdmin):
 def has_add_permission(self,request):return False
 def has_change_permission(self,request,obj=None):return False
@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
 def has_add_permission(self,request):return False
 def has_change_permission(self,request,obj=None):return False
 def has_delete_permission(self,request,obj=None):return False
