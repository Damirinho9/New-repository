import os
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from schedule.models import Teacher, StudyGroup, Subject, Room, Slot, Plan


class Command(BaseCommand):
    help = 'Creates synthetic sample data, permission groups, and an optional demo operator from environment variables.'

    def handle(self, *args, **kwargs):
        operator_permissions = [
            'add_timetable', 'view_timetable', 'view_lesson', 'change_lesson'
        ] + [
            f'{action}_{model}'
            for model in ('teacher', 'studygroup', 'subject', 'room', 'slot', 'unavailable', 'plan')
            for action in ('add', 'change', 'delete', 'view')
        ]
        groups = {}
        for name, perms in [
            ('Учебная часть', operator_permissions),
            ('Читатели', ['view_timetable', 'view_lesson']),
        ]:
            group, _ = Group.objects.get_or_create(name=name)
            group.permissions.set(
                Permission.objects.filter(content_type__app_label='schedule', codename__in=perms)
            )
            groups[name] = group

        teacher_a, _ = Teacher.objects.get_or_create(name='Преподаватель А')
        teacher_b, _ = Teacher.objects.get_or_create(name='Преподаватель Б')
        group_a, _ = StudyGroup.objects.get_or_create(name='Тест-01', defaults={'size': 20})
        group_b, _ = StudyGroup.objects.get_or_create(name='Тест-02', defaults={'size': 15})
        subject_a, _ = Subject.objects.get_or_create(name='Программирование')
        subject_b, _ = Subject.objects.get_or_create(name='Базы данных')
        Room.objects.get_or_create(name='101', defaults={'capacity': 30, 'kind': 'lecture'})
        Room.objects.get_or_create(name='202', defaults={'capacity': 25, 'kind': 'lab'})
        for day in range(1, 6):
            for order in range(1, 5):
                Slot.objects.get_or_create(day=day, order=order)
        for teacher, group, subject, kind, count in [
            (teacher_a, group_a, subject_a, 'lecture', 2),
            (teacher_a, group_b, subject_a, 'lecture', 2),
            (teacher_b, group_a, subject_b, 'lab', 2),
            (teacher_b, group_b, subject_b, 'lab', 2),
        ]:
            Plan.objects.get_or_create(
                teacher=teacher, group=group, subject=subject, kind=kind,
                defaults={'count': count},
            )

        username = os.environ.get('DEMO_USERNAME', '').strip()
        password = os.environ.get('DEMO_PASSWORD', '')
        if username and password:
            user, _ = get_user_model().objects.get_or_create(username=username)
            user.is_staff = True
            user.set_password(password)
            user.save(update_fields=['is_staff', 'password'])
            user.groups.add(groups['Учебная часть'])
            self.stdout.write(f'Демо-оператор {username} подготовлен из переменных окружения')

        self.stdout.write('Демонстрационные данные подготовлены')
