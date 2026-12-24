// Compact repeated binding fields before splitting the read-only snapshot.
const doc = await inspect()
const dictionary = new Map()
function intern(value) {
  if (!dictionary.has(value)) dictionary.set(value, dictionary.size)
  return dictionary.get(value)
}
for (const key of ['actions','links']) {
  doc.signature[key] = doc.signature[key].map(row => JSON.parse(row).map(intern))
}
doc.table = Array.from(dictionary.keys())
const ascii = JSON.stringify(doc).replace(/[\u007f-\uffff]/g, c =>
  '\\u' + c.charCodeAt(0).toString(16).padStart(4,'0'))
return {hash:sha256(ascii),length:ascii.length,offset,slice:ascii.slice(offset,offset+48000)}
