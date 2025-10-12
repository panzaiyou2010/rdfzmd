// 应用配置文件
const ROOT_PATH = '/rdfz-md-server';

const ensureRootPath = (base) => {
    const normalized = base.replace(/\/?$/, '');
    return normalized.endsWith(ROOT_PATH)
        ? normalized
        : `${normalized}${ROOT_PATH}`;
};

const DEFAULT_API_BASE_URL = (() => {
    if (typeof window !== 'undefined') {
        try {
            const override = localStorage.getItem('rdfzApiBaseUrl');
            if (override) {
                return ensureRootPath(override);
            }
        } catch (err) {
            console.warn('[CONFIG] 读取自定义 API 基地址失败:', err);
        }

        if (window.__RDFZ_API_BASE__) {
            return ensureRootPath(String(window.__RDFZ_API_BASE__));
        }

        if (window.location) {
            const { origin, protocol } = window.location;
            const isFileProtocol = protocol === 'file:';
            const isInvalidOrigin = !origin || origin === 'null';
            const fallbackOrigin = 'http://127.0.0.1:8000';
            const baseOrigin = (isFileProtocol || isInvalidOrigin) ? fallbackOrigin : origin;
            return ensureRootPath(baseOrigin);
        }
    }
    return ensureRootPath('http://36.111.150.146:8888');
})();

const CONFIG = {
    // API 基础地址
    API_BASE_URL: DEFAULT_API_BASE_URL,
    // 是否开启调试模式（输出详细日志）
    DEBUG: true,
    
    // 端点配置
    ENDPOINTS: {
        // 认证相关
        REGISTER: '/auth/register',
        LOGIN: '/auth/login',
        LOGOUT: '/auth/logout',
        REFRESH_TOKEN: '/auth/refresh',
        
        // 用户相关
        USERS: '/users',
        USER_ME: '/users/me',
    USER_PROFILE: '/users/me/profile',
        USER_BY_ID: '/users/:id',
        UPDATE_PASSWORD: '/users/me/password',
    USER_STATS: '/users/stats',
        
        // 活动相关
    EVENTS: '/events',
    EVENT_DETAIL: '/events/:id',
    EVENT_JOIN: '/events/:id/join',
    EVENT_LEAVE: '/events/:id/leave',
    EVENT_CATEGORIES: '/events/categories',
    EVENT_PARTICIPANTS: '/events/:id/participants',
    EVENT_REWARD_AWARD: '/events/:eventId/participants/:participantId/award',
    EVENT_REWARD_RETURN: '/events/:eventId/participants/:participantId/return',
    // legacy aliases for backward compatibility
    ACTIVITIES: '/events',
    ACTIVITY_REGISTER: '/events/:id/join',
        
        // 积分相关
        POINTS: '/api/v1/points',
        POINTS_BALANCE: '/users/me/points/balance',
        POINTS_RECORDS: '/users/me/points/records',
        POINTS_REDEEM: '/users/me/points/redeem',

        // 积分券（超级管理员）
        POINTS_VOUCHERS: '/admin/points/vouchers',
        POINTS_VOUCHERS_BATCH: '/admin/points/vouchers/batch',
        POINTS_VOUCHER_BY_ID: '/admin/points/vouchers/:id',
        POINTS_VOUCHER_ENABLE: '/admin/points/vouchers/:id/enable',
        POINTS_VOUCHER_DISABLE: '/admin/points/vouchers/:id/disable',

        // 图库相关
        GALLERY_IMAGES: '/gallery',
        GALLERY_IMAGE_DETAIL: '/gallery/:id',
        GALLERY_IMAGE_APPROVE: '/gallery/:id/approve',
        GALLERY_IMAGE_FEATURED: '/gallery/:id/featured',
        GALLERY_IMAGE_LIKE: '/gallery/:id/like',
        GALLERY_IMAGE_COMMENTS: '/gallery/:id/comments',
        GALLERY_IMAGE_COMMENT_DETAIL: '/gallery/:id/comments/:commentId',
        GALLERY_CATEGORIES: '/gallery/categories',
        GALLERY_TAGS: '/gallery/tags',

        // 论坛相关
        FORUM_POSTS: '/api/forum',
        FORUM_POST_DETAIL: '/api/forum/:id',
        FORUM_POST_LIKE: '/api/forum/:id/like',
        FORUM_POST_AWARD: '/api/forum/:id/award',
        FORUM_POST_COMMENTS: '/api/forum/:id/comments',
        FORUM_POST_COMMENT_DETAIL: '/api/forum/:id/comments/:commentId',

        // 商店相关
        STORE_PRODUCTS: '/api/v1/store/products',
        STORE_PRODUCT_DETAIL: '/api/v1/store/products/:id',
        STORE_PURCHASE: '/api/v1/store/purchase',
        STORE_PURCHASE_RECORDS: '/api/v1/store/purchase/records',
        STORE_PURCHASE_RECORD_DETAIL: '/api/v1/store/purchase/records/:orderId',
        STORE_USER_PRODUCTS: '/api/v1/store/user/products',
        STORE_USER_PRODUCT_USE: '/api/v1/store/user/products/:id/use',
        STORE_STATISTICS: '/api/v1/store/statistics'
    },
    
    // 本地存储键名
    STORAGE_KEYS: {
        ACCESS_TOKEN: 'accessToken',
        REFRESH_TOKEN: 'refreshToken',
        TOKEN_TYPE: 'tokenType',
        USER_INFO: 'userInfo'
    },
    
    // 分页配置
    PAGINATION: {
        DEFAULT_PAGE: 1,
        DEFAULT_LIMIT: 10,
        MAX_LIMIT: 100
    },
    
    // 应用信息
    APP_INFO: {
        NAME: 'RDFZ Sandbox',
        VERSION: '1.0.0',
        DESCRIPTION: '人大附中沙盒社前端应用'
    }
};

// 导出配置（兼容不同的模块系统）
if (typeof module !== 'undefined' && typeof module.exports !== 'undefined') {
    module.exports = CONFIG;
} else if (typeof window !== 'undefined') {
    window.CONFIG = CONFIG;
}