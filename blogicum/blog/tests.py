"""Дополнительные проверки прав доступа и форм."""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Category, Comment, Post, User


class AccessTests(TestCase):
    """Проверки пограничных сценариев работы с публикациями."""

    @classmethod
    def setUpTestData(cls):
        """Создать пользователей и записи для проверки прав."""
        cls.author = User.objects.create_user(username='author')
        cls.reader = User.objects.create_user(username='reader')
        cls.category = Category.objects.create(title='Test', slug='test')
        cls.post = Post.objects.create(
            title='Public', text='Original', author=cls.author,
            category=cls.category, pub_date=timezone.now(),
        )
        cls.future = Post.objects.create(
            title='Future', text='Hidden', author=cls.author,
            category=cls.category,
            pub_date=timezone.now() + timedelta(days=1),
        )
        cls.comment = Comment.objects.create(
            post=cls.post, author=cls.reader, text='Original comment',
        )

    def test_future_post_access_and_comments(self):
        """Отложенный пост и его комментирование доступны лишь автору."""
        detail = reverse('blog:post_detail', args=[self.future.pk])
        add = reverse('blog:add_comment', args=[self.future.pk])
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.client.force_login(self.reader)
        response = self.client.post(add, {'text': 'No'})
        self.assertEqual(response.status_code, 404)
        self.assertFalse(self.future.comments.exists())
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(detail).status_code, 200)
        response = self.client.post(add, {'text': 'Yes'})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.future.comments.get().author, self.author)

    def test_comment_must_belong_to_url_post(self):
        """Нельзя изменить комментарий через адрес другой публикации."""
        self.client.force_login(self.reader)
        for action in ('edit_comment', 'delete_comment'):
            url = reverse('blog:' + action,
                          args=[self.future.pk, self.comment.pk])
            response = self.client.post(url, {'text': 'Changed'})
            self.assertEqual(response.status_code, 404)
        self.comment.refresh_from_db()
        self.assertEqual(self.comment.text, 'Original comment')

    def test_delete_requires_confirmation(self):
        """GET показывает подтверждение и не удаляет объекты."""
        self.client.force_login(self.author)
        url = reverse('blog:delete_post', args=[self.post.pk])
        self.assertContains(self.client.get(url), 'Original')
        self.assertTrue(Post.objects.filter(pk=self.post.pk).exists())
        self.client.force_login(self.reader)
        url = reverse('blog:delete_comment',
                      args=[self.post.pk, self.comment.pk])
        self.assertContains(self.client.get(url), 'Original comment')
        self.assertTrue(Comment.objects.filter(pk=self.comment.pk).exists())

    def test_invalid_comment_shows_errors(self):
        """Пустой комментарий не сохраняется и возвращает ошибку формы."""
        self.client.force_login(self.reader)
        url = reverse('blog:add_comment', args=[self.post.pk])
        response = self.client.post(url, {'text': ''})
        self.assertEqual(response.status_code, 200)
        self.assertIn('text', response.context['form'].errors)
        self.assertEqual(self.post.comments.count(), 1)

    def test_post_form_get_is_unbound(self):
        """GET не валидирует пустую форму и сохраняет начальные данные."""
        self.client.force_login(self.author)
        for url in (reverse('blog:create_post'),
                    reverse('blog:edit_post', args=[self.post.pk])):
            self.assertFalse(self.client.get(url).context['form'].is_bound)

    def test_registration_creates_user(self):
        """Регистрация сохраняет пользователя и перенаправляет на вход."""
        response = self.client.post(reverse('registration'), {
            'username': 'newuser',
            'password1': 'Unique-registration-482!',
            'password2': 'Unique-registration-482!',
        })
        self.assertRedirects(response, reverse('login'))
        self.assertTrue(User.objects.get(username='newuser').check_password(
            'Unique-registration-482!'
        ))
