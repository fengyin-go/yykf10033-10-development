<template>
  <section class="page" data-module="delegation">
    <header class="page-head">
      <div>
        <h2>代审授权</h2>
        <p class="page-desc">
          主管只对指定案件的指定审批节点授权代审；撤销后代理人不能领取新事项，
          在途签出随之失效，已确认的签认经过保留签认人和授权来源。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="open-delegation" type="button" @click="openCreate">
          新增代审授权
        </button>
      </div>
    </header>

    <p v-if="errorMessage" class="error-text" data-testid="delegation-error">{{ errorMessage }}</p>

    <section class="delegation-grid">
      <article class="delegation-panel">
        <h3>审批待办（{{ todoAgent || '未指定办理人' }}）</h3>
        <label class="inline-field">
          <span>办理人</span>
          <input v-model="todoAgent" data-testid="todo-agent" placeholder="输入代理姓名" @change="reloadTodos" />
        </label>
        <p v-if="todoAgent" class="muted-line">
          收件箱 {{ todos.total }} 条，可操作 {{ todos.actionable }} 条；范围外的案件节点只读并标注原因。
        </p>
        <table class="data-table">
          <thead>
            <tr>
              <th>案件</th><th>审批节点</th><th>审批人员</th><th>风评版本</th>
              <th>可操作</th><th>说明</th><th>代审签出</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="todo in todos.items" :key="todo.id" :data-testid="`todo-${todo.id}`">
              <td>{{ todo['案件'] }}</td>
              <td>{{ todo['审批节点'] }}</td>
              <td>{{ todo['审批人员'] }}</td>
              <td>{{ todo['风评版本'] ? `v${todo['风评版本']}` : '—' }}</td>
              <td>{{ todo['可操作'] ? '是' : '否' }}</td>
              <td class="muted-line">{{ todo['可操作'] ? '—' : todo['不可操作原因'] }}</td>
              <td>
                <button
                  class="link"
                  type="button"
                  :disabled="!todo['可操作']"
                  :data-testid="`checkout-${todo.id}`"
                  @click="openCheckout(todo)"
                >
                  签出
                </button>
              </td>
            </tr>
            <tr v-if="todoAgent && !todos.items.length">
              <td colspan="7" class="empty-state">当前办理人没有相关审批待办</td>
            </tr>
          </tbody>
        </table>
      </article>

      <article class="delegation-panel">
        <h3>授权单</h3>
        <table class="data-table">
          <thead>
            <tr>
              <th>#</th><th>授权主管</th><th>代理人</th><th>授权范围</th><th>状态</th><th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in delegations.items" :key="row.id" :data-testid="`delegation-${row.id}`">
              <td>{{ row.id }}</td>
              <td>{{ row['授权主管'] }}</td>
              <td>{{ row['代理人'] }}</td>
              <td>
                <span v-for="scope in row['授权范围']" :key="`${scope['案件']}/${scope['审批节点']}`" class="scope-chip">
                  {{ scope['案件'] }} / {{ scope['审批节点'] }}
                </span>
              </td>
              <td>{{ row.status }}</td>
              <td>
                <button
                  v-if="row.status === '生效'"
                  class="link"
                  type="button"
                  :data-testid="`revoke-${row.id}`"
                  @click="revoke(row)"
                >
                  撤销
                </button>
                <span v-else class="muted-line">{{ row['撤销原因'] || '—' }}</span>
              </td>
            </tr>
            <tr v-if="!delegations.items.length">
              <td colspan="6" class="empty-state">尚无代审授权</td>
            </tr>
          </tbody>
        </table>
      </article>

      <article class="delegation-panel wide">
        <h3>签出回执</h3>
        <table class="data-table">
          <thead>
            <tr>
              <th>回执</th><th>审批单</th><th>案件</th><th>节点</th><th>签认人</th>
              <th>授权来源</th><th>风评版本</th><th>签出状态</th><th>是否有效</th><th>失效原因</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in checkouts.items" :key="row.id" :data-testid="`receipt-${row.id}`">
              <td>{{ row['回执编号'] }}</td>
              <td>{{ row['审批单ID'] }}</td>
              <td>{{ row['案件'] }}</td>
              <td>{{ row['审批节点'] }}</td>
              <td>{{ row['签认人'] }}</td>
              <td>{{ row['授权来源'] ? `授权单#${row['授权来源']}（${row['授权来源状态']}）` : '—' }}</td>
              <td>{{ row['风评版本'] ? `v${row['风评版本']}` : '—' }}</td>
              <td>{{ row['签出状态'] }}</td>
              <td>{{ row['是否有效'] ? '有效' : '未生效' }}</td>
              <td class="muted-line">{{ row['失效原因'] || '—' }}</td>
            </tr>
            <tr v-if="!checkouts.items.length">
              <td colspan="10" class="empty-state">暂无签出记录</td>
            </tr>
          </tbody>
        </table>
      </article>
    </section>

    <div v-if="showCreate" class="modal-backdrop" data-testid="delegation-modal">
      <form class="modal" @submit.prevent="submitDelegation">
        <h3>新增代审授权</h3>
        <label class="create-field">
          <span>授权主管</span>
          <input v-model="form.supervisor" data-testid="delegation-supervisor" required />
        </label>
        <label class="create-field">
          <span>代理人</span>
          <input v-model="form.agent" data-testid="delegation-agent" required />
        </label>
        <fieldset class="scope-fieldset">
          <legend>授权范围（案件 + 审批节点）</legend>
          <div v-for="(scope, index) in form.scopes" :key="index" class="scope-row">
            <input v-model="scope['案件']" :data-testid="`scope-case-${index}`" placeholder="案件" required />
            <input v-model="scope['审批节点']" :data-testid="`scope-node-${index}`" placeholder="审批节点" required />
            <button v-if="form.scopes.length > 1" class="link" type="button" @click="removeScope(index)">移除</button>
          </div>
          <button class="link" type="button" data-testid="add-scope" @click="addScope">+ 增加范围</button>
        </fieldset>
        <label class="create-field">
          <span>备注说明</span>
          <input v-model="form.remark" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" data-testid="submit-delegation" type="submit">确认授权</button>
        </div>
      </form>
    </div>

    <div v-if="checkoutTarget" class="modal-backdrop" data-testid="checkout-modal">
      <form class="modal" @submit.prevent="submitCheckout">
        <h3>
          代审签出：{{ checkoutTarget['案件'] }} / {{ checkoutTarget['审批节点'] }}
        </h3>
        <p class="muted-line">
          签出绑定当前待办的风评版本 v{{ checkoutTarget['风评版本'] }}；
          提交后在授权主管确认前都只是回执，不算生效意见。
        </p>
        <label class="create-field">
          <span>签认人</span>
          <input v-model="checkoutForm.agent" data-testid="checkout-agent" required />
        </label>
        <label class="create-field">
          <span>审批意见</span>
          <input v-model="checkoutForm.opinion" data-testid="checkout-opinion" required />
        </label>
        <label class="create-field">
          <span>审批结果</span>
          <input v-model="checkoutForm.result" data-testid="checkout-result" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="checkoutTarget = null">取消</button>
          <button class="btn primary" data-testid="submit-checkout" type="submit">提交签出</button>
        </div>
      </form>
    </div>

    <div v-if="confirmTarget" class="modal-backdrop" data-testid="confirm-modal">
      <form class="modal" @submit.prevent="submitConfirm">
        <h3>确认签出 {{ confirmTarget['回执编号'] }}</h3>
        <p class="muted-line">
          {{ confirmTarget['案件'] }} / {{ confirmTarget['审批节点'] }}，v{{ confirmTarget['风评版本'] }}，
          签认人 {{ confirmTarget['签认人'] }}
        </p>
        <label class="create-field">
          <span>确认人（授权主管）</span>
          <input v-model="confirmActor" data-testid="confirm-actor" required />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="confirmTarget = null">取消</button>
          <button class="btn primary" data-testid="submit-confirm" type="submit">确认生效</button>
        </div>
      </form>
    </div>

    <footer class="page-foot">
      <span>授权 {{ delegations.total }} 份，签出 {{ checkouts.total }} 条</span>
      <span v-if="notice" class="ok-text" data-testid="delegation-notice">{{ notice }}</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'

import {
  confirmCheckout,
  createDelegation,
  listCheckouts,
  listDelegations,
  loadTodos,
  revokeDelegation,
  submitCheckout as submitCheckoutApi,
} from '@/api/backend-service'
import type {
  ApprovalTodo,
  CheckoutPage,
  CheckoutReceipt,
  Delegation,
  DelegationPage,
  TodoPage,
} from '@/data/types'

const delegations = ref<DelegationPage>({ items: [], total: 0 })
const checkouts = ref<CheckoutPage>({ items: [], total: 0 })
const todos = ref<TodoPage>({ items: [], total: 0, actionable: 0 })
const todoAgent = ref('')
const errorMessage = ref('')
const notice = ref('')

const showCreate = ref(false)
const form = reactive({
  supervisor: '',
  agent: '',
  remark: '',
  scopes: [{ '案件': '', '审批节点': '' }],
})

const checkoutTarget = ref<ApprovalTodo | null>(null)
const checkoutForm = reactive({ agent: '', opinion: '', result: '' })
const confirmTarget = ref<CheckoutReceipt | null>(null)
const confirmActor = ref('')

function reportError(error: unknown, fallback: string) {
  errorMessage.value = error instanceof Error ? error.message : fallback
}

async function reload() {
  errorMessage.value = ''
  try {
    const [delegationPage, checkoutPage] = await Promise.all([listDelegations(), listCheckouts()])
    delegations.value = delegationPage
    checkouts.value = checkoutPage
    // 有生效授权时自动确认可确认的回执入口
    if (delegationPage.items.length && !todoAgent.value) {
      const active = delegationPage.items.find((item) => item.status === '生效')
      todoAgent.value = active?.['代理人'] ?? delegationPage.items[0]['代理人']
    }
    await reloadTodos()
  } catch (error) {
    reportError(error, '代审数据读取失败')
  }
}

async function reloadTodos() {
  if (!todoAgent.value) {
    todos.value = { items: [], total: 0, actionable: 0 }
    return
  }
  try {
    todos.value = await loadTodos(todoAgent.value)
  } catch (error) {
    reportError(error, '审批待办读取失败')
  }
}

function openCreate() {
  form.supervisor = ''
  form.agent = ''
  form.remark = ''
  form.scopes = [{ '案件': '', '审批节点': '' }]
  showCreate.value = true
}

function addScope() {
  form.scopes.push({ '案件': '', '审批节点': '' })
}

function removeScope(index: number) {
  form.scopes.splice(index, 1)
}

async function submitDelegation() {
  errorMessage.value = ''
  notice.value = ''
  try {
    const result = await createDelegation({
      supervisor: form.supervisor,
      agent: form.agent,
      scopes: form.scopes,
      remark: form.remark,
    })
    if (!result.ok) throw new Error(result.message)
    showCreate.value = false
    notice.value = result.message
    await reload()
  } catch (error) {
    reportError(error, '代审授权登记失败')
  }
}

async function revoke(row: Delegation) {
  errorMessage.value = ''
  notice.value = ''
  try {
    const result = await revokeDelegation(row.id, '主管撤销授权', row['授权主管'])
    if (!result.ok) throw new Error(result.message)
    notice.value = result.message
    await reload()
  } catch (error) {
    reportError(error, '撤销代审授权失败')
  }
}

function openCheckout(todo: ApprovalTodo) {
  checkoutTarget.value = todo
  checkoutForm.agent = todoAgent.value
  checkoutForm.opinion = ''
  checkoutForm.result = ''
}

async function submitCheckout() {
  if (!checkoutTarget.value) return
  errorMessage.value = ''
  notice.value = ''
  try {
    const result = await submitCheckoutApi({
      approvalId: checkoutTarget.value.id,
      agent: checkoutForm.agent,
      opinion: checkoutForm.opinion,
      result: checkoutForm.result,
      riskId: checkoutTarget.value['风评ID'],
      version: checkoutTarget.value['风评版本'],
    })
    if (!result.ok) throw new Error(result.message)
    checkoutTarget.value = null
    notice.value = result.message
    await reload()
    const fresh = checkouts.value.items.find((item) => item['回执编号'] === result.entry?.['回执编号'])
    if (fresh) confirmTarget.value = fresh
  } catch (error) {
    reportError(error, '签出失败')
  }
}

async function submitConfirm() {
  if (!confirmTarget.value) return
  errorMessage.value = ''
  notice.value = ''
  try {
    const result = await confirmCheckout(confirmTarget.value.id, confirmActor.value)
    if (!result.ok) throw new Error(result.message)
    confirmTarget.value = null
    confirmActor.value = ''
    notice.value = result.message
    await reload()
  } catch (error) {
    reportError(error, '确认签出失败')
  }
}

onMounted(reload)
</script>

<style scoped>
.delegation-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}
.delegation-panel {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 12px;
  overflow-x: auto;
}
.delegation-panel.wide { grid-column: 1 / -1; }
.delegation-panel h3 { margin: 0 0 10px; font-size: 14px; }
.inline-field { display: flex; gap: 8px; align-items: center; margin-bottom: 8px; font-size: 13px; }
.inline-field input, .scope-row input {
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 6px 8px;
  font-size: 13px;
}
.muted-line { color: var(--muted); font-size: 12px; }
.ok-text { color: #15803d; }
.scope-chip {
  display: inline-block;
  background: #eef2ff;
  border-radius: 999px;
  padding: 2px 8px;
  margin: 2px 4px 2px 0;
  font-size: 12px;
}
.scope-fieldset { border: 1px solid var(--border); border-radius: 8px; padding: 8px 12px; margin: 0 0 10px; }
.scope-fieldset legend { font-size: 12px; color: var(--muted); padding: 0 4px; }
.scope-row { display: flex; gap: 8px; margin-bottom: 6px; }
.scope-row input { flex: 1; }
.link:disabled { color: #94a3b8; cursor: not-allowed; }
</style>
