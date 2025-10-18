/**
 * 商店页面JavaScript
 * 处理商品展示、筛选、详情查看和购买功能
 */

class StorePage {
    constructor() {
        this.products = [];
        this.filteredProducts = [];
        this.currentCategory = 'all';
        this.currentPage = 1;
        this.pageSize = 8;
        this.selectedProduct = null;
        this.isLoading = false;
        
        // 初始化
        this.init();
    }
    
    /**
     * 初始化页面
     */
    async init() {
        // 检查用户登录状态
        await this.checkLoginStatus();
        
        // 加载商品数据
        await this.loadProducts();
        
        // 绑定事件
        this.bindEvents();
        
        // 渲染商品列表
        this.renderProducts();
    }
    
    /**
     * 检查用户登录状态
     */
    async checkLoginStatus() {
        try {
            const response = await api.auth.getCurrentUser();
            if (response.success) {
                const user = response.data;
                
                // 更新用户信息显示
                document.getElementById('userPointsDisplay').textContent = user.points || 0;
                
                // 如果用户有管理员权限，显示管理相关链接
            if (user.role === 'admin') {
                document.getElementById('navUsersLink').classList.remove('hidden');
                document.getElementById('mobileNavUsersLink').classList.remove('hidden');
                document.getElementById('navVouchersLink').classList.remove('hidden');
                document.getElementById('mobileNavVouchersLink').classList.remove('hidden');
            }
            
            // 所有用户都可以看到创建商品按钮
            document.getElementById('adminCreateProductBtn').classList.remove('hidden');
            }
        } catch (error) {
            console.error('检查登录状态失败:', error);
        }
    }
    
    /**
     * 加载商品数据
     */
    async loadProducts() {
        try {
            this.isLoading = true;
            
            // 获取商品数据
            const response = await api.store.getProducts({
                page: this.currentPage,
                size: this.pageSize
            });
            
            if (response.success) {
                this.products = response.data.items || [];
                this.filteredProducts = [...this.products];
            } else {
                utils.showToast('加载商品失败: ' + response.message, 'error');
            }
        } catch (error) {
            console.error('加载商品失败:', error);
            utils.showToast('加载商品失败，请稍后再试', 'error');
        } finally {
            this.isLoading = false;
        }
    }
    
    /**
     * 绑定事件
     */
    bindEvents() {
        // 分类筛选按钮
        document.querySelectorAll('.category-filter').forEach(button => {
            button.addEventListener('click', (e) => {
                const category = e.target.dataset.category;
                this.filterByCategory(category);
                
                // 更新按钮样式
                document.querySelectorAll('.category-filter').forEach(btn => {
                    btn.classList.remove('active', 'bg-primary', 'text-white');
                    btn.classList.add('bg-white', 'hover:bg-gray-100', 'text-dark');
                });
                
                e.target.classList.add('active', 'bg-primary', 'text-white');
                e.target.classList.remove('bg-white', 'hover:bg-gray-100', 'text-dark');
            });
        });
        
        // 加载更多按钮
        document.getElementById('loadMoreProducts').addEventListener('click', () => {
            this.loadMoreProducts();
        });
        
        // 关闭商品详情模态框
        document.getElementById('closeProductModal').addEventListener('click', () => {
            this.closeProductModal();
        });
        
        // 点击模态框背景关闭
        document.getElementById('productModal').addEventListener('click', (e) => {
            if (e.target.id === 'productModal') {
                this.closeProductModal();
            }
        });
        
        // 购买商品按钮
        document.getElementById('purchaseProduct').addEventListener('click', () => {
            this.showPurchaseConfirm();
        });
        
        // 取消购买按钮
        document.getElementById('cancelPurchase').addEventListener('click', () => {
            this.closePurchaseConfirm();
        });
        
        // 确认购买按钮
        document.getElementById('confirmPurchase').addEventListener('click', () => {
            this.purchaseProduct();
        });
        
        // 点击购买确认模态框背景关闭
        document.getElementById('purchaseConfirmModal').addEventListener('click', (e) => {
            if (e.target.id === 'purchaseConfirmModal') {
                this.closePurchaseConfirm();
            }
        });
        
        // 创建商品按钮
        document.getElementById('adminCreateProductBtn').addEventListener('click', () => {
            this.showCreateProductModal();
        });
        
        // 关闭创建商品模态框
        document.getElementById('closeCreateProductModal').addEventListener('click', () => {
            this.closeCreateProductModal();
        });
        
        // 点击创建商品模态框背景关闭
        document.getElementById('createProductModal').addEventListener('click', (e) => {
            if (e.target.id === 'createProductModal') {
                this.closeCreateProductModal();
            }
        });
        
        // 取消创建商品
        document.getElementById('cancelCreateProduct').addEventListener('click', () => {
            this.closeCreateProductModal();
        });
        
        // 提交创建商品表单
        document.getElementById('createProductForm').addEventListener('submit', (e) => {
            e.preventDefault();
            this.createProduct();
        });
    }
    
    /**
     * 根据分类筛选商品
     * @param {string} category - 商品分类
     */
    filterByCategory(category) {
        this.currentCategory = category;
        this.currentPage = 1;
        
        if (category === 'all') {
            this.filteredProducts = [...this.products];
        } else {
            this.filteredProducts = this.products.filter(product => product.category === category);
        }
        
        this.renderProducts();
    }
    
    /**
     * 渲染商品列表
     */
    renderProducts() {
        const container = document.getElementById('productsContainer');
        container.innerHTML = '';
        
        if (this.filteredProducts.length === 0) {
            container.innerHTML = `
                <div class="col-span-full text-center py-12">
                    <i class="fa fa-shopping-cart text-4xl text-gray-300 mb-4"></i>
                    <p class="text-gray-500">暂无相关商品</p>
                </div>
            `;
            return;
        }
        
        this.filteredProducts.forEach(product => {
            const productCard = this.createProductCard(product);
            container.appendChild(productCard);
        });
    }
    
    /**
     * 创建商品卡片
     * @param {Object} product - 商品对象
     * @returns {HTMLElement} 商品卡片元素
     */
    createProductCard(product) {
        const card = document.createElement('div');
        card.className = 'bg-white rounded-xl shadow-card hover:shadow-card-hover transition-shadow duration-300 overflow-hidden';
        
        // 确定库存状态
        let stockStatus = '';
        let stockClass = '';
        
        if (product.stock === 0) {
            stockStatus = '<span class="absolute top-2 right-2 bg-red-500 text-white px-2 py-1 rounded text-sm">已售罄</span>';
            stockClass = 'opacity-60';
        } else if (product.stock < 10) {
            stockStatus = `<span class="absolute top-2 right-2 bg-orange-500 text-white px-2 py-1 rounded text-sm">仅剩 ${product.stock} 件</span>`;
        }
        
        // 商品分类显示名称
        const categoryNames = {
            'avatar': '头像框',
            'decoration': '装饰品',
            'privilege': '特权',
            'material': '游戏材料'
        };
        
        // 安全转义用户输入
        const safeName = Utils.escapeHtml(product.name);
        const safeDescription = Utils.escapeHtml(product.description || '暂无描述');
        const safeImage = Utils.escapeHtml(product.image || 'https://picsum.photos/seed/' + product.id + '/300/200.jpg');
        const safeCategory = Utils.escapeHtml(categoryNames[product.category] || product.category);
        
        card.innerHTML = `
            <div class="relative ${stockClass}">
                <img src="${safeImage}" 
                     alt="${safeName}" 
                     class="w-full h-48 object-cover">
                ${stockStatus}
            </div>
            <div class="p-5">
                <div class="flex justify-between items-start mb-2">
                    <h3 class="text-lg font-semibold text-dark">${safeName}</h3>
                    <span class="text-sm bg-gray-100 text-gray-600 px-2 py-1 rounded">${safeCategory}</span>
                </div>
                <p class="text-gray-600 text-sm mb-4 line-clamp-2">${safeDescription}</p>
                <div class="flex justify-between items-center">
                    <div class="flex items-center">
                        <i class="fa fa-coins text-primary mr-1"></i>
                        <span class="text-lg font-bold text-primary">${product.price}</span>
                    </div>
                    <button class="view-product-btn bg-primary hover:bg-green-600 text-white px-3 py-1 rounded-lg transition duration-300" 
                            data-id="${product.id}">
                        查看详情
                    </button>
                </div>
            </div>
        `;
        
        // 绑定查看详情按钮事件
        card.querySelector('.view-product-btn').addEventListener('click', () => {
            this.showProductDetail(product.id);
        });
        
        return card;
    }
    
    /**
     * 显示商品详情
     * @param {string|number} productId - 商品ID
     */
    async showProductDetail(productId) {
        try {
            // 获取商品详情
            const response = await api.store.getProductById(productId);
            
            if (response.success) {
                this.selectedProduct = response.data;
                
                // 安全转义用户输入
                const safeName = Utils.escapeHtml(this.selectedProduct.name);
                const safeDescription = Utils.escapeHtml(this.selectedProduct.description || '暂无描述');
                const safeImage = Utils.escapeHtml(this.selectedProduct.image || 'https://picsum.photos/seed/' + this.selectedProduct.id + '/400/300.jpg');
                
                // 填充模态框内容
                document.getElementById('modalProductName').textContent = safeName;
                document.getElementById('modalProductImage').src = safeImage;
                document.getElementById('modalProductImage').alt = safeName;

                const priceElement = document.getElementById('modalProductPrice');
                priceElement.innerHTML = '';
                const priceIcon = document.createElement('i');
                priceIcon.className = 'fa fa-coins text-primary mr-1';
                priceIcon.setAttribute('aria-hidden', 'true');
                priceElement.appendChild(priceIcon);
                priceElement.appendChild(document.createTextNode(` ${this.selectedProduct.price}`));
                
                // 商品分类显示名称
                const categoryNames = {
                    'avatar': '头像框',
                    'decoration': '装饰品',
                    'privilege': '特权',
                    'material': '游戏材料'
                };
                const safeCategory = Utils.escapeHtml(categoryNames[this.selectedProduct.category] || this.selectedProduct.category);
                document.getElementById('modalProductCategory').textContent = safeCategory;
                
                // 库存状态
                let stockText = '';
                if (this.selectedProduct.stock === 0) {
                    stockText = '<span class="text-red-500">已售罄</span>';
                } else if (this.selectedProduct.stock < 10) {
                    stockText = `<span class="text-orange-500">仅剩 ${this.selectedProduct.stock} 件</span>`;
                } else {
                    stockText = `<span class="text-green-500">充足 (${this.selectedProduct.stock} 件)</span>`;
                }
                document.getElementById('modalProductStock').innerHTML = stockText;
                
                document.getElementById('modalProductDescription').textContent = safeDescription;
                
                // 更新购买按钮状态
                const purchaseBtn = document.getElementById('purchaseProduct');
                if (this.selectedProduct.stock === 0) {
                    purchaseBtn.disabled = true;
                    purchaseBtn.textContent = '已售罄';
                    purchaseBtn.classList.add('opacity-50', 'cursor-not-allowed');
                } else {
                    purchaseBtn.disabled = false;
                    purchaseBtn.textContent = '立即购买';
                    purchaseBtn.classList.remove('opacity-50', 'cursor-not-allowed');
                }
                
                // 显示模态框
                document.getElementById('productModal').classList.remove('hidden');
            } else {
                utils.showToast('获取商品详情失败: ' + response.message, 'error');
            }
        } catch (error) {
            console.error('获取商品详情失败:', error);
            utils.showToast('获取商品详情失败，请稍后再试', 'error');
        }
    }
    
    /**
     * 关闭商品详情模态框
     */
    closeProductModal() {
        document.getElementById('productModal').classList.add('hidden');
        this.selectedProduct = null;
    }
    
    /**
     * 显示购买确认模态框
     */
    showPurchaseConfirm() {
        if (!this.selectedProduct) return;
        
        const safeName = Utils.escapeHtml(this.selectedProduct.name);
        
        document.getElementById('confirmProductName').textContent = safeName;
        document.getElementById('confirmPrice').textContent = this.selectedProduct.price;
        document.getElementById('purchaseConfirmModal').classList.remove('hidden');
    }
    
    /**
     * 关闭购买确认模态框
     */
    closePurchaseConfirm() {
        document.getElementById('purchaseConfirmModal').classList.add('hidden');
    }
    
    /**
     * 购买商品
     */
    async purchaseProduct() {
        if (!this.selectedProduct) return;
        
        try {
            // 调用购买API
            const response = await api.store.purchaseProduct(this.selectedProduct.id);
            
            if (response.success) {
                // 关闭模态框
                this.closeProductModal();
                this.closePurchaseConfirm();
                
                // 显示成功提示
                this.showPurchaseSuccessToast();
                
                // 更新用户积分
                const userResponse = await api.auth.getCurrentUser();
                if (userResponse.success) {
                    const user = userResponse.data;
                    document.getElementById('userPointsDisplay').textContent = user.points || 0;
                }
                
                // 重新加载商品数据（更新库存）
                await this.loadProducts();
                this.renderProducts();
            } else {
                utils.showToast('购买失败: ' + response.message, 'error');
            }
        } catch (error) {
            console.error('购买商品失败:', error);
            utils.showToast('购买商品失败，请稍后再试', 'error');
        }
    }
    
    /**
     * 显示创建商品模态框
     */
    showCreateProductModal() {
        const modal = document.getElementById('createProductModal');
        const form = document.getElementById('createProductForm');
        const regularUserNotice = document.getElementById('regularUserNotice');
        
        // 重置表单
        form.reset();
        
        // 根据用户角色显示或隐藏提示
        const userRole = localStorage.getItem('userRole');
        if (userRole !== 'admin' && userRole !== 'super_admin') {
            regularUserNotice.classList.remove('hidden');
            // 限制普通用户只能选择游戏材料分类
            const categorySelect = document.getElementById('productCategory');
            categorySelect.value = 'material';
            categorySelect.disabled = true;
        } else {
            regularUserNotice.classList.add('hidden');
            const categorySelect = document.getElementById('productCategory');
            categorySelect.disabled = false;
        }
        
        modal.classList.remove('hidden');
    }
    
    /**
     * 关闭创建商品模态框
     */
    closeCreateProductModal() {
        document.getElementById('createProductModal').classList.add('hidden');
    }
    
    /**
 * 创建商品
 */
async createProduct() {
    try {
        // 获取表单数据
        const formData = new FormData(document.getElementById('createProductForm'));
        
        // 获取用户角色
        const userRole = localStorage.getItem('userRole');
        
        // 添加商品状态字段，非管理员创建的商品默认为待审核状态
        if (userRole !== 'admin' && userRole !== 'super_admin') {
            formData.append('status', 'pending');
        } else {
            formData.append('status', 'approved');
        }
        
        // 调用创建商品API
        const response = await api.store.createProduct(formData);
        
        if (response.success) {
            // 关闭模态框
            this.closeCreateProductModal();
            
            // 显示成功提示
            if (userRole !== 'admin' && userRole !== 'super_admin') {
                utils.showToast('商品创建成功，请等待管理员审核！', 'success');
            } else {
                utils.showToast('商品创建成功！', 'success');
            }
            
            // 重新加载商品数据
            await this.loadProducts();
            this.renderProducts();
        } else {
            utils.showToast('创建商品失败: ' + response.message, 'error');
        }
    } catch (error) {
        console.error('创建商品失败:', error);
        utils.showToast('创建商品失败，请稍后再试', 'error');
    }
}
    
    /**
     * 显示购买成功提示
     */
    showPurchaseSuccessToast() {
        const toast = document.getElementById('purchaseSuccessToast');
        toast.classList.remove('translate-y-20');
        
        // 3秒后自动隐藏
        setTimeout(() => {
            toast.classList.add('translate-y-20');
        }, 3000);
    }
    
    /**
     * 加载更多商品
     */
    async loadMoreProducts() {
        if (this.isLoading) return;
        
        this.currentPage++;
        
        try {
            this.isLoading = true;
            
            // 获取更多商品数据
            const response = await api.store.getProducts({
                page: this.currentPage,
                size: this.pageSize,
                category: this.currentCategory === 'all' ? undefined : this.currentCategory
            });
            
            if (response.success) {
                const newProducts = response.data.items || [];
                
                if (newProducts.length > 0) {
                    // 添加新商品到列表
                    this.products = [...this.products, ...newProducts];
                    
                    // 重新筛选
                    if (this.currentCategory === 'all') {
                        this.filteredProducts = [...this.products];
                    } else {
                        this.filteredProducts = this.products.filter(product => product.category === this.currentCategory);
                    }
                    
                    // 渲染新商品
                    const container = document.getElementById('productsContainer');
                    newProducts.forEach(product => {
                        const productCard = this.createProductCard(product);
                        container.appendChild(productCard);
                    });
                } else {
                    // 没有更多商品了
                    document.getElementById('loadMoreProducts').disabled = true;
                    document.getElementById('loadMoreProducts').textContent = '没有更多商品了';
                    document.getElementById('loadMoreProducts').classList.add('opacity-50', 'cursor-not-allowed');
                }
            } else {
                utils.showToast('加载更多商品失败: ' + response.message, 'error');
            }
        } catch (error) {
            console.error('加载更多商品失败:', error);
            utils.showToast('加载更多商品失败，请稍后再试', 'error');
        } finally {
            this.isLoading = false;
        }
    }
}

// 当DOM加载完成后初始化商店页面
document.addEventListener('DOMContentLoaded', () => {
    new StorePage();
});