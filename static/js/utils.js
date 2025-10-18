// 工具函数库
class Utils {
    // HTML 字符转义，防止 XSS
    static escapeHtml(input) {
        if (input == null) {
            return '';
        }
        return String(input)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    // 格式化日期
    static formatDate(dateString, format = 'YYYY-MM-DD HH:mm:ss') {
        if (!dateString) return '未知';
        
        const date = new Date(dateString);
        if (isNaN(date.getTime())) return '无效日期';
        
        const year = date.getFullYear();
        const month = String(date.getMonth() + 1).padStart(2, '0');
        const day = String(date.getDate()).padStart(2, '0');
        const hours = String(date.getHours()).padStart(2, '0');
        const minutes = String(date.getMinutes()).padStart(2, '0');
        const seconds = String(date.getSeconds()).padStart(2, '0');
        
        return format
            .replace('YYYY', year)
            .replace('MM', month)
            .replace('DD', day)
            .replace('HH', hours)
            .replace('mm', minutes)
            .replace('ss', seconds);
    }

    // 相对时间格式化
    static formatRelativeTime(dateString) {
        if (!dateString) return '未知';
        
        const date = new Date(dateString);
        const now = new Date();
        const diff = now - date;
        
        const seconds = Math.floor(diff / 1000);
        const minutes = Math.floor(seconds / 60);
        const hours = Math.floor(minutes / 60);
        const days = Math.floor(hours / 24);
        
        if (days > 30) {
            return this.formatDate(dateString, 'YYYY-MM-DD');
        } else if (days > 0) {
            return `${days}天前`;
        } else if (hours > 0) {
            return `${hours}小时前`;
        } else if (minutes > 0) {
            return `${minutes}分钟前`;
        } else {
            return '刚刚';
        }
    }

    // 防抖函数
    static debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    }

    // 节流函数
    static throttle(func, limit) {
        let inThrottle;
        return function() {
            const args = arguments;
            const context = this;
            if (!inThrottle) {
                func.apply(context, args);
                inThrottle = true;
                setTimeout(() => inThrottle = false, limit);
            }
        };
    }

    // 验证邮箱格式
    static validateEmail(email) {
        const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        return emailRegex.test(email);
    }

    // 验证密码强度
    static validatePassword(password) {
        // 至少6位，包含字母和数字
        const passwordRegex = /^(?=.*[A-Za-z])(?=.*\d)[A-Za-z\d@$!%*#?&]{6,}$/;
        return {
            isValid: passwordRegex.test(password),
            message: password.length < 6 ? '密码至少需要6位' :
                    !passwordRegex.test(password) ? '密码需要包含字母和数字' : ''
        };
    }

    // 复制到剪贴板
    static async copyToClipboard(text) {
        try {
            await navigator.clipboard.writeText(text);
            return true;
        } catch (err) {
            // 降级方案
            const textArea = document.createElement('textarea');
            textArea.value = text;
            textArea.style.position = 'fixed';
            textArea.style.left = '-999999px';
            textArea.style.top = '-999999px';
            document.body.appendChild(textArea);
            textArea.focus();
            textArea.select();
            
            try {
                document.execCommand('copy');
                return true;
            } catch (err) {
                return false;
            } finally {
                document.body.removeChild(textArea);
            }
        }
    }

    // 生成随机ID
    static generateId(length = 8) {
        const chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
        let result = '';
        for (let i = 0; i < length; i++) {
            result += chars.charAt(Math.floor(Math.random() * chars.length));
        }
        return result;
    }

    // 存储工具
    static storage = {
        get(key, defaultValue = null) {
            try {
                const item = localStorage.getItem(key);
                return item ? JSON.parse(item) : defaultValue;
            } catch (error) {
                console.error('Error getting item from localStorage:', error);
                return defaultValue;
            }
        },

        set(key, value) {
            try {
                localStorage.setItem(key, JSON.stringify(value));
                return true;
            } catch (error) {
                console.error('Error setting item to localStorage:', error);
                return false;
            }
        },

        remove(key) {
            try {
                localStorage.removeItem(key);
                return true;
            } catch (error) {
                console.error('Error removing item from localStorage:', error);
                return false;
            }
        },

        clear() {
            try {
                localStorage.clear();
                return true;
            } catch (error) {
                console.error('Error clearing localStorage:', error);
                return false;
            }
        }
    };

    // URL 工具
    static url = {
        getParam(name, url = window.location.href) {
            const urlObj = new URL(url);
            return urlObj.searchParams.get(name);
        },

        setParam(name, value, url = window.location.href) {
            const urlObj = new URL(url);
            urlObj.searchParams.set(name, value);
            return urlObj.toString();
        },

        removeParam(name, url = window.location.href) {
            const urlObj = new URL(url);
            urlObj.searchParams.delete(name);
            return urlObj.toString();
        }
    };

    // DOM 工具
    static dom = {
        createElement(tag, attributes = {}, children = []) {
            const element = document.createElement(tag);
            
            // 设置属性
            Object.keys(attributes).forEach(key => {
                if (key === 'className') {
                    element.className = attributes[key];
                } else if (key === 'innerHTML') {
                    element.innerHTML = attributes[key];
                } else {
                    element.setAttribute(key, attributes[key]);
                }
            });
            
            // 添加子元素
            children.forEach(child => {
                if (typeof child === 'string') {
                    element.appendChild(document.createTextNode(child));
                } else {
                    element.appendChild(child);
                }
            });
            
            return element;
        },

        addClass(element, className) {
            if (element && className) {
                element.classList.add(className);
            }
        },

        removeClass(element, className) {
            if (element && className) {
                element.classList.remove(className);
            }
        },

        toggleClass(element, className) {
            if (element && className) {
                element.classList.toggle(className);
            }
        },

        hasClass(element, className) {
            return element && className && element.classList.contains(className);
        }
    };

    // 动画工具
    static animation = {
        fadeIn(element, duration = 300) {
            element.style.opacity = '0';
            element.style.display = 'block';
            
            const start = performance.now();
            
            function animate(currentTime) {
                const elapsed = currentTime - start;
                const progress = Math.min(elapsed / duration, 1);
                
                element.style.opacity = progress;
                
                if (progress < 1) {
                    requestAnimationFrame(animate);
                }
            }
            
            requestAnimationFrame(animate);
        },

        fadeOut(element, duration = 300) {
            const start = performance.now();
            const startOpacity = parseFloat(element.style.opacity) || 1;
            
            function animate(currentTime) {
                const elapsed = currentTime - start;
                const progress = Math.min(elapsed / duration, 1);
                
                element.style.opacity = startOpacity * (1 - progress);
                
                if (progress < 1) {
                    requestAnimationFrame(animate);
                } else {
                    element.style.display = 'none';
                }
            }
            
            requestAnimationFrame(animate);
        }
    };

    // 错误处理
    static handleError(error, context = '') {
        console.error(`Error in ${context}:`, error);
        
        let message = '发生了未知错误';
        
        if (error.message) {
            message = error.message;
        } else if (typeof error === 'string') {
            message = error;
        }
        
        // 显示用户友好的错误消息
        this.showMessage(message, 'error');
    }

    // 显示消息
    static showMessage(message, type = 'info', duration = 3000) {
        // 创建消息元素
        const messageEl = document.createElement('div');
        messageEl.className = `message message-${type}`;
        messageEl.textContent = message;
        
        // 添加样式
        Object.assign(messageEl.style, {
            position: 'fixed',
            top: '20px',
            right: '20px',
            padding: '12px 20px',
            backgroundColor: type === 'error' ? '#f56565' : type === 'success' ? '#48bb78' : '#4299e1',
            color: 'white',
            borderRadius: '6px',
            boxShadow: '0 4px 6px rgba(0, 0, 0, 0.1)',
            zIndex: '10000',
            transition: 'all 0.3s ease',
            transform: 'translateX(100%)',
            maxWidth: '300px',
            wordWrap: 'break-word'
        });
        
        document.body.appendChild(messageEl);
        
        // 动画显示
        setTimeout(() => {
            messageEl.style.transform = 'translateX(0)';
        }, 10);
        
        // 自动隐藏
        setTimeout(() => {
            messageEl.style.transform = 'translateX(100%)';
            setTimeout(() => {
                if (messageEl.parentNode) {
                    messageEl.parentNode.removeChild(messageEl);
                }
            }, 300);
        }, duration);
    }

    // 加载状态管理
    static loading = {
        show(element, text = '加载中...') {
            if (!element) return;
            
            element.disabled = true;
            element.dataset.originalText = element.textContent;
            element.textContent = text;
            element.classList.add('loading');
        },

        hide(element) {
            if (!element) return;
            
            element.disabled = false;
            element.textContent = element.dataset.originalText;
            element.classList.remove('loading');
            delete element.dataset.originalText;
        }
    };

    // 数值格式化
    static formatNumber(value, {
        minimumFractionDigits = 0,
        maximumFractionDigits = 2,
    } = {}) {
        const num = this.coerceNumber(value, 0);

        try {
            return new Intl.NumberFormat('zh-CN', {
                minimumFractionDigits,
                maximumFractionDigits,
            }).format(num);
        } catch (error) {
            const digits = Math.min(Math.max(maximumFractionDigits, 0), 4);
            return num.toFixed(digits);
        }
    }

    static formatPoints(value, { withUnit = true } = {}) {
        const normalized = this.coerceNumber(value, 0);
        const formatted = this.formatNumber(normalized, {
            minimumFractionDigits: 0,
            maximumFractionDigits: 2,
        });
        return withUnit ? `${formatted} 积分` : formatted;
    }

    static formatRatio(ratio) {
        const normalized = this.normalizeRatio(ratio);
        const percentage = normalized * 100;
        const hasFraction = Math.abs(percentage % 1) > 1e-6;
        return `${percentage.toFixed(hasFraction ? 1 : 0)}%`;
    }

    static clamp(value, min, max) {
        if (typeof value !== 'number' || Number.isNaN(value)) {
            return min;
        }
        if (typeof min === 'number') {
            value = Math.max(value, min);
        }
        if (typeof max === 'number') {
            value = Math.min(value, max);
        }
        return value;
    }

    static parseInteger(value, defaultValue = null) {
        if (!this.hasValue(value) || value === '') {
            return defaultValue;
        }
        const parsed = Number.parseInt(String(value).trim(), 10);
        return Number.isNaN(parsed) ? defaultValue : parsed;
    }

    static parseFloat(value, defaultValue = null) {
        if (!this.hasValue(value) || value === '') {
            return defaultValue;
        }
        const parsed = Number.parseFloat(String(value).trim());
        return Number.isNaN(parsed) ? defaultValue : parsed;
    }

    static hasValue(value) {
        return value !== null && value !== undefined;
    }

    static coerceNumber(value, defaultValue = 0) {
        if (typeof value === 'number') {
            return Number.isFinite(value) ? value : defaultValue;
        }

        if (typeof value === 'string') {
            const normalized = value.replace(/,/g, '').trim();
            if (!normalized) {
                return defaultValue;
            }
            const parsed = Number(normalized);
            return Number.isFinite(parsed) ? parsed : defaultValue;
        }

        if (typeof value === 'boolean') {
            return value ? 1 : 0;
        }

        if (value instanceof Date) {
            const timestamp = value.getTime();
            return Number.isFinite(timestamp) ? timestamp : defaultValue;
        }

        return defaultValue;
    }

    static toPositiveInteger(value, defaultValue = 0) {
        const num = Math.floor(this.coerceNumber(value, defaultValue));
        return Number.isFinite(num) && num >= 0 ? num : defaultValue;
    }

    static normalizeRatio(value, { min = 0, max = 1 } = {}) {
        let ratio = this.coerceNumber(value, min);
        if (!Number.isFinite(ratio)) {
            ratio = min;
        }
        return this.clamp(ratio, min, max);
    }

    static formatPointsCompact(value, { decimals = 1, withUnit = true } = {}) {
        const num = this.coerceNumber(value, 0);
        const abs = Math.abs(num);

        if (abs >= 10000) {
            const formatted = (num / 10000).toFixed(decimals);
            return withUnit ? `${formatted} 万积分` : `${formatted} 万`;
        }

        if (abs >= 1000) {
            const formatted = (num / 1000).toFixed(decimals);
            return withUnit ? `${formatted} 千积分` : `${formatted} 千`;
        }

        return this.formatPoints(num, { withUnit });
    }

    // 获取用户头像 URL（统一的头像获取逻辑）
    static getUserAvatar(user) {
        if (!user) {
            return 'https://ui-avatars.com/api/?name=Guest&background=16A34A&color=fff';
        }

        // 如果用户有自定义头像，直接返回
        if (user.avatar) {
            return user.avatar;
        }

        // 否则使用 ui-avatars.com API 生成默认头像
        const displayName = user.nickname || user.username || 'User';
        return `https://ui-avatars.com/api/?name=${encodeURIComponent(displayName)}&background=16A34A&color=fff`;
    }
}

// 导出工具类
if (typeof module !== 'undefined' && typeof module.exports !== 'undefined') {
    module.exports = Utils;
} else if (typeof window !== 'undefined') {
    window.Utils = Utils;
}