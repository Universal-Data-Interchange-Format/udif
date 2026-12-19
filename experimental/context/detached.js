// Optional detached compact JWS example. Only use an externally pinned issuer key.
// Node built-ins, no key discovery, no persisted test secret.
'use strict'
const crypto = require('node:crypto')
const assert = require('node:assert/strict')
const header = Buffer.from('{"alg":"Ed25519"}').toString('base64url')
const input = bytes => Buffer.from(header + '.' + bytes.toString('base64url'))

function sign(bytes, key) {
  assert.equal(key.asymmetricKeyType, 'ed25519')
  return header + '..' + crypto.sign(null, input(bytes), key).toString('base64url')
}

function verify(bytes, jws, pinnedKey) {
  assert.equal(pinnedKey.asymmetricKeyType, 'ed25519')
  const parts = jws.split('.')
  assert.equal(parts.length, 3)
  assert.equal(parts[0], header)
  assert.equal(parts[1], '')
  const sig = Buffer.from(parts[2], 'base64url')
  assert.equal(sig.toString('base64url'), parts[2])
  assert(crypto.verify(null, input(bytes), pinnedKey, sig))
  return crypto.createHash('sha256').update(bytes).digest('hex')
}

module.exports = {sign, verify}
if (require.main === module) {
  const {privateKey, publicKey} = crypto.generateKeyPairSync('ed25519')
  const wrong = crypto.generateKeyPairSync('ed25519').publicKey
  const receipts = []
  let prior = null
  for (const [i, v] of require('./conformance.synthetic.json').entries()) {
    const raw = Buffer.from(v.utf8)
    const jws = sign(raw, privateKey)
    const hash = verify(raw, jws, publicKey)
    assert.equal(hash, v.sha256)
    const b = JSON.parse(v.utf8)
    assert.equal(b.prior, prior)
    assert.equal(b.sequence, i+1)
    receipts.push(hash)
    prior = hash
    assert.throws(() => verify(raw, jws, wrong))
    assert.throws(() => verify(Buffer.from(v.utf8+' '), jws, publicKey))
    assert.throws(() => verify(raw, 'e30' + jws.slice(header.length), publicKey))
  }
  if (process.argv[2] === '--receipts') console.log(JSON.stringify(receipts))
  else console.log('PASS: seven authenticated byte vectors, chain and rejection cases')
}
