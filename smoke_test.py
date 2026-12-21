"""Smoke-тест всего сценария через Django test client."""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.test import Client
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth.models import User
from storage.models import UserFile, UserProfile

# Чистим БД от предыдущих прогонов
UserFile.objects.all().delete()
User.objects.filter(username__in=['alice', 'bob']).delete()

c1 = Client()

# 1. Регистрация
r = c1.post('/register/', {
    'username': 'alice', 'email': 'alice@test.ru',
    'password1': 'Str0ngPass!2026', 'password2': 'Str0ngPass!2026',
}, follow=True)
assert r.status_code == 200 and '/login/' not in r.redirect_chain[0][0], r.redirect_chain
print('1. Регистрация: OK, редирект ->', r.redirect_chain[0][0])
assert UserProfile.objects.filter(user__username='alice').exists()
print('   UserProfile создан автоматически: OK')

# 2. Выход и вход
c1.post('/logout/')
c2 = Client()
r = c2.post('/login/', {'username': 'alice', 'password': 'Str0ngPass!2026'}, follow=True)
assert r.status_code == 200 and '/login/' not in r.redirect_chain[0][0]
print('2. Выход/вход: OK, редирект ->', r.redirect_chain[0][0])

# 3. Список без входа редиректит на логин
c_anon = Client()
r = c_anon.get('/')
assert r.status_code == 302 and '/login/' in r.url
print('3. Изоляция без входа: OK (302 ->', r.url, ')')

# 4. Загрузка фото и документа
png = (b'\x89PNG\r\n\x1a\n' + b'\x00' * 100)
r = c2.post('/upload/', {
    'file': SimpleUploadedFile('photo.png', png, content_type='image/png'),
    'title': 'Моё фото', 'is_public': 'on',
}, follow=True)
assert r.status_code == 200, r.status_code
f = UserFile.objects.get(title='Моё фото')
assert f.file_type == 'image' and f.owner.username == 'alice' and f.size == 108
print('4. Загрузка фото: OK, тип =', f.file_type, ', размер =', f.size)

r = c2.post('/upload/', {
    'file': SimpleUploadedFile('doc.txt', b'hello world', content_type='text/plain'),
    'title': '', 'is_public': '',
}, follow=True)
f2 = UserFile.objects.get(file__contains='doc')
assert f2.file_type == 'document' and f2.title == ''
print('   Загрузка документа: OK, тип =', f2.file_type)

# 5. Список и поиск
html = c2.get('/', {'q': 'фото'}).content.decode('utf-8')
assert 'Моё фото' in html
html = c2.get('/', {'type': 'document'}).content.decode('utf-8')
assert 'doc' in html and 'Моё фото' not in html
print('5. Список, поиск, фильтр по типу: OK')

# 6. Детальная страница и скачивание
r = c2.get(f'/file/{f.pk}/')
assert r.status_code == 200 and b'<img src=' in r.content
print('6. Детальная (img): OK')
r = c2.get(f'/file/{f2.pk}/download/')
assert r.status_code == 200 and b'hello world' in b''.join(r.streaming_content)
assert 'attachment' in r['Content-Disposition']
print('   Скачивание FileResponse: OK')

# 7. Изоляция: другой пользователь не видит чужой документ
User.objects.create_user('bob', password='Str0ngPass!2026')
c3 = Client()
c3.login(username='bob', password='Str0ngPass!2026')
r = c3.get(f'/file/{f2.pk}/')
assert r.status_code == 404, r.status_code
r = c3.get(f'/file/{f2.pk}/download/')
assert r.status_code == 404
r = c3.get(f'/file/{f2.pk}/delete/')
assert r.status_code == 404
print('7. Чужой приватный файл: 404 (детали, скачивание, удаление): OK')

# 8. Публичный файл виден другому пользователю
r = c3.get(f'/file/{f.pk}/')
assert r.status_code == 200
print('8. Публичный файл виден bob: OK')

# 9. Валидация: слишком большой тип
r = c2.post('/upload/', {
    'file': SimpleUploadedFile('virus.exe', b'MZ' + b'\x00' * 50),
    'title': 'x',
})
assert 'Недопустимый тип файла' in r.content.decode('utf-8')
assert not UserFile.objects.filter(title='x').exists()
print('9. Валидация типа (.exe отклонён): OK')

# 10. Удаление с подтверждением
before = UserFile.objects.count()
r = c2.post(f'/file/{f2.pk}/delete/', follow=True)
assert r.status_code == 200
assert UserFile.objects.count() == before - 1
assert not os.path.exists(f2.file.path)
print('10. Удаление (БД + физический файл): OK')

# 11. Квота: профиль alice показывает занятое место
p = UserProfile.objects.get(user__username='alice')
assert p.used_bytes == f.size
print('11. Квота UserProfile: занято', p.used_display(), 'из', p.quota_gb, 'ГБ — OK')

print('\nВСЕ ПРОВЕРКИ ПРОЙДЕНЫ ✓')