# 图库前端更新清单

## 需要更新的文件
- `static/js/gallery.js` - 主要图库交互逻辑
- `static/gallery.html` - 图库页面HTML（如需要）

## 1. 管理员功能UI

### 1.1 状态过滤器（仅管理员可见）
```javascript
// 在页面加载时检查用户角色
async function initGallery() {
    const currentUser = await getCurrentUser();
    
    // 如果是管理员，显示状态过滤器
    if (currentUser && ['admin', 'super_admin'].includes(currentUser.role)) {
        showAdminControls();
    }
}

function showAdminControls() {
    // 添加状态过滤下拉菜单
    const filterHTML = `
        <div class="status-filter">
            <label>图片状态：</label>
            <select id="statusFilter" onchange="filterByStatus()">
                <option value="">全部</option>
                <option value="approved">已通过</option>
                <option value="pending">待审核</option>
                <option value="rejected">已驳回</option>
            </select>
        </div>
    `;
    document.querySelector('.gallery-controls').insertAdjacentHTML('beforeend', filterHTML);
    
    // 显示批量操作按钮
    showBatchApprovalUI();
}
```

### 1.2 批量审核UI
```javascript
function showBatchApprovalUI() {
    const batchActionsHTML = `
        <div class="batch-actions" style="display:none;">
            <button onclick="batchApprove()">批量通过</button>
            <button onclick="batchReject()">批量驳回</button>
            <button onclick="clearSelection()">取消选择</button>
            <span class="selected-count">已选择: <strong>0</strong> 张</span>
        </div>
        <button onclick="toggleBatchMode()">批量管理</button>
    `;
    document.querySelector('.admin-controls').insertAdjacentHTML('beforeend', batchActionsHTML);
}

let batchMode = false;
let selectedImages = new Set();

function toggleBatchMode() {
    batchMode = !batchMode;
    document.querySelector('.batch-actions').style.display = batchMode ? 'block' : 'none';
    
    // 为每个图片添加复选框
    document.querySelectorAll('.gallery-item').forEach(item => {
        if (batchMode) {
            item.insertAdjacentHTML('beforeend', `
                <input type="checkbox" class="batch-checkbox" 
                       data-image-id="${item.dataset.imageId}"
                       onchange="updateSelection(this)">
            `);
        } else {
            item.querySelector('.batch-checkbox')?.remove();
        }
    });
}

function updateSelection(checkbox) {
    const imageId = checkbox.dataset.imageId;
    if (checkbox.checked) {
        selectedImages.add(imageId);
    } else {
        selectedImages.delete(imageId);
    }
    document.querySelector('.selected-count strong').textContent = selectedImages.size;
}

async function batchApprove() {
    if (selectedImages.size === 0) {
        alert('请至少选择一张图片');
        return;
    }
    
    const notes = prompt('审核备注（可选）:');
    
    try {
        const response = await fetch('/gallery/admin/batch-approve', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${getToken()}`
            },
            body: JSON.stringify({
                image_ids: Array.from(selectedImages),
                action: 'approve',
                notes: notes
            })
        });
        
        const result = await response.json();
        if (response.ok) {
            alert(`成功审核 ${result.success_count} 张图片`);
            if (result.failed_count > 0) {
                console.error('失败的图片:', result.failures);
            }
            // 刷新图库
            loadGallery();
            clearSelection();
        } else {
            alert('批量审核失败: ' + result.detail);
        }
    } catch (error) {
        console.error('批量审核错误:', error);
        alert('批量审核失败');
    }
}
```

### 1.3 图库统计仪表板
```javascript
async function loadGalleryStats() {
    try {
        const response = await fetch('/gallery/admin/stats', {
            headers: {
                'Authorization': `Bearer ${getToken()}`
            }
        });
        
        if (response.ok) {
            const stats = await response.json();
            displayStats(stats);
        }
    } catch (error) {
        console.error('加载统计数据失败:', error);
    }
}

function displayStats(stats) {
    const statsHTML = `
        <div class="gallery-stats">
            <div class="stat-item">
                <span class="stat-label">总图片数</span>
                <span class="stat-value">${stats.total_count}</span>
            </div>
            <div class="stat-item">
                <span class="stat-label">待审核</span>
                <span class="stat-value pending">${stats.pending_count}</span>
            </div>
            <div class="stat-item">
                <span class="stat-label">已通过</span>
                <span class="stat-value approved">${stats.approved_count}</span>
            </div>
            <div class="stat-item">
                <span class="stat-label">已驳回</span>
                <span class="stat-value rejected">${stats.rejected_count}</span>
            </div>
            <div class="stat-item">
                <span class="stat-label">精选</span>
                <span class="stat-value featured">${stats.featured_count}</span>
            </div>
            <div class="stat-item">
                <span class="stat-label">今日上传</span>
                <span class="stat-value today">${stats.today_upload_count}</span>
            </div>
        </div>
    `;
    document.querySelector('.stats-container').innerHTML = statsHTML;
}
```

### 1.4 审核历史查看
```javascript
async function showReviewHistory(imageId) {
    try {
        const response = await fetch(`/gallery/${imageId}/review-history`, {
            headers: {
                'Authorization': `Bearer ${getToken()}`
            }
        });
        
        if (response.ok) {
            const history = await response.json();
            displayReviewHistoryModal(history);
        }
    } catch (error) {
        console.error('加载审核历史失败:', error);
    }
}

function displayReviewHistoryModal(history) {
    const historyHTML = history.map(record => `
        <div class="history-item">
            <div class="history-header">
                <span class="history-date">${formatDate(record.created_at)}</span>
                <span class="history-reviewer">${record.reviewer_name}</span>
            </div>
            <div class="history-body">
                <span class="status-change">
                    ${record.previous_status || '新上传'} → ${record.new_status}
                </span>
                ${record.notes ? `<p class="history-notes">${record.notes}</p>` : ''}
            </div>
        </div>
    `).join('');
    
    showModal('审核历史', historyHTML);
}
```

## 2. 权限错误处理

### 2.1 统一错误处理
```javascript
async function handleApiResponse(response) {
    if (response.status === 403) {
        // 权限不足
        showToast('您没有权限执行此操作', 'error');
        return null;
    } else if (response.status === 401) {
        // 未登录
        showToast('请先登录', 'warning');
        redirectToLogin();
        return null;
    } else if (!response.ok) {
        const error = await response.json();
        showToast(error.detail || '操作失败', 'error');
        return null;
    }
    return await response.json();
}

// 在所有API调用中使用
async function loadImage(imageId) {
    const response = await fetch(`/gallery/${imageId}`);
    const data = await handleApiResponse(response);
    if (data) {
        displayImage(data);
    }
}
```

### 2.2 图片卡片权限标识
```javascript
function renderImageCard(image) {
    // 根据状态添加不同的样式类
    const statusClass = `status-${image.status}`;
    const isOwn = image.uploader_id === currentUser?.id;
    
    return `
        <div class="gallery-item ${statusClass}" data-image-id="${image.id}">
            <img src="${image.thumbnail_url || image.image_url}" 
                 alt="${image.title}"
                 onclick="viewImage('${image.id}')">
            <div class="image-info">
                <h3>${image.title}</h3>
                ${renderStatusBadge(image.status, isOwn)}
                <div class="image-meta">
                    <span>👁️ ${image.views}</span>
                    <span>❤️ ${image.like_count}</span>
                </div>
            </div>
        </div>
    `;
}

function renderStatusBadge(status, isOwn) {
    const badges = {
        'approved': '<span class="badge badge-success">已通过</span>',
        'pending': `<span class="badge badge-warning">待审核${isOwn ? '（我的）' : ''}</span>`,
        'rejected': `<span class="badge badge-danger">已驳回${isOwn ? '（我的）' : ''}</span>`
    };
    return badges[status] || '';
}
```

## 3. CSS样式更新

### 3.1 状态指示器样式
```css
/* 在 static/css/gallery.css 中添加 */

.status-approved {
    /* 已通过图片正常显示 */
}

.status-pending {
    border: 2px solid #ffc107;
    opacity: 0.8;
}

.status-rejected {
    border: 2px solid #dc3545;
    opacity: 0.6;
}

.badge {
    padding: 2px 8px;
    border-radius: 4px;
    font-size: 12px;
    font-weight: bold;
}

.badge-success {
    background-color: #28a745;
    color: white;
}

.badge-warning {
    background-color: #ffc107;
    color: #000;
}

.badge-danger {
    background-color: #dc3545;
    color: white;
}

/* 批量操作UI */
.batch-actions {
    background: #f8f9fa;
    padding: 10px;
    border-radius: 4px;
    margin: 10px 0;
}

.batch-checkbox {
    position: absolute;
    top: 10px;
    right: 10px;
    width: 20px;
    height: 20px;
    z-index: 10;
}

/* 统计仪表板 */
.gallery-stats {
    display: flex;
    gap: 20px;
    padding: 20px;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    border-radius: 8px;
    margin-bottom: 20px;
}

.stat-item {
    flex: 1;
    text-align: center;
    color: white;
}

.stat-label {
    display: block;
    font-size: 14px;
    opacity: 0.9;
}

.stat-value {
    display: block;
    font-size: 32px;
    font-weight: bold;
    margin-top: 5px;
}

.stat-value.pending {
    color: #ffc107;
}

.stat-value.approved {
    color: #28a745;
}

.stat-value.rejected {
    color: #dc3545;
}

/* 审核历史 */
.history-item {
    padding: 10px;
    border-left: 3px solid #667eea;
    margin-bottom: 10px;
    background: #f8f9fa;
}

.history-header {
    display: flex;
    justify-content: space-between;
    font-size: 12px;
    color: #666;
    margin-bottom: 5px;
}

.status-change {
    font-weight: bold;
    color: #333;
}

.history-notes {
    margin-top: 5px;
    padding: 5px;
    background: white;
    border-radius: 4px;
    font-size: 14px;
}
```

## 4. 实施步骤

1. **第一阶段：基础权限处理**
   - [ ] 添加统一的错误处理函数
   - [ ] 更新图片加载逻辑以处理403错误
   - [ ] 添加状态徽章显示

2. **第二阶段：管理员功能**
   - [ ] 实现状态过滤器
   - [ ] 添加批量操作UI
   - [ ] 实现统计仪表板

3. **第三阶段：高级功能**
   - [ ] 添加审核历史查看
   - [ ] 优化用户体验（加载动画、提示等）
   - [ ] 添加键盘快捷键支持

4. **测试验证**
   - [ ] 测试普通用户只能看到approved图片
   - [ ] 测试管理员可以看到所有状态
   - [ ] 测试批量操作功能
   - [ ] 测试403错误处理

## 5. 注意事项

1. 确保在调用API前检查用户权限，避免不必要的请求
2. 使用CSS隐藏而不是删除管理员控件，以便快速切换
3. 批量操作时注意性能，考虑分批处理大量图片
4. 保持良好的用户反馈，所有操作都应有明确的提示
5. 考虑添加撤销功能，特别是批量驳回操作

## 6. 可选增强功能

- [ ] 图片审核快捷键（键盘A通过，R驳回）
- [ ] 拖拽排序精选图片
- [ ] 审核队列自动刷新
- [ ] 审核记录导出功能
- [ ] 图片质量自动检测提示
