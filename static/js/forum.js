class ForumPage {
    constructor() {
        this.container = document.getElementById('forumPostsContainer');
        this.loadMoreButton = document.getElementById('loadMorePosts');
        this.searchInput = document.getElementById('searchInput');
        this.topicSelect = document.getElementById('topicSelect');
        this.postForm = document.getElementById('postForm');
        this.postImagesInput = document.getElementById('postImages');
        this.postImagesPreview = document.getElementById('postImagesPreview');
        this.submitButton = document.getElementById('submitPost');

        this.state = {
            page: 1,
            limit: 10,
            totalPages: 0,
            topic: 'all',
            search: '',
            items: [],
            loading: false,
        };

        this.bindEvents();
        this.fetchPosts(true);
    }

    get currentUser() {
        if (window.app && typeof window.app.getCurrentUser === 'function') {
            return window.app.getCurrentUser();
        }
        return null;
    }

    bindEvents() {
        if (this.loadMoreButton) {
            console.log('✅ "加载更多"按钮事件已绑定');
            this.loadMoreButton.addEventListener('click', () => {
                console.log('🖱️ "加载更多"按钮被点击');
                this.handleLoadMore();
            });
        } else {
            console.warn('⚠️ 未找到"加载更多"按钮元素');
        }

        if (this.searchInput) {
            const debouncedSearch = Utils.debounce((value) => {
                this.state.search = value.trim();
                this.fetchPosts(true);
            }, 400);

            this.searchInput.addEventListener('input', (event) => {
                debouncedSearch(event.target.value || '');
            });
        }

        if (this.topicSelect) {
            this.topicSelect.addEventListener('change', (event) => {
                this.state.topic = event.target.value || 'all';
                this.fetchPosts(true);
            });
        }

        if (this.postImagesInput && this.postImagesPreview) {
            this.postImagesInput.addEventListener('change', () => this.renderImagePreview());
        }

        if (this.postForm) {
            this.postForm.addEventListener('submit', (event) => this.handleSubmitPost(event));
        }
    }

    async handleSubmitPost(event) {
        event.preventDefault();
        const user = this.currentUser;
        if (!user) {
            Utils.showMessage('请先登录后再发帖', 'error');
            return;
        }

        if (!this.postForm || !this.submitButton) {
            return;
        }

        const formData = new FormData(this.postForm);
        if (!formData.get('title') || !formData.get('content')) {
            Utils.showMessage('请填写标题和内容', 'error');
            return;
        }

        try {
            Utils.loading.show(this.submitButton, '发布中...');
            const response = await apiService.createForumPost(formData);
            if (response.code !== 0) {
                throw new Error(response.message || '发布失败');
            }
            Utils.showMessage('帖子发布成功', 'success');
            this.postForm.reset();
            if (this.postImagesPreview) {
                this.postImagesPreview.classList.add('hidden');
                this.postImagesPreview.innerHTML = '';
            }
            await this.fetchPosts(true);
        } catch (error) {
            Utils.handleError(error, '发布帖子');
        } finally {
            Utils.loading.hide(this.submitButton);
        }
    }

    renderImagePreview() {
        if (!this.postImagesInput || !this.postImagesPreview) {
            return;
        }

        const files = Array.from(this.postImagesInput.files || []);
        if (!files.length) {
            this.postImagesPreview.classList.add('hidden');
            this.postImagesPreview.innerHTML = '';
            return;
        }

        this.postImagesPreview.innerHTML = '';
        files.forEach((file) => {
            const reader = new FileReader();
            reader.onload = (event) => {
                const url = event.target?.result;
                if (!url) return;
                const wrapper = document.createElement('div');
                wrapper.className = 'relative w-24 h-24 rounded-lg overflow-hidden border border-gray-200';
                const image = document.createElement('img');
                image.src = typeof url === 'string' ? url : '';
                image.alt = '预览';
                image.className = 'object-cover w-full h-full';
                wrapper.appendChild(image);
                this.postImagesPreview.appendChild(wrapper);
            };
            reader.readAsDataURL(file);
        });
        this.postImagesPreview.classList.remove('hidden');
    }

    async handleLoadMore() {
        console.log('📋 handleLoadMore 被调用', {
            loading: this.state.loading,
            currentPage: this.state.page,
            totalPages: this.state.totalPages
        });
        
        if (this.state.loading) {
            console.log('⏸️ 正在加载中，跳过本次请求');
            return;
        }
        
        if (this.state.page >= this.state.totalPages) {
            console.log('⏸️ 已经是最后一页，无需加载更多');
            return;
        }
        
        const previousPage = this.state.page;
        this.state.page += 1;
        console.log(`📄 准备加载第 ${this.state.page} 页`);
        
        // 显示加载状态
        if (this.loadMoreButton) {
            this.loadMoreButton.disabled = true;
            this.loadMoreButton.innerHTML = '<i class="fa fa-spinner fa-spin mr-2"></i>加载中...';
        }
        
        try {
            await this.fetchPosts();
            console.log('✅ 加载更多成功');
        } catch (error) {
            // 如果加载失败，恢复页码
            this.state.page = previousPage;
            console.error('❌ 加载更多帖子失败:', error);
        } finally {
            // 恢复按钮状态
            if (this.loadMoreButton) {
                this.loadMoreButton.innerHTML = '加载更多帖子';
                this.updateLoadMoreButton();
            }
        }
    }

    async fetchPosts(reset = false) {
        if (this.state.loading) {
            return;
        }
        this.state.loading = true;
        if (reset) {
            this.state.page = 1;
            this.state.items = [];
            if (this.container) {
                this.container.innerHTML = this.renderLoadingState();
            }
        }

        try {
            const response = await apiService.getForumPosts({
                page: this.state.page,
                limit: this.state.limit,
                topic: this.state.topic,
                search: this.state.search,
            });
            if (response.code !== 0) {
                throw new Error(response.message || '加载帖子失败');
            }

            const items = response.data?.items || [];
            const pagination = response.data?.pagination;
            this.state.items = reset ? items : [...this.state.items, ...items];
            if (pagination) {
                this.state.totalPages = pagination.totalPages || 0;
                // 调试信息
                console.log(`论坛帖子分页信息: 当前页=${this.state.page}, 总页数=${this.state.totalPages}, 本次加载=${items.length}条`);
            } else if (!items.length) {
                this.state.totalPages = 1;
            }

            this.renderPosts();
        } catch (error) {
            Utils.handleError(error, '加载帖子');
            if (reset && this.container) {
                this.container.innerHTML = this.renderErrorState(error);
            }
            throw error; // 重新抛出错误以便 handleLoadMore 可以处理
        } finally {
            this.state.loading = false;
            // 在 loading 状态更新后再更新按钮
            this.updateLoadMoreButton();
        }
    }

    updateLoadMoreButton() {
        if (!this.loadMoreButton) {
            console.warn('⚠️ updateLoadMoreButton: 按钮元素不存在');
            return;
        }
        const hasMore = this.state.page < this.state.totalPages;
        // 调试信息
        console.log(`🔄 更新"加载更多"按钮状态:`, {
            hasMore,
            currentPage: this.state.page,
            totalPages: this.state.totalPages,
            loading: this.state.loading,
            willBeHidden: !hasMore
        });
        
        this.loadMoreButton.classList.toggle('hidden', !hasMore);
        this.loadMoreButton.disabled = !hasMore || this.state.loading;
    }

    renderPosts() {
        if (!this.container) return;
        if (!this.state.items.length) {
            this.container.innerHTML = this.renderEmptyState();
            return;
        }

        const fragment = document.createDocumentFragment();
        this.state.items.forEach((post) => {
            const wrapper = document.createElement('div');
            wrapper.className = 'bg-white rounded-xl shadow-card overflow-hidden card-hover animate-fade-in-up';
            wrapper.innerHTML = this.buildPostCard(post);
            fragment.appendChild(wrapper);
        });
        this.container.innerHTML = '';
        this.container.appendChild(fragment);
        this.attachPostEvents();
    }

    renderEmptyState() {
        return `
            <div class="bg-white rounded-xl shadow-card p-8 text-center text-gray-500">
                <i class="fa fa-comments-o text-3xl mb-3" aria-hidden="true"></i>
                <p>暂无帖子，快来抢沙发吧！</p>
            </div>
        `;
    }

    renderLoadingState() {
        return `
            <div class="bg-white rounded-xl shadow-card p-8 text-center text-gray-500">
                <i class="fa fa-spinner fa-spin text-3xl mb-3" aria-hidden="true"></i>
                <p>正在加载帖子...</p>
            </div>
        `;
    }

    renderErrorState(error) {
        const message = error?.message || '加载失败，请稍后重试';
        return `
            <div class="bg-white rounded-xl shadow-card p-8 text-center text-red-500">
                <i class="fa fa-exclamation-circle text-3xl mb-3" aria-hidden="true"></i>
                <p>${message}</p>
            </div>
        `;
    }

    buildPostCard(post) {
        const author = post.author || {};
        const createdAt = Utils.formatRelativeTime(post.createdAt) || '刚刚';
        const topicBadgeClass = this.getTopicBadgeClass(post.topic);
        const topicLabel = this.translateTopic(post.topic);
        const isPinned = post.isPinned;
        const images = (post.images || []).slice(0, 6);

        // 过滤并生成图片HTML
        const validImages = images.filter(img => img && img.url);
        const imageSection = validImages.length
            ? `<div class="flex flex-wrap gap-2 mb-4">${validImages
                  .map((img) => this.renderPostImage(img, post))
                  .filter(html => html) // 过滤掉空的HTML
                  .join('')}</div>`
            : '';

        const pinTag = isPinned
            ? '<span class="inline-flex items-center gap-1 text-xs text-primary font-semibold bg-primary/10 px-2.5 py-1 rounded-full mr-2"><i class="fa fa-thumb-tack"></i> 置顶</span>'
            : '';

        const safeAvatar = Utils.escapeHtml(Utils.getUserAvatar(author));
        const safeNickname = Utils.escapeHtml(author.nickname || author.username || '匿名用户');
        const safeTitle = Utils.escapeHtml(post.title);
        const safeContent = Utils.escapeHtml(post.content);

        return `
            <div class="p-6" data-post-id="${post.id}">
                <div class="flex justify-between items-start mb-4">
                    <div class="flex items-center space-x-3">
                        <img src="${safeAvatar}" alt="用户头像" class="h-10 w-10 rounded-full object-cover border border-gray-200">
                        <div>
                            <h3 class="font-bold text-dark">${safeNickname}</h3>
                            <p class="text-sm text-gray-500">发布于 ${createdAt}</p>
                        </div>
                    </div>
                    <span class="${topicBadgeClass}">${topicLabel}</span>
                </div>

                <h2 class="text-xl font-bold text-dark mb-3">${pinTag}${safeTitle}</h2>
                <p class="text-gray-600 mb-4 whitespace-pre-line">${safeContent}</p>

                ${imageSection}

                <div class="flex flex-wrap justify-between items-center gap-4">
                    <div class="flex items-center space-x-4 text-gray-500 text-sm">
                        <div class="flex items-center gap-1">
                            <i class="fa fa-eye" aria-hidden="true"></i>
                            <span>${post.views ?? 0}</span>
                        </div>
                        <div class="flex items-center gap-1">
                            <button class="like-button flex items-center text-gray-500 hover:text-accent transition" data-action="like" data-post-id="${post.id}" aria-label="点赞">
                                <i class="fa fa-thumbs-up mr-1" aria-hidden="true"></i>
                                <span class="like-count">${post.likeCount ?? 0}</span>
                            </button>
                        </div>
                        <div class="flex items-center gap-1">
                            <i class="fa fa-comment-o" aria-hidden="true"></i>
                            <span>${post.commentCount ?? 0}</span>
                        </div>
                        <div class="flex items-center gap-1">
                            <i class="fa fa-coins" aria-hidden="true"></i>
                            <span>${post.pointsReceived ?? 0}</span>
                        </div>
                    </div>
                    <div class="flex items-center gap-3 text-sm">
                        <a href="forum_post.html?id=${post.id}" class="text-primary hover:text-primary/80 font-medium flex items-center gap-1">
                            查看详情 <i class="fa fa-arrow-right" aria-hidden="true"></i>
                        </a>
                        <button class="points-button bg-accent hover:bg-orange-600 text-white font-medium py-1.5 px-4 rounded-lg transition flex items-center gap-1" data-action="award" data-post-id="${post.id}">
                            <i class="fa fa-gift" aria-hidden="true"></i>投积分
                        </button>
                    </div>
                </div>
            </div>
        `;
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
            <a href="${safeFullUrl}" target="_blank" rel="noopener" class="relative group block w-48 h-36 overflow-hidden rounded-lg">
                <img src="${safeUrl}" alt="帖子图片" class="object-cover w-full h-full transition-transform duration-300 group-hover:scale-105"
                     onerror="this.style.display='none';"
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
            <div class="absolute top-2 right-2 ${badgeClass} text-white text-xs font-bold px-2 py-1 rounded-full shadow-lg">
                <i class="fa fa-clock-o mr-1"></i>${badgeText}
            </div>
        `;
    }

    attachPostEvents() {
        if (!this.container) return;
        this.container.querySelectorAll('[data-action="like"]').forEach((button) => {
            button.addEventListener('click', () => this.handleLike(button));
        });
        this.container.querySelectorAll('[data-action="award"]').forEach((button) => {
            button.addEventListener('click', () => this.handleAward(button));
        });
    }

    async handleLike(button) {
        const user = this.currentUser;
        if (!user) {
            Utils.showMessage('请先登录再点赞', 'error');
            return;
        }
        const postId = button.dataset.postId;
        if (!postId) return;
        button.disabled = true;
        try {
            const response = await apiService.toggleForumPostLike(postId);
            if (response.code !== 0) {
                throw new Error(response.message || '操作失败');
            }
            const likeCountEl = button.querySelector('.like-count');
            if (likeCountEl) {
                likeCountEl.textContent = response.data.likeCount ?? 0;
            }
            button.classList.toggle('liked', !!response.data.liked);
        } catch (error) {
            Utils.handleError(error, '点赞帖子');
        } finally {
            button.disabled = false;
        }
    }

    async handleAward(button) {
        const user = this.currentUser;
        if (!user) {
            Utils.showMessage('请先登录再投积分', 'error');
            return;
        }
        const postId = button.dataset.postId;
        if (!postId) return;

        const pointsText = prompt('请输入要投的积分数量（正整数）');
        if (!pointsText) return;
        const points = Number(pointsText);
        if (!Number.isFinite(points) || points <= 0) {
            Utils.showMessage('请输入有效的积分数量', 'error');
            return;
        }

        button.disabled = true;
        const originalHtml = button.innerHTML;
        button.innerHTML = '<i class="fa fa-spinner fa-spin" aria-hidden="true"></i> 投递中...';
        try {
            const response = await apiService.awardForumPostPoints(postId, { points });
            if (response.code !== 0) {
                throw new Error(response.message || '投积分失败');
            }
            Utils.showMessage('积分投递成功', 'success');
            await this.fetchPosts(true);
        } catch (error) {
            Utils.handleError(error, '投递积分');
        } finally {
            button.disabled = false;
            button.innerHTML = originalHtml;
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
            development: 'bg-red-100 text-red-700 text-xs font-medium px-2.5 py.0.5 rounded',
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
            development: '开发讨论',
            suggestions: '建议反馈',
        };
        return map[String(topic).toLowerCase()] || '综合讨论';
    }
}

// Utility to escape HTML if not already provided by Utils
if (typeof Utils.escapeHtml !== 'function') {
    Utils.escapeHtml = function (input) {
        if (input == null) return '';
        return String(input)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#039;');
    };
}

document.addEventListener('DOMContentLoaded', () => {
    new ForumPage();
});
