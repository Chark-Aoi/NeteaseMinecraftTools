import test from 'node:test';
import assert from 'node:assert/strict';
import { tokenize, parseFlags, asBool, asString, asInt, oneOf } from '../lib/args.js';

test('tokenize 支持引号与转义', () => {
  assert.deepEqual(tokenize('search "red stone" --limit 3'), ['search', 'red stone', '--limit', '3']);
  assert.deepEqual(tokenize("open 'a b' c"), ['open', 'a b', 'c']);
  assert.deepEqual(tokenize("find #1 'quoted\\'x'"), ['find', '#1', "quoted'x"]);
  assert.deepEqual(tokenize('   '), []);
  assert.throws(() => tokenize('search "oops'), /引号没有闭合/);
});

test('parseFlags 拆位置参数和 --flag', () => {
  const r = parseFlags(['search', '红石', '--limit', '5', '--case-sensitive', '--per-line=false', '--name=a b'], ['case-sensitive', 'per-line']);
  assert.deepEqual(r.positional, ['search', '红石']);
  assert.deepEqual(r.flags, { limit: '5', 'case-sensitive': true, 'per-line': 'false', name: 'a b' });
});

test('parseFlags 布尔 flag 不吞后面的参数', () => {
  const r = parseFlags(['--force', 'tail'], ['force']);
  assert.deepEqual(r.flags, { force: true });
  assert.deepEqual(r.positional, ['tail']);
});

test('asBool 解析真假值', () => {
  assert.equal(asBool(undefined), false);
  assert.equal(asBool('false', true), false);
  assert.equal(asBool('0'), false);
  assert.equal(asBool('off', true), false);
  assert.equal(asBool('true'), true);
  assert.equal(asBool('yes'), true);
  assert.equal(asBool('anything', false), true);
});

test('asString 与 asInt 校验', () => {
  assert.equal(asString(undefined, 'x'), undefined);
  assert.equal(asString('12', 'x'), '12');
  assert.throws(() => asString(true, 'x'), /需要一个值/);
  assert.equal(asInt(undefined, 'limit'), null);
  assert.equal(asInt('5', 'limit', { min: 1, max: 10 }), 5);
  assert.equal(asInt('', 'limit', { fallback: 3 }), 3);
  assert.throws(() => asInt('1.5', 'limit'), /需要整数/);
  assert.throws(() => asInt('abc', 'limit'), /需要整数/);
  assert.throws(() => asInt('0', 'limit', { min: 1 }), /不能小于 1/);
  assert.throws(() => asInt('11', 'limit', { max: 10 }), /不能大于 10/);
  assert.throws(() => asInt(true, 'limit'), /需要一个数字/);
});

test('oneOf 只接受给定值', () => {
  assert.equal(oneOf(undefined, ['a', 'b'], 'type'), undefined);
  assert.equal(oneOf('a', ['a', 'b'], 'type'), 'a');
  assert.throws(() => oneOf('c', ['a', 'b'], 'type'), /只支持：a \/ b/);
});
