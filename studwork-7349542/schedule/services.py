from django.db import transaction
from . import models as m
from .solver import Need,Room,Slot,Placement,solve,violations,SchedulingError

def inputs():
 return ([Need(p.pk,p.teacher_id,p.group_id,p.group.size,p.kind,p.count) for p in m.Plan.objects.select_related('group')], [Room(r.pk,r.capacity,r.kind) for r in m.Room.objects.all()], [Slot(s.pk,s.day,s.order) for s in m.Slot.objects.all()], set(m.Unavailable.objects.values_list('teacher_id','slot_id')))
@transaction.atomic
def generate(name):
 if not name.strip():raise SchedulingError('Укажите период')
 if m.Timetable.objects.filter(name=name).exists():raise SchedulingError('Период уже существует; укажите новое название')
 n,r,s,b=inputs()
 if not n:raise SchedulingError('Учебный план пуст')
 ps=solve(n,r,s,b); ns={x.id:x for x in n}; t=m.Timetable.objects.create(name=name)
 m.Lesson.objects.bulk_create([m.Lesson(timetable=t,plan_id=p.need,teacher_id=ns[p.need].teacher,group_id=ns[p.need].group,slot_id=p.slot,room_id=p.room) for p in ps]);return t
@transaction.atomic
def move(lesson_id,slot,room):
 original=m.Lesson.objects.get(pk=lesson_id)
 m.Timetable.objects.select_for_update().get(pk=original.timetable_id)
 l=m.Lesson.objects.select_for_update().get(pk=lesson_id);n,r,s,b=inputs();ns={x.id:x for x in n};rs={x.id:x for x in r};ss={x.id:x for x in s}
 if slot not in ss or room not in rs:raise SchedulingError('Неизвестный интервал или аудитория')
 qs=[Placement(x.plan_id,x.slot_id,x.room_id) for x in m.Lesson.objects.filter(timetable=l.timetable).exclude(pk=l.pk)]
 errors=violations(Placement(l.plan_id,slot,room),ns,rs,ss,b,qs)
 if errors:raise SchedulingError('; '.join(errors))
 l.slot_id=slot;l.room_id=room;l.save(update_fields=['slot','room']);return l
