from django.db import models
from django.core.validators import MinValueValidator,MaxValueValidator
class Teacher(models.Model):
 name=models.CharField('ФИО',max_length=120,unique=True)
 def __str__(self):return self.name
class StudyGroup(models.Model):
 name=models.CharField('Группа',max_length=32,unique=True);size=models.PositiveIntegerField('Численность',validators=[MinValueValidator(1)])
 def __str__(self):return self.name
class Subject(models.Model):
 name=models.CharField('Дисциплина',max_length=120,unique=True)
 def __str__(self):return self.name
KINDS=[('lecture','Лекционная'),('lab','Лабораторная')]
class Room(models.Model):
 name=models.CharField('Аудитория',max_length=32,unique=True);capacity=models.PositiveIntegerField('Вместимость',validators=[MinValueValidator(1)]);kind=models.CharField('Тип',max_length=16,choices=KINDS)
 def __str__(self):return self.name
class Slot(models.Model):
 day=models.PositiveSmallIntegerField('День недели',validators=[MinValueValidator(1),MaxValueValidator(6)]);order=models.PositiveSmallIntegerField('Номер пары',validators=[MinValueValidator(1),MaxValueValidator(8)])
 class Meta:constraints=[models.UniqueConstraint(fields=['day','order'],name='uniq_slot')];ordering=['day','order']
 def __str__(self):return f'{["","Пн","Вт","Ср","Чт","Пт","Сб"][self.day]} / {self.order}'
class Unavailable(models.Model):
 teacher=models.ForeignKey(Teacher,on_delete=models.CASCADE,verbose_name='Преподаватель');slot=models.ForeignKey(Slot,on_delete=models.CASCADE,verbose_name='Интервал')
 class Meta:constraints=[models.UniqueConstraint(fields=['teacher','slot'],name='uniq_block')]
 def __str__(self):return f'{self.teacher} / {self.slot}'
class Plan(models.Model):
 teacher=models.ForeignKey(Teacher,on_delete=models.PROTECT,verbose_name='Преподаватель');group=models.ForeignKey(StudyGroup,on_delete=models.PROTECT,verbose_name='Группа');subject=models.ForeignKey(Subject,on_delete=models.PROTECT,verbose_name='Дисциплина');kind=models.CharField('Тип аудитории',max_length=16,choices=KINDS);count=models.PositiveIntegerField('Пар в неделю',validators=[MinValueValidator(1)])
 class Meta:constraints=[models.UniqueConstraint(fields=['teacher','group','subject','kind'],name='uniq_plan')]
 def __str__(self):return f'{self.group} / {self.subject} / {self.teacher}'
class Timetable(models.Model):
 name=models.CharField('Период',max_length=100,unique=True);created=models.DateTimeField(auto_now_add=True)
 def __str__(self):return self.name
class Lesson(models.Model):
 timetable=models.ForeignKey(Timetable,on_delete=models.CASCADE);plan=models.ForeignKey(Plan,on_delete=models.PROTECT);teacher=models.ForeignKey(Teacher,on_delete=models.PROTECT);group=models.ForeignKey(StudyGroup,on_delete=models.PROTECT);slot=models.ForeignKey(Slot,on_delete=models.PROTECT);room=models.ForeignKey(Room,on_delete=models.PROTECT)
 class Meta:
  constraints=[models.UniqueConstraint(fields=['timetable','slot',x],name=f'uniq_lesson_{x}') for x in ('teacher','group','room')]
