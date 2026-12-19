// Compatibility vector for this flat string-only event, not a general serializer.
const v = require('./integrity-vector.json')
const assert = require('node:assert/strict')
const ascii = s => JSON.stringify(s).replace(/[^ -~]/g,
  c => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'))
const text = '{' + Object.keys(v.event).sort().map(
  k => ascii(k) + ': ' + ascii(v.event[k])).join(', ') + '}'
assert.equal(text, v.serialized)
assert.equal(require('node:crypto').createHash('sha256').update(text).digest('hex'), v.digest)
