// Run as the body of an async Figma Plugin API call on the design page.
const ns = "androidUI"
const page = figma.currentPage
const indexes = page.findAll(node => node.name === "INDEX" && node.getSharedPluginData(ns, "version"))
if (indexes.length !== 1) throw Error("Expected one protected INDEX")
const index = indexes[0]
const version = JSON.parse(index.getSharedPluginData(ns, "version"))
const expected = new Set()
for (let i = 0; i < version.parts; i++) {
  const rows = JSON.parse(index.getSharedPluginData(ns, "actions" + i))
  for (const row of rows) expected.add(JSON.stringify(row))
}
if (version.v !== 1 || !version.count || expected.size !== version.count) {
  throw Error("Incomplete or duplicated action baseline")
}
const errors = []
const observed = []
const scopeNames = new Set()
function isOwner(n) {
  return n.type !== "INSTANCE" && !!n.getSharedPluginData(ns, "owner")
}
for (const node of page.findAll(isOwner)) {
  const owner = node.getSharedPluginData(ns, "owner")
  if (owner !== node.name || scopeNames.has(owner)) errors.push(["owner", node.id, owner])
  scopeNames.add(owner)
}
const candidates = page.findAll(n => n.name.startsWith("ACTION_") || !!n.getSharedPluginData(ns, "binding"))
for (const node of candidates) {
  const raw = node.getSharedPluginData(ns, "binding")
  if (!raw) {
    errors.push(["missing metadata", node.id, node.name])
    continue
  }
  const [owner, variant, action, slot] = JSON.parse(raw)
  let parent = node.parent
  let child = node
  while (parent && parent !== page && !isOwner(parent) && parent.name !== owner) {
    child = parent
    parent = parent.parent
  }
  if (!parent || parent.name !== owner || (variant && child.name !== variant)) {
    errors.push(["scope", node.id, owner, variant])
  }
  if (node.name !== action) errors.push(["name", node.id, node.name, action])
  if (!expected.delete(raw)) errors.push(["unexpected or duplicate", node.id, raw])
  observed.push([owner, variant, action, slot])
}
return {count: observed.length, owners: scopeNames.size, errors, missing: Array.from(expected), observed}
