// src/utils/payloadCrypto.js
// Encrypts login password with backend's RSA-OAEP (SHA-256 / MGF1-SHA-256) public key.
// Uses native Web Crypto API on HTTPS/localhost, and falls back to RFC 8017 RSA-OAEP
// with window.crypto.getRandomValues + BigInt on plain HTTP LAN IPs where crypto.subtle
// is disabled by browsers.

function pemToArrayBuffer(pem) {
  const b64 = pem
    .replace(/-----BEGIN PUBLIC KEY-----/g, '')
    .replace(/-----END PUBLIC KEY-----/g, '')
    .replace(/\s+/g, '')
  const binary = atob(b64)
  const bytes = new Uint8Array(binary.length)
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i)
  }
  return bytes.buffer
}

function bytesToBase64(bytes) {
  let binary = ''
  for (let i = 0; i < bytes.length; i++) {
    binary += String.fromCharCode(bytes[i])
  }
  return btoa(binary)
}

function xorBytes(a, b) {
  const out = new Uint8Array(a.length)
  for (let i = 0; i < a.length; i++) out[i] = a[i] ^ b[i]
  return out
}

// Pure JS SHA-256 (FIPS 180-4) for HTTP LAN fallback where crypto.subtle is unavailable
const SHA256_K = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
])

function rotr(x, n) {
  return (x >>> n) | (x << (32 - n))
}

function sha256(input) {
  const len = input.length
  const bitLen = len * 8
  const paddedLen = Math.ceil((len + 9) / 64) * 64
  const padded = new Uint8Array(paddedLen)
  padded.set(input)
  padded[len] = 0x80

  const view = new DataView(padded.buffer)
  const highBits = Math.floor(bitLen / 0x100000000)
  const lowBits = bitLen >>> 0
  view.setUint32(paddedLen - 8, highBits, false)
  view.setUint32(paddedLen - 4, lowBits, false)

  let h0 = 0x6a09e667
  let h1 = 0xbb67ae85
  let h2 = 0x3c6ef372
  let h3 = 0xa54ff53a
  let h4 = 0x510e527f
  let h5 = 0x9b05688c
  let h6 = 0x1f83d9ab
  let h7 = 0x5be0cd19

  const w = new Uint32Array(64)

  for (let offset = 0; offset < paddedLen; offset += 64) {
    for (let i = 0; i < 16; i++) {
      w[i] = view.getUint32(offset + i * 4, false)
    }
    for (let i = 16; i < 64; i++) {
      const s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3)
      const s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10)
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0
    }

    let a = h0, b = h1, c = h2, d = h3
    let e = h4, f = h5, g = h6, h = h7

    for (let i = 0; i < 64; i++) {
      const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)
      const ch = (e & f) ^ (~e & g)
      const temp1 = (h + S1 + ch + SHA256_K[i] + w[i]) >>> 0
      const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)
      const maj = (a & b) ^ (a & c) ^ (b & c)
      const temp2 = (S0 + maj) >>> 0

      h = g
      g = f
      f = e
      e = (d + temp1) >>> 0
      d = c
      c = b
      b = a
      a = (temp1 + temp2) >>> 0
    }

    h0 = (h0 + a) >>> 0
    h1 = (h1 + b) >>> 0
    h2 = (h2 + c) >>> 0
    h3 = (h3 + d) >>> 0
    h4 = (h4 + e) >>> 0
    h5 = (h5 + f) >>> 0
    h6 = (h6 + g) >>> 0
    h7 = (h7 + h) >>> 0
  }

  const out = new Uint8Array(32)
  const outView = new DataView(out.buffer)
  outView.setUint32(0, h0, false)
  outView.setUint32(4, h1, false)
  outView.setUint32(8, h2, false)
  outView.setUint32(12, h3, false)
  outView.setUint32(16, h4, false)
  outView.setUint32(20, h5, false)
  outView.setUint32(24, h6, false)
  outView.setUint32(28, h7, false)
  return out
}

function mgf1Sha256(seed, maskLen) {
  const mask = new Uint8Array(maskLen)
  const counterBuf = new Uint8Array(seed.length + 4)
  counterBuf.set(seed, 0)
  const view = new DataView(counterBuf.buffer)
  let offset = 0
  for (let counter = 0; offset < maskLen; counter++) {
    view.setUint32(seed.length, counter, false)
    const digest = sha256(counterBuf)
    const take = Math.min(digest.length, maskLen - offset)
    mask.set(digest.subarray(0, take), offset)
    offset += take
  }
  return mask
}

function bytesToBigInt(bytes) {
  let hex = ''
  for (let i = 0; i < bytes.length; i++) {
    hex += bytes[i].toString(16).padStart(2, '0')
  }
  return BigInt('0x' + (hex || '0'))
}

function bigIntToBytes(value, length) {
  let hex = value.toString(16).padStart(length * 2, '0')
  const out = new Uint8Array(length)
  for (let i = 0; i < length; i++) {
    out[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16)
  }
  return out
}

function modPow(base, exp, mod) {
  let result = 1n
  base %= mod
  while (exp > 0n) {
    if (exp & 1n) result = (result * base) % mod
    exp >>= 1n
    base = (base * base) % mod
  }
  return result
}

function encryptRsaOaepFallback(plainBytes, keyInfo) {
  const hLen = 32 // SHA-256
  const k = keyInfo.key_bytes
  if (plainBytes.length > k - 2 * hLen - 2) {
    throw new Error('Password is too long to encrypt')
  }

  // Empty label hash: SHA-256("")
  const lHash = sha256(new Uint8Array(0))
  const dbLen = k - hLen - 1
  const db = new Uint8Array(dbLen)
  db.set(lHash, 0)
  // PS is zero-filled automatically by Uint8Array
  db[dbLen - plainBytes.length - 1] = 0x01
  db.set(plainBytes, dbLen - plainBytes.length)

  const seed = new Uint8Array(hLen)
  globalThis.crypto.getRandomValues(seed)

  const dbMask = mgf1Sha256(seed, dbLen)
  const maskedDB = xorBytes(db, dbMask)
  const seedMask = mgf1Sha256(maskedDB, hLen)
  const maskedSeed = xorBytes(seed, seedMask)

  const em = new Uint8Array(k)
  em[0] = 0x00
  em.set(maskedSeed, 1)
  em.set(maskedDB, 1 + hLen)

  const m = bytesToBigInt(em)
  const n = BigInt('0x' + keyInfo.n)
  const e = BigInt(keyInfo.e)
  const c = modPow(m, e, n)
  return bytesToBase64(bigIntToBytes(c, k))
}

export async function encryptPassword(password, keyInfo) {
  const plainBytes = new TextEncoder().encode(password)

  // Prefer native Web Crypto API on HTTPS / localhost
  if (globalThis.crypto?.subtle && keyInfo.public_key_pem) {
    const spki = pemToArrayBuffer(keyInfo.public_key_pem)
    const cryptoKey = await globalThis.crypto.subtle.importKey(
      'spki',
      spki,
      { name: 'RSA-OAEP', hash: 'SHA-256' },
      false,
      ['encrypt']
    )
    const cipherBuf = await globalThis.crypto.subtle.encrypt(
      { name: 'RSA-OAEP' },
      cryptoKey,
      plainBytes
    )
    return {
      encrypted_password: bytesToBase64(new Uint8Array(cipherBuf)),
      key_id: keyInfo.key_id,
    }
  }

  // Fallback for plain HTTP LAN origins (e.g. http://192.168.11.232:5173)
  return {
    encrypted_password: encryptRsaOaepFallback(plainBytes, keyInfo),
    key_id: keyInfo.key_id,
  }
}
