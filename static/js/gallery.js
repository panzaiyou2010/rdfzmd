const GALLERY_DEFAULT_PAGE_SIZE = 12;

class GalleryPage {
    constructor() {
        this.state = {
            filters: {
                status: '',
                categoryId: '',
                tags: [],
                isFeatured: false,
                mine: false,
                search: '',
                sortField: 'created_at',
                sortOrder: 'desc',
            },
            pagination: {
                page: 1,
                limit: GALLERY_DEFAULT_PAGE_SIZE,
                total: 0,
                totalPages: 0,
            },
            categories: [],
            tags: [],
            images: [],
            currentUser: null,
            isAdmin: false,
            loading: false,
            localLiked: new Set(),
            manageMode: false,
        };

        this.manageAccessDenied = false;
        this.originalPageKey = null;

        this.modalState = {
            mode: 'create',
            imageId: null,
            detail: null,
        };

        this.reviewState = {
            imageId: null,
            summary: null,
        };

        this.commentState = {
            imageId: null,
            detail: null,
            comments: [],
        };

        this.previewState = {
            imageId: null,
            detail: null,
        };

        this.pageHeaderElements = { title: null, subtitle: null };
        this.defaultPageMetadata = null;
        this.manageToggleButton = null;
        this.manageToggleButtonLabel = null;
        this.previousPublicFilters = null;

        this.categoryModal = null;
        this.categoryModalElements = {};
        this.categoryModalState = {
            saving: false,
        };

        this.searchDebounce = Utils.debounce((value) => {
            this.setFilter('search', value, { fetch: true, updateControl: false });
        }, 400);
    }

    async init() {
        await this.waitForAppInstance();
        this.determineMode();
        this.cacheDom();
        this.bindEvents();
        this.restoreFiltersFromUrl();
        this.applyManageModeDefaults();
        await this.refreshUserState();
        if (this.manageAccessDenied) {
            this.handleManageAccessDenied();
            return;
        }
        await this.loadInitialData();
    }

    async waitForAppInstance() {
        const maxAttempts = 30;
        let attempts = 0;
        while (attempts < maxAttempts) {
            if (window.app && typeof window.app.getCurrentUser === 'function') {
                return;
            }
            await this.sleep(100);
            attempts += 1;
        }
    }

    determineMode() {
        if (typeof document !== 'undefined' && document.body && document.body.dataset) {
            this.originalPageKey = document.body.dataset.page || null;
        }
        try {
            const url = new URL(window.location.href);
            this.state.manageMode = url.searchParams.get('mode') === 'manage';
        } catch (error) {
            this.state.manageMode = false;
        }

        this.setManageModeClasses(this.state.manageMode);
    }

    async refreshUserState() {
        const appInstance = window.app;
        if (appInstance && typeof appInstance.getCurrentUser === 'function') {
            this.state.currentUser = appInstance.getCurrentUser() || null;
        } else {
            this.state.currentUser = null;
        }

        const role = this.state.currentUser?.role ? String(this.state.currentUser.role).toLowerCase() : '';
        this.state.isAdmin = this.isAdminRole(role);
        this.state.localLiked = new Set();

        this.updateUploadButtonsVisibility();
        this.updateAdminOnlyElements();
        this.updateManageToggleButtonState();
        this.manageAccessDenied = this.state.manageMode && !this.state.isAdmin;

        this.syncFilterControls();
        if (this.state.manageMode && this.state.isAdmin) {
            this.setManageModeClasses(true);
            this.updateManageModeUI();
        } else {
            this.setManageModeClasses(false);
            this.restorePublicGalleryUI();
        }
    }

    cacheDom() {
        this.filterControls = {
            status: document.getElementById('filterStatus'),
            category: document.getElementById('filterCategory'),
            tags: document.getElementById('filterTags'),
            featured: document.getElementById('filterFeatured'),
            mine: document.getElementById('filterMine'),
            sortField: document.getElementById('filterSortField'),
            sortOrder: document.getElementById('filterSortOrder'),
            search: document.getElementById('filterSearch'),
            reset: document.getElementById('resetFiltersButton'),
        };

        this.activeTagContainer = document.getElementById('activeTagContainer');
        this.galleryGrid = document.getElementById('galleryGrid');
        this.galleryStats = document.getElementById('galleryStats');
        this.galleryEmpty = document.getElementById('galleryEmpty');
        this.galleryLoading = document.getElementById('galleryLoading');
        this.galleryPagination = document.getElementById('galleryPagination');

        this.pageHeaderElements = {
            title: document.getElementById('galleryPageTitle'),
            subtitle: document.getElementById('galleryPageSubtitle'),
        };
        if (!this.defaultPageMetadata) {
            this.defaultPageMetadata = {
                title: this.pageHeaderElements.title ? this.pageHeaderElements.title.textContent : '',
                subtitle: this.pageHeaderElements.subtitle ? this.pageHeaderElements.subtitle.textContent : '',
                documentTitle: typeof document !== 'undefined' ? document.title : '',
            };
        }

        this.uploadButtons = {
            primary: document.getElementById('uploadImageButton'),
            empty: document.getElementById('emptyUploadButton'),
            floating: document.getElementById('floatingUploadButton'),
            manageCategories: document.getElementById('manageCategoriesButton'),
        };
        this.manageToggleButton = document.getElementById('toggleManageModeButton');
        this.manageToggleButtonLabel = this.manageToggleButton ? this.manageToggleButton.querySelector('span') : null;

        this.imageModal = document.getElementById('imageModal');
        this.imageForm = document.getElementById('imageForm');
        this.imageModalTitle = document.getElementById('imageModalTitle');
        this.imageModalClose = document.getElementById('closeImageModal');
        this.imageFormElements = {
            title: document.getElementById('imageTitle'),
            description: document.getElementById('imageDescription'),
            category: document.getElementById('imageCategory'),
            tags: document.getElementById('imageTags'),
            commentsEnabled: document.getElementById('imageCommentsEnabled'),
            status: document.getElementById('imageStatus'),
            file: document.getElementById('imageFile'),
        };
        this.imageModalButtons = {
            pick: document.getElementById('pickImageButton'),
            remove: document.getElementById('removeImageButton'),
            cancel: document.getElementById('cancelImageButton'),
            submit: document.getElementById('submitImageButton'),
        };
        const fileWrapper = this.imageModalButtons.pick ? this.imageModalButtons.pick.closest('.border-2') : null;
        this.imageModalFileWrapper = fileWrapper;
        this.imagePreviewContainer = document.getElementById('imagePreview');
        this.imagePreviewElement = this.imagePreviewContainer ? this.imagePreviewContainer.querySelector('img') : null;

        this.reviewModal = document.getElementById('reviewModal');
        this.reviewModalElements = {
            close: document.getElementById('closeReviewModal'),
            title: document.getElementById('reviewTitle'),
            status: document.getElementById('reviewStatus'),
            notes: document.getElementById('reviewNotes'),
            approve: document.getElementById('approveImageButton'),
            reject: document.getElementById('rejectImageButton'),
        };

        this.commentDrawer = document.getElementById('commentDrawer');
        this.commentDrawerSubtitle = document.getElementById('commentDrawerSubtitle');
        this.commentList = document.getElementById('commentList');
        this.commentFormContainer = document.getElementById('commentFormContainer');
        this.commentForm = document.getElementById('commentForm');
        this.commentContent = document.getElementById('commentContent');
        this.commentSubmitButton = document.getElementById('submitCommentButton');
        this.commentLoginHint = document.getElementById('commentLoginHint');
        this.commentDrawerClose = document.getElementById('closeCommentDrawer');

        this.previewModal = document.getElementById('imagePreviewModal');
        this.previewModalElements = {
            close: document.getElementById('closePreviewModal'),
            image: document.getElementById('previewImage'),
            imageInfo: document.getElementById('previewImageInfo'),
            downloadButton: document.getElementById('previewDownloadButton'),
            title: document.getElementById('previewTitle'),
            subtitle: document.getElementById('previewSubtitle'),
            description: document.getElementById('previewDescription'),
            tags: document.getElementById('previewTags'),
            likeCount: document.getElementById('previewLikeCount'),
            commentCount: document.getElementById('previewCommentCount'),
            viewCount: document.getElementById('previewViewCount'),
            category: document.getElementById('previewCategory'),
            status: document.getElementById('previewStatus'),
            featured: document.getElementById('previewFeatured'),
            likeButton: document.getElementById('previewLikeButton'),
            commentsButton: document.getElementById('previewCommentsButton'),
            manageButton: document.getElementById('previewManageButton'),
            prevButton: document.getElementById('previewPrevButton'),
            nextButton: document.getElementById('previewNextButton'),
        };

        this.categoryModal = document.getElementById('categoryModal');
        this.categoryModalElements = {
            overlay: this.categoryModal ? this.categoryModal.querySelector('.modal-overlay') : null,
            close: document.getElementById('closeCategoryModal'),
            list: document.getElementById('categoryList'),
            empty: document.getElementById('categoryEmpty'),
            count: document.getElementById('categoryCount'),
            refresh: document.getElementById('refreshCategoryButton'),
            form: document.getElementById('categoryForm'),
            inputs: {
                name: document.getElementById('categoryName'),
                description: document.getElementById('categoryDescription'),
                sortOrder: document.getElementById('categorySortOrder'),
            },
            submit: document.getElementById('submitCategoryButton'),
        };
    }

    bindEvents() {
        if (this.filterControls.status) {
            this.filterControls.status.addEventListener('change', (event) => {
                this.setFilter('status', event.target.value, { fetch: true });
            });
        }

        if (this.filterControls.category) {
            this.filterControls.category.addEventListener('change', (event) => {
                this.setFilter('categoryId', event.target.value, { fetch: true });
            });
        }

        if (this.filterControls.tags) {
            this.filterControls.tags.addEventListener('blur', (event) => {
                const tags = this.parseTags(event.target.value);
                this.setFilter('tags', tags, { fetch: true });
            });
            this.filterControls.tags.addEventListener('keydown', (event) => {
                if (event.key === 'Enter') {
                    event.preventDefault();
                    const tags = this.parseTags(event.target.value);
                    this.setFilter('tags', tags, { fetch: true });
                }
            });
        }

        if (this.filterControls.featured) {
            this.filterControls.featured.addEventListener('change', (event) => {
                this.setFilter('isFeatured', event.target.checked, { fetch: true });
            });
        }

        if (this.filterControls.mine) {
            this.filterControls.mine.addEventListener('change', (event) => {
                this.setFilter('mine', event.target.checked, { fetch: true });
            });
        }

        if (this.filterControls.sortField) {
            this.filterControls.sortField.addEventListener('change', (event) => {
                this.setFilter('sortField', event.target.value, { fetch: true });
            });
        }

        if (this.filterControls.sortOrder) {
            this.filterControls.sortOrder.addEventListener('click', () => {
                const nextOrder = this.state.filters.sortOrder === 'desc' ? 'asc' : 'desc';
                this.setFilter('sortOrder', nextOrder, { fetch: true });
            });
        }

        if (this.filterControls.search) {
            this.filterControls.search.addEventListener('input', (event) => {
                this.searchDebounce(event.target.value || '');
            });
        }

        if (this.filterControls.reset) {
            this.filterControls.reset.addEventListener('click', () => {
                this.resetFilters();
            });
        }

        if (this.activeTagContainer) {
            this.activeTagContainer.addEventListener('click', (event) => {
                const chip = event.target.closest('[data-tag]');
                if (!chip) return;
                const tag = chip.dataset.tag;
                this.removeTag(tag);
            });
        }

        if (this.galleryGrid) {
            this.galleryGrid.addEventListener('click', (event) => this.handleGalleryGridClick(event));
        }

        if (this.galleryPagination) {
            this.galleryPagination.addEventListener('click', (event) => this.handlePaginationClick(event));
        }

        Object.entries(this.uploadButtons).forEach(([key, button]) => {
            if (!button) return;
            if (key === 'manageCategories') {
                button.addEventListener('click', () => this.openCategoryModal());
            } else {
                button.addEventListener('click', () => this.handleUploadButton());
            }
        });

        if (this.manageToggleButton) {
            this.manageToggleButton.addEventListener('click', () => this.handleManageToggle());
        }

        if (this.imageModalClose) {
            this.imageModalClose.addEventListener('click', () => this.closeImageModal());
        }
        if (this.imageModalButtons.cancel) {
            this.imageModalButtons.cancel.addEventListener('click', () => this.closeImageModal());
        }
        if (this.imageModalButtons.pick) {
            this.imageModalButtons.pick.addEventListener('click', () => {
                this.imageFormElements.file?.click();
            });
        }
        if (this.imageFormElements.file) {
            this.imageFormElements.file.addEventListener('change', (event) => this.handleFileChange(event));
        }
        if (this.imageModalButtons.remove) {
            this.imageModalButtons.remove.addEventListener('click', () => this.clearImageFile());
        }
        if (this.imageForm) {
            this.imageForm.addEventListener('submit', (event) => this.handleImageFormSubmit(event));
        }

        if (this.reviewModalElements.close) {
            this.reviewModalElements.close.addEventListener('click', () => this.closeReviewModal());
        }
        if (this.reviewModalElements.approve) {
            this.reviewModalElements.approve.addEventListener('click', () => this.submitApproval(true));
        }
        if (this.reviewModalElements.reject) {
            this.reviewModalElements.reject.addEventListener('click', () => this.submitApproval(false));
        }

        if (this.commentDrawerClose) {
            this.commentDrawerClose.addEventListener('click', () => this.closeCommentDrawer());
        }
        if (this.commentForm) {
            this.commentForm.addEventListener('submit', (event) => this.handleCommentFormSubmit(event));
        }
        if (this.commentList) {
            this.commentList.addEventListener('click', (event) => this.handleCommentListClick(event));
        }
        
        // 添加点击评论抽屉外部区域关闭的功能
        document.addEventListener('click', (event) => {
            if (this.commentDrawer && !this.commentDrawer.classList.contains('translate-x-full')) {
                // 检查点击的是否在评论抽屉外部
                if (!this.commentDrawer.contains(event.target)) {
                    // 检查是否点击的是触发评论抽屉的按钮（避免打开后立即关闭）
                    const isCommentTrigger = event.target.closest('[data-action="comments"]');
                    if (!isCommentTrigger) {
                        this.closeCommentDrawer();
                    }
                }
            }
        });

        if (this.previewModalElements.close) {
            this.previewModalElements.close.addEventListener('click', () => this.closePreviewModal());
        }
        if (this.previewModal) {
            const overlay = this.previewModal.querySelector('.modal-overlay');
            if (overlay) {
                overlay.addEventListener('click', () => this.closePreviewModal());
            }
        }
        if (this.previewModalElements.commentsButton) {
            this.previewModalElements.commentsButton.addEventListener('click', () => {
                if (!this.previewState.imageId) return;
                // 先保存imageId，再关闭模态框（关闭会清空previewState）
                const imageId = this.previewState.imageId;
                this.closePreviewModal();
                this.openCommentDrawer(imageId);
            });
        }
        if (this.previewModalElements.likeButton) {
            this.previewModalElements.likeButton.addEventListener('click', () => {
                if (!this.previewState.imageId) return;
                this.handlePreviewLike();
            });
        }
        if (this.previewModalElements.manageButton) {
            this.previewModalElements.manageButton.addEventListener('click', () => {
                if (!this.previewState.imageId) return;
                // 先保存imageId，再关闭模态框（关闭会清空previewState）
                const imageId = this.previewState.imageId;
                this.closePreviewModal();
                this.openImageModal('edit', imageId);
            });
        }
        if (this.previewModalElements.downloadButton) {
            this.previewModalElements.downloadButton.addEventListener('click', () => {
                if (!this.previewState.detail) return;
                this.downloadImage();
            });
        }
        if (this.previewModalElements.prevButton) {
            this.previewModalElements.prevButton.addEventListener('click', () => {
                this.navigatePreview('prev');
            });
        }
        if (this.previewModalElements.nextButton) {
            this.previewModalElements.nextButton.addEventListener('click', () => {
                this.navigatePreview('next');
            });
        }
        // 图片点击放大功能
        if (this.previewModalElements.image) {
            this.previewModalElements.image.addEventListener('click', () => {
                this.toggleImageZoom();
            });
        }

        if (this.categoryModalElements.close) {
            this.categoryModalElements.close.addEventListener('click', () => this.closeCategoryModal());
        }
        if (this.categoryModal && this.categoryModalElements.overlay) {
            this.categoryModal.addEventListener('click', (event) => {
                if (event.target === this.categoryModal || event.target === this.categoryModalElements.overlay) {
                    this.closeCategoryModal();
                }
            });
        }
        if (this.categoryModalElements.refresh) {
            this.categoryModalElements.refresh.addEventListener('click', () => this.handleCategoryRefresh());
        }
        if (this.categoryModalElements.form) {
            this.categoryModalElements.form.addEventListener('submit', (event) => this.handleCategoryFormSubmit(event));
        }

        document.addEventListener('keydown', (event) => {
            if (event.key === 'Escape') {
                this.closeImageModal();
                this.closeReviewModal();
                this.closeCommentDrawer();
                this.closePreviewModal();
                this.closeCategoryModal();
            }
            // 预览模态框键盘导航
            this.handlePreviewKeydown(event);
        });
    }

    restoreFiltersFromUrl() {
        try {
            const url = new URL(window.location.href);
            const params = url.searchParams;

            const status = params.get('status') || '';
            const categoryId = params.get('category') || '';
            const tagsParam = params.get('tags') || '';
            const isFeatured = params.get('featured');
            const mine = params.get('mine');
            const search = params.get('search') || '';
            const sortField = params.get('sortField') || 'created_at';
            const sortOrder = params.get('sortOrder') || 'desc';
            const page = Utils.toPositiveInteger(params.get('page'), 1) || 1;

            if (status) this.state.filters.status = status;
            if (categoryId) this.state.filters.categoryId = categoryId;
            if (tagsParam) {
                this.state.filters.tags = this.parseTags(tagsParam);
            }
            if (isFeatured !== null) {
                this.state.filters.isFeatured = isFeatured === '1' || isFeatured === 'true';
            }
            if (mine !== null) {
                this.state.filters.mine = mine === '1' || mine === 'true';
            }
            if (search) this.state.filters.search = search;
            if (sortField) this.state.filters.sortField = sortField;
            if (sortOrder) this.state.filters.sortOrder = sortOrder;
            if (page > 0) this.state.pagination.page = page;
        } catch (error) {
            console.warn('[Gallery] Failed to parse filters from URL', error);
        }

        this.syncFilterControls();
    }

    applyManageModeDefaults() {
        if (!this.state.manageMode) {
            return;
        }
        if (!this.state.filters.status) {
            this.state.filters.status = 'pending';
        }
        this.syncFilterControls();
    }

    async loadInitialData() {
        this.setLoading(true);
        try {
            await Promise.allSettled([
                this.fetchCategories(),
                this.fetchTags(),
            ]);
            await this.fetchImages({ page: this.state.pagination.page, updateUrl: false });
        } catch (error) {
            console.error('Failed to initialize gallery:', error);
            Utils.handleError(error, '加载图库数据');
        } finally {
            this.setLoading(false);
        }
    }

    updateManageModeUI() {
        if (!this.state.manageMode || !this.state.isAdmin) {
            return;
        }

        const { title, subtitle } = this.pageHeaderElements || {};
        if (title) {
            title.textContent = '图片管理后台';
        }
        if (subtitle) {
            subtitle.textContent = '审核、精选并维护社团图库内容，确保高质量展示。';
        }
        if (typeof document !== 'undefined' && document.title) {
            document.title = 'RDFZ Sandbox - 图片管理';
        }

        this.updateManageToggleButtonState();
    }

    restorePublicGalleryUI() {
        const defaults = this.defaultPageMetadata || {};
        const { title, subtitle } = this.pageHeaderElements || {};
        if (title) {
            title.textContent = defaults.title || '校园图库';
        }
        if (subtitle) {
            subtitle.textContent = defaults.subtitle || '汇集社团与同学的精彩瞬间，支持分类、标签、精选与互动';
        }
        if (typeof document !== 'undefined' && document.title && defaults.documentTitle) {
            document.title = defaults.documentTitle;
        }
    }

    setManageModeClasses(isManage) {
        if (typeof document === 'undefined' || !document.body) {
            return;
        }
        if (!this.originalPageKey && document.body.dataset) {
            this.originalPageKey = document.body.dataset.page || null;
        }
        if (document.body.dataset) {
            document.body.dataset.page = 'gallery';
        }
        if (isManage) {
            document.body.classList.add('gallery-manage-mode');
            document.body.classList.add('gallery-manage-enabled');
        } else {
            document.body.classList.remove('gallery-manage-mode');
            document.body.classList.remove('gallery-manage-enabled');
        }
        if (window.app && typeof window.app.highlightActiveNav === 'function') {
            window.app.highlightActiveNav();
        }
    }

    updateManageToggleButtonState() {
        if (!this.manageToggleButton) return;
        const shouldShow = this.state.isAdmin;
        this.manageToggleButton.classList.toggle('hidden', !shouldShow);
        if (!shouldShow) {
            this.manageToggleButton.setAttribute('aria-hidden', 'true');
            return;
        }
        this.manageToggleButton.removeAttribute('aria-hidden');
        this.manageToggleButton.setAttribute('aria-pressed', this.state.manageMode ? 'true' : 'false');
        this.manageToggleButton.dataset.mode = this.state.manageMode ? 'manage' : 'view';
        if (this.manageToggleButtonLabel) {
            this.manageToggleButtonLabel.textContent = this.state.manageMode ? '退出管理模式' : '进入管理模式';
        }
    }

    handleManageToggle() {
        if (!this.state.isAdmin) {
            Utils.showMessage('仅管理员可进入管理模式', 'error');
            return;
        }

        const enteringManage = !this.state.manageMode;
        if (enteringManage) {
            this.previousPublicFilters = JSON.parse(JSON.stringify(this.state.filters));
            this.state.manageMode = true;
            this.applyManageModeDefaults();
        } else {
            this.state.manageMode = false;
            if (this.previousPublicFilters) {
                this.state.filters = JSON.parse(JSON.stringify(this.previousPublicFilters));
            } else {
                this.state.filters = {
                    status: '',
                    categoryId: '',
                    tags: [],
                    isFeatured: false,
                    mine: false,
                    search: '',
                    sortField: 'created_at',
                    sortOrder: 'desc',
                };
            }
            this.previousPublicFilters = null;
        }

        this.state.pagination.page = 1;

        this.updateManageToggleButtonState();
        this.setManageModeClasses(this.state.manageMode);

        if (this.state.manageMode) {
            this.updateManageModeUI();
        } else {
            this.restorePublicGalleryUI();
        }

        this.syncFilterControls();
        this.fetchImages({ page: 1 });
    }

    handleManageAccessDenied() {
        this.state.manageMode = false;
        this.setManageModeClasses(false);
        this.restorePublicGalleryUI();
        this.updateManageToggleButtonState();
        Utils.showMessage('仅管理员可访问图片管理模块', 'error');
        setTimeout(() => {
            window.location.replace('gallery.html');
        }, 1500);
    }

    async fetchCategories({ showLoading = false } = {}) {
        const refreshButton = this.categoryModalElements?.refresh || null;
        try {
            if (showLoading && refreshButton) {
                refreshButton.disabled = true;
                refreshButton.dataset.originalHtml = refreshButton.innerHTML;
                refreshButton.innerHTML = '<i class="fa fa-spinner fa-spin"></i> 刷新中...';
            }
            const response = await apiService.getGalleryCategories();
            const categories = response?.data?.categories || [];
            this.state.categories = categories;
            this.state.categoryLookup = this.buildCategoryLookup(categories);
            this.populateCategoryControls();
            this.renderCategoryList();
        } catch (error) {
            console.error('Failed to load categories:', error);
            if (showLoading) {
                Utils.showMessage('刷新分类列表失败，请稍后再试', 'error');
            }
        } finally {
            if (showLoading && refreshButton) {
                refreshButton.disabled = false;
                if (refreshButton.dataset.originalHtml !== undefined) {
                    refreshButton.innerHTML = refreshButton.dataset.originalHtml;
                    delete refreshButton.dataset.originalHtml;
                }
            }
        }
    }

    populateCategoryControls() {
        const optionsHtml = ['<option value="">全部分类</option>'];
        const sorted = this.getSortedCategories();
        sorted.forEach((category) => {
            optionsHtml.push(`<option value="${category.id}">${this.escapeHtml(category.name)}</option>`);
        });
        if (this.filterControls.category) {
            this.filterControls.category.innerHTML = optionsHtml.join('');
            this.filterControls.category.value = this.state.filters.categoryId || '';
        }
        if (this.imageFormElements.category) {
            const formOptions = ['<option value="">未分类</option>'];
            sorted.forEach((category) => {
                formOptions.push(`<option value="${category.id}">${this.escapeHtml(category.name)}</option>`);
            });
            this.imageFormElements.category.innerHTML = formOptions.join('');
        }
    }

    getSortedCategories() {
        const categories = Array.isArray(this.state.categories) ? [...this.state.categories] : [];
        return categories.sort((a, b) => {
            const aOrder = Utils.parseInteger(a?.sortOrder, Number.POSITIVE_INFINITY);
            const bOrder = Utils.parseInteger(b?.sortOrder, Number.POSITIVE_INFINITY);
            if (aOrder !== bOrder) {
                return aOrder - bOrder;
            }
            const aName = (a?.name || '').toLowerCase();
            const bName = (b?.name || '').toLowerCase();
            return aName.localeCompare(bName, 'zh-CN');
        });
    }

    renderCategoryList() {
        const listElement = this.categoryModalElements?.list;
        const emptyElement = this.categoryModalElements?.empty;
        const countElement = this.categoryModalElements?.count;
        if (!listElement) {
            return;
        }

        const sorted = this.getSortedCategories();

        if (countElement) {
            countElement.textContent = String(sorted.length);
        }

        if (!sorted.length) {
            listElement.innerHTML = '';
            if (emptyElement) {
                emptyElement.classList.remove('hidden');
            }
            return;
        }

        const items = sorted.map((category) => this.renderCategoryItem(category));
        listElement.innerHTML = items.join('');
        if (emptyElement) {
            emptyElement.classList.add('hidden');
        }
    }

    renderCategoryItem(category) {
        const safeName = this.escapeHtml(category?.name || '未命名分类');
        const description = category?.description ? `<p class="text-sm text-gray-500 mt-1">${this.escapeHtml(category.description)}</p>` : '<p class="text-xs text-gray-400 mt-1">暂无描述</p>';
        const hasSortOrder = category?.sortOrder !== null && category?.sortOrder !== undefined && category?.sortOrder !== '';
        const sortOrderLabel = hasSortOrder ? String(category.sortOrder) : '默认';
        const metaItems = [
            { icon: 'fa-sort-amount-asc', label: `排序：${sortOrderLabel}` },
        ];
        if (category?.createdAt) {
            metaItems.push({ icon: 'fa-clock-o', label: Utils.formatDate(category.createdAt, 'YYYY-MM-DD HH:mm') });
        }
        if (category?.id) {
            metaItems.push({ icon: 'fa-id-badge', label: `ID: ${category.id}` });
        }
        const isActive = category?.isActive !== false;
        const statusClass = isActive ? 'bg-green-100 text-green-700' : 'bg-gray-200 text-gray-600';
        const statusIcon = isActive ? 'fa-check-circle' : 'fa-minus-circle';
        const statusLabel = isActive ? '启用' : '停用';
        const metaHtml = metaItems
            .filter((item) => item && item.label)
            .map((item) => `<span class="text-xs text-gray-500 flex items-center gap-1 whitespace-normal break-words"><i class="fa ${item.icon}"></i>${this.escapeHtml(item.label)}</span>`)
            .join('');
        const metaSection = metaHtml ? `<div class="mt-3 flex flex-wrap gap-3">${metaHtml}</div>` : '';

        return `
            <article class="bg-white border border-gray-100 rounded-xl shadow-subtle p-4">
                <div class="flex items-start justify-between gap-3">
                    <div>
                        <h4 class="text-base font-semibold text-dark">${safeName}</h4>
                        ${description}
                    </div>
                    <span class="inline-flex items-center gap-1 px-2 py-1 rounded-full text-xs font-medium ${statusClass}">
                        <i class="fa ${statusIcon}"></i>${statusLabel}
                    </span>
                </div>
                ${metaSection}
            </article>
        `;
    }

    handleCategoryRefresh() {
        if (!this.state.isAdmin) {
            Utils.showMessage('仅管理员可刷新分类列表', 'error');
            return;
        }
        this.fetchCategories({ showLoading: true });
    }

    resetCategoryForm({ focus = false } = {}) {
        const inputs = this.categoryModalElements?.inputs;
        if (!inputs) {
            return;
        }
        if (inputs.name) inputs.name.value = '';
        if (inputs.description) inputs.description.value = '';
        if (inputs.sortOrder) inputs.sortOrder.value = '';
        if (focus && inputs.name) {
            setTimeout(() => inputs.name.focus(), 0);
        }
    }

    openCategoryModal() {
        if (!this.state.isAdmin) {
            Utils.showMessage('仅管理员可管理分类', 'error');
            return;
        }
        if (!this.categoryModal) {
            return;
        }
        if (!this.state.categories.length) {
            this.fetchCategories();
        }
        this.renderCategoryList();
        this.resetCategoryForm({ focus: true });
        this.categoryModal.classList.remove('hidden');
        this.categoryModal.classList.add('flex');
    }

    closeCategoryModal() {
        if (!this.categoryModal) {
            return;
        }
        this.categoryModal.classList.add('hidden');
        this.categoryModal.classList.remove('flex');
    }

    async handleCategoryFormSubmit(event) {
        event.preventDefault();
        if (!this.state.isAdmin) {
            Utils.showMessage('仅管理员可创建分类', 'error');
            return;
        }
        const inputs = this.categoryModalElements?.inputs || {};
        const submitButton = this.categoryModalElements?.submit || null;
        const nameInput = inputs.name;
        if (!nameInput) {
            return;
        }

        const name = nameInput.value.trim();
        if (!name) {
            Utils.showMessage('分类名称不能为空', 'error');
            nameInput.focus();
            return;
        }

        const description = inputs.description ? inputs.description.value.trim() : '';
        const sortRaw = inputs.sortOrder ? inputs.sortOrder.value.trim() : '';
        let sortOrder;
        if (sortRaw !== '') {
            const parsed = Utils.parseInteger(sortRaw, null);
            if (parsed === null) {
                Utils.showMessage('排序值必须为整数', 'error');
                inputs.sortOrder?.focus();
                return;
            }
            sortOrder = parsed;
        }

        const payload = {
            name,
        };
        if (description) {
            payload.description = description;
        }
        if (sortOrder !== undefined) {
            payload.sortOrder = sortOrder;
        }

        try {
            if (submitButton) {
                Utils.loading.show(submitButton, '创建中...');
            }
            const response = await apiService.createGalleryCategory(payload);
            const created = response?.data;
            if (created) {
                Utils.showMessage('分类创建成功', 'success');
                this.state.categories.push(created);
                this.state.categoryLookup = this.buildCategoryLookup(this.state.categories);
                this.populateCategoryControls();
                this.renderCategoryList();
                this.resetCategoryForm({ focus: true });
            } else {
                await this.fetchCategories();
            }
        } catch (error) {
            console.error('Failed to create category:', error);
            Utils.handleError(error, '创建分类');
        } finally {
            if (submitButton) {
                Utils.loading.hide(submitButton);
            }
        }
    }

    async fetchTags() {
        try {
            const response = await apiService.getGalleryTags();
            this.state.tags = response?.data?.tags || [];
        } catch (error) {
            console.warn('Failed to load gallery tags', error);
        }
    }

    async fetchImages({ page = 1, updateUrl = true } = {}) {
        this.state.pagination.page = page;
        this.setLoading(true);

        const query = {
            page,
            limit: this.state.pagination.limit,
            status: this.state.filters.status,
            categoryId: this.state.filters.categoryId,
            tagIds: this.state.filters.tags,
            search: this.state.filters.search,
            sortField: this.state.filters.sortField,
            sortOrder: this.state.filters.sortOrder,
        };

        if (this.state.filters.isFeatured) {
            query.isFeatured = true;
        }
        if (this.state.filters.mine && this.state.currentUser?.id) {
            query.uploaderId = this.state.currentUser.id;
        }

        try {
            const response = await apiService.getGalleryImages(query);
            const payload = response?.data || {};
            const items = Array.isArray(payload.items) ? payload.items : [];
            if (Array.isArray(payload.categories) && payload.categories.length) {
                this.state.categories = payload.categories;
                this.state.categoryLookup = this.buildCategoryLookup(payload.categories);
                this.populateCategoryControls();
                this.renderCategoryList();
            }
            this.state.images = this.decorateImages(items);
            const pagination = payload.pagination || {};
            this.state.pagination = {
                page: pagination.page || page,
                limit: pagination.limit || this.state.pagination.limit,
                total: pagination.total || (payload.items ? payload.items.length : 0),
                totalPages: pagination.totalPages || Math.max(1, Math.ceil((pagination.total || 0) / (pagination.limit || this.state.pagination.limit))) || 1,
            };

            this.renderImages();
            this.renderStats();
            this.renderPagination();
            this.updateEmptyState();

            if (updateUrl) {
                this.updateUrlWithFilters();
            }
        } catch (error) {
            console.error('Failed to fetch gallery images:', error);
            Utils.handleError(error, '加载图片列表');
        } finally {
            this.setLoading(false);
        }
    }

    setLoading(isLoading) {
        this.state.loading = isLoading;
        if (this.galleryLoading) {
            this.galleryLoading.classList.toggle('hidden', !isLoading);
        }
        if (this.galleryGrid) {
            this.galleryGrid.classList.toggle('opacity-50', isLoading);
        }
    }

    updateEmptyState() {
        const hasImages = Array.isArray(this.state.images) && this.state.images.length > 0;
        if (this.galleryEmpty) {
            this.galleryEmpty.classList.toggle('hidden', hasImages);
        }
        if (this.uploadButtons.empty) {
            this.uploadButtons.empty.classList.toggle('hidden', !this.state.currentUser);
        }
    }

    renderImages() {
        if (!this.galleryGrid) return;

        if (!this.state.images.length) {
            this.galleryGrid.innerHTML = '';
            return;
        }

        const cards = this.state.images.map((image) => this.renderImageCard(image));
        this.galleryGrid.innerHTML = cards.join('');
    }

    decorateImages(images) {
        if (!Array.isArray(images)) {
            return [];
        }
        return images.map((item) => this.decorateImage(item)).filter(Boolean);
    }

    decorateImage(image) {
        if (!image) {
            return null;
        }

        const categoryId = image.categoryId || image.category?.id || null;
        const categoryName = image.categoryName
            || image.category?.name
            || this.getCategoryName(categoryId)
            || '';

        if (categoryId && categoryName && !this.state.categoryLookup[categoryId]) {
            this.state.categoryLookup = {
                ...this.state.categoryLookup,
                [categoryId]: categoryName,
            };
        }

        return {
            ...image,
            categoryId,
            categoryName,
            tags: Array.isArray(image.tags) ? image.tags : [],
        };
    }

    buildCategoryLookup(categories) {
        const lookup = {};
        if (!Array.isArray(categories)) {
            return lookup;
        }
        categories.forEach((category) => {
            if (category?.id) {
                lookup[category.id] = category.name || '';
            }
        });
        return lookup;
    }

    getCategoryName(categoryId) {
        if (!categoryId) {
            return '';
        }
        return this.state.categoryLookup?.[categoryId] || '';
    }

    renderCategoryBadge(image) {
        const categoryId = image?.categoryId || image?.category?.id;
        const categoryName = image?.categoryName || image?.category?.name || this.getCategoryName(categoryId);
        if (!categoryId || !categoryName) {
            return '';
        }
        const safeId = this.escapeHtml(categoryId);
        const safeName = this.escapeHtml(categoryName);
        return `<button type="button" class="gallery-category-badge" data-action="filter-category" data-category-id="${safeId}" title="筛选分类：${safeName}">
            <i class="fa fa-folder-open"></i>${safeName}
        </button>`;
    }

    handleCategoryBadgeClick(categoryId) {
        if (!categoryId) {
            return;
        }
        const value = String(categoryId);
        const shouldClear = this.state.filters.categoryId === value;
        this.setFilter('categoryId', shouldClear ? '' : value, { fetch: true });
    }

    renderImageCard(image) {
        const thumbnail = this.resolveImageUrl(image.thumbnailUrl || image.url);
        const statusBadge = this.renderStatusBadge(image.status);
        const featuredBadge = image.isFeatured ? '<span class="gallery-featured-badge" title="精选">精选</span>' : '';
        const tagsHtml = this.renderTags(image.tags);
        const uploaderName = image.uploader?.nickname || image.uploader?.username || '未知用户';
        const createdAt = Utils.formatRelativeTime(image.createdAt);
        const isOwner = !!(this.state.currentUser && image.uploader && image.uploader.id === this.state.currentUser.id);
        const canEdit = isOwner || this.state.isAdmin;
        const canDelete = canEdit;
        const canReview = this.state.isAdmin && image.status === 'pending';
        const canFeature = this.state.isAdmin;
        const liked = this.state.localLiked.has(image.id);
        const canLike = !!this.state.currentUser;
        const likeIcon = liked ? 'fa-heart' : 'fa-heart-o';
        const likeClass = liked ? 'text-primary' : 'text-gray-500 hover:text-primary';
        const commentLabel = image.isCommentsEnabled ? '查看评论' : '评论关闭';
        const commentButtonClass = image.isCommentsEnabled ? 'text-gray-500 hover:text-primary' : 'text-gray-300 cursor-not-allowed';

        const adminActions = [];
        if (canReview) {
            adminActions.push(`<button type="button" class="gallery-action-button" data-action="review" title="审核图片">
                <i class="fa fa-check-square"></i>
            </button>`);
        }
        if (canFeature) {
            adminActions.push(`<button type="button" class="gallery-action-button" data-action="featured" data-featured="${image.isFeatured ? '1' : '0'}" title="${image.isFeatured ? '取消精选' : '设为精选'}">
                <i class="fa ${image.isFeatured ? 'fa-star' : 'fa-star-o'}"></i>
            </button>`);
        }
        if (canEdit) {
            adminActions.push(`<button type="button" class="gallery-action-button" data-action="edit" title="编辑图片">
                <i class="fa fa-pencil"></i>
            </button>`);
        }
        if (canDelete) {
            adminActions.push(`<button type="button" class="gallery-action-button text-red-500 hover:text-red-600" data-action="delete" title="删除图片">
                <i class="fa fa-trash"></i>
            </button>`);
        }

        return `
            <article class="gallery-card" data-image-id="${image.id}">
                <div class="gallery-card-image">
                    <img src="${thumbnail}" alt="${this.escapeHtml(image.title)}" loading="lazy">
                    ${statusBadge}
                    ${featuredBadge}
                </div>
                <div class="gallery-card-body">
                    <header class="gallery-card-header">
                        <h3 class="gallery-card-title" title="${this.escapeHtml(image.title)}">${this.escapeHtml(image.title)}</h3>
                        <button type="button" class="gallery-action-button" data-action="view" title="查看详情">
                            <i class="fa fa-search"></i>
                        </button>
                    </header>
                    <p class="gallery-card-description">${this.escapeHtml(image.description || '暂无描述')}</p>
                    ${tagsHtml}
                    <footer class="gallery-card-footer">
                        <div class="gallery-card-meta">
                            <span><i class="fa fa-user"></i>${this.escapeHtml(uploaderName)}</span>
                            <span><i class="fa fa-clock-o"></i>${createdAt}</span>
                        </div>
                        <div class="gallery-card-stats">
                            <button type="button" class="gallery-action-button ${likeClass}" data-action="like" title="点赞" ${canLike ? '' : 'data-requires-login="1"'}>
                                <i class="fa ${likeIcon}"></i>
                                <span data-like-count>${Utils.formatNumber(image.likeCount || 0, { maximumFractionDigits: 0 })}</span>
                            </button>
                            <button type="button" class="gallery-action-button ${commentButtonClass}" data-action="comments" title="${commentLabel}" ${image.isCommentsEnabled ? '' : 'disabled'}>
                                <i class="fa fa-comments"></i>
                                <span>${Utils.formatNumber(image.commentCount || 0, { maximumFractionDigits: 0 })}</span>
                            </button>
                            <span class="gallery-card-views" title="浏览量">
                                <i class="fa fa-eye"></i>${Utils.formatNumber(image.views || 0, { maximumFractionDigits: 0 })}
                            </span>
                        </div>
                    </footer>
                    ${adminActions.length ? `<div class="gallery-card-actions">${adminActions.join('')}</div>` : ''}
                </div>
            </article>
        `;
    }

    renderStatusBadge(status) {
        if (!status) return '';
        const normalized = String(status).toLowerCase();
        let label = '待审核';
        let badgeClass = 'status-pending';
        if (normalized === 'approved') {
            label = '已通过';
            badgeClass = 'status-approved';
        } else if (normalized === 'rejected') {
            label = '已驳回';
            badgeClass = 'status-rejected';
        }
    return `<span class="gallery-status-badge ${badgeClass}" data-status="${normalized}" title="${label}">${label}</span>`;
    }

    renderTags(tags) {
        if (!tags || !tags.length) return '';
        const items = tags.map((tag) => `<span class="gallery-tag">${this.escapeHtml(tag.name || tag)}</span>`);
        return `<div class="gallery-card-tags">${items.join('')}</div>`;
    }

    handleGalleryGridClick(event) {
        const actionElement = event.target.closest('[data-action]');
        
        // 如果点击的是图片本身（不是按钮），打开预览
        if (!actionElement) {
            // 检查是否点击了图片
            if (event.target.tagName === 'IMG') {
                const card = event.target.closest('[data-image-id]');
                if (card && card.dataset.imageId) {
                    this.openPreviewModal(card.dataset.imageId);
                }
            }
            return;
        }
        
        const card = actionElement.closest('[data-image-id]');
        if (!card) return;
        const imageId = card.dataset.imageId;
        const action = actionElement.dataset.action;

        switch (action) {
            case 'like':
                this.handleLike(imageId, actionElement);
                break;
            case 'view':
            case 'preview':
                this.openPreviewModal(imageId);
                break;
            case 'comments':
                // 检查评论抽屉是否已经打开，如果是则关闭，否则打开
                if (this.commentState && this.commentState.imageId === imageId && !this.commentDrawer.classList.contains('translate-x-full')) {
                    this.closeCommentDrawer();
                } else {
                    this.openCommentDrawer(imageId);
                }
                break;
            case 'edit':
                this.openImageModal('edit', imageId);
                break;
            case 'delete':
                this.handleDeleteImage(imageId);
                break;
            case 'review':
                this.openReviewModal(imageId);
                break;
            case 'featured': {
                const isFeatured = actionElement.dataset.featured === '1';
                this.toggleFeatured(imageId, !isFeatured);
                break;
            }
            case 'filter-category': {
                this.handleCategoryBadgeClick(actionElement.dataset.categoryId || '');
                break;
            }
            default:
                break;
        }
    }

    async handleLike(imageId, button) {
        if (!this.ensureLoggedIn('点赞')) {
            return;
        }
        if (!button) return;

        try {
            button.classList.add('animate-pulse');
            const response = await apiService.toggleGalleryImageLike(imageId);
            const payload = response?.data || {};
            const liked = !!payload.liked;
            const likeCount = Utils.toPositiveInteger(payload.likeCount, 0);

            this.updateLocalLikeState(imageId, liked);
            this.updateImageStat(imageId, { likeCount });
            this.updateLikeButton(button, liked, likeCount);
        } catch (error) {
            console.error('Failed to toggle like:', error);
            Utils.handleError(error, '点赞图片');
        } finally {
            button.classList.remove('animate-pulse');
        }
    }

    updateLocalLikeState(imageId, liked) {
        if (!this.state.localLiked) {
            this.state.localLiked = new Set();
        }
        if (liked) {
            this.state.localLiked.add(imageId);
        } else {
            this.state.localLiked.delete(imageId);
        }
    }

    updateLikeButton(button, liked, likeCount) {
        const icon = button.querySelector('i');
        const counter = button.querySelector('[data-like-count]');
        if (icon) {
            icon.classList.toggle('fa-heart', liked);
            icon.classList.toggle('fa-heart-o', !liked);
        }
        button.classList.toggle('text-primary', liked);
        button.classList.toggle('text-gray-500', !liked);
        if (counter) {
            counter.textContent = Utils.formatNumber(likeCount, { maximumFractionDigits: 0 });
        }
    }

    async handleDeleteImage(imageId) {
        if (!this.ensureLoggedIn('删除图片')) {
            return;
        }
        if (!confirm('确定要删除这张图片吗？此操作不可撤销。')) {
            return;
        }
        try {
            await apiService.deleteGalleryImage(imageId);
            Utils.showMessage('图片已删除', 'success');
            this.removeImageFromState(imageId);
        } catch (error) {
            console.error('Failed to delete image:', error);
            Utils.handleError(error, '删除图片');
        }
    }

    removeImageFromState(imageId) {
        const index = this.state.images.findIndex((item) => item.id === imageId);
        if (index !== -1) {
            this.state.images.splice(index, 1);
            this.renderImages();
            this.updateEmptyState();
        }
        if (!this.state.images.length && this.state.pagination.page > 1) {
            this.fetchImages({ page: this.state.pagination.page - 1 });
        }
    }

    async openImageModal(mode = 'create', imageId = null) {
        if (mode === 'create' && !this.ensureLoggedIn('上传图片')) {
            return;
        }

        this.modalState = {
            mode,
            imageId,
            detail: null,
        };

        if (mode === 'edit' && imageId) {
            try {
                const response = await apiService.getGalleryImageDetail(imageId);
                this.modalState.detail = response?.data || null;
            } catch (error) {
                console.error('Failed to load image detail:', error);
                Utils.handleError(error, '加载图片详情');
                return;
            }
        }

        this.populateImageForm();
        this.showImageModal();
    }

    populateImageForm() {
        if (!this.imageForm) return;
        this.imageForm.reset();
        this.clearImageFile();

        const { mode, detail } = this.modalState;
        const isEdit = mode === 'edit' && detail;

        if (this.imageModalTitle) {
            this.imageModalTitle.textContent = isEdit ? '编辑图片信息' : '上传图片';
        }

        if (this.imageModalFileWrapper) {
            this.imageModalFileWrapper.classList.toggle('hidden', isEdit);
        }

        if (this.imageModalButtons.pick) {
            this.imageModalButtons.pick.disabled = isEdit;
        }
        if (this.imageFormElements.file) {
            this.imageFormElements.file.disabled = isEdit;
        }
        if (this.imageModalButtons.remove) {
            this.imageModalButtons.remove.classList.toggle('hidden', isEdit);
        }

        if (isEdit && detail) {
            if (this.imageFormElements.title) this.imageFormElements.title.value = detail.title || '';
            if (this.imageFormElements.description) this.imageFormElements.description.value = detail.description || '';
            if (this.imageFormElements.category) this.imageFormElements.category.value = detail.categoryId || '';
            if (this.imageFormElements.tags) {
                const tags = (detail.tags || []).map((tag) => tag.name).join(', ');
                this.imageFormElements.tags.value = tags;
            }
            if (this.imageFormElements.commentsEnabled) {
                this.imageFormElements.commentsEnabled.checked = !!detail.isCommentsEnabled;
            }
            if (this.imageFormElements.status) {
                this.imageFormElements.status.value = detail.status || 'pending';
                this.imageFormElements.status.closest('.admin-only')?.classList.toggle('hidden', !this.state.isAdmin);
            }
            if (this.imagePreviewContainer && this.imagePreviewElement) {
                const previewUrl = this.resolveImageUrl(detail.thumbnailUrl || detail.url);
                if (previewUrl) {
                    this.imagePreviewElement.src = previewUrl;
                    this.imagePreviewContainer.classList.remove('hidden');
                }
            }
        } else {
            if (this.imageFormElements.status) {
                this.imageFormElements.status.value = 'pending';
                this.imageFormElements.status.closest('.admin-only')?.classList.toggle('hidden', !this.state.isAdmin);
            }
            if (this.imagePreviewContainer) {
                this.imagePreviewContainer.classList.add('hidden');
            }
        }
    }

    showImageModal() {
        if (!this.imageModal) return;
        this.imageModal.classList.remove('hidden');
        this.imageModal.classList.add('flex');
    }

    closeImageModal() {
        if (!this.imageModal) return;
        this.imageModal.classList.add('hidden');
        this.imageModal.classList.remove('flex');
        this.modalState = {
            mode: 'create',
            imageId: null,
            detail: null,
        };
    }

    async handleImageFormSubmit(event) {
        event.preventDefault();
        if (!this.ensureLoggedIn('提交图片')) {
            return;
        }

        if (!this.imageModalButtons.submit) return;

        try {
            Utils.loading.show(this.imageModalButtons.submit, '提交中...');
            const { mode, imageId } = this.modalState;
            let response;
            if (mode === 'edit' && imageId) {
                const payload = this.buildUpdatePayload();
                response = await apiService.updateGalleryImage(imageId, payload);
                Utils.showMessage('图片信息已更新', 'success');
            } else {
                const formData = this.buildUploadFormData();
                response = await apiService.uploadGalleryImage(formData);
                Utils.showMessage('图片上传成功，等待审核', 'success');
            }

            if (response?.data) {
                this.updateImageInState(response.data);
            } else {
                await this.fetchImages({ page: this.state.pagination.page });
            }
            this.closeImageModal();
        } catch (error) {
            console.error('Failed to submit image form:', error);
            Utils.handleError(error, '提交图片');
        } finally {
            Utils.loading.hide(this.imageModalButtons.submit);
        }
    }

    buildUploadFormData() {
        const formData = new FormData();
        const title = this.imageFormElements.title?.value?.trim();
        const description = this.imageFormElements.description?.value?.trim();
        const categoryId = this.imageFormElements.category?.value || '';
        const tags = this.parseTags(this.imageFormElements.tags?.value || '');
        const commentsEnabled = this.imageFormElements.commentsEnabled?.checked ?? true;
        const status = this.imageFormElements.status?.value || '';
        const fileInput = this.imageFormElements.file;

        if (!title) {
            throw new Error('标题不能为空');
        }
        if (!fileInput || !fileInput.files || !fileInput.files.length) {
            throw new Error('请选择要上传的图片文件');
        }

        formData.append('title', title);
        if (description) formData.append('description', description);
        if (categoryId) formData.append('categoryId', categoryId);
        tags.forEach((tag) => formData.append('tags', tag));
        formData.append('isCommentsEnabled', commentsEnabled ? 'true' : 'false');
        if (status && this.state.isAdmin) {
            formData.append('status', status);
        }
        formData.append('file', fileInput.files[0]);
        return formData;
    }

    buildUpdatePayload() {
        const payload = {};
        const title = this.imageFormElements.title?.value?.trim();
        const description = this.imageFormElements.description?.value?.trim();
        const categoryId = this.imageFormElements.category?.value || '';
        const tags = this.parseTags(this.imageFormElements.tags?.value || '');
        const commentsEnabled = this.imageFormElements.commentsEnabled?.checked ?? true;
        const status = this.imageFormElements.status?.value || '';

        if (title) payload.title = title;
        if (description !== undefined) payload.description = description;
        payload.categoryId = categoryId || null;
        payload.tags = tags;
        payload.isCommentsEnabled = commentsEnabled;
        if (this.state.isAdmin && status) {
            payload.status = status;
        }
        return payload;
    }

    handleFileChange(event) {
        const input = event.target;
        if (!input || !input.files || !input.files.length) {
            this.clearImageFile();
            return;
        }
        const file = input.files[0];
        if (!file.type.startsWith('image/')) {
            Utils.showMessage('请选择图片文件', 'error');
            input.value = '';
            return;
        }
        if (file.size > 5 * 1024 * 1024) {
            Utils.showMessage('图片大小不能超过 5MB', 'error');
            input.value = '';
            return;
        }
        const reader = new FileReader();
        reader.onload = () => {
            if (this.imagePreviewElement && this.imagePreviewContainer) {
                this.imagePreviewElement.src = reader.result;
                this.imagePreviewContainer.classList.remove('hidden');
            }
        };
        reader.readAsDataURL(file);
    }

    clearImageFile() {
        if (this.imageFormElements.file) {
            this.imageFormElements.file.value = '';
        }
        if (this.imagePreviewContainer) {
            this.imagePreviewContainer.classList.add('hidden');
        }
    }

    async openReviewModal(imageId) {
        const summary = this.state.images.find((item) => item.id === imageId) || null;
        if (!summary) {
            Utils.handleError('未找到图片信息', '审核图片');
            return;
        }
        this.reviewState = { imageId, summary };

        if (this.reviewModalElements.title) {
            this.reviewModalElements.title.textContent = summary.title || '图片';
        }
        if (this.reviewModalElements.status) {
            this.reviewModalElements.status.innerHTML = this.renderStatusBadge(summary.status);
        }
        if (this.reviewModalElements.notes) {
            this.reviewModalElements.notes.value = summary.reviewNotes || '';
        }

        if (this.reviewModal) {
            this.reviewModal.classList.remove('hidden');
            this.reviewModal.classList.add('flex');
        }
    }

    closeReviewModal() {
        if (!this.reviewModal) return;
        this.reviewModal.classList.add('hidden');
        this.reviewModal.classList.remove('flex');
        if (this.reviewModalElements.notes) {
            this.reviewModalElements.notes.value = '';
        }
        this.reviewState = {
            imageId: null,
            summary: null,
        };
    }

    async submitApproval(approved) {
        if (!this.state.isAdmin) return;
        if (!this.reviewState.imageId) return;

        const notes = this.reviewModalElements.notes?.value?.trim() || undefined;
        try {
            const response = await apiService.approveGalleryImage(this.reviewState.imageId, {
                approved,
                reason: notes,
            });
            const updated = response?.data;
            if (updated) {
                this.updateImageInState(updated);
                Utils.showMessage(approved ? '已通过审核' : '已驳回图片', 'success');
            }
            this.closeReviewModal();
        } catch (error) {
            console.error('Failed to submit approval:', error);
            Utils.handleError(error, '审核图片');
        }
    }

    async toggleFeatured(imageId, featured) {
        if (!this.state.isAdmin) return;
        try {
            const response = await apiService.setGalleryImageFeatured(imageId, { featured });
            if (response?.data) {
                this.updateImageInState(response.data);
                Utils.showMessage(featured ? '已设为精选' : '已取消精选', 'success');
            }
        } catch (error) {
            console.error('Failed to toggle featured:', error);
            Utils.handleError(error, '设置精选');
        }
    }

    updateImageInState(updated) {
        if (!updated || !updated.id) {
            return;
        }
        const index = this.state.images.findIndex((item) => item.id === updated.id);
        if (index !== -1) {
            this.state.images[index] = { ...this.state.images[index], ...updated };
        } else {
            this.state.images.unshift(updated);
        }
        this.renderImages();
    }

    async openCommentDrawer(imageId) {
        try {
            const response = await apiService.getGalleryImageDetail(imageId);
            const detail = response?.data;
            if (!detail) return;
            this.commentState = {
                imageId,
                detail,
                comments: detail.comments || [],
            };
            this.renderCommentDrawer();
            this.updateImageInState(detail);
        } catch (error) {
            console.error('Failed to load image detail:', error);
            Utils.handleError(error, '加载图片详情');
        }
    }

    renderCommentDrawer() {
        const { detail, comments } = this.commentState;
        if (!detail || !this.commentDrawer) return;

        const statsParts = [];
        statsParts.push(`上传于 ${Utils.formatRelativeTime(detail.createdAt)}`);
        if (detail.uploader) {
            statsParts.push(`作者：${this.escapeHtml(detail.uploader.nickname || detail.uploader.username || '未知用户')}`);
        }
        this.commentDrawerSubtitle.textContent = statsParts.join(' · ');

        if (this.commentList) {
            this.commentList.innerHTML = this.renderComments(comments);
        }

        const canComment = detail.isCommentsEnabled && !!this.state.currentUser;
        if (this.commentFormContainer) {
            this.commentFormContainer.classList.toggle('hidden', !detail.isCommentsEnabled && !this.state.currentUser);
        }
        if (this.commentForm) {
            this.commentForm.classList.toggle('hidden', !detail.isCommentsEnabled || !this.state.currentUser);
        }
        if (this.commentLoginHint) {
            this.commentLoginHint.classList.toggle('hidden', !!this.state.currentUser || !detail.isCommentsEnabled);
        }
        if (this.commentSubmitButton) {
            this.commentSubmitButton.disabled = !canComment;
        }
        if (this.commentContent) {
            this.commentContent.value = '';
            this.commentContent.placeholder = detail.isCommentsEnabled ? '写下你的评论...' : '该图片已关闭评论';
            this.commentContent.disabled = !detail.isCommentsEnabled;
        }

        this.commentDrawer.classList.remove('translate-x-full');
    }

    renderComments(comments) {
        if (!comments || !comments.length) {
            return '<p class="text-sm text-gray-400">暂无评论，快来抢沙发吧！</p>';
        }
        return comments.map((comment) => {
            const author = comment.author || {};
            const displayName = author.nickname || author.username || '用户';
            const canDelete = this.state.isAdmin || (this.state.currentUser && author.id === this.state.currentUser.id);
            return `
                <article class="gallery-comment" data-comment-id="${comment.id}">
                    <header class="gallery-comment-header">
                        <div>
                            <div class="gallery-comment-author">${this.escapeHtml(displayName)}</div>
                            <time class="gallery-comment-time">${Utils.formatRelativeTime(comment.createdAt)}</time>
                        </div>
                        ${canDelete ? `<button type="button" class="gallery-comment-delete" data-action="delete-comment" title="删除评论">
                            <i class="fa fa-trash"></i>
                        </button>` : ''}
                    </header>
                    <p class="gallery-comment-content">${this.escapeHtml(comment.content)}</p>
                </article>
            `;
        }).join('');
    }

    handleCommentDrawerClose() {
        this.closeCommentDrawer();
    }

    closeCommentDrawer() {
        if (!this.commentDrawer) return;
        this.commentDrawer.classList.add('translate-x-full');
        this.commentState = {
            imageId: null,
            detail: null,
            comments: [],
        };
    }

    async handleCommentFormSubmit(event) {
        event.preventDefault();
        if (!this.commentState.imageId) return;
        if (!this.ensureLoggedIn('发表评论')) {
            return;
        }
        if (!this.commentContent) return;
        const content = this.commentContent.value.trim();
        if (!content) {
            Utils.showMessage('评论内容不能为空', 'error');
            return;
        }

        try {
            Utils.loading.show(this.commentSubmitButton, '发布中...');
            const response = await apiService.addGalleryImageComment(this.commentState.imageId, { content });
            const newComment = response?.data;
            if (newComment) {
                this.commentState.comments.unshift(newComment);
                if (this.commentList) {
                    this.commentList.innerHTML = this.renderComments(this.commentState.comments);
                }
                this.commentContent.value = '';
                Utils.showMessage('评论已发布', 'success');
                if (this.commentState.detail) {
                    this.commentState.detail.commentCount = (this.commentState.detail.commentCount || 0) + 1;
                }
                this.updateImageStat(this.commentState.imageId, {
                    commentCount: (this.commentState.detail?.commentCount || 0) + 1,
                });
            }
        } catch (error) {
            console.error('Failed to add comment:', error);
            Utils.handleError(error, '发表评论');
        } finally {
            Utils.loading.hide(this.commentSubmitButton);
        }
    }

    async handleCommentListClick(event) {
        const button = event.target.closest('[data-action="delete-comment"]');
        if (!button) return;
        if (!this.commentState.imageId) return;
        const commentElement = button.closest('[data-comment-id]');
        if (!commentElement) return;
        const commentId = commentElement.dataset.commentId;
        if (!commentId) return;

        if (!confirm('确定要删除这条评论吗？')) {
            return;
        }

        try {
            await apiService.deleteGalleryImageComment(this.commentState.imageId, commentId);
            this.commentState.comments = this.commentState.comments.filter((item) => item.id !== commentId);
            if (this.commentList) {
                this.commentList.innerHTML = this.renderComments(this.commentState.comments);
            }
            Utils.showMessage('评论已删除', 'success');
            if (this.commentState.detail) {
                const currentCount = this.commentState.detail.commentCount || 1;
                this.commentState.detail.commentCount = Math.max(currentCount - 1, 0);
            }
            this.updateImageStat(this.commentState.imageId, {
                commentCount: Math.max((this.commentState.detail?.commentCount || 1) - 1, 0),
            });
        } catch (error) {
            console.error('Failed to delete comment:', error);
            Utils.handleError(error, '删除评论');
        }
    }

    updateImageStat(imageId, stats) {
        const image = this.state.images.find((item) => item.id === imageId);
        if (image) {
            Object.keys(stats).forEach((key) => {
                const camelKey = this.toCamelCase(key);
                image[camelKey] = stats[key];
            });
            this.renderImages();
        }
    }

    toCamelCase(key) {
        if (!key) return key;
        return key.replace(/[_.-](\w|$)/g, (_, ch) => ch.toUpperCase());
    }

    updateUploadButtonsVisibility() {
        const showUpload = !!this.state.currentUser;
        const showFloating = showUpload;
        const showManage = this.state.isAdmin;

        if (this.uploadButtons.primary) this.uploadButtons.primary.classList.toggle('hidden', !showUpload);
        if (this.uploadButtons.empty) this.uploadButtons.empty.classList.toggle('hidden', !showUpload);
        if (this.uploadButtons.floating) this.uploadButtons.floating.classList.toggle('hidden', !showFloating);
        if (this.uploadButtons.manageCategories) this.uploadButtons.manageCategories.classList.toggle('hidden', !showManage);
    }

    updateAdminOnlyElements() {
        const elements = document.querySelectorAll('.admin-only');
        elements.forEach((element) => {
            element.classList.toggle('hidden', !this.state.isAdmin);
        });
    }

    handleUploadButton() {
        if (!this.ensureLoggedIn('上传图片')) {
            return;
        }
        this.openImageModal('create');
    }

    manageCategories() {
        this.openCategoryModal();
    }

    setFilter(key, value, { fetch = false, updateControl = true } = {}) {
        if (key === 'tags' && Array.isArray(value)) {
            this.state.filters[key] = value;
        } else {
            this.state.filters[key] = value;
        }
        if (key === 'mine' && value && !(this.state.currentUser && this.state.currentUser.id)) {
            Utils.showMessage('请先登录后再筛选我的图片', 'info');
            this.state.filters.mine = false;
        }

        if (updateControl) {
            this.syncFilterControls();
        }
        this.updateActiveTags();
        this.updateUrlWithFilters();

        if (fetch) {
            this.fetchImages({ page: 1 });
        }
    }

    syncFilterControls() {
        if (this.filterControls.status) this.filterControls.status.value = this.state.filters.status || '';
        if (this.filterControls.category) this.filterControls.category.value = this.state.filters.categoryId || '';
        if (this.filterControls.tags) this.filterControls.tags.value = this.state.filters.tags.join(', ');
        if (this.filterControls.featured) this.filterControls.featured.checked = !!this.state.filters.isFeatured;
        if (this.filterControls.mine) this.filterControls.mine.checked = !!this.state.filters.mine;
        if (this.filterControls.sortField) this.filterControls.sortField.value = this.state.filters.sortField || 'created_at';
        if (this.filterControls.sortOrder) this.filterControls.sortOrder.textContent = this.state.filters.sortOrder === 'desc' ? '降序' : '升序';
        if (this.filterControls.search) this.filterControls.search.value = this.state.filters.search || '';
        this.updateActiveTags();
    }

    updateUrlWithFilters() {
        try {
            const url = new URL(window.location.href);
            const params = url.searchParams;

            const { filters, pagination } = this.state;

            this.updateUrlParam(params, 'status', filters.status);
            this.updateUrlParam(params, 'category', filters.categoryId);
            this.updateUrlParam(params, 'tags', filters.tags.length ? filters.tags.join(',') : '');
            this.updateUrlParam(params, 'featured', filters.isFeatured ? '1' : '');
            this.updateUrlParam(params, 'mine', filters.mine ? '1' : '');
            this.updateUrlParam(params, 'search', filters.search);
            this.updateUrlParam(params, 'sortField', filters.sortField);
            this.updateUrlParam(params, 'sortOrder', filters.sortOrder);
            this.updateUrlParam(params, 'page', pagination.page > 1 ? String(pagination.page) : '');
            this.updateUrlParam(params, 'mode', this.state.manageMode ? 'manage' : '');

            const queryString = params.toString();
            const newUrl = queryString ? `${url.pathname}?${queryString}` : url.pathname;
            history.replaceState({}, '', newUrl);
        } catch (error) {
            console.warn('[Gallery] Failed to update URL', error);
        }
    }

    updateUrlParam(params, key, value) {
        if (!params) return;
        if (value === undefined || value === null || value === '') {
            params.delete(key);
        } else {
            params.set(key, value);
        }
    }

    parseTags(value) {
        if (!value) return [];
        const tags = String(value).split(',').map((tag) => tag.trim()).filter((tag) => tag.length > 0);
        return Array.from(new Set(tags));
    }

    updateActiveTags() {
        if (!this.activeTagContainer) return;
        const tags = this.state.filters.tags;
        if (!tags.length) {
            this.activeTagContainer.innerHTML = '';
            return;
        }
        const chips = tags.map((tag) => `<span class="filter-chip" data-tag="${tag}">
            ${this.escapeHtml(tag)}
            <button type="button" aria-label="移除标签">×</button>
        </span>`);
        this.activeTagContainer.innerHTML = chips.join('');
    }

    removeTag(tag) {
        if (!tag) return;
        this.state.filters.tags = this.state.filters.tags.filter((item) => item !== tag);
        this.syncFilterControls();
        this.fetchImages({ page: 1 });
    }

    resetFilters() {
        this.state.filters = {
            status: '',
            categoryId: '',
            tags: [],
            isFeatured: false,
            mine: false,
            search: '',
            sortField: 'created_at',
            sortOrder: 'desc',
        };
        this.syncFilterControls();
        this.fetchImages({ page: 1 });
    }

    renderStats() {
        if (!this.galleryStats) return;
        const { total, page, totalPages } = this.state.pagination;
        const count = Utils.formatNumber(total || 0, { maximumFractionDigits: 0 });
        this.galleryStats.textContent = `共 ${count} 张图片 · 第 ${page}/${totalPages || 1} 页`;
    }

    renderPagination() {
        if (!this.galleryPagination) return;
        const { page, totalPages } = this.state.pagination;
        if (!totalPages || totalPages <= 1) {
            this.galleryPagination.innerHTML = '';
            return;
        }
        this.galleryPagination.innerHTML = `
            <div class="pagination-inner">
                <button type="button" class="pagination-button" data-page="prev" ${page <= 1 ? 'disabled' : ''}>上一页</button>
                <span class="pagination-info">第 ${page} / ${totalPages} 页</span>
                <button type="button" class="pagination-button" data-page="next" ${page >= totalPages ? 'disabled' : ''}>下一页</button>
            </div>
        `;
    }

    handlePaginationClick(event) {
        const button = event.target.closest('[data-page]');
        if (!button) return;
        const { page, totalPages } = this.state.pagination;
        const action = button.dataset.page;
        if (action === 'prev' && page > 1) {
            this.fetchImages({ page: page - 1 });
        } else if (action === 'next' && page < totalPages) {
            this.fetchImages({ page: page + 1 });
        }
    }

    ensureLoggedIn(actionName = '') {
        if (this.state.currentUser) return true;
        if (actionName) {
            Utils.showMessage(`请先登录后再${actionName}`, 'info');
        } else {
            Utils.showMessage('请先登录', 'info');
        }
        return false;
    }

    isAdminRole(role) {
        return role === 'admin' || role === 'super_admin';
    }

    escapeHtml(value) {
        if (value === null || value === undefined) return '';
        return String(value)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    resolveImageUrl(url) {
        if (!url) return '';
        
        // 如果已经是完整的URL（包含http://或https://），直接返回
        if (url.startsWith('http://') || url.startsWith('https://')) {
            return url;
        }
        
        // 如果是绝对路径（以/开头），添加API基础URL
        if (url.startsWith('/')) {
            return CONFIG.API_BASE_URL + url;
        }
        
        // 如果是相对路径，添加API基础URL和uploads路径
        return CONFIG.API_BASE_URL + '/uploads/' + url;
    }

    sleep(ms) {
        return new Promise((resolve) => setTimeout(resolve, ms));
    }

    // ====================================================================
    // 图片预览模态框功能
    // ====================================================================

    async openPreviewModal(imageId) {
        if (!imageId) return;
        
        try {
            // 显示加载状态
            this.showPreviewModal();
            this.setPreviewLoading(true);
            
            // 获取图片详情
            const response = await apiService.getGalleryImageDetail(imageId);
            const detail = response?.data;
            
            if (!detail) {
                throw new Error('图片详情加载失败');
            }
            
            // 保存预览状态
            this.previewState = {
                imageId,
                detail,
            };
            
            // 渲染预览内容
            this.renderPreviewModal(detail);
            
        } catch (error) {
            console.error('Failed to load image preview:', error);
            Utils.handleError(error, '加载图片预览');
            this.closePreviewModal();
        } finally {
            this.setPreviewLoading(false);
        }
    }

    showPreviewModal() {
        if (!this.previewModal) return;
        this.previewModal.classList.remove('hidden');
        this.previewModal.classList.add('flex');
        document.body.style.overflow = 'hidden'; // 禁止页面滚动
    }

    closePreviewModal() {
        if (!this.previewModal) return;
        this.previewModal.classList.add('hidden');
        this.previewModal.classList.remove('flex');
        document.body.style.overflow = ''; // 恢复页面滚动
        
        // 清空预览状态
        this.previewState = {
            imageId: null,
            detail: null,
        };
        
        // 清空图片src以释放内存
        if (this.previewModalElements.image) {
            this.previewModalElements.image.src = '';
        }
    }

    setPreviewLoading(isLoading) {
        if (!this.previewModalElements.image) return;
        
        const imageWrapper = this.previewModalElements.image.parentElement;
        if (!imageWrapper) return;
        
        if (isLoading) {
            // 显示加载动画
            imageWrapper.classList.add('relative');
            const spinner = document.createElement('div');
            spinner.className = 'absolute inset-0 flex items-center justify-center bg-gray-100';
            spinner.innerHTML = '<i class="fa fa-spinner fa-spin text-4xl text-primary"></i>';
            spinner.id = 'preview-spinner';
            imageWrapper.appendChild(spinner);
        } else {
            // 移除加载动画
            const spinner = document.getElementById('preview-spinner');
            if (spinner) {
                spinner.remove();
            }
        }
    }

    renderPreviewModal(detail) {
        if (!detail) return;
        
        // 渲染图片 - 优先使用原图，失败时使用缩略图
        if (this.previewModalElements.image) {
            const fullImageUrl = this.resolveImageUrl(detail.url);
            const thumbnailUrl = this.resolveImageUrl(detail.thumbnailUrl || detail.url);
            
            // 先显示缩略图，然后加载原图
            this.previewModalElements.image.src = thumbnailUrl;
            this.previewModalElements.image.alt = detail.title || '图片预览';
            
            // 预加载原图
            const fullImage = new Image();
            fullImage.onload = () => {
                if (this.previewModalElements.image && this.previewState.imageId === detail.id) {
                    this.previewModalElements.image.src = fullImageUrl;
                }
            };
            fullImage.onerror = () => {
                console.warn('Failed to load full image, using thumbnail');
            };
            fullImage.src = fullImageUrl;
        }
        
        // 渲染状态徽章
        if (this.previewModalElements.status) {
            const status = detail.status || 'pending';
            const shouldShowStatus = this.state.isAdmin || status !== 'approved';
            if (shouldShowStatus) {
                this.previewModalElements.status.innerHTML = this.renderStatusBadge(status);
                this.previewModalElements.status.classList.remove('hidden');
            } else {
                this.previewModalElements.status.classList.add('hidden');
            }
        }
        
        // 渲染精选徽章
        if (this.previewModalElements.featured) {
            const isFeatured = !!detail.isFeatured;
            this.previewModalElements.featured.classList.toggle('hidden', !isFeatured);
        }
        
        // 渲染标题
        if (this.previewModalElements.title) {
            this.previewModalElements.title.textContent = detail.title || '未命名图片';
        }
        
        // 渲染副标题（上传者和时间）
        if (this.previewModalElements.subtitle) {
            const uploaderName = detail.uploader?.nickname || detail.uploader?.username || '未知用户';
            const uploadTime = Utils.formatRelativeTime(detail.createdAt);
            this.previewModalElements.subtitle.textContent = `由 ${uploaderName} 上传于 ${uploadTime}`;
        }
        
        // 渲染描述
        if (this.previewModalElements.description) {
            this.previewModalElements.description.textContent = detail.description || '暂无描述';
        }
        
        // 渲染标签
        if (this.previewModalElements.tags) {
            const tags = detail.tags || [];
            if (tags.length > 0) {
                const tagElements = tags.map(tag => 
                    `<span class="gallery-tag">${this.escapeHtml(tag.name || tag)}</span>`
                ).join('');
                this.previewModalElements.tags.innerHTML = tagElements;
            } else {
                this.previewModalElements.tags.innerHTML = '<span class="text-gray-400">暂无标签</span>';
            }
        }
        
        // 渲染统计数据
        if (this.previewModalElements.likeCount) {
            this.previewModalElements.likeCount.textContent = Utils.formatNumber(detail.likeCount || 0, { maximumFractionDigits: 0 });
        }
        if (this.previewModalElements.commentCount) {
            this.previewModalElements.commentCount.textContent = Utils.formatNumber(detail.commentCount || 0, { maximumFractionDigits: 0 });
        }
        if (this.previewModalElements.viewCount) {
            this.previewModalElements.viewCount.textContent = Utils.formatNumber(detail.views || 0, { maximumFractionDigits: 0 });
        }
        
        // 渲染分类
        if (this.previewModalElements.category) {
            const categoryName = detail.categoryName || detail.category?.name || this.getCategoryName(detail.categoryId) || '未分类';
            this.previewModalElements.category.textContent = categoryName;
        }
        
        // 渲染图片信息（文件大小、分辨率等）
        if (this.previewModalElements.imageInfo) {
            const infoText = [];
            if (detail.width && detail.height) {
                infoText.push(`${detail.width} × ${detail.height}`);
            }
            if (detail.fileSize) {
                const sizeMB = (detail.fileSize / (1024 * 1024)).toFixed(2);
                infoText.push(`${sizeMB} MB`);
            }
            if (detail.mimeType) {
                const format = detail.mimeType.split('/')[1]?.toUpperCase();
                if (format) {
                    infoText.push(format);
                }
            }
            this.previewModalElements.imageInfo.textContent = infoText.join(' · ');
        }
        
        // 渲染操作按钮
        if (this.previewModalElements.commentsButton) {
            const isCommentsEnabled = !!detail.isCommentsEnabled;
            this.previewModalElements.commentsButton.disabled = !isCommentsEnabled;
            this.previewModalElements.commentsButton.title = isCommentsEnabled ? '查看评论' : '评论已关闭';
            this.previewModalElements.commentsButton.classList.toggle('opacity-50', !isCommentsEnabled);
            this.previewModalElements.commentsButton.classList.toggle('cursor-not-allowed', !isCommentsEnabled);
        }
        
        // 渲染点赞按钮状态
        if (this.previewModalElements.likeButton) {
            const liked = this.state.localLiked.has(detail.id);
            const icon = this.previewModalElements.likeButton.querySelector('i');
            const text = this.previewModalElements.likeButton.querySelector('span');
            
            if (icon) {
                icon.classList.toggle('fa-heart', liked);
                icon.classList.toggle('fa-heart-o', !liked);
            }
            if (text) {
                text.textContent = liked ? '已点赞' : '点赞';
            }
            
            this.previewModalElements.likeButton.classList.toggle('text-primary', liked);
            this.previewModalElements.likeButton.classList.toggle('border-primary', liked);
            this.previewModalElements.likeButton.disabled = !this.state.currentUser;
            
            if (!this.state.currentUser) {
                this.previewModalElements.likeButton.classList.add('opacity-50', 'cursor-not-allowed');
                this.previewModalElements.likeButton.title = '请先登录';
            } else {
                this.previewModalElements.likeButton.classList.remove('opacity-50', 'cursor-not-allowed');
                this.previewModalElements.likeButton.title = liked ? '取消点赞' : '点赞';
            }
        }
        
        // 渲染管理按钮（仅管理员或所有者可见）
        if (this.previewModalElements.manageButton) {
            const isOwner = !!(this.state.currentUser && detail.uploader && detail.uploader.id === this.state.currentUser.id);
            const canManage = isOwner || this.state.isAdmin;
            this.previewModalElements.manageButton.classList.toggle('hidden', !canManage);
        }
        
        // 更新导航按钮可见性（只有多张图片时显示）
        const hasMultipleImages = this.state.images.length > 1;
        if (this.previewModalElements.prevButton) {
            this.previewModalElements.prevButton.classList.toggle('hidden', !hasMultipleImages);
        }
        if (this.previewModalElements.nextButton) {
            this.previewModalElements.nextButton.classList.toggle('hidden', !hasMultipleImages);
        }
    }

    // 键盘导航支持
    handlePreviewKeydown(event) {
        if (!this.previewModal || this.previewModal.classList.contains('hidden')) {
            return;
        }
        
        switch (event.key) {
            case 'Escape':
                this.closePreviewModal();
                break;
            case 'ArrowLeft':
                this.navigatePreview('prev');
                break;
            case 'ArrowRight':
                this.navigatePreview('next');
                break;
            default:
                break;
        }
    }

    navigatePreview(direction) {
        if (!this.previewState.imageId || !this.state.images.length) {
            return;
        }
        
        const currentIndex = this.state.images.findIndex(img => img.id === this.previewState.imageId);
        if (currentIndex === -1) {
            return;
        }
        
        let nextIndex;
        if (direction === 'prev') {
            nextIndex = currentIndex > 0 ? currentIndex - 1 : this.state.images.length - 1;
        } else {
            nextIndex = currentIndex < this.state.images.length - 1 ? currentIndex + 1 : 0;
        }
        
        const nextImage = this.state.images[nextIndex];
        if (nextImage) {
            this.openPreviewModal(nextImage.id);
        }
    }

    async handlePreviewLike() {
        if (!this.ensureLoggedIn('点赞')) {
            return;
        }
        
        if (!this.previewState.imageId) return;
        
        const button = this.previewModalElements.likeButton;
        if (!button) return;
        
        try {
            button.classList.add('animate-pulse');
            const response = await apiService.toggleGalleryImageLike(this.previewState.imageId);
            const payload = response?.data || {};
            const liked = !!payload.liked;
            const likeCount = Utils.toPositiveInteger(payload.likeCount, 0);
            
            // 更新本地状态
            this.updateLocalLikeState(this.previewState.imageId, liked);
            
            // 更新预览模态框中的显示
            if (this.previewModalElements.likeCount) {
                this.previewModalElements.likeCount.textContent = Utils.formatNumber(likeCount, { maximumFractionDigits: 0 });
            }
            
            // 更新点赞按钮
            const icon = button.querySelector('i');
            const text = button.querySelector('span');
            if (icon) {
                icon.classList.toggle('fa-heart', liked);
                icon.classList.toggle('fa-heart-o', !liked);
            }
            if (text) {
                text.textContent = liked ? '已点赞' : '点赞';
            }
            button.classList.toggle('text-primary', liked);
            button.classList.toggle('border-primary', liked);
            
            // 更新图片列表中的状态
            this.updateImageStat(this.previewState.imageId, { likeCount });
            
            // 更新预览状态中的detail
            if (this.previewState.detail) {
                this.previewState.detail.likeCount = likeCount;
            }
        } catch (error) {
            console.error('Failed to toggle like:', error);
            Utils.handleError(error, '点赞图片');
        } finally {
            button.classList.remove('animate-pulse');
        }
    }

    downloadImage() {
        if (!this.previewState.detail) return;
        
        const imageUrl = this.resolveImageUrl(this.previewState.detail.url);
        const fileName = this.previewState.detail.title || 'image';
        
        // 创建一个临时的a标签来触发下载
        const link = document.createElement('a');
        link.href = imageUrl;
        link.download = fileName;
        link.target = '_blank';
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        
        Utils.showMessage('开始下载图片', 'success');
    }

    toggleImageZoom() {
        const image = this.previewModalElements.image;
        if (!image) return;
        
        // 切换缩放状态
        image.classList.toggle('scale-150');
        image.classList.toggle('cursor-zoom-out');
        image.classList.toggle('cursor-zoom-in');
        
        // 如果放大了，添加可拖动功能
        if (image.classList.contains('scale-150')) {
            this.enableImageDrag(image);
        } else {
            this.disableImageDrag(image);
        }
    }

    enableImageDrag(image) {
        let isDragging = false;
        let startX, startY, translateX = 0, translateY = 0;
        
        const onMouseDown = (e) => {
            isDragging = true;
            startX = e.clientX - translateX;
            startY = e.clientY - translateY;
            image.style.cursor = 'grabbing';
        };
        
        const onMouseMove = (e) => {
            if (!isDragging) return;
            translateX = e.clientX - startX;
            translateY = e.clientY - startY;
            image.style.transform = `translate(${translateX}px, ${translateY}px) scale(1.5)`;
        };
        
        const onMouseUp = () => {
            isDragging = false;
            image.style.cursor = 'zoom-out';
        };
        
        image.addEventListener('mousedown', onMouseDown);
        document.addEventListener('mousemove', onMouseMove);
        document.addEventListener('mouseup', onMouseUp);
        
        // 保存事件处理器以便后续移除
        image._dragHandlers = { onMouseDown, onMouseMove, onMouseUp };
    }

    disableImageDrag(image) {
        if (!image._dragHandlers) return;
        
        const { onMouseDown, onMouseMove, onMouseUp } = image._dragHandlers;
        image.removeEventListener('mousedown', onMouseDown);
        document.removeEventListener('mousemove', onMouseMove);
        document.removeEventListener('mouseup', onMouseUp);
        
        delete image._dragHandlers;
        image.style.transform = '';
    }
}

let galleryPage;

document.addEventListener('DOMContentLoaded', () => {
    if (document.body?.dataset?.page === 'gallery') {
        galleryPage = new GalleryPage();
        galleryPage.init();
        if (typeof window !== 'undefined') {
            window.galleryPage = galleryPage;
        }
    }
});

if (typeof module !== 'undefined' && typeof module.exports !== 'undefined') {
    module.exports = GalleryPage;
} else if (typeof window !== 'undefined') {
    window.GalleryPage = GalleryPage;
}
