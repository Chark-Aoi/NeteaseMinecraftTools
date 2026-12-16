// 命令解析小工具：按 shell 风格分词（支持引号），再拆出位置参数和 --flag。

export function tokenize(input) {
  const s = String(input ?? '');
  const tokens = [];
  let cur = '';
  let has = false;
  let quote = null;
  for (let i = 0; i < s.length; i += 1) {
    const ch = s[i];
    if (quote) {
      if (ch === quote) { quote = null; continue; }
      if (ch === '\\' && s[i + 1] === quote) { cur += quote; i += 1; has = true; continue; }
      cur += ch; has = true;
    } else {
      if (/\s/.test(ch)) {
        if (has) { tokens.push(cur); cur = ''; has = false; }
        continue;
      }
      if (ch === '"' || ch === "'") { quote = ch; has = true; continue; }
      cur += ch; has = true;
    }
  }
  if (quote) throw new Error('引号没有闭合：' + quote);
  if (has) tokens.push(cur);
  return tokens;
}

export function parseFlags(tokens, booleanFlags = []) {
  const bools = new Set(booleanFlags);
  const flags = {};
  const positional = [];
  for (let i = 0; i < tokens.length; i += 1) {
    const t = tokens[i];
    if (t === '--') { positional.push(...tokens.slice(i + 1)); break; }
    if (t.startsWith('--') && t.length > 2) {
      let key = t.slice(2);
      let val;
      const eq = key.indexOf('=');
      if (eq >= 0) { val = key.slice(eq + 1); key = key.slice(0, eq); }
      if (val === undefined) {
        if (bools.has(key)) val = true;
        else if (i + 1 < tokens.length && !tokens[i + 1].startsWith('--')) val = tokens[++i];
        else val = true;
      }
      flags[key] = val;
    } else {
      positional.push(t);
    }
  }
  return { positional, flags };
}

export function asBool(value, fallback = false) {
  if (value === undefined || value === null || value === '') return fallback;
  if (value === true) return true;
  if (value === false) return false;
  const s = String(value).toLowerCase();
  if (s === 'true' || s === '1' || s === 'yes' || s === 'on') return true;
  if (s === 'false' || s === '0' || s === 'no' || s === 'off') return false;
  return true;
}

export function asString(value, name) {
  if (value === undefined || value === null) return undefined;
  if (value === true) throw new Error('--' + name + ' 需要一个值');
  return String(value);
}

export function asInt(value, name, { min = null, max = null, fallback = null } = {}) {
  if (value === undefined || value === null || value === '') return fallback;
  if (value === true) throw new Error('--' + name + ' 需要一个数字');
  const n = Number(value);
  if (!Number.isFinite(n) || !Number.isInteger(n)) throw new Error('--' + name + ' 需要整数：' + value);
  if (min !== null && n < min) throw new Error('--' + name + ' 不能小于 ' + min);
  if (max !== null && n > max) throw new Error('--' + name + ' 不能大于 ' + max);
  return n;
}

export function oneOf(value, allowed, name) {
  if (value === undefined) return undefined;
  if (!allowed.includes(value)) {
    throw new Error('--' + name + ' 只支持：' + allowed.join(' / ') + '（收到：' + value + '）');
  }
  return value;
}
