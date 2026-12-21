export function guideIntent(message:string) {
  if (/巡检|扫描|全图.*断|查漏/.test(message)) return 'inspect'
  if (/复习|出卷|掌握度|学到哪/.test(message)) return 'review'
  if (/查找|搜索|检索|找一下|帮我找|在哪里|查一下/.test(message)) return 'lookup'
  if (/第[一二三四五六七八九十\d]+项|换掉|改成|先不加|关联上|修改方案/.test(message)) return 'revise'
  if (/补齐|补全|记一下|记录一下|今天学了/.test(message)) return 'structure'
  if (/想学|开始学|创建|新建|建个星系|规划|学习路线|学.+从.+开始/.test(message)) return 'galaxy'
  if (/^(这个|那个|帮我|继续|弄一下|改一下|它)[。？?！!]*$/.test(message.trim())) return 'clarify'
  return 'chat'
}
