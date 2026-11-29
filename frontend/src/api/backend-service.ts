import { request } from './client'
import { moduleMeta } from '@/data/modules'
import type {
  ActionResult,
  ApprovalTodo,
  CheckoutPage,
  CheckoutReceipt,
  Delegation,
  DelegationPage,
  EntryRow,
  OverviewResult,
  PageResult,
  TodoPage,
} from '@/data/types'

export { moduleMeta }

export async function listEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<PageResult> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}?${query}`)
  if (!response.ok) throw new Error('业务数据读取失败')
  return await response.json()
}

export async function createEntry(
  key: string,
  values: Record<string, string>,
): Promise<ActionResult> {
  const response = await request(`/api/${key}`, {
    method: 'POST',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

export async function runAction(
  key: string,
  id: number,
  action: string,
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}/actions`, {
    method: 'POST',
    body: JSON.stringify({ action }),
  })
  return await response.json()
}

export async function downloadEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<void> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}/export?${query}`)
  if (!response.ok) throw new Error('业务数据导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${key}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function loadOverview(): Promise<OverviewResult> {
  const response = await request('/api/overview')
  if (!response.ok) throw new Error('运营概览读取失败')
  return await response.json()
}

// ---- 代审授权与签出 ----

export async function listDelegations(): Promise<DelegationPage> {
  const response = await request('/api/approval-delegations')
  if (!response.ok) throw new Error('代审授权读取失败')
  return await response.json()
}

export async function createDelegation(input: {
  supervisor: string
  agent: string
  scopes: Array<{ '案件': string; '审批节点': string }>
  remark?: string
}): Promise<ActionResult & { entry?: Delegation }> {
  const response = await request('/api/approval-delegations', {
    method: 'POST',
    body: JSON.stringify({
      授权主管: input.supervisor,
      代理人: input.agent,
      授权范围: input.scopes,
      备注说明: input.remark ?? '',
    }),
  })
  return await response.json()
}

export async function revokeDelegation(
  id: number,
  reason: string,
  actor: string,
): Promise<ActionResult & { entry?: Delegation }> {
  const response = await request(`/api/approval-delegations/${id}/revoke`, {
    method: 'POST',
    body: JSON.stringify({ 撤销原因: reason, 操作人: actor }),
  })
  return await response.json()
}

export async function loadTodos(agent: string): Promise<TodoPage> {
  const response = await request(`/api/approval-todos/${encodeURIComponent(agent)}`)
  if (!response.ok) throw new Error('审批待办读取失败')
  return await response.json()
}

export async function listCheckouts(approvalId?: number): Promise<CheckoutPage> {
  const query = approvalId ? `?approval_id=${approvalId}` : ''
  const response = await request(`/api/approval-checkouts${query}`)
  if (!response.ok) throw new Error('签出回执读取失败')
  return await response.json()
}

export async function submitCheckout(input: {
  approvalId: number
  agent: string
  opinion: string
  result?: string
  riskId?: number | null
  version?: number | null
}): Promise<ActionResult & { entry?: CheckoutReceipt }> {
  const response = await request(`/api/approval/${input.approvalId}/checkout`, {
    method: 'POST',
    body: JSON.stringify({
      签认人: input.agent,
      审批意见: input.opinion,
      审批结果: input.result ?? '',
      风评ID: input.riskId ?? null,
      风评版本: input.version ?? null,
    }),
  })
  return await response.json()
}

export async function confirmCheckout(
  checkoutId: number,
  actor: string,
): Promise<ActionResult & { entry?: CheckoutReceipt }> {
  const response = await request(`/api/approval-checkouts/${checkoutId}/confirm`, {
    method: 'POST',
    body: JSON.stringify({ 确认人: actor }),
  })
  return await response.json()
}

export async function reassessRisk(
  riskId: number,
  evaluator: string,
  remark = '',
): Promise<ActionResult> {
  const response = await request(`/api/risk_assess/${riskId}/reassess`, {
    method: 'POST',
    body: JSON.stringify({ 评估人员: evaluator, 备注说明: remark }),
  })
  return await response.json()
}

export type { ApprovalTodo, CheckoutReceipt, Delegation }
