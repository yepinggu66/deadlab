/**
 * DEADLAB · 商业授权 (License v3.0)
 * 三档授权：
 *   lifetime  终身商业版（老卡密，永久有效）
 *   annual    年度会员（激活起 365 天）
 *   report    单次报告（激活起 7 天内可看可导出）
 * 卡密只存加盐 SHA-256 哈希，前端无明文。
 */

(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.DEADLAB_LICENSE = factory();
    if (typeof window !== 'undefined') window.DEADLAB_LICENSE = root.DEADLAB_LICENSE;
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {

  const SALT = 'DEADLAB_SALT_2026_SECURE';
  const YEAR = 365 * 864e5;
  const WEEK = 7 * 864e5;

  // 终身商业版（历史卡密，保持有效）
  const OFFICIAL_HASHES = new Set([
    "c79cad0fa4a835a58fdd5e1884c8c34dd4fec788a835fa8468903f45a871b273",
    "1c98dd1c97a6d830c96eb2f8c35f71e28f8ed74beecc87b0fb393611062b6e72",
    "d92746617c1eef1b51cca4fd5ed95aa57fe59356179da5f7f8b2ebf3e20a24b4",
    "19183e998549b8c0a7b2579fd03ea28aa16fe2bc365460f8275fc5ad4a38ecf1",
    "7cd189907650d38fb67ea9fa342e1252ac6accad925bfb6bcf5aa4cd4dfc554d",
    "e33f16960cc8078a11605f38c0cf8fa4a511a7a41348de281b34df6d3264b5ea",
    "f858f8d5e795c462610e461b03f5c987e431d12154590028ab9e434450a5e187",
    "a7c390238caebe24d2f960a3e32bfb3a338b863d51e8bbb30bde8500f26d1aa0",
    "58b98a61f8e5e5be9600f82e1d44542bf379b887bb4e58ee61f4cd8ebfb474eb",
    "df4db46b5d5d98ef577d659a338a85c95b6effdb5030af7368ae388cb96cccab",
    "2e9fb3b8afe3dbbf4701ebb1d627b5b8470407477dcc42ed894bf4619e18804f",
    "2695803db754015edcc3d0433c0056ebadc14c792d3e070e20b439556cccb75e",
    "8cee6a3d0ba29d6e2c7fe7a88e77ee92401a1a72a73fc9d00e26414bcba272e5",
    "e10786dbb59f0df052dbc6ee0d30ad15ae1639215be0d2eb2c24228bb11da934",
    "c33956613844d2108b776792dcac7f28284199c0aa46d30002292f6931b387bd",
    "b56d15286c628f7e41eeac98a3047141e3481dba387088ead2874f477b3774b0",
    "9b6699f8e13cc1b0a8623e197c27390aa44f418d75332d0f86589bc3370a0db9",
    "5fc077311b52a420a80e3d71c1e6fe2e02e5066beb6bf23f20b240bce29f574c",
    "63083e7e55f822b72e08b00ee7a12589fa1fa67ff97bb58d04f1897c6fbb7e46",
    "e36f1fb281ca8be5346623e7c551aabaeffc1f6c108856d3c6efae984e5836b8"
  ]);

  // 年度会员（¥99 / 365 天）
  const ANNUAL_HASHES = new Set([
    "181d4fbf0508051eb35c0d20a020d9caf07d4c74fd7c9ddf87e700c8b6e3f28f",
    "96cd9847df4baf8ed80c652b298caa9fc5ef9eebc28c37efef71a9a74d21bd78",
    "635a05ebe33afb24886f28b7eb4fa29b471fd360b6716c9516affb2f26f21c75",
    "bc6b0491349ef8803a4bee2d044b172d0adafe96e860194895c097b27695549f",
    "68649a11efad5ee5f15608bb18eff6e4d0a69359c02cc91344bbfaa65db77be2",
    "cf2c7df1fd422e5e67b065b78fbdb217fb68e38488aaa0b1a7c1c2f6c0c53773",
    "c48ade9460f79e6a8ba02791de2fe50f81c84037396b49024d09b510d9d1bc6f",
    "9da5084394ed79b22eafc42c99d0e5d880f0f94b88111a2e4999f15562cd82fd",
    "cb3314b5c44863a16e61331a2e41749f43819da998c8d59ed0d06eb9f3421a73",
    "7020d12398b50ee2ccc39e9cc11a064f62981f4238677c4bcbac11a96ba39597",
    "a8a499e1b5ee18e3ab8d8f7e71f362a4e186ac82efd8b45eb69bff4cb19d344c",
    "cba5f6893ea8582f778b0f6ee046322efd3789fddd3b505173b7b25ee4c5a396"
  ]);

  // 单次报告（¥9.9 / 7 天）
  const REPORT_HASHES = new Set([
    "06f42ebd01f5c6a1defe8f93620347b5d06a46561e5c1091d472d3ab69173316",
    "1fdf7a8775f7f41b7d56d53d94661c6a9aa16b5f80a355e0f207558f0c7ed976",
    "ffd9bc1a606e5cfa2b5a244069ad47bdf2a369f784771ec9ce927263b3ad6ce2",
    "b4d0455a405b876741df9abe07173ea559b44d1c1cefb8183961537e5d27f2b8",
    "745ea9d8253046283c6997d91485cb6b7e19c3a925552db89ad45224dd7ec075",
    "e224fb0e44ab529d180afd427a03f6c2a664998b7d7e8ba4df2fab9db9144f55",
    "537ad1dd87f504fa45bf6c1e92d3b3b96c5b61c2d42f5f3a02d6ae4e86810289",
    "c5b2b79aaafc7b4c21030553a054e1421dc608316c2f37b410f44c4f42137f3f",
    "e90fbde790e58cce6dce379586705624c7b2beca6dcf9b14590027f232314383",
    "7ba02208907b9fa69654f70555a7c728efec7f02cbd0eba13734a9551dff88d2",
    "97960330a68472155dee9732a442519ad320d493b5aabb69b9eda4195075f3a4",
    "cf61ce75f29d62e21456829efbbe72cce1c3d9da26ea4f6da827f08d8ac5bf72"
  ]);

  function sha256(ascii) {
    function rightRotate(value, amount) {
      return (value >>> amount) | (value << (32 - amount));
    }
    var mathPow = Math.pow;
    var maxWord = mathPow(2, 32);
    var lengthProperty = 'length';
    var i, j;
    var result = '';
    var words = [];
    var asciiBitLength = ascii[lengthProperty] * 8;
    var hash = [];
    var k = [];
    var primeCounter = 0;
    var isComposite = {};
    for (var candidate = 2; primeCounter < 64; candidate++) {
      if (!isComposite[candidate]) {
        for (i = 0; i < 313; i += candidate) isComposite[i] = candidate;
        hash[primeCounter] = (mathPow(candidate, 0.5) * maxWord) | 0;
        k[primeCounter++] = (mathPow(candidate, 1 / 3) * maxWord) | 0;
      }
    }
    ascii += '\x80';
    while (ascii[lengthProperty] % 64 - 56) ascii += '\x00';
    for (i = 0; i < ascii[lengthProperty]; i++) {
      j = ascii.charCodeAt(i);
      words[i >> 2] |= j << ((3 - i) % 4) * 8;
    }
    words[words[lengthProperty]] = (asciiBitLength / maxWord) | 0;
    words[words[lengthProperty]] = asciiBitLength;
    for (j = 0; j < words[lengthProperty];) {
      var w = words.slice(j, j += 16), oldHash = hash;
      hash = hash.slice(0, 8);
      for (i = 0; i < 64; i++) {
        var w15 = w[i - 15], w2 = w[i - 2];
        var s0 = rightRotate(w15, 7) ^ rightRotate(w15, 18) ^ (w15 >>> 3);
        var s1 = rightRotate(w2, 17) ^ rightRotate(w2, 19) ^ (w2 >>> 10);
        var ch = (hash[4] & hash[5]) ^ (~hash[4] & hash[6]);
        var maj = (hash[0] & hash[1]) ^ (hash[0] & hash[2]) ^ (hash[1] & hash[2]);
        var temp1 = hash[7] + (rightRotate(hash[4], 6) ^ rightRotate(hash[4], 11) ^ rightRotate(hash[4], 25)) + ch + k[i] + (w[i] = (i < 16) ? w[i] : (w[i - 16] + s0 + w[i - 7] + s1) | 0);
        var temp2 = (rightRotate(hash[0], 2) ^ rightRotate(hash[0], 13) ^ rightRotate(hash[0], 22)) + maj;
        hash = [(temp1 + temp2) | 0].concat(hash);
        hash[4] = (hash[4] + temp1) | 0;
      }
      for (i = 0; i < 8; i++) hash[i] = (hash[i] + oldHash[i]) | 0;
    }
    for (i = 0; i < 8; i++) {
      for (j = 3; j + 1; j--) {
        var b = (hash[i] >> (j * 8)) & 255;
        result += ((b < 16) ? 0 : '') + b.toString(16);
      }
    }
    return result;
  }

  function hashOf(code) {
    return sha256(String(code).trim().toUpperCase() + SALT);
  }

  function tokenFor(hash) {
    return 'DL_AUTH_V3_' + hash.slice(0, 16) + '_' + hash.slice(-8).toUpperCase();
  }

  function verifyCode(code) {
    if (!code) return { valid: false, message: '请输入激活码' };
    const cleaned = String(code).trim().toUpperCase();
    const h = hashOf(cleaned);

    if (OFFICIAL_HASHES.has(h)) {
      return { valid: true, tier: 'lifetime', token: tokenFor(h), message: '终身商业版激活成功' };
    }
    if (ANNUAL_HASHES.has(h)) {
      return { valid: true, tier: 'annual', token: tokenFor(h), message: '年度会员激活成功（365 天）' };
    }
    if (REPORT_HASHES.has(h)) {
      return { valid: true, tier: 'report', token: tokenFor(h), message: '单次报告已解锁（7 天）' };
    }
    return { valid: false, message: '激活码无效，请检查输入或重新购买' };
  }

  function readLicense() {
    if (typeof localStorage === 'undefined') return null;
    try {
      const raw = localStorage.getItem('dl_license_token');
      if (!raw) return null;
      if (raw.charAt(0) === '{') {
        const j = JSON.parse(raw);
        return j && j.token ? j : null;
      }
      // 兼容 v2：纯 token 字符串
      return { token: raw, tier: 'lifetime', at: Number(localStorage.getItem('dl_license_time') || 0) || Date.now() };
    } catch (e) { return null; }
  }

  function getLicense() {
    const lic = readLicense();
    if (!lic) return null;
    const tier = lic.tier || 'lifetime';
    if (tier === 'annual' && Date.now() - (lic.at || 0) > YEAR) return { token: lic.token, tier: 'annual', at: lic.at, expired: true };
    return lic;
  }

  function isLicensed() {
    const lic = getLicense();
    if (!lic || lic.expired) return false;
    if (lic.tier === 'report') return false;
    return true;
  }

  function activateLicense(token, tier) {
    if (typeof localStorage === 'undefined') return false;
    try {
      localStorage.setItem('dl_license_token', JSON.stringify({ token: token, tier: tier || 'lifetime', at: Date.now() }));
      localStorage.setItem('dl_license_time', String(Date.now()));
      return true;
    } catch (e) { return false; }
  }

  // ---- 单次报告通行证（7 天） ----
  function activateReportPass() {
    if (typeof localStorage === 'undefined') return false;
    try { localStorage.setItem('dl_report_pass', String(Date.now())); return true; } catch (e) { return false; }
  }
  function isReportPass() {
    if (typeof localStorage === 'undefined') return false;
    try {
      const t = Number(localStorage.getItem('dl_report_pass') || 0);
      return t > 0 && (Date.now() - t) < WEEK;
    } catch (e) { return false; }
  }
  function reportPassLeftDays() {
    try {
      const t = Number(localStorage.getItem('dl_report_pass') || 0);
      if (!t) return 0;
      return Math.max(0, Math.ceil((WEEK - (Date.now() - t)) / 864e5));
    } catch (e) { return 0; }
  }

  function revokeLicense() {
    if (typeof localStorage === 'undefined') return;
    try {
      localStorage.removeItem('dl_license_token');
      localStorage.removeItem('dl_license_time');
      localStorage.removeItem('dl_report_pass');
    } catch (e) {}
  }

  return {
    OFFICIAL_HASHES, ANNUAL_HASHES, REPORT_HASHES,
    verifyCode, getLicense, isLicensed, activateLicense,
    activateReportPass, isReportPass, reportPassLeftDays, revokeLicense
  };
});
