(function () {
    class PointsVouchersAdminPage {
        constructor() {
            if (document.body?.dataset?.page !== 'vouchers') {
                return;
            }

            this.limit = 20;
            this.state = {
                page: 1,
                status: 'all',
                search: '',
                batchId: ''
            };
            this.voucherCache = new Map();
            this.isLoading = false;
            this.isInitialized = false;
            this.debouncedSearch = Utils.debounce(this.handleSearch.bind(this), 400);
            this.debouncedBatchFilter = Utils.debounce(this.handleBatchFilter.bind(this), 400);

            document.addEventListener('DOMContentLoaded', () => this.init());
        }

        async init() {
            if (this.isInitialized) return;
            this.isInitialized = true;

            await this.waitForAppReady();
            this.cacheElements();

            const user = window.app?.getCurrentUser?.();
            if (!user) {
                Utils.showMessage('请先登录后再访问积分券管理页面', 'error');
                setTimeout(() => {
                    window.location.href = 'login.html';
                }, 1200);
                return;
            }

            const role = String(user.role || '').toLowerCase();
            if (role !== 'super_admin') {
                Utils.showMessage('只有超级管理员可以访问积分券管理页面', 'error');
                setTimeout(() => {
                    window.location.href = 'index.html';
                }, 1500);
                return;
            }

            this.bindEvents();
            await this.loadVouchers();
        }

        async waitForAppReady(timeout = 6000) {
            const start = Date.now();
            while (Date.now() - start < timeout) {
                if (window.app && typeof window.app.getCurrentUser === 'function') {
                    return;
                }
                await new Promise(res => setTimeout(res, 50));
            }
        }

        cacheElements() {
            this.elements = {
                tableBody: document.getElementById('voucherTableBody'),
                statusFilter: document.getElementById('voucherStatusFilter'),
                searchInput: document.getElementById('voucherSearchInput'),
                batchInput: document.getElementById('voucherBatchFilterInput'),
                refreshButton: document.getElementById('voucherRefreshButton'),
                prevPage: document.getElementById('voucherPrevPage'),
                nextPage: document.getElementById('voucherNextPage'),
                currentPage: document.getElementById('voucherCurrentPage'),
                startIndex: document.getElementById('voucherStartIndex'),
                endIndex: document.getElementById('voucherEndIndex'),
                totalCount: document.getElementById('voucherTotalCount'),
                createForm: document.getElementById('createVoucherForm'),
                batchForm: document.getElementById('batchVoucherForm'),
                createSubmit: document.querySelector('#createVoucherForm button[type="submit"]'),
                batchSubmit: document.querySelector('#batchVoucherForm button[type="submit"]'),
                statTotal: document.getElementById('statTotalVouchers'),
                statActive: document.getElementById('statActiveVouchers'),
                statRedeemed: document.getElementById('statRedeemedVouchers'),
                qrModal: document.getElementById('qrPreviewModal'),
                qrClose: document.getElementById('qrPreviewClose'),
                qrImage: document.getElementById('qrPreviewImage'),
                qrCode: document.getElementById('qrPreviewCode'),
                qrValue: document.getElementById('qrPreviewValue'),
                qrExpiry: document.getElementById('qrPreviewExpiry'),
                qrDownload: document.getElementById('qrDownloadButton')
            };
        }

        bindEvents() {
            this.elements.statusFilter?.addEventListener('change', (event) => {
                this.state.status = event.target.value;
                this.state.page = 1;
                this.loadVouchers();
            });

            this.elements.searchInput?.addEventListener('input', (event) => {
                this.debouncedSearch(event.target.value);
            });

            this.elements.batchInput?.addEventListener('input', (event) => {
                this.debouncedBatchFilter(event.target.value);
            });

            this.elements.refreshButton?.addEventListener('click', () => {
                this.loadVouchers();
            });

            this.elements.prevPage?.addEventListener('click', () => {
                if (this.state.page > 1) {
                    this.state.page -= 1;
                    this.loadVouchers();
                }
            });

            this.elements.nextPage?.addEventListener('click', () => {
                this.state.page += 1;
                this.loadVouchers();
            });

            this.elements.createForm?.addEventListener('submit', (event) => {
                event.preventDefault();
                this.handleCreateVoucher();
            });

            this.elements.batchForm?.addEventListener('submit', (event) => {
                event.preventDefault();
                this.handleBatchCreate();
            });

            this.elements.tableBody?.addEventListener('click', (event) => {
                const target = event.target.closest('[data-action]');
                if (!target) {
                    return;
                }
                const action = target.dataset.action;
                const id = target.dataset.id;
                if (!id) {
                    return;
                }

                switch (action) {
                    case 'copy-code':
                        this.copyVoucherCode(id);
                        break;
                    case 'view-qr':
                        this.openQrModal(id);
                        break;
                    case 'enable':
                        this.toggleVoucherStatus(id, 'enable');
                        break;
                    case 'disable':
                        this.toggleVoucherStatus(id, 'disable');
                        break;
                    case 'delete':
                        this.deleteVoucher(id);
                        break;
                    default:
                        break;
                }
            });

            this.elements.qrClose?.addEventListener('click', () => this.closeQrModal());
            this.elements.qrModal?.addEventListener('click', (event) => {
                if (event.target === this.elements.qrModal) {
                    this.closeQrModal();
                }
            });
            document.addEventListener('keydown', (event) => {
                if (event.key === 'Escape') {
                    this.closeQrModal();
                }
            });
            this.elements.qrDownload?.addEventListener('click', () => this.downloadQrImage());
        }

        handleSearch(value) {
            this.state.search = value.trim();
            this.state.page = 1;
            this.loadVouchers();
        }

        handleBatchFilter(value) {
            this.state.batchId = value.trim();
            this.state.page = 1;
            this.loadVouchers();
        }

        setTableLoading(isLoading) {
            this.isLoading = isLoading;
            if (!this.elements.tableBody) return;

            if (isLoading) {
                this.elements.tableBody.innerHTML = `
                    <tr>
                        <td colspan="6" class="px-6 py-12 text-center text-gray-500">
                            <i class="fa fa-spinner fa-spin text-3xl text-gray-300 mb-4"></i>
                            <p>正在加载积分券数据...</p>
                        </td>
                    </tr>
                `;
            }
        }

        async loadVouchers() {
            if (this.isLoading) {
                return;
            }
            this.setTableLoading(true);

            const query = {
                page: this.state.page,
                limit: this.limit,
            };

            if (this.state.status && this.state.status !== 'all') {
                query.status = this.state.status;
            }
            if (this.state.search) {
                query.search = this.state.search;
            }
            if (this.state.batchId) {
                query.batchId = this.state.batchId;
            }

            try {
                const response = await apiService.getPointsVouchers(query);
                if (response.code !== 0) {
                    throw new Error(response.message || '加载积分券失败');
                }
                const data = response.data || {};
                this.renderVoucherTable(data.items || []);
                this.updatePagination(data.pagination || {});
                await this.refreshStats(data.pagination?.total ?? null);
            } catch (error) {
                Utils.handleError(error, 'load vouchers');
                this.elements.tableBody.innerHTML = `
                    <tr>
                        <td colspan="6" class="px-6 py-12 text-center text-red-500">
                            <i class="fa fa-exclamation-triangle text-3xl mb-4"></i>
                            <p>加载失败：${error.message || '未知错误'}</p>
                        </td>
                    </tr>
                `;
            } finally {
                this.isLoading = false;
            }
        }

        renderVoucherTable(items) {
            if (!this.elements.tableBody) return;
            this.voucherCache.clear();

            if (!items.length) {
                this.elements.tableBody.innerHTML = `
                    <tr>
                        <td colspan="6" class="px-6 py-12 text-center text-gray-500">
                            <i class="fa fa-inbox text-3xl text-gray-300 mb-4"></i>
                            <p>没有找到符合条件的积分券。</p>
                        </td>
                    </tr>
                `;
                return;
            }

            const rows = items.map((voucher) => {
                this.voucherCache.set(voucher.id, voucher);
                const statusInfo = this.getStatusInfo(voucher.status);
                const redeemedInfo = voucher.redeemedBy ?
                    `<span class="text-xs text-gray-500">用户：${voucher.redeemedBy.slice(0, 8)}...<br>${voucher.redeemedAt ? Utils.formatDate(voucher.redeemedAt) : ''}</span>` :
                    '<span class="text-xs text-gray-400">未兑换</span>';
                const expiresText = voucher.expiresAt ? Utils.formatDate(voucher.expiresAt) : '永久有效';

                const canToggle = voucher.status !== 'redeemed';
                const toggleButton = canToggle ? `
                    <button data-action="${voucher.status === 'active' ? 'disable' : 'enable'}" data-id="${voucher.id}"
                        class="px-3 py-1 text-xs rounded-lg border ${voucher.status === 'active' ? 'border-amber-400 text-amber-500 hover:bg-amber-50' : 'border-green-500 text-green-600 hover:bg-green-50'}">
                        ${voucher.status === 'active' ? '<i class="fa fa-pause mr-1"></i>禁用' : '<i class="fa fa-play mr-1"></i>启用'}
                    </button>
                ` : '';

                const deleteButton = voucher.status === 'redeemed' ? '' : `
                    <button data-action="delete" data-id="${voucher.id}"
                        class="px-3 py-1 text-xs rounded-lg border border-red-400 text-red-500 hover:bg-red-50">
                        <i class="fa fa-trash mr-1"></i>删除
                    </button>`;

                return `
                    <tr class="hover:bg-gray-50">
                        <td class="px-4 py-4 align-top">
                            <div class="flex flex-col">
                                <span class="font-semibold tracking-wider text-dark">${voucher.code}</span>
                                <span class="text-xs text-gray-500 mt-1">面值：<span class="text-primary font-semibold">${voucher.value}</span> 分</span>
                                <div class="flex items-center gap-2 mt-2">
                                    <button data-action="copy-code" data-id="${voucher.id}" class="text-xs text-primary hover:text-green-600 flex items-center">
                                        <i class="fa fa-copy mr-1"></i>复制
                                    </button>
                                    ${voucher.qrCodeImage ? `<button data-action="view-qr" data-id="${voucher.id}" class="text-xs text-secondary hover:text-cyan-600 flex items-center"><i class="fa fa-qrcode mr-1"></i>二维码</button>` : ''}
                                </div>
                            </div>
                        </td>
                        <td class="px-4 py-4 align-top">
                            <div class="text-sm text-gray-600">${voucher.batchId || '<span class="text-gray-400">—</span>'}</div>
                            <div class="text-xs text-gray-400 mt-1">创建：${voucher.createdAt ? Utils.formatDate(voucher.createdAt) : '未知'}</div>
                        </td>
                        <td class="px-4 py-4 align-top">
                            <span class="inline-flex items-center px-3 py-1 rounded-full text-xs font-medium ${statusInfo.className}">
                                ${statusInfo.label}
                            </span>
                        </td>
                        <td class="px-4 py-4 align-top text-sm text-gray-600">
                            ${expiresText}
                        </td>
                        <td class="px-4 py-4 align-top">
                            ${redeemedInfo}
                        </td>
                        <td class="px-4 py-4 align-top">
                            <div class="flex flex-col gap-2">
                                ${toggleButton}
                                ${deleteButton}
                            </div>
                        </td>
                    </tr>
                `;
            }).join('');

            this.elements.tableBody.innerHTML = rows;
        }

        updatePagination(pagination) {
            const page = pagination.page || this.state.page;
            const limit = pagination.limit || this.limit;
            const total = pagination.total || 0;
            const totalPages = pagination.total_pages || pagination.totalPages || Math.ceil(total / limit) || 1;

            if (this.elements.startIndex) {
                const start = total === 0 ? 0 : (page - 1) * limit + 1;
                this.elements.startIndex.textContent = start;
            }
            if (this.elements.endIndex) {
                const end = Math.min(page * limit, total);
                this.elements.endIndex.textContent = end;
            }
            if (this.elements.totalCount) {
                this.elements.totalCount.textContent = total;
            }
            if (this.elements.currentPage) {
                this.elements.currentPage.textContent = `第 ${Math.min(page, totalPages)} / ${totalPages || 1} 页`;
            }

            if (this.elements.prevPage) {
                this.elements.prevPage.disabled = page <= 1;
            }
            if (this.elements.nextPage) {
                this.elements.nextPage.disabled = page >= totalPages;
            }

            this.state.page = Math.min(page, totalPages);
        }

        getStatusInfo(status) {
            const normalized = String(status || '').toLowerCase();
            switch (normalized) {
                case 'active':
                    return { label: '已启用', className: 'bg-green-100 text-green-700' };
                case 'disabled':
                    return { label: '已禁用', className: 'bg-gray-100 text-gray-600' };
                case 'redeemed':
                    return { label: '已兑换', className: 'bg-amber-100 text-amber-600' };
                default:
                    return { label: '未知', className: 'bg-gray-100 text-gray-500' };
            }
        }

        async refreshStats(totalFromList) {
            if (this.elements.statTotal) {
                this.elements.statTotal.textContent = typeof totalFromList === 'number' ? totalFromList : '--';
            }

            try {
                const [activeRes, redeemedRes] = await Promise.all([
                    apiService.getPointsVouchers({ page: 1, limit: 1, status: 'active' }),
                    apiService.getPointsVouchers({ page: 1, limit: 1, status: 'redeemed' })
                ]);

                const activeTotal = activeRes?.data?.pagination?.total ?? activeRes?.data?.pagination?.total_pages ?? 0;
                const redeemedTotal = redeemedRes?.data?.pagination?.total ?? redeemedRes?.data?.pagination?.total_pages ?? 0;

                if (this.elements.statActive) {
                    this.elements.statActive.textContent = activeTotal;
                }
                if (this.elements.statRedeemed) {
                    this.elements.statRedeemed.textContent = redeemedTotal;
                }
            } catch (error) {
                console.warn('Failed to refresh voucher stats', error);
            }
        }

        async handleCreateVoucher() {
            const valueInput = document.getElementById('createVoucherValue');
            const expiryInput = document.getElementById('createVoucherExpiresAt');
            const batchInput = document.getElementById('createVoucherBatchId');

            if (!valueInput) return;
            const value = Number(valueInput.value);
            if (!value || value < 1) {
                Utils.showMessage('请输入有效的积分面值', 'error');
                return;
            }

            const payload = { value };
            if (expiryInput?.value) {
                const iso = new Date(expiryInput.value);
                if (!isNaN(iso.getTime())) {
                    payload.expiresAt = iso.toISOString();
                }
            }
            if (batchInput?.value.trim()) {
                payload.batchId = batchInput.value.trim();
            }

            try {
                Utils.loading.show(this.elements.createSubmit, '创建中...');
                const response = await apiService.createPointsVoucher(payload);
                if (response.code !== 0) {
                    throw new Error(response.message || '创建积分券失败');
                }
                Utils.showMessage('积分券创建成功', 'success');
                this.elements.createForm.reset();
                this.state.page = 1;
                await this.loadVouchers();
            } catch (error) {
                Utils.handleError(error, 'create voucher');
            } finally {
                Utils.loading.hide(this.elements.createSubmit);
            }
        }

        async handleBatchCreate() {
            const valueInput = document.getElementById('batchVoucherValue');
            const quantityInput = document.getElementById('batchVoucherQuantity');
            const expiryInput = document.getElementById('batchVoucherExpiresAt');
            const batchInput = document.getElementById('batchVoucherBatchId');

            if (!valueInput || !quantityInput) return;

            const value = Number(valueInput.value);
            const quantity = Number(quantityInput.value);

            if (!value || value < 1) {
                Utils.showMessage('请输入有效的积分面值', 'error');
                return;
            }
            if (!quantity || quantity < 1) {
                Utils.showMessage('请输入正确的批量数量', 'error');
                return;
            }

            const payload = { value, quantity };
            if (expiryInput?.value) {
                const iso = new Date(expiryInput.value);
                if (!isNaN(iso.getTime())) {
                    payload.expiresAt = iso.toISOString();
                }
            }
            if (batchInput?.value.trim()) {
                payload.batchId = batchInput.value.trim();
            }

            try {
                Utils.loading.show(this.elements.batchSubmit, '生成中...');
                const response = await apiService.createPointsVouchersBatch(payload);
                if (response.code !== 0) {
                    throw new Error(response.message || '批量生成积分券失败');
                }
                Utils.showMessage(`成功生成 ${response.data?.length || quantity} 张积分券`, 'success');
                this.elements.batchForm.reset();
                this.state.page = 1;
                await this.loadVouchers();
            } catch (error) {
                Utils.handleError(error, 'batch create vouchers');
            } finally {
                Utils.loading.hide(this.elements.batchSubmit);
            }
        }

        async copyVoucherCode(id) {
            const voucher = this.voucherCache.get(id);
            if (!voucher) return;
            const success = await Utils.copyToClipboard(voucher.code);
            Utils.showMessage(success ? '已复制兑换码到剪贴板' : '复制失败，请手动复制', success ? 'success' : 'error');
        }

        openQrModal(id) {
            const voucher = this.voucherCache.get(id);
            if (!voucher || !voucher.qrCodeImage) {
                Utils.showMessage('该积分券暂无二维码', 'info');
                return;
            }
            this.currentPreviewVoucher = voucher;
            this.elements.qrImage.src = voucher.qrCodeImage;
            this.elements.qrCode.textContent = voucher.code;
            this.elements.qrValue.textContent = `面值：${voucher.value} 分`;
            this.elements.qrExpiry.textContent = voucher.expiresAt ? `有效期至：${Utils.formatDate(voucher.expiresAt)}` : '永久有效';
            this.elements.qrModal.classList.remove('hidden');
            this.elements.qrModal.classList.add('flex');
        }

        closeQrModal() {
            if (!this.elements.qrModal) return;
            this.elements.qrModal.classList.add('hidden');
            this.elements.qrModal.classList.remove('flex');
            this.elements.qrImage.src = '';
            this.currentPreviewVoucher = null;
        }

        downloadQrImage() {
            if (!this.currentPreviewVoucher?.qrCodeImage) {
                return;
            }
            const link = document.createElement('a');
            link.href = this.currentPreviewVoucher.qrCodeImage;
            link.download = `voucher-${this.currentPreviewVoucher.code}.png`;
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
        }

        async toggleVoucherStatus(id, action) {
            const voucher = this.voucherCache.get(id);
            if (!voucher) return;

            const isEnable = action === 'enable';
            const confirmMsg = isEnable ? '确定要启用这张积分券吗？' : '确定要禁用这张积分券吗？';
            if (!confirm(confirmMsg)) {
                return;
            }
            try {
                const response = isEnable
                    ? await apiService.enablePointsVoucher(id)
                    : await apiService.disablePointsVoucher(id);

                if (response.code !== 0) {
                    throw new Error(response.message || '操作失败');
                }
                Utils.showMessage(isEnable ? '积分券已启用' : '积分券已禁用', 'success');
                await this.loadVouchers();
            } catch (error) {
                Utils.handleError(error, 'toggle voucher status');
            }
        }

        async deleteVoucher(id) {
            const voucher = this.voucherCache.get(id);
            if (!voucher) return;
            if (!confirm(`确定要删除积分券 ${voucher.code} 吗？删除后无法恢复。`)) {
                return;
            }
            try {
                const response = await apiService.deletePointsVoucher(id);
                if (response.code !== 0) {
                    throw new Error(response.message || '删除积分券失败');
                }
                Utils.showMessage('积分券已删除', 'success');
                await this.loadVouchers();
            } catch (error) {
                Utils.handleError(error, 'delete voucher');
            }
        }
    }

    new PointsVouchersAdminPage();
})();
