# 活动积分奖励设计方案

## 背景与目标

- 让活动积分在系统内形成可配置的流动闭环，支持创建者向参与者发放奖励并允许退回。
- 奖励档位要求支持自由比例配置，不局限于 $\frac{1}{3}$、$\frac{2}{3}$、$1$。
- 活动创建时需预冻结创建者积分额度，保障后续发放时余额充足。
- 发放动作由活动组织者在 UI 手动完成，可根据参与表现选择不同档位或自定义积分。
- 发放后金额立即划入参与者账户，状态不可重复发放；退回无需审批，可再次发放。
- 参与者应在界面看到预期积分、档位说明以及实时状态；所有操作伴随站内消息通知。

## 核心需求梳理

1. **奖励配置**：活动支持开启或关闭积分奖励，配置基础积分、任意档位比例与描述。
2. **积分冻结**：活动激活奖励后立即冻结创建者部分积分，额度与活动规模联动。
3. **奖励发放**：组织者可按档位或自定义积分向参与者发放，一次性完成扣减与到账。
4. **奖励退回**：参与者可在 UI 发起退回，无需审批，退回后可再次发放。
5. **状态与展示**：组织者和参与者界面需展示预期积分、当前状态、档位信息与发放历史。
6. **通知与审计**：成功发放与退回触发站内消息；持久化交易与流水，便于审计与数据导出。

## 数据模型改造

### 新增/调整字段

- `points_accounts`
  - `frozen_balance INT DEFAULT 0`：冻结金额；可用余额 = `balance - frozen_balance`。
- `events`
  - `enable_points_reward BOOL DEFAULT FALSE`
  - `reward_base_points INT DEFAULT 0`
  - `reward_grade_scheme JSONB NOT NULL DEFAULT '[]'`
    - 结构示例：

      ```json
      [
        {"id":"excellent","label":"优秀","ratio":1.0,"description":"全额奖励"},
        {"id":"good","label":"良好","ratio":0.66,"description":"表现良好"}
      ]
      ```
  - `reward_return_policy JSONB`
    - 例：`{"enabled":true,"autoRefreeze":true,"deadlineDays":null}`。
- `event_participants`
  - `planned_points INT DEFAULT 0`
  - `reward_status VARCHAR(20) DEFAULT 'pending'`
  - `reward_grade VARCHAR(50)`
  - `awarded_points INT`
  - `awarded_at TIMESTAMP`
  - `returned_at TIMESTAMP`
  - `return_reason TEXT`
-### 新表：`event_reward_transactions`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | UUID | 主键 |
| `event_id` | FK | 对应活动 |
| `participant_id` | FK | 对应参与者 |
| `operator_id` | FK | 操作人（组织者 / 系统） |
| `action` | ENUM(`freeze`,`unfreeze`,`award`,`return`) | 操作类型 |
| `grade` | VARCHAR | 使用的档位 ID |
| `amount` | INT | 积分变化值 |
| `freeze_delta` | INT | 冻结金额变化（正值=冻结，负值=解冻） |
| `description` | TEXT | 备注 |
| `points_record_out_id` | FK | 组织者积分流水 ID |
| `points_record_in_id` | FK | 参与者积分流水 ID |
| `created_at` | TIMESTAMP | 创建时间 |


> 备注：历史活动默认 `enable_points_reward = false`，避免影响既有数据。

## 服务层与仓储逻辑

- `PointsRepository`
  - `freeze_points(user_id, amount, reason)`：增加 `frozen_balance`，记录 `PointsRecord` 类型 `event_reward_freeze`。
  - `unfreeze_points(user_id, amount, reason)`：减少冻结，记录类型 `event_reward_unfreeze`。
  - `transfer_between_users(from_user, to_user, amount, *, type_out, type_in, description, unfreeze=False)`：核心扣减/补偿方法，保证事务一致。
- `EventRepository`
  - 创建/更新活动时根据奖励配置计算冻结差额并调用 `freeze_points`/`unfreeze_points`。
  - `lock_participant_for_reward(event_id, participant_id)`：使用 `SELECT ... FOR UPDATE`，防止并发发放。
  - `save_participant_reward_fields(...)`：集中更新 `reward_status`、`grade`、`awarded_points` 等。
  - 维护 `event_reward_transactions` 表的写入。
- `EventService`
  - `configure_rewards(...)`
    - 校验档位比例（非负、上限可配置、可选校验总和 ≥ 1）。
    - 计算冻结额度 = `reward_base_points * planned_participant_count`（可按 `max_participants` 或 `current_participants`）。
    - 冻结差额并写交易记录 `freeze` / `unfreeze`。
  - `award_reward(event, participant, grade, custom_amount, operator)`
    1. 上锁参与者记录，校验 `reward_status == 'pending' or 'returned'`。
    2. 计算奖励值：`amount = custom_amount ?? floor(base * ratio)`。
    3. 解冻对应额度（若 `autoRefreeze` 为 `true` 则从 `frozen_balance` 转为可用后再扣减）。
    4. 扣减组织者积分 `event_reward_out`，增加参与者积分 `event_reward_in`。
    5. 更新参与者状态为 `awarded`，写交易记录 `award`。
  - `return_reward(event, participant, operator, reason)`
    1. 校验 `reward_status == 'awarded'`，检查退回政策、是否在截止时间内。
    2. 参与者余额足够时扣除，组织者增加积分，并视 `autoRefreeze` 再次冻结同额。
    3. 状态改为 `returned`，记录 `returned_at`、`return_reason`，写 `return` 交易。

所有发放、退回流程必须在单事务中完成，异常时回滚，避免冻结与余额不一致。

## API 设计概览

| 方法 | 路径 | 描述 |
| --- | --- | --- |
| `POST` | `/events` | 创建活动，附奖励配置；内部自动冻结组织者积分 |
| `PUT` | `/events/{id}` | 更新奖励配置；自动调整冻结额度 |
| `GET` | `/events/{id}` | 返回活动详情及奖励方案、统计 |
| `GET` | `/events/{id}/participants` | 列出参与者及奖励状态（组织者权限） |
| `POST` | `/events/{event_id}/participants/{participant_id}/rewards` | 发放奖励 |
| `POST` | `/events/{event_id}/participants/{participant_id}/rewards/return` | 退回奖励（参与者权限） |
| `GET` | `/users/{id}/points/records` | 增加新的流水类型展示 |

> 鉴权：发放接口仅活动 owner 或管理员可调用；退回接口仅目标参与者调用。

## 前端交互方案

### 活动配置

- 新增“积分奖励”模块：开关、基础积分输入框、档位动态表格（支持增删、实时计算积分、拖拽排序可选）。
- 显示“将冻结 X 积分 / 当前余额 Y / 差额 Z”，不足时禁用提交或给予提示。
- 退回策略设置：复选框 + 截止天数或说明文本。

### 活动奖励管理（组织者）

- `Rewards` 页签展示：
  - 顶部统计：已发放 / 待发放人数、总冻结、总退回。
  - 表格列：参与者、预期积分、当前状态、档位/积分、操作按钮。
  - 发放弹窗：选择档位、输入自定义积分（可选）、备注；确认后锁定行状态并刷新统计。
  - 退回历史：在参与者行 info 中展示最后一次退回时间与原因。
  - 批量操作（后续迭代）：多选 + 批量设置档位再统一发放。

### 参与者视角

- 活动详情中展示“预期积分”与档位说明；未发放用灰色提示。
- 已发放显示“已获得 X 积分（档位名称）”，提供“查看详情 / 查看记录”。
- 若允许退回：按钮触发确认框（可填写原因），完成后状态置为“已退回，等待重新发放”。

### 通用组件

- 更新 `api.js` 支持新接口；在页面脚本中复用 `Utils` 提供的比例校验、金额格式方法。
- 多端导航确保组织者和管理员能快速进入奖励面板。

## 站内消息集成

- 新增通知类型：
  - `event_reward_awarded`
    - 收件人：参与者
    - 内容：包含活动名、档位、积分数、操作入口
  - `event_reward_returned`
    - 收件人：参与者 + 组织者
    - 内容：确认退回成功、冻结额度恢复信息
  - `event_reward_return_failed`（可选）
    - 收件人：组织者
    - 场景：退回扣款失败（余额不足等）
- 消息字段：`recipient_id`、`title`、`body`、`action_url`、`payload JSON`、`read_status`、`created_at`。
- 前端：顶部铃铛或消息中心显示未读数；奖励相关消息可添加图标区分，点击跳转到活动奖励页签。

## 推进与测试

1. **阶段一：后端基础能力**
   - 编写数据库迁移脚本，添加新字段与表。
   - 实现冻结、发放、退回服务与仓储逻辑；补充单元测试、集成测试。
2. **阶段二：前端交互与接口联调**
   - 实现活动配置 UI、奖励管理面板、参与者视图与退回流程。
   - 接入站内消息入口，确保触发与展示链路可用。
3. **阶段三：验收与监控**
   - 编写端到端测试场景：创建活动 → 配置奖励 → 报名 → 发放 → 退回 → 再次发放。
   - 上线前准备数据备份、监控脚本，关注冻结金额与积分余额一致性。

## 风险与缓解

- **冻结额度与参与人数不同步**：
  - 变更报名人数时触发重新冻结；若无法同步，可定期校对冻结总额。
- **并发发放重复扣减**：
  - 使用数据库锁或乐观锁保护 `event_participants` 行；接口层返回友好提示。
- **退回时参与者余额不足**：
  - 提前在 UI 提示余额不足风险；后端返回错误并提醒联系管理员处理。
- **比例误配置导致奖励过小或为负**：
  - 前端与后端双重校验 `ratio >= 0`，并且 `floor(base * ratio) >= 1`。
- **通知缺失或泛滥**：
  - 通过消息中心增加“奖励”类别筛选；可配置是否发送提醒。

## 后续扩展建议

- 支持批量发放和表现评分导入。
- 增加奖励统计报表、导出功能。
- 接入外部通知（电子邮件、IM 推送）。
- 在活动列表中增加“奖励计划”标签，提升参与积极性。

---

本方案覆盖数据模型、服务流程、前端交互及通知集成，后续可按阶段逐步落地，并根据实际运营反馈进行迭代。