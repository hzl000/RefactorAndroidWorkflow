figma.skipInvisibleInstanceChildren = false;
// Resolve the linked page and encode guard results within the Figma MCP limit.
if (figma.fileKey !== target.fileKey) throw Error('无法验证文件身份')

const indexNode = node => node.name === 'INDEX' && node.getSharedPluginData('androidUI', 'version')
let targetPage
if (target.nodeId) {
  targetPage = await figma.getNodeByIdAsync(target.nodeId)
  while (targetPage && targetPage.type !== 'PAGE') targetPage = targetPage.parent
  if (!targetPage) throw Error('链接没有指向可识别的设计页')
} else if (figma.root.children.length === 1) {
  targetPage = figma.root.children[0]
} else {
  const matches = await Promise.all(figma.root.children.map(async page => {
    await page.loadAsync()
    return page.findOne(indexNode) ? page : null
  }))
  const pages = matches.filter(Boolean)
  if (pages.length !== 1) throw Error('请复制包含唯一 INDEX 的设计页链接')
  targetPage = pages[0]
}
if (figma.currentPage.id !== targetPage.id) await figma.setCurrentPageAsync(targetPage)

// Decode large progress updates sent as LZW-compressed ASCII JSON.
function unpackJSON(encoded) {
  const bytes = atob(encoded)
  const dictionary = []
  const parts = []
  let next = 129
  let previous = ''
  for (let i = 0; i < bytes.length; i++) {
    const first = bytes.charCodeAt(i)
    const code = first < 128 ? first : ((first & 127) << 8) | bytes.charCodeAt(++i)
    if (code === 128) {
      dictionary.length = 0
      next = 129
      previous = ''
      continue
    }
    const entry = code < 128 ? String.fromCharCode(code)
      : code === next && previous ? previous + previous[0] : dictionary[code]
    if (entry === undefined) throw Error('Figma 请求编码无效')
    if (previous && next < 32768) dictionary[next++] = previous + entry[0]
    parts.push(entry)
    previous = entry
  }
  return JSON.parse(parts.join(''))
}

const asciiJSON = value => JSON.stringify(value).replace(/[\u007f-\uffff]/g, char =>
  '\\u' + char.charCodeAt(0).toString(16).padStart(4, '0'))
const signatureHash = signature => sha256(asciiJSON(signature))
const request = target.packedRequest ? unpackJSON(target.packedRequest) : target.request
if (request.op === 'init' || request.op === 'migrate') {
  const current = await runRedesignGuard({ op: 'inspect' })
  if (signatureHash(current.signature) !== request.baselineHash) throw Error('副本与 A 不一致')
  request.baseline = current.signature
}

const result = await runRedesignGuard(request)
if (request.op === 'inspect') {
  const { state, signature } = result
  if (state) {
    const { a, b, rev, progress } = state
    result.state = { a, b, rev, progress: request.summary ? undefined : progress }
  }
  // The complete signature stays in Figma. Init and migration recheck it before writing.
  result.signatureHash = signatureHash(signature)
  result.counts = Object.fromEntries(Object.entries(signature).map(([key, rows]) => [key, rows.length]))
  result.counts.functionIds = new Set(signature.actions.map(row => JSON.parse(row)[2])).size
  result.motions = signature.motions
  delete result.signature
}
// Never return the entire progress log after a write. Read it via inspect.
if (result.ok && result.state) {
  // Revision comes from the guard, without a second write or scan.
  delete result.state
}
const value = { pageId: targetPage.id, result }
const ascii = asciiJSON(value)
if (!target.resultHash && ascii.length <= 60000) return value
if (request.op !== 'inspect' && request.op !== 'check') {
  throw Error('设计校验结果超过 Figma MCP 的单次返回上限')
}
const hash = sha256(ascii)
if (target.resultHash && target.resultHash !== hash) throw Error('分段读取期间设计数据变化，请重新检查')
const offset = target.offset || 0
return { pageId: targetPage.id, hash, length: ascii.length, offset, slice: ascii.slice(offset, offset + 24000) }
