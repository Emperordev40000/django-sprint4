"""Страницы публикаций и личного кабинета."""
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import CommentForm, PostForm, ProfileForm
from .models import Category, Comment, Post, User

POSTS_PER_PAGE = 10


def public_posts():
    """Условия доступности публикации всем посетителям."""
    return Q(is_published=True, category__is_published=True,
             pub_date__lte=timezone.now())


def post_list():
    """Публикации со связанными объектами и числом комментариев."""
    return Post.objects.select_related(
        'author', 'category', 'location'
    ).annotate(comment_count=Count('comments')).order_by('-pub_date', '-pk')


def paginate(request, posts):
    """Получить страницу списка публикаций."""
    return Paginator(posts, POSTS_PER_PAGE).get_page(request.GET.get('page'))


def visible_post(request, post_id):
    """Получить доступный пост с учётом прав автора."""
    condition = public_posts()
    if request.user.is_authenticated:
        condition |= Q(author=request.user)
    return get_object_or_404(post_list().filter(condition), pk=post_id)


def index(request):
    """Показать ленту опубликованных записей."""
    return render(request, 'blog/index.html', {
        'page_obj': paginate(request, post_list().filter(public_posts())),
    })


def post_detail(request, post_id):
    """Показать публикацию и комментарии."""
    post = visible_post(request, post_id)
    return render(request, 'blog/detail.html', {
        'post': post, 'form': CommentForm(),
        'comments': post.comments.select_related('author'),
    })


def category_posts(request, category_slug):
    """Показать опубликованные записи выбранной категории."""
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True
    )
    posts = post_list().filter(public_posts(), category=category)
    return render(request, 'blog/category.html', {
        'category': category, 'page_obj': paginate(request, posts),
    })


def profile(request, username):
    """Показать профиль и доступные посетителю публикации."""
    author = get_object_or_404(User, username=username)
    posts = post_list().filter(author=author)
    if request.user != author:
        posts = posts.filter(public_posts())
    return render(request, 'blog/profile.html', {
        'profile': author, 'page_obj': paginate(request, posts),
    })


@login_required
def edit_profile(request):
    """Редактировать собственный профиль."""
    form = ProfileForm(
        request.POST if request.method == 'POST' else None,
        instance=request.user,
    )
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        return redirect('blog:profile', username=user.username)
    return render(request, 'blog/user.html', {'form': form})


@login_required
def create_post(request):
    """Создать публикацию от имени текущего пользователя."""
    form = PostForm(
        request.POST if request.method == 'POST' else None,
        request.FILES or None,
    )
    if request.method == 'POST' and form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def edit_post(request, post_id):
    """Изменить публикацию, если посетитель является её автором."""
    post = get_object_or_404(Post, pk=post_id)
    if post.author != request.user:
        return redirect('blog:post_detail', post_id=post_id)
    form = PostForm(
        request.POST if request.method == 'POST' else None,
        request.FILES or None, instance=post,
    )
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    """Подтвердить и удалить собственную публикацию."""
    post = get_object_or_404(Post, pk=post_id)
    if post.author != request.user:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {
        'form': PostForm(instance=post),
    })


@login_required
@require_POST
def add_comment(request, post_id):
    """Добавить комментарий к доступной публикации."""
    post = visible_post(request, post_id)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.author = request.user
        comment.post = post
        comment.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/detail.html', {
        'post': post, 'form': form,
        'comments': post.comments.select_related('author'),
    })


@login_required
def edit_comment(request, post_id, comment_id):
    """Редактировать собственный комментарий указанного поста."""
    comment = get_object_or_404(
        Comment, pk=comment_id, post_id=post_id, author=request.user
    )
    form = CommentForm(
        request.POST if request.method == 'POST' else None, instance=comment
    )
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {
        'form': form, 'comment': comment,
    })


@login_required
def delete_comment(request, post_id, comment_id):
    """Подтвердить и удалить собственный комментарий."""
    comment = get_object_or_404(
        Comment, pk=comment_id, post_id=post_id, author=request.user
    )
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {'comment': comment})
