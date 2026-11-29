/** 纯前端数据层的公共类型：与全栈版后端返回的结构保持一致，换回后端时页面不用改。 */

export type EntryRow = {
  id: number
  status: string
  pending: boolean
  abnormal: boolean
  [field: string]: string | number | boolean
}

export type ModuleMeta = {
  key: string
  name: string
  entity: string
  desc: string
  fields: string[]
  statuses: string[]
  actions: string[]
  actionTargets: Record<string, string>
  metrics: string[]
}

export type PageResult = {
  items: EntryRow[]
  total: number
  page: number
  size: number
}

export type ActionResult = {
  ok: boolean
  message: string
}

export type OverviewResult = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}

export type DelegationScope = {
  '案件': string
  '审批节点': string
}

export type Delegation = {
  id: number
  status: string
  '授权主管': string
  '代理人': string
  '授权范围': DelegationScope[]
  '授权时间': string
  '撤销时间': string
  '撤销原因': string
  '备注说明': string
}

export type ApprovalTodo = {
  id: number
  '案件': string
  '审批节点': string
  '审批人员': string
  '风评ID': number | null
  '风评版本': number | null
  '可操作': boolean
  '不可操作原因': string
  '代审授权': Delegation | null
  [field: string]: string | number | boolean | Delegation | DelegationScope[] | null
}

export type CheckoutReceipt = {
  id: number
  '回执编号': string
  '签出状态': string
  '是否有效': boolean
  '待确认': boolean
  '签认人': string
  '签认身份': string
  '授权来源': number | null
  '授权来源状态': string
  '审批单ID': number
  '案件': string
  '审批节点': string
  '风评ID': number | null
  '风评版本': number | null
  '审批意见': string
  '审批结果': string
  '提交时间': string
  '确认时间': string
  '失效原因': string
}

export type DelegationPage = {
  items: Delegation[]
  total: number
}

export type CheckoutPage = {
  items: CheckoutReceipt[]
  total: number
}

export type TodoPage = {
  items: ApprovalTodo[]
  total: number
  actionable: number
}
