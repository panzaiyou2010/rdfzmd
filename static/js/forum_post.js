if (typeof Utils !== 'undefined' && typeof Utils.escapeHtml !== 'function') {
    Utils.escapeHtml = function (input) {
        if (input == null) return '';
        return String(input)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    };
}

class ForumPostPage {
    constructor() {
        this.postId = Utils?.url?.getParam('id') || null;
        this.container = document.getElementById('postContainer');
        this.commentSection = document.getElementById('commentSection');
        this.commentCount = document.getElementById('commentCount');
        this.commentsContainer = document.getElementById('commentsContainer');
        this.commentFormWrapper = document.getElementById('commentFormWrapper');
        this.commentForm = document.getElementById('commentForm');
        this.commentContent = document.getElementById('commentContent');
        this.commentLoginHint = document.getElementById('commentLoginHint');
        this.breadcrumbTitle = document.getElementById('breadcrumbTitle');

        this.likeButton = null;
        this.awardButton = null;
        this.statsRefs = {};
        this.commentFormBound = false;

        this.state = {
            loading: false,
            post: null,
            comments: [],
        };

        if (!this.postId) {
            this.renderError('未提供帖子 ID');
            return;
        }

        this.init();
    }

    get currentUser() {
        return window.app?.getCurrentUser?.() ?? null;
    }

    async init() {
        try {
            await this.fetchPostDetail();
            this.setupCommentForm();
        } catch (error) {
            Utils.handleError(error, '加载帖子详情');
            this.renderError(error?.message || '加载帖子失败，请稍后重试。');
        }
    }

    async fetchPostDetail() {
        this.state.loading = true;
        try {
            const response = await apiService.getForumPostDetail(this.postId);
            if (response.code !== 0) {
                throw new Error(response.message || '加载帖子失败');
            }
            this.state.post = response.data;
            const likedResponse = await apiService.getForumPostLiked(this.postId);
            if (likedResponse.code !== 0) {
                throw new Error(response.message || '加载帖子失败');
            }
            this.state.post.liked = likedResponse.data.liked;
            this.state.comments = Array.isArray(response.data.comments) ? response.data.comments : [];
            this.renderPost();
            this.renderComments();
            this.updatePostCounters();
        } finally {
            this.state.loading = false;
        }
    }

    async refreshPostData({ refreshComments = false, overrides = {} } = {}) {
        try {
            const response = await apiService.getForumPostDetail(this.postId);
            if (response.code !== 0) {
                throw new Error(response.message || '刷新帖子数据失败');
            }
            const nextPost = response.data || {};
            Object.assign(nextPost, overrides);
            this.state.post = nextPost;

            if (refreshComments) {
                this.state.comments = Array.isArray(nextPost.comments) ? nextPost.comments : [];
            } else if (!this.state.comments?.length && Array.isArray(nextPost.comments)) {
                this.state.comments = nextPost.comments;
            }

            this.renderPost();
            if (refreshComments) {
                this.renderComments();
            }
            this.updatePostCounters();
        } catch (error) {
            Utils.handleError(error, '刷新帖子数据');
        }
    }

    renderPost() {
        if (!this.container || !this.state.post) {
            return;
        }

        const post = this.state.post;
        const author = post.author || {};
        const topicBadgeClass = this.getTopicBadgeClass(post.topic);
        const topicLabel = this.translateTopic(post.topic);
        const createdAt = Utils.formatRelativeTime(post.createdAt) || '刚刚';
        const updatedAt = post.updatedAt && post.updatedAt !== post.createdAt
            ? Utils.formatRelativeTime(post.updatedAt)
            : null;

        this.breadcrumbTitle.textContent = post.title || '帖子详情';

        const images = (post.images || []).filter(img => img && img.url).map((image) => this.renderPostImage(image, post)).filter(html => html).join('');

        const safeAvatar = Utils.escapeHtml(Utils.getUserAvatar(author));
        const safeNickname = Utils.escapeHtml(author.nickname || author.username || '匿名用户');
        
        // 判断当前用户是否可以删除帖子（作者或超级管理员）
        const currentUser = this.currentUser;
        const isPostAuthor = currentUser && post.author && currentUser.id === post.author.id;
        const isAdmin = currentUser && (currentUser.role === 'admin' || currentUser.role === 'super_admin');
        const canDelete = isPostAuthor || isAdmin;
        
        // 调试日志
        console.log('帖子删除权限检查:', {
            postId: post.id,
            authorId: post.author?.id,
            currentUserId: currentUser?.id,
            currentUserRole: currentUser?.role,
            isPostAuthor,
            isAdmin,
            canDelete
        });
        
        this.container.innerHTML = `
            <article class="space-y-6" data-post-id="${post.id}">
                <header class="space-y-4">
                    <div class="flex items-start justify-between gap-4 flex-wrap">
                        <div class="space-y-2">
                            <div class="flex items-center gap-2 text-sm text-gray-500">
                                <span class="inline-flex items-center gap-1">
                                    <img src="${safeAvatar}" alt="用户头像" class="h-8 w-8 rounded-full object-cover border border-gray-200">
                                    <span class="font-medium text-dark">${safeNickname}</span>
                                </span>
                                <span>•</span>
                                <span>发布于 ${createdAt}</span>
                                ${updatedAt ? `<span>• 更新于 ${updatedAt}</span>` : ''}
                            </div>
                            <h1 class="text-3xl font-bold text-dark leading-tight">${Utils.escapeHtml(post.title)}</h1>
                        </div>
                        <div class="flex items-center gap-2">
                            <span class="${topicBadgeClass}">${topicLabel}</span>
                            ${post.isPinned ? '<span class="inline-flex items-center gap-1 text-xs text-primary font-semibold bg-primary/10 px-2.5 py-1 rounded-full"><i class="fa fa-thumb-tack"></i> 置顶</span>' : ''}
                            ${post.isLocked ? '<span class="inline-flex items-center gap-1 text-xs text-red-500 font-semibold bg-red-100 px-2.5 py-1 rounded-full"><i class="fa fa-lock"></i> 已锁定</span>' : ''}
                            ${canDelete ? `
                                <button class="delete-post-button text-red-500 hover:text-red-700 hover:bg-red-50 px-3 py-1 rounded-lg transition flex items-center gap-1" data-action="delete">
                                    <i class="fa fa-trash-o"></i>
                                    <span class="text-sm">删除</span>
                                </button>
                            ` : ''}
                        </div>
                    </div>
                </header>

                <section class="text-gray-700 leading-7 whitespace-pre-line">${Utils.escapeHtml(post.content)}</section>

                ${images ? `<section class="grid gap-4 md:grid-cols-2">${images}</section>` : ''}

                <section class="bg-gray-50 border border-gray-100 rounded-xl p-4 flex flex-wrap items-center gap-6 text-sm text-gray-600">
                    <div class="flex items-center gap-2" data-stat="views">
                        <i class="fa fa-eye" aria-hidden="true"></i>
                        <span class="stat-value">${post.views ?? 0}</span>
                        <span class="stat-label">浏览</span>
                    </div>
                    <button class="like-button flex items-center gap-2 text-gray-600 hover:text-accent transition" data-action="like">
                        <i class="fa fa-thumbs-up" aria-hidden="true"></i>
                        <span class="stat-label">点赞</span>
                        <span class="stat-value like-count">${post.likeCount ?? 0}</span>
                    </button>
                    <div class="flex items-center gap-2" data-stat="comments">
                        <i class="fa fa-comment-o" aria-hidden="true"></i>
                        <span class="stat-value">${post.commentCount ?? 0}</span>
                        <span class="stat-label">评论</span>
                    </div>
                    <div class="flex items-center gap-2" data-stat="points">
                        <i class="fa fa-coins" aria-hidden="true"></i>
                        <span class="stat-value">${post.pointsReceived ?? 0}</span>
                        <span class="stat-label">积分</span>
                    </div>
                    <div class="flex-1"></div>
                    <button class="points-button bg-accent hover:bg-orange-600 text-white font-medium py-2 px-4 rounded-lg transition flex items-center gap-2" data-action="award">
                        <i class="fa fa-gift" aria-hidden="true"></i>投积分
                    </button>
                </section>
            </article>
        `;

        this.likeButton = this.container.querySelector('[data-action="like"]');
        this.awardButton = this.container.querySelector('[data-action="award"]');
        this.deleteButton = this.container.querySelector('[data-action="delete"]');
        this.statsRefs = {
            views: this.container.querySelector('[data-stat="views"] .stat-value'),
            likes: this.container.querySelector('[data-action="like"] .stat-value'),
            comments: this.container.querySelector('[data-stat="comments"] .stat-value'),
            points: this.container.querySelector('[data-stat="points"] .stat-value'),
        };

        this.likeButton?.addEventListener('click', () => this.handleLike());
        this.awardButton?.addEventListener('click', () => this.handleAward());
        this.deleteButton?.addEventListener('click', () => this.handleDeletePost());

        if (post.liked) {
            this.likeButton?.classList.add('liked');
        }
    }

    renderPostImage(image, post = null) {
        // 权限检查：管理员、帖子作者可以看到所有状态的图片，其他用户只能看到已审核的图片
        const currentUser = this.currentUser;
        const isAdmin = currentUser && (currentUser.role === 'admin' || currentUser.role === 'super_admin');
        const isPostAuthor = post && currentUser && currentUser.id === post.author?.id;
        
        // 如果图片未审核，检查权限
        if (image.status && image.status !== 'approved') {
            if (!isAdmin && !isPostAuthor) {
                return ''; // 不显示未审核的图片
            }
        }

        const thumbnailUrl = image.thumbnailUrl || image.url;
        const fullUrl = image.url;
        const safeUrl = Utils.escapeHtml(
            thumbnailUrl?.startsWith('http') ? thumbnailUrl : CONFIG.API_BASE_URL + thumbnailUrl
        );
        const safeFullUrl = Utils.escapeHtml(
            fullUrl?.startsWith('http') ? fullUrl : CONFIG.API_BASE_URL + fullUrl
        );
        
        // 获取状态标签
        const statusBadge = this.getImageStatusBadge(image.status, isAdmin, isPostAuthor);
        
        return `
            <a href="${safeFullUrl}" target="_blank" rel="noopener" class="block group overflow-hidden rounded-xl border border-gray-200 relative">
                <img src="${safeUrl}" alt="帖子图片" class="object-cover w-full h-64 transition-transform duration-300 group-hover:scale-105"
                     onerror="this.style.display='none'; this.parentElement.style.display='none';"
                     onload="this.style.display='block';">
                ${statusBadge}
            </a>
        `;
    }

    getImageStatusBadge(status, isAdmin, isPostAuthor) {
        // 只有管理员或帖子作者看到未审核的图片时才显示状态标签
        if (!status || status === 'approved') {
            return '';
        }
        
        if (!isAdmin && !isPostAuthor) {
            return '';
        }
        
        let badgeText = '';
        let badgeClass = '';
        
        switch (status) {
            case 'pending':
                badgeText = '审核中';
                badgeClass = 'bg-yellow-500';
                break;
            case 'rejected':
                badgeText = '未通过';
                badgeClass = 'bg-red-500';
                break;
            default:
                badgeText = status;
                badgeClass = 'bg-gray-500';
        }
        
        return `
            <div class="absolute top-2 right-2 ${badgeClass} text-white text-xs font-bold px-2 py-1 rounded-full shadow-lg z-10">
                <i class="fa fa-clock-o mr-1"></i>${badgeText}
            </div>
        `;
    }

    renderComments() {
        if (!this.commentsContainer) return;

        const comments = this.state.comments || [];
        const count = comments.length;
        if (this.commentCount) {
            const totalCount = this.state.post?.commentCount ?? count;
            this.commentCount.textContent = `评论 ${totalCount} 条`;
        }

        if (!count) {
            this.commentsContainer.innerHTML = `
                <div class="bg-gray-50 border border-dashed border-gray-200 rounded-xl p-8 text-center text-gray-500">
                    <i class="fa fa-commenting-o text-3xl mb-3" aria-hidden="true"></i>
                    <p>暂时还没有评论，快来抢沙发吧！</p>
                </div>
            `;
            return;
        }

        const fragment = document.createDocumentFragment();
        comments.forEach((comment) => {
            const node = document.createElement('div');
            node.className = 'comment-card bg-white border border-gray-100 rounded-xl p-5 shadow-subtle';
            node.innerHTML = this.buildCommentCard(comment);
            const deleteButton = node.querySelector('[data-action="delete-comment"]');
            if (deleteButton) {
                deleteButton.addEventListener('click', () => this.handleDeleteComment(comment));
            }
            fragment.appendChild(node);
        });
        this.commentsContainer.innerHTML = '';
        this.commentsContainer.appendChild(fragment);
    }

    buildCommentCard(comment) {
        const author = comment.author || {};
        const createdAt = Utils.formatRelativeTime(comment.createdAt) || '刚刚';
        const canDelete = this.canDeleteComment(comment);
        const safeAvatar = Utils.escapeHtml(Utils.getUserAvatar(author));
        const safeNickname = Utils.escapeHtml(author.nickname || author.username || '用户');
        return `
            <div class="flex gap-4">
                <img src="${safeAvatar}" alt="用户头像" class="h-10 w-10 rounded-full object-cover border border-gray-200">
                <div class="flex-1 space-y-2">
                    <div class="flex items-center justify-between">
                        <div>
                            <div class="font-semibold text-dark">${safeNickname}</div>
                            <div class="text-xs text-gray-400">${createdAt}</div>
                        </div>
                        ${canDelete ? `
                            <button class="text-xs text-gray-400 hover:text-red-500 transition" data-action="delete-comment">
                                <i class="fa fa-trash" aria-hidden="true"></i> 删除
                            </button>
                        ` : ''}
                    </div>
                    <p class="text-gray-700 whitespace-pre-line">${Utils.escapeHtml(comment.content)}</p>
                </div>
            </div>
        `;
    }

    setupCommentForm() {
        if (!this.commentFormWrapper) return;
        const user = this.currentUser;
        if (user) {
            this.commentForm?.classList.remove('hidden');
            this.commentLoginHint?.classList.add('hidden');
            if (!this.commentFormBound && this.commentForm) {
                this.commentForm.addEventListener('submit', (event) => this.handleSubmitComment(event));
                this.commentFormBound = true;
            }
        } else {
            this.commentForm?.classList.add('hidden');
            this.commentLoginHint?.classList.remove('hidden');
        }
    }

    async handleSubmitComment(event) {
        event.preventDefault();
        if (!this.commentContent) return;
        const content = this.commentContent.value.trim();
        if (!content) {
            Utils.showMessage('请输入评论内容', 'error');
            return;
        }
        const submitButton = event.submitter || this.commentForm?.querySelector('button[type="submit"]');
        try {
            if (submitButton) {
                Utils.loading.show(submitButton, '发布中...');
            }
            const response = await apiService.addForumPostComment(this.postId, { content });
            if (response.code !== 0) {
                throw new Error(response.message || '发布评论失败');
            }
            this.commentContent.value = '';
            await this.refreshPostData({ refreshComments: true });
            Utils.showMessage('评论发布成功', 'success');
        } catch (error) {
            Utils.handleError(error, '发布评论');
        } finally {
            if (submitButton) {
                Utils.loading.hide(submitButton);
            }
        }
    }

    async handleDeleteComment(comment) {
        if (!confirm('确定删除这条评论吗？')) {
            return;
        }
        try {
            await apiService.deleteForumPostComment(this.postId, comment.id);
            await this.refreshPostData({ refreshComments: true });
            Utils.showMessage('评论已删除', 'success');
        } catch (error) {
            Utils.handleError(error, '删除评论');
        }
    }

    canDeleteComment(comment) {
        const user = this.currentUser;
        if (!user) return false;
        if (comment.author?.id === user.id) return true;
        const role = user.role ? String(user.role).toLowerCase() : '';
        return role === 'admin' || role === 'super_admin';
    }

    async handleLike() {
        if (!this.currentUser) {
            Utils.showMessage('请先登录再点赞', 'error');
            return;
        }
        if (!this.likeButton) return;
        this.likeButton.disabled = true;
        try {
            const response = await apiService.toggleForumPostLike(this.postId);
            if (response.code !== 0) {
                throw new Error(response.message || '点赞失败');
            }
            const overrides = {
                liked: !!response.data.liked,
                likeCount: response.data.likeCount ?? this.state.post?.likeCount ?? 0,
            };
            await this.refreshPostData({ overrides });
        } catch (error) {
            Utils.handleError(error, '点赞帖子');
        } finally {
            this.likeButton.disabled = false;
        }
    }

    async handleAward() {
        if (!this.currentUser) {
            Utils.showMessage('请先登录再投积分', 'error');
            return;
        }
        const pointsText = prompt('请输入要投的积分数量（正整数）');
        if (!pointsText) return;
        const points = Number(pointsText);
        if (!Number.isFinite(points) || points <= 0) {
            Utils.showMessage('请输入有效的积分数量', 'error');
            return;
        }
        if (points > 100000) {
            Utils.showMessage('单次投递积分不能超过 100000', 'error');
            return;
        }
        const originalHtml = this.awardButton?.innerHTML;
        if (this.awardButton) {
            this.awardButton.disabled = true;
            this.awardButton.innerHTML = '<i class="fa fa-spinner fa-spin" aria-hidden="true"></i> 投递中...';
        }
        try {
            const response = await apiService.awardForumPostPoints(this.postId, { points });
            if (response.code !== 0) {
                throw new Error(response.message || '投积分失败');
            }
            this.state.post.pointsReceived = response.data.pointsReceived ?? points;
            Utils.showMessage('积分投递成功', 'success');
            this.updatePostCounters();
        } catch (error) {
            Utils.handleError(error, '投递积分');
        } finally {
            if (this.awardButton) {
                this.awardButton.disabled = false;
                this.awardButton.innerHTML = originalHtml;
            }
        }
    }

    async handleDeletePost() {
        if (!this.currentUser) {
            Utils.showMessage('请先登录', 'warning');
            window.location.href = 'login.html';
            return;
        }

        const confirmed = confirm('确定要删除这篇帖子吗？此操作不可撤销！');
        if (!confirmed) {
            return;
        }

        try {
            const response = await apiService.deleteForumPost(this.postId);
            if (response.code === 0) {
                Utils.showMessage('删除成功！', 'success');
                // 延迟跳转，让用户看到成功消息
                setTimeout(() => {
                    window.location.href = 'forum.html';
                }, 1000);
            } else {
                throw new Error(response.message || '删除失败');
            }
        } catch (error) {
            console.error('Delete post error:', error);
            Utils.handleError(error, '删除帖子');
        }
    }

    updatePostCounters() {
        if (!this.state.post || !this.container) return;
        if (this.statsRefs?.views) {
            this.statsRefs.views.textContent = this.state.post.views ?? 0;
        }
        if (this.statsRefs?.likes) {
            this.statsRefs.likes.textContent = this.state.post.likeCount ?? 0;
        }
        if (this.statsRefs?.comments) {
            this.statsRefs.comments.textContent = this.state.post.commentCount ?? 0;
        }
        if (this.statsRefs?.points) {
            this.statsRefs.points.textContent = this.state.post.pointsReceived ?? 0;
        }
        if (this.commentCount) {
            const totalCount = this.state.post.commentCount ?? this.state.comments.length;
            this.commentCount.textContent = `评论 ${totalCount} 条`;
        }
    }

    renderError(message) {
        if (this.container) {
            this.container.innerHTML = `
                <div class="bg-white rounded-xl border border-red-100 text-red-500 p-8 text-center space-y-3">
                    <i class="fa fa-exclamation-circle text-4xl" aria-hidden="true"></i>
                    <div class="text-lg font-semibold">无法加载帖子</div>
                    <p>${Utils.escapeHtml(message)}</p>
                    <a href="forum.html" class="inline-flex items-center gap-2 text-sm text-primary hover:text-primary/80">
                        <i class="fa fa-arrow-left" aria-hidden="true"></i> 返回论坛
                    </a>
                </div>
            `;
        }
        if (this.commentSection) {
            this.commentSection.classList.add('hidden');
        }
    }

    getTopicBadgeClass(topic) {
        const map = {
            general: 'bg-gray-100 text-gray-700 text-xs font-medium px-2.5 py-0.5 rounded',
            building: 'bg-primary/10 text-primary text-xs font-medium px-2.5 py-0.5 rounded',
            redstone: 'bg-secondary/10 text-secondary text-xs font-medium px-2.5 py-0.5 rounded',
            adventure: 'bg-accent/10 text-accent text-xs font-medium px-2.5 py-0.5 rounded',
            survival: 'bg-green-100 text-green-700 text-xs font-medium px-2.5 py-0.5 rounded',
            creative: 'bg-purple-100 text-purple-700 text-xs font-medium px-2.5 py-0.5 rounded',
            events: 'bg-blue-100 text-blue-700 text-xs font-medium px-2.5 py-0.5 rounded',
            suggestions: 'bg-amber-100 text-amber-700 text-xs font-medium px-2.5 py-0.5 rounded',
        };
        return map[String(topic).toLowerCase()] || map.general;
    }

    translateTopic(topic) {
        const map = {
            general: '综合讨论',
            building: '建筑分享',
            redstone: '红石电路',
            adventure: '冒险探索',
            survival: '生存技巧',
            creative: '创造模式',
            events: '活动讨论',
            suggestions: '建议反馈',
        };
        return map[String(topic).toLowerCase()] || '综合讨论';
    }
}

document.addEventListener('DOMContentLoaded', () => {
    new ForumPostPage();
});
