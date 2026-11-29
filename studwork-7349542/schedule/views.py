import csv
from django.contrib.auth.decorators import login_required,permission_required
from django.shortcuts import render,redirect,get_object_or_404
from django.views.decorators.http import require_POST
from django.http import HttpResponse
from django.contrib import messages
from django.db import IntegrityError
from .models import Timetable,Lesson,StudyGroup,Teacher,Room,Slot
from .services import generate,move
from .solver import SchedulingError
@login_required
@permission_required('schedule.view_timetable',raise_exception=True)
def index(request):return render(request,'schedule/index.html',{'tables':Timetable.objects.order_by('-created')})
@login_required
@permission_required('schedule.view_timetable',raise_exception=True)
def detail(request,pk):
 t=get_object_or_404(Timetable,pk=pk);qs=Lesson.objects.filter(timetable=t).select_related('plan__subject','teacher','group','room','slot').order_by('slot__day','slot__order','room__name')
 for field in ('group','teacher','room'):
  val=request.GET.get(field,'')
  if val.isdecimal():qs=qs.filter(**{field+'_id':int(val)})
 return render(request,'schedule/detail.html',{'t':t,'lessons':qs,'groups':StudyGroup.objects.all(),'teachers':Teacher.objects.all(),'rooms':Room.objects.all(),'slots':Slot.objects.all()})
@permission_required('schedule.add_timetable',raise_exception=True)
@require_POST
def create(request):
 try:t=generate(request.POST.get('name','').strip());return redirect('detail',pk=t.pk)
 except SchedulingError as e:messages.error(request,str(e));return redirect('index')
 except IntegrityError:messages.error(request,'Не удалось сохранить расписание: конфликт данных');return redirect('index')
@permission_required('schedule.change_lesson',raise_exception=True)
@require_POST
def edit(request,pk):
 l=get_object_or_404(Lesson,pk=pk)
 try:move(pk,int(request.POST['slot']),int(request.POST['room']));messages.success(request,'Занятие перенесено')
 except SchedulingError as e:messages.error(request,str(e))
 except (IntegrityError,ValueError,KeyError):messages.error(request,'Не удалось сохранить перенос: проверьте введенные данные')
 return redirect('detail',pk=l.timetable_id)
@login_required
@permission_required('schedule.view_timetable',raise_exception=True)
def export(request,pk):
 t=get_object_or_404(Timetable,pk=pk);res=HttpResponse(content_type='text/csv; charset=utf-8');res['Content-Disposition']='attachment; filename="timetable.csv"';res.write('\ufeff');w=csv.writer(res,delimiter=';');w.writerow(['День','Пара','Группа','Дисциплина','Преподаватель','Аудитория'])
 def safe(x):
  s=str(x);return "'"+s if s.startswith(('=','+','-','@','\t','\r')) else s
 for l in Lesson.objects.filter(timetable=t).select_related('plan__subject','group','teacher','room','slot').order_by('slot__day','slot__order'):w.writerow([l.slot.day,l.slot.order,*map(safe,[l.group,l.plan.subject,l.teacher,l.room])])
 return res
