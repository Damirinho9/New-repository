from django.test import TestCase
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.db import IntegrityError, transaction

from .models import Teacher, StudyGroup, Subject, Room, Timetable, Lesson
from .services import generate, move
from .solver import SchedulingError


class IntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed')
        cls.timetable = generate('Тестовый период')
        cls.viewer = get_user_model().objects.create_user('viewer', password='local-test-only')
        cls.viewer.user_permissions.add(
            Permission.objects.get(content_type__app_label='schedule', codename='view_timetable')
        )

    def test_01_postgresql_seed_and_generation(self):
        self.assertEqual(self.timetable.lesson_set.count(), 8)
        self.assertGreater(Teacher.objects.count(), 0)
        self.assertGreater(StudyGroup.objects.count(), 0)

    def test_02_authentication_and_view(self):
        self.assertEqual(self.client.get('/').status_code, 302)
        self.assertTrue(self.client.login(username='viewer', password='local-test-only'))
        self.assertEqual(self.client.get('/').status_code, 200)
        self.assertEqual(self.client.get(f'/timetable/{self.timetable.pk}/').status_code, 200)

    def test_03_reference_crud(self):
        teacher = Teacher.objects.create(name='Преподаватель CRUD')
        group = StudyGroup.objects.create(name='CRUD-01', size=18)
        subject = Subject.objects.create(name='Тестирование CRUD')
        room = Room.objects.create(name='CRUD-101', capacity=20, kind='lecture')
        teacher.name = 'Преподаватель CRUD обновлен'
        teacher.save(update_fields=['name'])
        self.assertTrue(Teacher.objects.filter(pk=teacher.pk, name__contains='обновлен').exists())
        self.assertTrue(StudyGroup.objects.filter(pk=group.pk).exists())
        self.assertTrue(Subject.objects.filter(pk=subject.pk).exists())
        room.delete()
        self.assertFalse(Room.objects.filter(pk=room.pk).exists())

    def test_04_generation_has_no_resource_conflicts(self):
        rows = list(self.timetable.lesson_set.all())
        for field in ('teacher_id', 'group_id', 'room_id'):
            keys = {(x.slot_id, getattr(x, field)) for x in rows}
            self.assertEqual(len(keys), len(rows))

    def test_05_conflict_and_capacity_are_blocked(self):
        lesson = self.timetable.lesson_set.select_related('plan').first()
        room = Room.objects.create(name='Small', capacity=1, kind=lesson.plan.kind)
        with self.assertRaises(SchedulingError):
            move(lesson.pk, lesson.slot_id, room.pk)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Lesson.objects.create(
                    timetable=lesson.timetable,
                    plan=lesson.plan,
                    teacher=lesson.teacher,
                    group=lesson.group,
                    slot=lesson.slot,
                    room=lesson.room,
                )

    def test_06_permissions_block_generation_for_reader(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.post('/generate/', {'name': 'Недопустимый запуск'}).status_code, 403)

    def test_07_export_returns_csv(self):
        self.client.force_login(self.viewer)
        response = self.client.get(f'/timetable/{self.timetable.pk}/export/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/csv; charset=utf-8')
        self.assertIn('Преподаватель'.encode('utf-8'), response.content)
