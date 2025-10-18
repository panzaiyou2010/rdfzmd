// 主应用逻辑
class App {
    constructor() {
        this.currentUser = null;
        this.init();
    }

    // 从本地存储还原用户信息
    getStoredUserInfo() {
        const raw = localStorage.getItem(CONFIG.STORAGE_KEYS.USER_INFO);
        if (!raw) {
            return null;
        }
        try {
            return JSON.parse(raw);
        } catch (error) {
            console.warn('[App] Failed to parse stored user info', error);
            return null;
        }
    }

    // 初始化应用
    async init() {
        try {
            // 检查用户登录状态
            await this.checkAuthStatus();
            
            // 初始化页面组件
            this.initNavigation();
            this.ensureGalleryNavLinks();
            this.highlightActiveNav();
            this.initMobileMenu();
            this.initScrollEffects();
            this.loadRecentActivities();
            
            // 绑定事件处理器
            this.bindEventHandlers();
            
            console.log('App initialized successfully');
        } catch (error) {
            console.error('App initialization failed:', error);
            Utils.handleError(error, 'App initialization');
        }
    }

    // 检查用户认证状态
    async checkAuthStatus() {
        const token = localStorage.getItem(CONFIG.STORAGE_KEYS.ACCESS_TOKEN);

        if (!token) {
            this.currentUser = null;
            this.updateUserInterface(false);
            return;
        }

        const storedUser = this.getStoredUserInfo();
        if (storedUser) {
            this.currentUser = storedUser;
            this.updateUserInterface(true, { skipPoints: true });
        }

        try {
            const response = await apiService.getCurrentUser();
            if (response.code === 0) {
                this.currentUser = response.data;
                localStorage.setItem(CONFIG.STORAGE_KEYS.USER_INFO, JSON.stringify(response.data));
                this.updateUserInterface(true);
                return;
            }
            throw new Error('Token validation failed');
        } catch (error) {
            console.warn('Token validation failed, clearing auth data', error);
            apiService.clearAuth();
            this.currentUser = null;
            this.updateUserInterface(false);
        }
    }

    // 更新用户界面
    updateUserInterface(isLoggedIn, options = {}) {
        const { skipPoints = false } = options;
        const notLoggedInSection = document.getElementById('notLoggedIn');
        const loggedInSection = document.getElementById('loggedIn');
        const mobileUserSection = document.getElementById('mobileUserSection');

        const DISPLAY_CLASS_NAMES = ['flex', 'inline-flex', 'grid', 'inline-grid', 'block', 'inline-block'];

        const getDisplayClasses = (element) => {
            return Array.from(element.classList).filter(cls => {
                const baseClass = cls.split(':').pop();
                return DISPLAY_CLASS_NAMES.includes(baseClass);
            });
        };

        const showSection = (section, visible) => {
            if (!section) return;

            const currentDisplayClasses = getDisplayClasses(section);

            if (visible) {
                section.classList.remove('hidden');

                const stored = section.dataset.displayClasses;
                if (stored) {
                    stored.split(' ').forEach(cls => {
                        if (cls) {
                            section.classList.add(cls);
                        }
                    });
                } else if (currentDisplayClasses.length > 0) {
                    currentDisplayClasses.forEach(cls => section.classList.add(cls));
                } else {
                    section.classList.add('flex');
                }
            } else {
                if (!section.dataset.displayClasses && currentDisplayClasses.length > 0) {
                    section.dataset.displayClasses = currentDisplayClasses.join(' ');
                }

                section.classList.add('hidden');
                currentDisplayClasses.forEach(cls => section.classList.remove(cls));
            }
        };

        if (isLoggedIn && this.currentUser) {
            // 显示已登录状态
            showSection(notLoggedInSection, false);
            showSection(loggedInSection, true);

            // 更新用户信息
            this.updateUserInfo(skipPoints);
            
            // 更新移动端菜单
            this.updateMobileUserMenu(true);
            
        } else {
            // 显示未登录状态
            showSection(notLoggedInSection, true);
            showSection(loggedInSection, false);
            
            // 更新移动端菜单
            this.updateMobileUserMenu(false);
        }

        this.updateRoleProtectedLinks();
    }

    // 更新用户信息显示
    updateUserInfo(skipPoints = false) {
        if (!this.currentUser) return;

        const userNickname = document.getElementById('userNickname');
        const userAvatar = document.getElementById('userAvatar');
        const userPoints = document.getElementById('userPoints');

        if (userNickname) {
            userNickname.textContent = this.currentUser.nickname || this.currentUser.username;
        }

        if (userAvatar && this.currentUser.avatar) {
            userAvatar.src = this.currentUser.avatar;
        }

        // 加载用户积分（可选跳过以避免重复请求）
        if (!skipPoints) {
            this.loadUserPoints();
        }
    }

    // 加载用户积分
    async loadUserPoints() {
        try {
            const response = await apiService.getPointsBalance();
            if (response.code === 0) {
                const userPoints = document.getElementById('userPoints');
                if (userPoints) {
                    userPoints.textContent = response.data.balance || 0;
                }
            }
        } catch (error) {
            console.error('Failed to load user points:', error);
        }
    }

    // 更新移动端用户菜单
    updateMobileUserMenu(isLoggedIn) {
        const mobileUserSection = document.getElementById('mobileUserSection');
        if (!mobileUserSection) return;

        if (isLoggedIn && this.currentUser) {
            mobileUserSection.innerHTML = `
                <hr class="my-2">
                <a href="profile.html" class="block px-4 py-2 text-dark hover:text-primary transition duration-300 ease-in-out">
                    <i class="fa fa-user mr-2" aria-hidden="true"></i>个人中心
                </a>
                <a href="settings.html" class="block px-4 py-2 text-dark hover:text-primary transition duration-300 ease-in-out">
                    <i class="fa fa-cog mr-2" aria-hidden="true"></i>设置
                </a>
                <button id="mobileLogoutButton" class="block w-full text-left px-4 py-2 text-dark hover:text-primary transition duration-300 ease-in-out">
                    <i class="fa fa-sign-out mr-2" aria-hidden="true"></i>退出登录
                </button>
            `;
            
            // 绑定移动端退出登录事件
            const mobileLogoutButton = document.getElementById('mobileLogoutButton');
            if (mobileLogoutButton) {
                mobileLogoutButton.addEventListener('click', () => this.handleLogout());
            }
        } else {
            mobileUserSection.innerHTML = `
                <hr class="my-2">
                <a href="login.html" class="block px-4 py-2 text-dark hover:text-primary transition duration-300 ease-in-out">
                    <i class="fa fa-sign-in mr-2" aria-hidden="true"></i>登录
                </a>
                <a href="register.html" class="block px-4 py-2 text-dark hover:text-primary transition duration-300 ease-in-out">
                    <i class="fa fa-user-plus mr-2" aria-hidden="true"></i>注册
                </a>
            `;
        }
    }

    // 根据权限更新导航显示
    updateRoleProtectedLinks() {
        const role = this.currentUser?.role ? String(this.currentUser.role).toLowerCase() : '';

        const linkConfigs = [
            {
                elements: [
                    document.getElementById('navUsersLink'),
                    document.getElementById('mobileNavUsersLink'),
                ],
                allowedRoles: new Set(['admin', 'super_admin']),
            },
            {
                elements: [
                    document.getElementById('navVouchersLink'),
                    document.getElementById('mobileNavVouchersLink'),
                ],
                allowedRoles: new Set(['super_admin']),
            },
        ];

        linkConfigs.forEach(({ elements, allowedRoles }) => {
            const shouldShow = allowedRoles.has(role);
            elements.forEach(link => {
                if (!link) {
                    return;
                }
                if (shouldShow) {
                    link.classList.remove('hidden');
                } else {
                    link.classList.add('hidden');
                }
            });
        });

        this.highlightActiveNav();
    }

    // 高亮当前页面对应的导航链接
    highlightActiveNav() {
        const activeNavKey = document.body?.dataset?.page;
        if (!activeNavKey) {
            return;
        }

        const navLinks = document.querySelectorAll('[data-nav]');
        navLinks.forEach(link => {
            if (link.dataset.nav === activeNavKey) {
                link.setAttribute('data-active', 'true');
            } else {
                link.removeAttribute('data-active');
            }
        });
    }

    ensureGalleryNavLinks() {
        const navLinks = document.getElementById('navLinks');
        if (navLinks && !navLinks.querySelector('[data-nav="gallery"]')) {
            const galleryLink = document.createElement('a');
            galleryLink.href = 'gallery.html';
            galleryLink.dataset.nav = 'gallery';
            galleryLink.className = 'nav-link btn-hover text-dark hover:text-primary font-medium py-2 px-4 rounded-lg transition duration-300 ease-in-out flex items-center';
            galleryLink.innerHTML = '<i class="fa fa-picture-o mr-2" aria-hidden="true"></i>图库';

            const insertBefore = navLinks.querySelector('#navUsersLink') || navLinks.querySelector('#navVouchersLink') || null;
            if (insertBefore) {
                navLinks.insertBefore(galleryLink, insertBefore);
            } else {
                navLinks.appendChild(galleryLink);
            }
        }

        const mobileMenu = document.getElementById('mobileMenu');
        const mobileContainer = mobileMenu ? mobileMenu.querySelector('.container') : null;
        if (mobileContainer && !mobileContainer.querySelector('[data-nav="gallery"]')) {
            const galleryMobileLink = document.createElement('a');
            galleryMobileLink.href = 'gallery.html';
            galleryMobileLink.dataset.nav = 'gallery';
            galleryMobileLink.className = 'nav-link block px-4 py-2 text-dark hover:text-primary transition duration-300 ease-in-out';
            galleryMobileLink.innerHTML = '<i class="fa fa-picture-o mr-2" aria-hidden="true"></i>图库';

            const mobileUsersLink = mobileContainer.querySelector('#mobileNavUsersLink');
            const mobileVouchersLink = mobileContainer.querySelector('#mobileNavVouchersLink');
            const mobileUserSection = mobileContainer.querySelector('#mobileUserSection');

            if (mobileUsersLink) {
                mobileContainer.insertBefore(galleryMobileLink, mobileUsersLink);
            } else if (mobileVouchersLink) {
                mobileContainer.insertBefore(galleryMobileLink, mobileVouchersLink);
            } else if (mobileUserSection) {
                mobileContainer.insertBefore(galleryMobileLink, mobileUserSection);
            } else {
                mobileContainer.appendChild(galleryMobileLink);
            }
        }
        this.updateRoleProtectedLinks();
    }

    // 初始化导航
    initNavigation() {
        // 用户菜单切换
        const userMenuButton = document.getElementById('userMenuButton');
        const userMenu = document.getElementById('userMenu');

        if (userMenuButton && userMenu) {
            userMenuButton.addEventListener('click', (e) => {
                e.stopPropagation();
                userMenu.classList.toggle('hidden');
            });

            // 点击外部关闭菜单
            document.addEventListener('click', (e) => {
                if (!userMenuButton.contains(e.target) && !userMenu.contains(e.target)) {
                    userMenu.classList.add('hidden');
                }
            });
        }
    }

    // 初始化移动端菜单
    initMobileMenu() {
        const menuButton = document.getElementById('menuButton');
        const mobileMenu = document.getElementById('mobileMenu');

        if (menuButton && mobileMenu) {
            menuButton.addEventListener('click', () => {
                mobileMenu.classList.toggle('hidden');
                
                // 切换菜单图标
                const icon = menuButton.querySelector('i');
                icon.classList.toggle('fa-bars');
                icon.classList.toggle('fa-times');
            });

            // 点击菜单项后关闭菜单
            const menuLinks = mobileMenu.querySelectorAll('a');
            menuLinks.forEach(link => {
                link.addEventListener('click', () => {
                    mobileMenu.classList.add('hidden');
                    const icon = menuButton.querySelector('i');
                    icon.classList.add('fa-bars');
                    icon.classList.remove('fa-times');
                });
            });
        }
    }

    // 初始化滚动效果
    initScrollEffects() {
        // 导航栏滚动效果
        window.addEventListener('scroll', Utils.throttle(() => {
            const navbar = document.querySelector('.navbar');
            if (window.scrollY > 50) {
                navbar.classList.add('scrolled');
            } else {
                navbar.classList.remove('scrolled');
            }
        }, 100));

        // 平滑滚动
        document.querySelectorAll('a[href^="#"]').forEach(anchor => {
            anchor.addEventListener('click', (e) => {
                e.preventDefault();
                const targetId = anchor.getAttribute('href');
                if (targetId === '#') return;

                const targetElement = document.querySelector(targetId);
                if (targetElement) {
                    window.scrollTo({
                        top: targetElement.offsetTop - 100,
                        behavior: 'smooth'
                    });
                }
            });
        });

        // 元素进入视口动画
        this.initScrollAnimations();
    }

    // 初始化滚动动画
    initScrollAnimations() {
        if ('IntersectionObserver' in window) {
            const observer = new IntersectionObserver((entries) => {
                entries.forEach(entry => {
                    if (entry.isIntersecting) {
                        entry.target.classList.add('animate-fade-in-up');
                        observer.unobserve(entry.target);
                    }
                });
            }, {
                root: null,
                rootMargin: '0px',
                threshold: 0.1
            });

            // 观察需要动画的元素
            document.querySelectorAll('.card-hover, h2').forEach(el => {
                observer.observe(el);
            });
        }
    }

    // 加载最近活动
    async loadRecentActivities() {
        const activitiesContainer = document.getElementById('activitiesContainer');
        if (!activitiesContainer) return;

        try {
            const response = await apiService.getActivities(1, 4, null, null, {
                sortField: 'startTime',
                sortOrder: 'asc',
            });

            if (response.code === 0) {
                const activities = response.data?.items || response.data?.list || [];

                if (activities.length > 0) {
                    activitiesContainer.innerHTML = activities.map(activity => this.createHomeActivityCard(activity)).join('');
                    return;
                }
            } else {
                // 显示默认活动内容
                this.showDefaultActivities();
            }
        } catch (error) {
            console.error('Failed to load activities:', error);
            this.showDefaultActivities();
        }
    }

    createHomeActivityCard(activity) {
        const startDate = Utils.formatDate(activity.startTime, 'YYYY-MM-DD');
        const participantCount = typeof activity.participantCount === 'number' ? activity.participantCount : (activity.currentParticipants || 0);
        const maxParticipants = activity.maxParticipants || '不限';
        const rewardBadge = this.renderHomeActivityReward(activity);
        
        const safeTitle = Utils.escapeHtml(activity.title);
        const safeDescription = Utils.escapeHtml(activity.description || '暂无描述');

        return `
            <div class="bg-white rounded-xl shadow-card overflow-hidden card-hover animate-fade-in-up">
                <div class="h-60 bg-primary/10 flex items-center justify-center relative">
                    <i class="fa fa-calendar-check-o text-6xl text-primary" aria-hidden="true"></i>
                    ${rewardBadge.badge}
                </div>
                <div class="p-6 space-y-4">
                    <div class="flex items-center text-sm text-gray-500">
                        <i class="fa fa-clock-o mr-2" aria-hidden="true"></i>
                        <span>${startDate}</span>
                    </div>
                    <div>
                        <h3 class="text-2xl font-bold mb-2 text-dark line-clamp-2">${safeTitle}</h3>
                        <p class="text-gray-600 mb-2 line-clamp-3">
                            ${safeDescription}
                        </p>
                    </div>
                    ${rewardBadge.summary}
                    <div class="flex justify-between items-center text-sm text-gray-500">
                        <span>
                            <i class="fa fa-users mr-1" aria-hidden="true"></i>
                            ${participantCount}/${maxParticipants}
                        </span>
                        <a href="activities.html?id=${activity.id}" class="text-primary hover:text-primary/80 font-medium flex items-center">
                            了解详情 <i class="fa fa-arrow-right ml-2" aria-hidden="true"></i>
                        </a>
                    </div>
                </div>
            </div>
        `;
    }

    renderHomeActivityReward(activity) {
        if (!activity.enablePointsReward) {
            return { badge: '', summary: '' };
        }

        const basePointsValue = typeof activity.rewardBasePoints === 'number'
            ? activity.rewardBasePoints
            : Number.parseFloat(activity.rewardBasePoints) || 0;
        const basePoints = Utils.formatPoints(basePointsValue);
        const gradeCount = Array.isArray(activity.rewardGradeScheme) ? activity.rewardGradeScheme.length : 0;
        const allowReturn = !!(activity.rewardReturnPolicy && activity.rewardReturnPolicy.enabled);

        const badge = `
            <div class="absolute top-4 right-4 bg-primary text-white text-xs font-semibold px-3 py-1 rounded-full shadow-card">
                <i class="fa fa-gift mr-1"></i> 积分奖励
            </div>
        `;

        const summary = `
            <div class="bg-primary/5 border border-primary/10 rounded-lg px-3 py-2 text-xs text-primary/90">
                <div class="flex flex-wrap items-center gap-2">
                    <span class="inline-flex items-center gap-1">
                        <i class="fa fa-star"></i>${basePoints}
                    </span>
                    ${gradeCount ? `<span class="inline-flex items-center gap-1">
                        <i class="fa fa-layer-group"></i>${gradeCount} 个档位
                    </span>` : ''}
                    <span class="inline-flex items-center gap-1">
                        <i class="fa ${allowReturn ? 'fa-undo' : 'fa-ban'}"></i>${allowReturn ? '支持退回' : '不可退回'}
                    </span>
                </div>
            </div>
        `;

        return { badge, summary };
    }

    // 显示默认活动内容
    showDefaultActivities() {
        const activitiesContainer = document.getElementById('activitiesContainer');
        if (!activitiesContainer) return;

        activitiesContainer.innerHTML = `
            <div class="bg-white rounded-xl shadow-card overflow-hidden card-hover animate-fade-in-up animate-delay-100">
                <div class="h-60 bg-primary/10 flex items-center justify-center">
                    <i class="fa fa-calendar-check-o text-6xl text-primary" aria-hidden="true"></i>
                </div>
                <div class="p-6">
                    <div class="flex items-center text-sm text-gray-500 mb-3">
                        <i class="fa fa-clock-o mr-2" aria-hidden="true"></i>
                        <span>即将开始</span>
                    </div>
                    <h3 class="text-2xl font-bold mb-3 text-dark">建筑大赛</h3>
                    <p class="text-gray-600 mb-4">
                        展示你的建筑才华，参加我们的月度建筑大赛，主题为"未来城市"。
                    </p>
                    <a href="activities.html" class="text-primary hover:text-primary/80 font-medium flex items-center">
                        了解详情 <i class="fa fa-arrow-right ml-2" aria-hidden="true"></i>
                    </a>
                </div>
            </div>
            
            <div class="bg-white rounded-xl shadow-card overflow-hidden card-hover animate-fade-in-up animate-delay-200">
                <div class="h-60 bg-secondary/10 flex items-center justify-center">
                    <i class="fa fa-gamepad text-6xl text-secondary" aria-hidden="true"></i>
                </div>
                <div class="p-6">
                    <div class="flex items-center text-sm text-gray-500 mb-3">
                        <i class="fa fa-clock-o mr-2" aria-hidden="true"></i>
                        <span>报名中</span>
                    </div>
                    <h3 class="text-2xl font-bold mb-3 text-dark">PvP挑战赛</h3>
                    <p class="text-gray-600 mb-4">
                        准备好战斗了吗？我们的PvP挑战赛即将开始，考验你的战斗技巧和团队协作能力。
                    </p>
                    <a href="activities.html" class="text-secondary hover:text-secondary/80 font-medium flex items-center">
                        报名参加 <i class="fa fa-arrow-right ml-2" aria-hidden="true"></i>
                    </a>
                </div>
            </div>
        `;
    }

    // 绑定事件处理器
    bindEventHandlers() {
        // 退出登录按钮
        const logoutButton = document.getElementById('logoutButton');
        if (logoutButton) {
            logoutButton.addEventListener('click', () => this.handleLogout());
        }
    }

    // 处理用户登出
    async handleLogout() {
        try {
            // 显示确认对话框
            if (!confirm('确定要退出登录吗？')) {
                return;
            }

            // 调用登出API
            await apiService.logout();
            
            // 更新UI状态
            this.currentUser = null;
            this.updateUserInterface(false);
            
            // 显示成功消息
            Utils.showMessage('已成功退出登录', 'success');
            
            // 可选：跳转到首页
            setTimeout(() => {
                window.location.reload();
            }, 1000);
            
        } catch (error) {
            console.error('Logout failed:', error);
            Utils.handleError(error, 'logout');
        }
    }

    // 获取当前用户
    getCurrentUser() {
        return this.currentUser;
    }

    // 设置当前用户
    setCurrentUser(user) {
        this.currentUser = user;
        this.updateUserInterface(!!user);
    }
}

// 页面加载完成后初始化应用，避免在DOM未完全加载时初始化
document.addEventListener('DOMContentLoaded', () => {
    window.app = new App();
});

// 导出App类（用于其他页面）
if (typeof module !== 'undefined' && typeof module.exports !== 'undefined') {
    module.exports = App;
} else if (typeof window !== 'undefined') {
    window.App = App;
}