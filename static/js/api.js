// API 服务类
class ApiService {
    constructor() {
        this.baseURL = CONFIG.API_BASE_URL;
        this.token = this.getToken();
    }

    // 获取存储的token
    getToken() {
        return localStorage.getItem(CONFIG.STORAGE_KEYS.ACCESS_TOKEN);
    }

    // 设置token
    setToken(token) {
        this.token = token;
        if (token) {
            localStorage.setItem(CONFIG.STORAGE_KEYS.ACCESS_TOKEN, token);
        } else {
            localStorage.removeItem(CONFIG.STORAGE_KEYS.ACCESS_TOKEN);
        }
    }

    // 获取请求头
    getHeaders(isFormData = false) {
        const headers = {
            'Accept': 'application/json'
        };

        if (!isFormData) {
            headers['Content-Type'] = 'application/json';
        }

        if (this.token) {
            headers['Authorization'] = `Bearer ${this.token}`;
        }

        return headers;
    }

    // 处理URL参数替换
    buildUrl(endpoint, params = {}) {
        let url = endpoint;
        Object.keys(params).forEach(key => {
            url = url.replace(`:${key}`, params[key]);
        });
        return this.baseURL + url;
    }

    // 通用请求方法
    async request(method, endpoint, data = null, options = {}) {
        const url = this.buildUrl(endpoint, options.urlParams || {});
        const config = {
            method: method.toUpperCase(),
            headers: this.getHeaders(options.isFormData),
            ...options.fetchOptions
        };

        // 添加请求体
        if (data) {
            if (options.isFormData) {
                config.body = data;
            } else {
                config.body = JSON.stringify(data);
            }
        }

        // 添加查询参数
        const finalUrl = options.queryParams ? 
            `${url}?${new URLSearchParams(options.queryParams).toString()}` : url;

        if (CONFIG.DEBUG) {
            console.log('[API][REQUEST]', method.toUpperCase(), finalUrl, {
                headers: config.headers,
                body: data,
                options
            });
        }

        try {
            const response = await fetch(finalUrl, config);
            let responseData;
            let rawText = '';
            try {
                responseData = await response.clone().json();
            } catch (parseErr) {
                rawText = await response.text();
                responseData = { raw: rawText, message: '非JSON响应', code: response.status };
            }

            if (CONFIG.DEBUG) {
                console.log('[API][RESPONSE]', method.toUpperCase(), finalUrl, {
                    status: response.status,
                    ok: response.ok,
                    data: responseData
                });
            }

            // 处理token过期
            if (response.status === 401 && (responseData.code === 401 || /token/i.test(responseData.message || ''))) {
                await this.handleTokenExpiry();
                throw new Error('Token expired, please login again');
            }

            if (!response.ok) {
                const errMsg = responseData.message || rawText || `HTTP error! status: ${response.status}`;
                const error = new Error(errMsg);
                error.status = response.status;
                error.data = responseData;
                throw error;
            }

            return responseData;
        } catch (error) {
            if (CONFIG.DEBUG) {
                console.error('[API][ERROR]', method.toUpperCase(), finalUrl, error);
            } else {
                console.error('API request failed:', error);
            }
            throw error;
        }
    }

    // 处理token过期
    async handleTokenExpiry() {
        this.clearAuth();
        // 可以在这里添加重定向到登录页面的逻辑
        if (window.location.pathname !== '/login.html') {
            window.location.href = '/login.html';
        }
    }

    // 清除认证信息
    clearAuth() {
        localStorage.removeItem(CONFIG.STORAGE_KEYS.ACCESS_TOKEN);
        localStorage.removeItem(CONFIG.STORAGE_KEYS.REFRESH_TOKEN);
        localStorage.removeItem(CONFIG.STORAGE_KEYS.TOKEN_TYPE);
        localStorage.removeItem(CONFIG.STORAGE_KEYS.USER_INFO);
        this.token = null;
    }

    // GET 请求
    async get(endpoint, options = {}) {
        return this.request('GET', endpoint, null, options);
    }

    // POST 请求
    async post(endpoint, data, options = {}) {
        return this.request('POST', endpoint, data, options);
    }

    // PUT 请求
    async put(endpoint, data, options = {}) {
        return this.request('PUT', endpoint, data, options);
    }

    // DELETE 请求
    async delete(endpoint, options = {}) {
        return this.request('DELETE', endpoint, null, options);
    }

    // 用户注册
    async register(userData) {
        const response = await this.post(CONFIG.ENDPOINTS.REGISTER, userData);
        if (response.code === 0) {
            this.setToken(response.data.accessToken);
            localStorage.setItem(CONFIG.STORAGE_KEYS.REFRESH_TOKEN, response.data.refreshToken);
            localStorage.setItem(CONFIG.STORAGE_KEYS.TOKEN_TYPE, response.data.tokenType);
            localStorage.setItem(CONFIG.STORAGE_KEYS.USER_INFO, JSON.stringify(response.data.user));
        }
        return response;
    }

    // 用户登录
    async login(credentials) {
        // 兼容后端可能使用的字段名（如果后端要求 username 而不是 email 可自动回退）
        const payload = { ...credentials };
        if (!payload.email && payload.username) {
            payload.email = payload.username;
        }
        // 一些后端可能使用 login / account 字段，这里做一次兜底映射（仅在调试模式下提示）
        if (CONFIG.DEBUG && !payload.email && payload.account) {
            payload.email = payload.account;
            console.warn('[API][login] 使用 account 字段映射为 email 发送');
        }
        const response = await this.post(CONFIG.ENDPOINTS.LOGIN, payload);
        if (response.code === 0) {
            this.setToken(response.data.accessToken);
            localStorage.setItem(CONFIG.STORAGE_KEYS.REFRESH_TOKEN, response.data.refreshToken);
            localStorage.setItem(CONFIG.STORAGE_KEYS.TOKEN_TYPE, response.data.tokenType);
            localStorage.setItem(CONFIG.STORAGE_KEYS.USER_INFO, JSON.stringify(response.data.user));
        }
        return response;
    }

    // 用户登出
    async logout() {
        try {
            await this.post(CONFIG.ENDPOINTS.LOGOUT);
        } catch (error) {
            console.error('Logout request failed:', error);
        } finally {
            this.clearAuth();
        }
    }

    // 获取当前用户信息
    async getCurrentUser() {
        return this.get(CONFIG.ENDPOINTS.USER_ME);
    }

    async getUserProfile() {
        return this.get(CONFIG.ENDPOINTS.USER_PROFILE);
    }

    // 获取用户列表
    async getUsers({
        page = CONFIG.PAGINATION.DEFAULT_PAGE,
        limit = CONFIG.PAGINATION.DEFAULT_LIMIT,
        search = null,
        username = null,
        roles = null,
        verified = null,
        sortField = 'createdAt',
        sortOrder = 'desc',
    } = {}) {
        const queryParams = { page, limit, sortField, sortOrder };
        if (search) {
            queryParams.search = search;
        }
        if (username) {
            queryParams.username = username;
        }
        if (roles && roles.length) {
            const filteredRoles = roles.filter(role => role && role !== 'all');
            if (filteredRoles.length) {
                queryParams.roles = filteredRoles.join(',');
            }
        }
        if (typeof verified === 'boolean') {
            queryParams.verified = verified;
        }
        return this.get(CONFIG.ENDPOINTS.USERS, { queryParams });
    }

    // 获取指定用户信息
    async getUser(userId) {
        return this.get(CONFIG.ENDPOINTS.USER_BY_ID, {
            urlParams: { id: userId }
        });
    }

    // 获取用户统计数据
    async getUserStats() {
        const response = await this.get('/api/users/stats');
        return response;
    }

    async updateUserRole(userId, data) {
        const response = await this.put(`/api/users/${userId}/role`, data);
        return response;
    }

    async updateUserStatus(userId, data) {
        const response = await this.put(`/api/users/${userId}/status`, data);
        return response;
    }

    // 更新用户信息
    async updateUser(userId, userData) {
        return this.put(CONFIG.ENDPOINTS.USER_BY_ID, userData, {
            urlParams: { id: userId }
        });
    }

    // 更新密码
    async updatePassword(passwordData) {
        return this.put(CONFIG.ENDPOINTS.UPDATE_PASSWORD, passwordData);
    }

    // 获取用户积分余额
    async getPointsBalance() {
        return this.get(CONFIG.ENDPOINTS.POINTS_BALANCE);
    }

    // 获取用户积分记录
    async getPointsRecords(page = 1, limit = 10, type = null) {
        const queryParams = { page, limit };
        if (type) {
            queryParams.type = type;
        }
        return this.get(CONFIG.ENDPOINTS.POINTS_RECORDS, { queryParams });
    }

    async redeemPointsVoucher(code) {
        return this.post(CONFIG.ENDPOINTS.POINTS_REDEEM, { code });
    }

    // 积分券（超级管理员）
    async getPointsVouchers({
        page = 1,
        limit = 20,
        status = null,
        batchId = null,
        search = null,
    } = {}) {
        const queryParams = { page, limit };
        if (status && status !== 'all') {
            queryParams.status = status;
        }
        if (batchId) {
            queryParams.batchId = batchId;
        }
        if (search) {
            queryParams.search = search;
        }
        return this.get(CONFIG.ENDPOINTS.POINTS_VOUCHERS, { queryParams });
    }

    async getPointsVoucherById(voucherId) {
        return this.get(CONFIG.ENDPOINTS.POINTS_VOUCHER_BY_ID, {
            urlParams: { id: voucherId }
        });
    }

    async createPointsVoucher(data) {
        return this.post(CONFIG.ENDPOINTS.POINTS_VOUCHERS, data);
    }

    async createPointsVouchersBatch(data) {
        return this.post(CONFIG.ENDPOINTS.POINTS_VOUCHERS_BATCH, data);
    }

    async enablePointsVoucher(voucherId) {
        return this.post(CONFIG.ENDPOINTS.POINTS_VOUCHER_ENABLE, null, {
            urlParams: { id: voucherId }
        });
    }

    async disablePointsVoucher(voucherId) {
        return this.post(CONFIG.ENDPOINTS.POINTS_VOUCHER_DISABLE, null, {
            urlParams: { id: voucherId }
        });
    }

    async deletePointsVoucher(voucherId) {
        return this.delete(CONFIG.ENDPOINTS.POINTS_VOUCHER_BY_ID, {
            urlParams: { id: voucherId }
        });
    }

    // 获取活动列表
    async getActivities(
        page = 1,
        pageSize = 10,
        status = null,
        search = null,
        { categoryId = null, ownerId = null, sortField = null, sortOrder = null } = {}
    ) {
        const queryParams = { page, limit: pageSize };
        if (status && status !== 'all') queryParams.status = status;
        if (search) queryParams.search = search;
        if (categoryId) queryParams.categoryId = categoryId;
        if (ownerId) queryParams.ownerId = ownerId;
        if (sortField) queryParams.sortField = sortField;
        if (sortOrder) queryParams.sortOrder = sortOrder;
        return this.get(CONFIG.ENDPOINTS.EVENTS, { queryParams });
    }

    async getEventDetail(eventId) {
        return this.get(CONFIG.ENDPOINTS.EVENT_DETAIL, {
            urlParams: { id: eventId }
        });
    }

    async updateEvent(eventId, eventData) {
        return this.put(CONFIG.ENDPOINTS.EVENT_DETAIL, eventData, {
            urlParams: { id: eventId }
        });
    }

    async deleteEvent(eventId) {
        return this.delete(CONFIG.ENDPOINTS.EVENT_DETAIL, {
            urlParams: { id: eventId }
        });
    }

    async joinEvent(eventId) {
        return this.post(CONFIG.ENDPOINTS.EVENT_JOIN, null, {
            urlParams: { id: eventId }
        });
    }

    async leaveEvent(eventId) {
        return this.post(CONFIG.ENDPOINTS.EVENT_LEAVE, null, {
            urlParams: { id: eventId }
        });
    }

    async getEventCategories() {
        return this.get(CONFIG.ENDPOINTS.EVENT_CATEGORIES);
    }

    async getEventParticipants(eventId) {
        return this.get(CONFIG.ENDPOINTS.EVENT_PARTICIPANTS, {
            urlParams: { id: eventId }
        });
    }

    async createEvent(eventData) {
        return this.post(CONFIG.ENDPOINTS.EVENTS, eventData);
    }

    async awardEventParticipant(eventId, participantId, payload) {
        return this.post(CONFIG.ENDPOINTS.EVENT_REWARD_AWARD, payload, {
            urlParams: {
                eventId,
                participantId,
            },
        });
    }

    async returnEventReward(eventId, participantId, payload) {
        return this.post(CONFIG.ENDPOINTS.EVENT_REWARD_RETURN, payload, {
            urlParams: {
                eventId,
                participantId,
            },
        });
    }

    // 图库相关
    async getGalleryImages({
        page = CONFIG.PAGINATION.DEFAULT_PAGE,
        limit = 12,
        status = null,
        categoryId = null,
        tagIds = null,
        uploaderId = null,
        isFeatured = null,
        search = null,
        sortField = 'created_at',
        sortOrder = 'desc',
    } = {}) {
        const queryParams = { page, limit, sortField, sortOrder };

        if (status && status !== 'all') {
            queryParams.status = status;
        }
        if (categoryId) {
            queryParams.categoryId = categoryId;
        }
        if (tagIds && tagIds.length) {
            queryParams.tagIds = Array.isArray(tagIds) ? tagIds.join(',') : tagIds;
        }
        if (uploaderId) {
            queryParams.uploaderId = uploaderId;
        }
        if (typeof isFeatured === 'boolean') {
            queryParams.isFeatured = isFeatured;
        }
        if (search) {
            queryParams.search = search;
        }

        return this.get(CONFIG.ENDPOINTS.GALLERY_IMAGES, { queryParams });
    }

    async getGalleryImageDetail(imageId) {
        return this.get(CONFIG.ENDPOINTS.GALLERY_IMAGE_DETAIL, {
            urlParams: { id: imageId },
        });
    }

    async uploadGalleryImage(formData) {
        return this.post(CONFIG.ENDPOINTS.GALLERY_IMAGES, formData, {
            isFormData: true,
        });
    }

    async updateGalleryImage(imageId, payload) {
        return this.put(CONFIG.ENDPOINTS.GALLERY_IMAGE_DETAIL, payload, {
            urlParams: { id: imageId },
        });
    }

    async deleteGalleryImage(imageId) {
        return this.delete(CONFIG.ENDPOINTS.GALLERY_IMAGE_DETAIL, {
            urlParams: { id: imageId },
        });
    }

    async approveGalleryImage(imageId, { approved, reason = null }) {
        return this.post(CONFIG.ENDPOINTS.GALLERY_IMAGE_APPROVE, {
            approved,
            reason,
        }, {
            urlParams: { id: imageId },
        });
    }

    async setGalleryImageFeatured(imageId, featured) {
        const payload = typeof featured === 'object' ? featured : { featured: !!featured };
        return this.put(CONFIG.ENDPOINTS.GALLERY_IMAGE_FEATURED, payload, {
            urlParams: { id: imageId },
        });
    }

    async toggleGalleryImageLike(imageId) {
        return this.post(CONFIG.ENDPOINTS.GALLERY_IMAGE_LIKE, null, {
            urlParams: { id: imageId },
        });
    }

    async getGalleryImageComments(imageId) {
        return this.get(CONFIG.ENDPOINTS.GALLERY_IMAGE_COMMENTS, {
            urlParams: { id: imageId },
        });
    }

    async addGalleryImageComment(imageId, payload) {
        return this.post(CONFIG.ENDPOINTS.GALLERY_IMAGE_COMMENTS, payload, {
            urlParams: { id: imageId },
        });
    }

    async deleteGalleryImageComment(imageId, commentId) {
        return this.delete(CONFIG.ENDPOINTS.GALLERY_IMAGE_COMMENT_DETAIL, {
            urlParams: { id: imageId, commentId },
        });
    }

    async getGalleryCategories() {
        return this.get(CONFIG.ENDPOINTS.GALLERY_CATEGORIES);
    }

    async createGalleryCategory(payload) {
        return this.post(CONFIG.ENDPOINTS.GALLERY_CATEGORIES, payload);
    }

    async getGalleryTags() {
        return this.get(CONFIG.ENDPOINTS.GALLERY_TAGS);
    }

    // 论坛相关
    async getForumPosts({
        page = 1,
        limit = 10,
        topic = null,
        authorId = null,
        search = null,
        sortField = 'created_at',
        sortOrder = 'desc',
    } = {}) {
        const queryParams = { page, limit, sortField, sortOrder };
        if (topic && topic !== 'all') {
            queryParams.topic = topic;
        }
        if (authorId) {
            queryParams.authorId = authorId;
        }
        if (search) {
            queryParams.search = search;
        }
        return this.get(CONFIG.ENDPOINTS.FORUM_POSTS, { queryParams });
    }

    async getForumPostDetail(postId) {
        return this.get(CONFIG.ENDPOINTS.FORUM_POST_DETAIL, {
            urlParams: { id: postId },
        });
    }

    async getForumPostLiked(postId) {
        return this.get(CONFIG.ENDPOINTS.FORUM_POST_LIKE, {
            urlParams: { id: postId },
        });
    }

    async createForumPost(payload) {
        const isFormData = typeof FormData !== 'undefined' && payload instanceof FormData;
        return this.post(CONFIG.ENDPOINTS.FORUM_POSTS, payload, {
            isFormData,
        });
    }

    async updateForumPost(postId, payload) {
        const isFormData = typeof FormData !== 'undefined' && payload instanceof FormData;
        return this.put(CONFIG.ENDPOINTS.FORUM_POST_DETAIL, payload, {
            urlParams: { id: postId },
            isFormData,
        });
    }

    async deleteForumPost(postId) {
        return this.delete(CONFIG.ENDPOINTS.FORUM_POST_DETAIL, {
            urlParams: { id: postId },
        });
    }

    async toggleForumPostLike(postId) {
        return this.post(CONFIG.ENDPOINTS.FORUM_POST_LIKE, null, {
            urlParams: { id: postId },
        });
    }

    async awardForumPostPoints(postId, payload) {
        return this.post(CONFIG.ENDPOINTS.FORUM_POST_AWARD, payload, {
            urlParams: { id: postId },
        });
    }

    async getForumPostComments(postId) {
        return this.get(CONFIG.ENDPOINTS.FORUM_POST_COMMENTS, {
            urlParams: { id: postId },
        });
    }

    async addForumPostComment(postId, payload) {
        return this.post(CONFIG.ENDPOINTS.FORUM_POST_COMMENTS, payload, {
            urlParams: { id: postId },
        });
    }

    async deleteForumPostComment(postId, commentId) {
        return this.delete(CONFIG.ENDPOINTS.FORUM_POST_COMMENT_DETAIL, {
            urlParams: { id: postId, commentId },
        });
    }

    // backward compatibility helpers
    async registerActivity(activityId) {
        return this.joinEvent(activityId);
    }

    // 商店相关
    async getProducts({
        page = 1,
        size = 10,
        category = null,
        sort = 'newest',
        keyword = null
    } = {}) {
        const queryParams = { page, size };
        
        if (category && category !== 'all') {
            queryParams.category = category;
        }
        
        if (sort) {
            queryParams.sort = sort;
        }
        
        if (keyword) {
            queryParams.keyword = keyword;
        }
        
        return this.get(CONFIG.ENDPOINTS.STORE_PRODUCTS, { queryParams });
    }

    async getProductById(productId) {
        return this.get(CONFIG.ENDPOINTS.STORE_PRODUCT_DETAIL, {
            urlParams: { id: productId },
        });
    }

    async createProduct(formData) {
        return this.post(CONFIG.ENDPOINTS.STORE_PRODUCTS, formData, {
            isFormData: true,
        });
    }

    async updateProduct(productId, formData) {
        return this.put(CONFIG.ENDPOINTS.STORE_PRODUCT_DETAIL, formData, {
            urlParams: { id: productId },
            isFormData: true,
        });
    }

    async deleteProduct(productId) {
        return this.delete(CONFIG.ENDPOINTS.STORE_PRODUCT_DETAIL, {
            urlParams: { id: productId },
        });
    }

    async purchaseProduct(productId, quantity = 1) {
        return this.post(CONFIG.ENDPOINTS.STORE_PURCHASE, {
            product_id: productId,
            quantity
        });
    }

    async getPurchaseRecords({
        page = 1,
        size = 10,
        status = 'all'
    } = {}) {
        const queryParams = { page, size };
        
        if (status && status !== 'all') {
            queryParams.status = status;
        }
        
        return this.get(CONFIG.ENDPOINTS.STORE_PURCHASE_RECORDS, { queryParams });
    }

    async getPurchaseRecordDetail(orderId) {
        return this.get(CONFIG.ENDPOINTS.STORE_PURCHASE_RECORD_DETAIL, {
            urlParams: { orderId },
        });
    }

    async getUserProducts({
        page = 1,
        size = 10,
        category = null
    } = {}) {
        const queryParams = { page, size };
        
        if (category && category !== 'all') {
            queryParams.category = category;
        }
        
        return this.get(CONFIG.ENDPOINTS.STORE_USER_PRODUCTS, { queryParams });
    }

    async useUserProduct(userProductId) {
        return this.post(CONFIG.ENDPOINTS.STORE_USER_PRODUCT_USE, null, {
            urlParams: { id: userProductId },
        });
    }

    async getStoreStatistics({
        startDate = null,
        endDate = null
    } = {}) {
        const queryParams = {};
        
        if (startDate) {
            queryParams.start_date = startDate;
        }
        
        if (endDate) {
            queryParams.end_date = endDate;
        }
        
        return this.get(CONFIG.ENDPOINTS.STORE_STATISTICS, { queryParams });
    }
}

// 创建全局API实例
const apiService = new ApiService();

// 导出API服务
if (typeof module !== 'undefined' && typeof module.exports !== 'undefined') {
    module.exports = ApiService;
} else if (typeof window !== 'undefined') {
    window.ApiService = ApiService;
    window.apiService = apiService;
}