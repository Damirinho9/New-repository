from django.db import migrations, models
import django.db.models.deletion as deletion
import django.core.validators as v

def pk():return ('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID'))
def fk(field,verbose=None,cascade=False):
 kw={'on_delete':deletion.CASCADE if cascade else deletion.PROTECT,'to':'schedule.'+field.lower()}
 if verbose:kw['verbose_name']=verbose
 return models.ForeignKey(**kw)
def pos(label):return models.PositiveIntegerField(label,validators=[v.MinValueValidator(1)])
def kind(label):return models.CharField(label,max_length=16,choices=[('lecture','Лекционная'),('lab','Лабораторная')])
class Migration(migrations.Migration):
 initial=True
 dependencies=[]
 operations=[
  migrations.CreateModel(name='Teacher',fields=[pk(),('name',models.CharField('ФИО',max_length=120,unique=True))]),
  migrations.CreateModel(name='StudyGroup',fields=[pk(),('name',models.CharField('Группа',max_length=32,unique=True)),('size',pos('Численность'))]),
  migrations.CreateModel(name='Subject',fields=[pk(),('name',models.CharField('Дисциплина',max_length=120,unique=True))]),
  migrations.CreateModel(name='Room',fields=[pk(),('name',models.CharField('Аудитория',max_length=32,unique=True)),('capacity',pos('Вместимость')),('kind',kind('Тип'))]),
  migrations.CreateModel(name='Slot',fields=[pk(),('day',models.PositiveSmallIntegerField('День недели',validators=[v.MinValueValidator(1),v.MaxValueValidator(6)])),('order',models.PositiveSmallIntegerField('Номер пары',validators=[v.MinValueValidator(1),v.MaxValueValidator(8)]))],options={'ordering':['day','order'],'constraints':[models.UniqueConstraint(fields=['day','order'],name='uniq_slot')]}),
  migrations.CreateModel(name='Unavailable',fields=[pk(),('teacher',fk('Teacher','Преподаватель',True)),('slot',fk('Slot','Интервал',True))],options={'constraints':[models.UniqueConstraint(fields=['teacher','slot'],name='uniq_block')]}),
  migrations.CreateModel(name='Plan',fields=[pk(),('teacher',fk('Teacher','Преподаватель')),('group',fk('StudyGroup','Группа')),('subject',fk('Subject','Дисциплина')),('kind',kind('Тип аудитории')),('count',pos('Пар в неделю'))],options={'constraints':[models.UniqueConstraint(fields=['teacher','group','subject','kind'],name='uniq_plan')]}),
  migrations.CreateModel(name='Timetable',fields=[pk(),('name',models.CharField('Период',max_length=100,unique=True)),('created',models.DateTimeField(auto_now_add=True))]),
  migrations.CreateModel(name='Lesson',fields=[pk(),('timetable',fk('Timetable',cascade=True)),('plan',fk('Plan')),('teacher',fk('Teacher')),('group',fk('StudyGroup')),('slot',fk('Slot')),('room',fk('Room'))],options={'constraints':[models.UniqueConstraint(fields=['timetable','slot',x],name=f'uniq_lesson_{x}') for x in ('teacher','group','room')]})]
