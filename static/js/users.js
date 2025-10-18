class UsersPage {
    constructor() {
        this.currentPage = CONFIG.PAGINATION.DEFAULT_PAGE;
        this.pageSize = CONFIG.PAGINATION.DEFAULT_LIMIT;
        this.totalPages = 0;
        this.totalItems = 0;
        this.users = [];
        this.stats = null;

        this.searchQuery = '';
        this.sortField = 'createdAt';
        this.sortOrder = 'desc';
        this.filters = {
            roles: ['all'],
            verified: null,
        };

        this.usernameExact = null;

        this.accessDenied = false;
        this.loading = false;

        this.usersListEl = document.getElementById('usersList');
        this.paginationEl = document.getElementById('pagination');
        this.pageNumbersEl = document.getElementById('pageNumbers');
        this.searchInput = document.getElementById('searchInput');
        this.sortSelect = document.getElementById('sortSelect');
        this.filterButton = document.getElementById('filterButton');
        this.filterMenu = document.getElementById('filterMenu');
        this.roleCheckboxes = Array.from(document.querySelectorAll('.filter-role'));
        this.verifiedCheckboxes = Array.from(document.querySelectorAll('.filter-verified'));
        this.prevPageMobileBtn = document.getElementById('prevPageMobile');
        this.nextPageMobileBtn = document.getElementById('nextPageMobile');
    }

    async init() {
        this.bindEvents();

        const hasAccess = await this.ensureAdminAccess();
        if (!hasAccess) {
            return;
        }

        await Promise.all([this.fetchStats(), this.fetchUsers()]);
    }

    bindEvents() {
        const mobileMenuButton = document.getElementById('mobile-menu-button');
        const mobileMenu = document.getElementById('mobile-menu');
        if (mobileMenuButton && mobileMenu) {
            mobileMenuButton.addEventListener('click', () => {
                mobileMenu.classList.toggle('hidden');
                const icon = mobileMenuButton.querySelector('i');
                if (icon) {
                    icon.classList.toggle('fa-bars');
                    icon.classList.toggle('fa-times');
                }
            });
        }

        if (this.searchInput) {
            this.searchInput.addEventListener('input', Utils.debounce((event) => {
                this.searchQuery = (event.target.value || '').trim();
                this.usernameExact = this.parseExactUsername(this.searchQuery);
                this.currentPage = 1;
                this.fetchUsers();
            }, 300));
        }

        if (this.filterButton && this.filterMenu) {
            this.filterButton.addEventListener('click', (event) => {
                event.stopPropagation();
                this.filterMenu.classList.toggle('hidden');
            });

            this.filterMenu.addEventListener('click', (event) => {
                event.stopPropagation();
            });

            document.addEventListener('click', (event) => {
                if (!this.filterButton.contains(event.target) && !this.filterMenu.contains(event.target)) {
                    this.filterMenu.classList.add('hidden');
                }
            });
        }

        this.roleCheckboxes.forEach((checkbox) => {
            checkbox.addEventListener('change', () => {
                this.updateRoleFilters(checkbox);
                this.currentPage = 1;
                this.fetchUsers();
            });
        });

        this.verifiedCheckboxes.forEach((checkbox) => {
            checkbox.addEventListener('change', () => {
                this.updateVerifiedFilter();
                this.currentPage = 1;
                this.fetchUsers();
            });
        });

        if (this.sortSelect) {
            this.sortSelect.addEventListener('change', (event) => {
                const [field, order] = (event.target.value || '').split('-');
                this.sortField = field || 'createdAt';
                this.sortOrder = (order || 'desc').toLowerCase();
                this.currentPage = 1;
                this.fetchUsers();
            });
        }

        if (this.prevPageMobileBtn) {
            this.prevPageMobileBtn.addEventListener('click', () => {
                if (this.currentPage > 1) {
                    this.gotoPage(this.currentPage - 1);
                }
            });
        }

        if (this.nextPageMobileBtn) {
            this.nextPageMobileBtn.addEventListener('click', () => {
                if (this.currentPage < this.totalPages) {
                    this.gotoPage(this.currentPage + 1);
                }
            });
        }
    }

    async ensureAdminAccess() {
        const token = localStorage.getItem(CONFIG.STORAGE_KEYS.ACCESS_TOKEN);
        if (!token) {
            this.renderForbidden('请先登录后再访问用户管理页');
            return false;
        }

        try {
            const response = await apiService.getCurrentUser();
            if (response.code === 0) {
                this.currentUser = response.data;
                const normalizedRole = (this.currentUser.role || '').toLowerCase().trim();
                const allowedRoles = new Set(['admin', 'super_admin', 'super-admin', 'superadmin']);
                if (!allowedRoles.has(normalizedRole)) {
                    console.warn('[UsersPage] 当前用户角色无访问权限:', this.currentUser.role);
                    this.renderForbidden('仅管理员或超级管理员可以访问用户管理页');
                    return false;
                }
                return true;
            }
            throw new Error(response.message || '获取用户信息失败');
        } catch (error) {
            console.error('Failed to ensure admin access:', error);
            this.handleApiError(error, () => this.renderForbidden('访问受限，请重新登录管理员账号'));
            return false;
        }
    }

    async fetchStats() {
        if (this.accessDenied) {
            return;
        }

        this.setStatsLoading();
        try {
            const response = await apiService.getUserStats();
            if (response.code === 0) {
                this.stats = response.data || {};
                this.updateStatistics(this.stats);
            } else {
                throw new Error(response.message || '获取统计数据失败');
            }
        } catch (error) {
            this.handleApiError(error, () => {
                this.updateStatistics(null);
            });
        }
    }

    async fetchUsers() {
        if (this.accessDenied) {
            return;
        }

        this.setLoading(true);
        try {
            const response = await apiService.getUsers({
                page: this.currentPage,
                limit: this.pageSize,
                search: this.searchQuery,
                username: this.usernameExact,
                roles: this.filters.roles,
                verified: this.filters.verified,
                sortField: this.sortField,
                sortOrder: this.sortOrder,
            });

            if (response.code === 0) {
                this.users = response.data.items || [];
                const pagination = response.data.pagination || {};
                this.totalItems = pagination.total ?? this.users.length;
                this.totalPages = pagination.totalPages ?? (this.users.length ? 1 : 0);
                this.pageSize = pagination.limit || this.pageSize;
                this.currentPage = pagination.page || this.currentPage;

                this.displayUsers();
                this.updatePagination();
            } else {
                throw new Error(response.message || '获取用户数据失败');
            }
        } catch (error) {
            this.handleApiError(error, () => this.showError('加载用户数据失败，请稍后再试'));
        } finally {
            this.setLoading(false);
        }
    }

    updateRoleFilters(changedCheckbox) {
        if (changedCheckbox.value === 'all') {
            if (!changedCheckbox.checked) {
                changedCheckbox.checked = true;
            }
            this.filters.roles = ['all'];
            this.roleCheckboxes.forEach((checkbox) => {
                if (checkbox.value !== 'all') {
                    checkbox.checked = false;
                }
            });
            return;
        }

        const selectedRoles = this.roleCheckboxes
            .filter((checkbox) => checkbox.value !== 'all' && checkbox.checked)
            .map((checkbox) => checkbox.value);

        if (selectedRoles.length === 0) {
            const allCheckbox = this.roleCheckboxes.find((checkbox) => checkbox.value === 'all');
            if (allCheckbox) {
                allCheckbox.checked = true;
            }
            this.filters.roles = ['all'];
        } else {
            const allCheckbox = this.roleCheckboxes.find((checkbox) => checkbox.value === 'all');
            if (allCheckbox) {
                allCheckbox.checked = false;
            }
            this.filters.roles = selectedRoles;
        }
    }

    updateVerifiedFilter() {
        const selected = this.verifiedCheckboxes.filter((checkbox) => checkbox.checked).map((checkbox) => checkbox.value);
        if (selected.length === 0 || selected.length === this.verifiedCheckboxes.length) {
            this.filters.verified = null;
        } else {
            this.filters.verified = selected.includes('verified');
        }
    }

    setLoading(isLoading) {
        this.loading = isLoading;
        const usersListMobile = document.getElementById('usersListMobile');
        
        if (isLoading) {
            const loadingHtml = `
                <div class="text-center">
                    <i class="fa fa-spinner fa-spin text-4xl text-gray-300 mb-4"></i>
                    <p class="text-gray-500">正在加载用户数据...</p>
                </div>
            `;
            
            // 桌面端加载状态
            if (this.usersListEl) {
                this.usersListEl.innerHTML = `
                    <li class="px-6 py-12">
                        ${loadingHtml}
                    </li>
                `;
            }
            
            // 移动端加载状态
            if (usersListMobile) {
                usersListMobile.innerHTML = `
                    <div class="bg-white rounded-xl shadow-card p-6">
                        ${loadingHtml}
                    </div>
                `;
            }
        }
    }

    setStatsLoading() {
        const totalEl = document.getElementById('totalUsers');
        const newMonthEl = document.getElementById('newUsersThisMonth');
        const verifiedEl = document.getElementById('verifiedUsers');
        if (totalEl) totalEl.textContent = '加载中...';
        if (newMonthEl) newMonthEl.textContent = '计算中...';
        if (verifiedEl) verifiedEl.textContent = '计算中...';
    }

    updateStatistics(stats) {
        const totalEl = document.getElementById('totalUsers');
        const newMonthEl = document.getElementById('newUsersThisMonth');
        const verifiedEl = document.getElementById('verifiedUsers');

        if (!totalEl || !newMonthEl || !verifiedEl) {
            return;
        }

        if (!stats) {
            totalEl.textContent = '--';
            newMonthEl.textContent = '--';
            verifiedEl.textContent = '--';
            return;
        }

        totalEl.textContent = stats.totalUsers ?? 0;
        newMonthEl.textContent = stats.newUsersThisMonth ?? 0;
        verifiedEl.textContent = stats.verifiedUsers ?? 0;
    }

    displayUsers() {
        const usersListMobile = document.getElementById('usersListMobile');
        
        if (!this.usersListEl && !usersListMobile) {
            return;
        }

        if (!this.users.length) {
            const title = this.usernameExact ? `未找到用户 @${this.usernameExact}` : '没有找到用户';
            const description = this.usernameExact
                ? '请确认用户名是否正确，或清空搜索条件后再试。'
                : '尝试调整搜索条件或筛选器';
            
            // 桌面端空状态
            if (this.usersListEl) {
                this.usersListEl.innerHTML = `
                    <li class="px-6 py-12">
                        <div class="text-center">
                            <i class="fa fa-users text-4xl text-gray-300 mb-4"></i>
                            <h3 class="text-lg font-medium text-gray-900 mb-2">${title}</h3>
                            <p class="text-gray-500">${description}</p>
                        </div>
                    </li>
                `;
            }
            
            // 移动端空状态
            if (usersListMobile) {
                usersListMobile.innerHTML = `
                    <div class="bg-white rounded-xl shadow-card p-6">
                        <div class="text-center">
                            <i class="fa fa-users text-4xl text-gray-300 mb-4"></i>
                            <h3 class="text-lg font-medium text-gray-900 mb-2">${title}</h3>
                            <p class="text-gray-500">${description}</p>
                        </div>
                    </div>
                `;
            }
            
            if (this.paginationEl) {
                this.paginationEl.classList.add('hidden');
            }
            return;
        }

        // 渲染桌面端列表
        if (this.usersListEl) {
            this.usersListEl.innerHTML = this.users.map((user) => {
                const safeUsername = Utils.escapeHtml(user.username);
                const safeNickname = Utils.escapeHtml(user.nickname || user.username);
                const safeEmail = Utils.escapeHtml(user.email || '未绑定邮箱');
                const safeGrade = Utils.escapeHtml(user.grade || '未设置');
                const safeClassName = Utils.escapeHtml(user.className || '');
                // 使用统一的头像获取函数
                const safeAvatar = Utils.escapeHtml(Utils.getUserAvatar(user));
                
                return `
                <li class="px-6 py-4 hover:bg-gray-50">
                    <div class="flex items-center space-x-4">
                        <div class="flex-shrink-0">
                            <img class="h-12 w-12 rounded-full"
                                 src="${safeAvatar}"
                                 alt="${safeUsername}">
                        </div>
                        <div class="flex-1 min-w-0">
                            <div class="flex items-center space-x-3">
                                <p class="text-sm font-medium text-gray-900 truncate">
                                    ${safeNickname}
                                </p>
                                ${this.renderRoleBadge(user.role)}
                                ${user.isVerified ? '<span class="badge badge-success">已验证</span>' : '<span class="badge badge-warning">未验证</span>'}
                                ${this.renderStatusBadge(user.isActive)}
                            </div>
                            <div class="flex items-center space-x-4 mt-1">
                                <p class="text-sm text-gray-500 truncate">
                                    <i class="fa fa-envelope mr-1"></i>
                                    ${safeEmail}
                                </p>
                                <p class="text-sm text-gray-500">
                                    <i class="fa fa-graduation-cap mr-1"></i>
                                    ${safeGrade} ${safeClassName}
                                </p>
                            </div>
                        </div>
                        <div class="flex-shrink-0 text-right">
                            <div class="text-sm text-gray-500 mb-2">
                                <div>注册：${Utils.formatDate(user.createdAt, 'YYYY-MM-DD')}</div>
                                <div>登录：${user.lastLoginAt ? Utils.formatRelativeTime(user.lastLoginAt) : '从未'}</div>
                            </div>
                            <div class="flex space-x-2">
                                ${this.renderActionButtons(user)}
                            </div>
                        </div>
                    </div>
                </li>
            `;
            }).join('');
        }

        // 渲染移动端卡片列表
        if (usersListMobile) {
            usersListMobile.innerHTML = this.users.map((user) => {
                const safeUsername = Utils.escapeHtml(user.username);
                const safeNickname = Utils.escapeHtml(user.nickname || user.username);
                const safeEmail = Utils.escapeHtml(user.email || '未绑定邮箱');
                const safeGrade = Utils.escapeHtml(user.grade || '未设置');
                const safeClassName = Utils.escapeHtml(user.className || '');
                const safeAvatar = Utils.escapeHtml(Utils.getUserAvatar(user));
                
                return `
                <div class="bg-white rounded-xl shadow-card p-6">
                    <div class="flex items-start space-x-4 mb-4">
                        <div class="flex-shrink-0">
                            <img class="h-12 w-12 rounded-full object-cover" src="${safeAvatar}" alt="${safeUsername}">
                        </div>
                        <div class="flex-1 min-w-0">
                            <div class="flex items-center space-x-2 mb-1">
                                <h3 class="text-base font-medium text-gray-900 truncate">${safeNickname}</h3>
                            </div>
                            <div class="flex flex-wrap gap-1 mb-2">
                                ${this.renderRoleBadge(user.role)}
                                ${user.isVerified ? '<span class="badge badge-success text-xs">已验证</span>' : '<span class="badge badge-warning text-xs">未验证</span>'}
                                ${this.renderStatusBadge(user.isActive)}
                            </div>
                            <p class="text-sm text-gray-500 truncate mb-1">
                                <i class="fa fa-envelope mr-1"></i>${safeEmail}
                            </p>
                            <p class="text-sm text-gray-500">
                                <i class="fa fa-graduation-cap mr-1"></i>${safeGrade} ${safeClassName}
                            </p>
                            <div class="text-xs text-gray-400 mt-2">
                                <div>注册：${Utils.formatDate(user.createdAt, 'YYYY-MM-DD')}</div>
                                <div>登录：${user.lastLoginAt ? Utils.formatRelativeTime(user.lastLoginAt) : '从未'}</div>
                            </div>
                        </div>
                    </div>
                    <div class="flex items-center justify-start gap-2 pt-4 border-t border-gray-100">
                        ${this.renderActionButtons(user)}
                    </div>
                </div>
            `;
            }).join('');
        }

        if (this.paginationEl) {
            this.paginationEl.classList.toggle('hidden', this.totalPages <= 1);
        }
    }

    updatePagination() {
        if (!this.paginationEl || !this.pageNumbersEl) {
            return;
        }

        if (this.totalPages <= 1) {
            this.paginationEl.classList.add('hidden');
            return;
        }

        const startItem = (this.currentPage - 1) * this.pageSize + 1;
        const endItem = Math.min(this.currentPage * this.pageSize, this.totalItems);
        const totalItemsEl = document.getElementById('totalItems');
        const startItemEl = document.getElementById('startItem');
        const endItemEl = document.getElementById('endItem');

        if (startItemEl) startItemEl.textContent = startItem;
        if (endItemEl) endItemEl.textContent = endItem;
        if (totalItemsEl) totalItemsEl.textContent = this.totalItems;

        const maxVisiblePages = 5;
        let startPage = Math.max(1, this.currentPage - Math.floor(maxVisiblePages / 2));
        let endPage = Math.min(this.totalPages, startPage + maxVisiblePages - 1);
        if (endPage - startPage + 1 < maxVisiblePages) {
            startPage = Math.max(1, endPage - maxVisiblePages + 1);
        }

        let html = '';
        html += `
            <button class="pagination-btn relative inline-flex items-center px-2 py-2 rounded-l-md border border-gray-300 bg-white text-sm font-medium text-gray-500 hover:bg-gray-50 ${this.currentPage === 1 ? 'cursor-not-allowed opacity-50' : ''}"
                    data-page="${this.currentPage - 1}" ${this.currentPage === 1 ? 'disabled' : ''}>
                <i class="fa fa-chevron-left"></i>
            </button>
        `;

        if (startPage > 1) {
            html += `<button class="pagination-btn relative inline-flex items-center px-4 py-2 border border-gray-300 bg-white text-sm font-medium text-gray-700 hover:bg-gray-50" data-page="1">1</button>`;
            if (startPage > 2) {
                html += `<span class="relative inline-flex items-center px-4 py-2 border border-gray-300 bg-white text-sm font-medium text-gray-700">...</span>`;
            }
        }

        for (let page = startPage; page <= endPage; page++) {
            html += `
                <button class="pagination-btn relative inline-flex items-center px-4 py-2 border border-gray-300 text-sm font-medium ${page === this.currentPage ? 'z-10 bg-primary border-primary text-white' : 'bg-white text-gray-700 hover:bg-gray-50'}"
                        data-page="${page}">${page}</button>
            `;
        }

        if (endPage < this.totalPages) {
            if (endPage < this.totalPages - 1) {
                html += `<span class="relative inline-flex items-center px-4 py-2 border border-gray-300 bg-white text-sm font-medium text-gray-700">...</span>`;
            }
            html += `<button class="pagination-btn relative inline-flex items-center px-4 py-2 border border-gray-300 bg-white text-sm font-medium text-gray-700 hover:bg-gray-50" data-page="${this.totalPages}">${this.totalPages}</button>`;
        }

        html += `
            <button class="pagination-btn relative inline-flex items-center px-2 py-2 rounded-r-md border border-gray-300 bg-white text-sm font-medium text-gray-500 hover:bg-gray-50 ${this.currentPage === this.totalPages ? 'cursor-not-allowed opacity-50' : ''}"
                    data-page="${this.currentPage + 1}" ${this.currentPage === this.totalPages ? 'disabled' : ''}>
                <i class="fa fa-chevron-right"></i>
            </button>
        `;

        this.pageNumbersEl.innerHTML = html;
        this.pageNumbersEl.classList.remove('hidden');

        this.pageNumbersEl.querySelectorAll('.pagination-btn').forEach((button) => {
            button.addEventListener('click', () => {
                const page = parseInt(button.dataset.page, 10);
                if (!Number.isNaN(page)) {
                    this.gotoPage(page);
                }
            });
        });
    }

    gotoPage(page) {
        if (page < 1 || page > this.totalPages || page === this.currentPage) {
            return;
        }
        this.currentPage = page;
        this.fetchUsers();
    }

    parseExactUsername(query) {
        const value = (query || '').trim();
        if (!value) {
            return null;
        }
        if (value.startsWith('@') && value.length > 1) {
            return value.slice(1).trim();
        }
        const match = value.match(/^username\s*:\s*(.+)$/i);
        if (match && match[1]) {
            return match[1].trim();
        }
        return null;
    }

    renderRoleBadge(role) {
        if (!role) {
            return '';
        }
        if (role === 'super_admin') {
            return '<span class="badge badge-danger">超级管理员</span>';
        }
        if (role === 'admin') {
            return '<span class="badge badge-info">管理员</span>';
        }
        if (role === 'moderator') {
            return '<span class="badge badge-info">版主</span>';
        }
        return '<span class="badge badge-secondary">普通成员</span>';
    }

    renderStatusBadge(isActive) {
        if (isActive) {
            return '<span class="badge badge-success"><i class="fa fa-check-circle mr-1"></i>启用</span>';
        } else {
            return '<span class="badge badge-danger"><i class="fa fa-ban mr-1"></i>禁用</span>';
        }
    }

    renderActionButtons(user) {
        if (!this.currentUser) return '';
        
        const buttons = [];
        const currentUserRole = this.currentUser.role;
        const targetUserRole = user.role;
        
        // 角色层级
        const roleHierarchy = { 'super_admin': 3, 'admin': 2, 'moderator': 1, 'member': 0 };
        const currentLevel = roleHierarchy[currentUserRole] || 0;
        const targetLevel = roleHierarchy[targetUserRole] || 0;
        
        // 超级管理员可以设置其他人为管理员
        if (currentUserRole === 'super_admin' && targetUserRole !== 'super_admin') {
            if (targetUserRole !== 'admin') {
                buttons.push(`
                    <button onclick="usersPage.promoteToAdmin('${user.id}')" 
                            class="text-xs px-2 py-1 bg-blue-100 text-blue-700 rounded hover:bg-blue-200 transition-colors"
                            title="设为管理员">
                        <i class="fa fa-user-plus mr-1"></i>设为管理员
                    </button>
                `);
            } else {
                buttons.push(`
                    <button onclick="usersPage.demoteFromAdmin('${user.id}')" 
                            class="text-xs px-2 py-1 bg-gray-100 text-gray-700 rounded hover:bg-gray-200 transition-colors"
                            title="取消管理员">
                        <i class="fa fa-user-minus mr-1"></i>取消管理员
                    </button>
                `);
            }
        }
        
        // 管理员可以禁用低级别用户
        if (currentLevel > targetLevel) {
            if (user.isActive) {
                buttons.push(`
                    <button onclick="usersPage.disableUser('${user.id}')" 
                            class="text-xs px-2 py-1 bg-red-100 text-red-700 rounded hover:bg-red-200 transition-colors"
                            title="禁用用户">
                        <i class="fa fa-ban mr-1"></i>禁用
                    </button>
                `);
            } else {
                buttons.push(`
                    <button onclick="usersPage.enableUser('${user.id}')" 
                            class="text-xs px-2 py-1 bg-green-100 text-green-700 rounded hover:bg-green-200 transition-colors"
                            title="启用用户">
                        <i class="fa fa-check mr-1"></i>启用
                    </button>
                `);
            }
        }
        
        return buttons.join('');
    }

    handleApiError(error, fallback) {
        if (error && (error.status === 401 || error.status === 403)) {
            const backendMessage = error?.data?.message || error?.message;
            const forbiddenMessage = backendMessage
                ? `${backendMessage}。请使用管理员或超级管理员账号重新登录。`
                : '仅管理员或超级管理员可以访问用户管理页';
            this.renderForbidden(forbiddenMessage);
            return;
        }
        console.error('API request failed:', error);
        if (typeof fallback === 'function') {
            fallback();
        }
        if (error && error.message) {
            Utils.showMessage(error.message, 'error');
        }
    }

    renderForbidden(message) {
        this.accessDenied = true;
        this.updateStatistics(null);
        const usersListMobile = document.getElementById('usersListMobile');
        
        const forbiddenHtml = `
            <div class="text-center">
                <i class="fa fa-lock text-4xl text-gray-300 mb-4"></i>
                <h3 class="text-lg font-medium text-gray-900 mb-2">无法访问</h3>
                <p class="text-gray-500">${message}</p>
            </div>
        `;
        
        // 桌面端禁止访问状态
        if (this.usersListEl) {
            this.usersListEl.innerHTML = `
                <li class="px-6 py-12">
                    ${forbiddenHtml}
                </li>
            `;
        }
        
        // 移动端禁止访问状态
        if (usersListMobile) {
            usersListMobile.innerHTML = `
                <div class="bg-white rounded-xl shadow-card p-6">
                    ${forbiddenHtml}
                </div>
            `;
        }
        
        if (this.paginationEl) {
            this.paginationEl.classList.add('hidden');
        }
        this.disableControls();
    }

    disableControls() {
        if (this.searchInput) {
            this.searchInput.disabled = true;
        }
        if (this.sortSelect) {
            this.sortSelect.disabled = true;
        }
        if (this.filterButton) {
            this.filterButton.setAttribute('disabled', 'disabled');
            this.filterButton.classList.add('opacity-50', 'cursor-not-allowed');
        }
        this.roleCheckboxes.forEach((checkbox) => {
            checkbox.disabled = true;
        });
        this.verifiedCheckboxes.forEach((checkbox) => {
            checkbox.disabled = true;
        });
        if (this.prevPageMobileBtn) {
            this.prevPageMobileBtn.disabled = true;
        }
        if (this.nextPageMobileBtn) {
            this.nextPageMobileBtn.disabled = true;
        }
    }

    showError(message) {
        const usersListMobile = document.getElementById('usersListMobile');
        
        if (!this.usersListEl && !usersListMobile) {
            return;
        }
        
        const errorHtml = `
            <div class="text-center">
                <i class="fa fa-exclamation-triangle text-4xl text-red-400 mb-4"></i>
                <h3 class="text-lg font-medium text-gray-900 mb-2">加载失败</h3>
                <p class="text-gray-500">${message}</p>
                <button id="reloadUsers" class="mt-4 bg-primary text-white px-4 py-2 rounded-md hover:bg-primary/90">
                    重新加载
                </button>
            </div>
        `;
        
        // 桌面端错误状态
        if (this.usersListEl) {
            this.usersListEl.innerHTML = `
                <li class="px-6 py-12">
                    ${errorHtml}
                </li>
            `;
        }
        
        // 移动端错误状态
        if (usersListMobile) {
            usersListMobile.innerHTML = `
                <div class="bg-white rounded-xl shadow-card p-6">
                    ${errorHtml}
                </div>
            `;
        }
        
        const reloadBtn = document.getElementById('reloadUsers');
        if (reloadBtn) {
            reloadBtn.addEventListener('click', () => window.location.reload());
        }
    }

    async promoteToAdmin(userId) {
        if (!confirm('确定要将此用户设为管理员吗？')) {
            return;
        }
        
        try {
            const response = await apiService.updateUserRole(userId, { role: 'admin' });
            if (response.code === 0) {
                Utils.showMessage('用户已成功设为管理员', 'success');
                await this.fetchUsers(); // 刷新用户列表
            } else {
                throw new Error(response.message || '操作失败');
            }
        } catch (error) {
            console.error('Failed to promote user to admin:', error);
            Utils.showMessage(error.message || '设为管理员失败', 'error');
        }
    }

    async demoteFromAdmin(userId) {
        if (!confirm('确定要取消此用户的管理员权限吗？')) {
            return;
        }
        
        try {
            const response = await apiService.updateUserRole(userId, { role: 'member' });
            if (response.code === 0) {
                Utils.showMessage('已取消管理员权限', 'success');
                await this.fetchUsers(); // 刷新用户列表
            } else {
                throw new Error(response.message || '操作失败');
            }
        } catch (error) {
            console.error('Failed to demote user from admin:', error);
            Utils.showMessage(error.message || '取消管理员权限失败', 'error');
        }
    }

    async disableUser(userId) {
        if (!confirm('确定要禁用此用户吗？用户将无法登录。')) {
            return;
        }
        
        try {
            const response = await apiService.updateUserStatus(userId, { isActive: false });
            if (response.code === 0) {
                Utils.showMessage('用户已禁用', 'success');
                await this.fetchUsers(); // 刷新用户列表
            } else {
                throw new Error(response.message || '操作失败');
            }
        } catch (error) {
            console.error('Failed to disable user:', error);
            Utils.showMessage(error.message || '禁用用户失败', 'error');
        }
    }

    async enableUser(userId) {
        if (!confirm('确定要启用此用户吗？')) {
            return;
        }
        
        try {
            const response = await apiService.updateUserStatus(userId, { isActive: true });
            if (response.code === 0) {
                Utils.showMessage('用户已启用', 'success');
                await this.fetchUsers(); // 刷新用户列表
            } else {
                throw new Error(response.message || '操作失败');
            }
        } catch (error) {
            console.error('Failed to enable user:', error);
            Utils.showMessage(error.message || '启用用户失败', 'error');
        }
    }
}

let usersPage; // 全局变量，供按钮点击事件使用

document.addEventListener('DOMContentLoaded', () => {
    usersPage = new UsersPage();
    usersPage.init();
});

if (typeof module !== 'undefined' && typeof module.exports !== 'undefined') {
    module.exports = UsersPage;
} else if (typeof window !== 'undefined') {
    window.UsersPage = UsersPage;
}
