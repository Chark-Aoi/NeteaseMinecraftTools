// 解析器单测：合成格、嵌套表、Infobox（新结构）、标题、wikitext
import assert from 'node:assert';
import { htmlToText, extractInfobox, listHeadings, wikitextToText } from '../lib/text.js';

const html = '<div class="mw-parser-output"><table class="wikitable" data-description="合成配方"><tr><th>名称</th><th>合成配方</th></tr>' +
  '<tr><td>石砖</td><td><span class="mcui mcui-Crafting_Table"><span class="mcui-input"><span class="mcui-row"><span class="invslot"></span><span class="searchaux" style="display:none">[[|]]</span><span class="invslot"><span class="invslot-item" title="石头"></span></span><span class="invslot"></span></span></span><span class="mcui-arrow">→</span><span class="mcui-output"><span class="invslot"><span class="invslot-item" title="石砖"></span></span></span></span><span class="searchaux">[[|]]</span></td></tr></table></div>';
const out = htmlToText(html);
assert.ok(out.includes('[合成] · 石头 · → 石砖'), 'crafting grid: ' + out);
assert.ok(!out.includes('[[|]]'), 'searchaux stripped: ' + out);
assert.ok(out.includes('| 名称 | 合成配方 |'), 'table header: ' + out);
assert.ok(out.includes('| --- | --- |'), 'header separator: ' + out);

const nested = '<div class="mw-parser-output"><table class="wikitable" data-description="外层"><tr><td>前</td><td><table class="wikitable" data-description="内层"><tr><td>甲</td><td>乙</td></tr></table></td></tr></table></div>';
const nout = htmlToText(nested);
assert.ok(nout.includes('[表：内层]') && nout.includes('甲') && nout.includes('乙'), 'nested table: ' + nout);

// 合并单元格：rowspan 重复值
const span = '<div class="mw-parser-output"><table class="wikitable"><tr><th>方块</th><th>属性</th><th>值</th></tr><tr><td rowspan="2">石头</td><td>a</td><td>1</td></tr><tr><td>b</td><td>2</td></tr></table></div>';
const sout = htmlToText(span);
assert.ok(sout.includes('| 石头 | a | 1 |') && sout.includes('| 石头 | b | 2 |'), 'rowspan repeated: ' + sout);

// tabber 拆子节
const tab = '<div class="mw-parser-output"><div class="tabber"><div class="tabbertab" data-title="方块"><p>方块内容</p></div><div class="tabbertab" data-title="物品"><p>物品内容</p></div></div></div>';
const tout = htmlToText(tab);
assert.ok(tout.includes('#### 方块') && tout.includes('方块内容') && tout.includes('#### 物品'), 'tabber: ' + tout);

// Infobox 新结构：infobox 容器 + infobox-rows-tabber
const box = '<div class="mw-parser-output"><div class="infobox"><div class="infobox-title">石头</div><div class="infobox-rows-tabber"><div class="tabber"><div class="tabbertab" data-title="方块"><table class="infobox-rows"><tr><th>硬度</th><td>1.5</td></tr></table></div><div class="tabbertab" data-title="物品"><table class="infobox-rows"><tr><th>最大堆叠</th><td>64</td></tr></table></div></div></div></div></div>';
const inf = extractInfobox(box);
assert.ok(inf.length === 1 && inf[0].title === '石头', 'infobox title: ' + JSON.stringify(inf));
assert.ok(inf[0].blocks.some((b) => b.title === '方块' && b.rows.some((r) => r[0] === '硬度' && r[1] === '1.5')), 'infobox rows: ' + JSON.stringify(inf));
assert.ok(inf[0].blocks.some((b) => b.title === '物品' && b.rows.some((r) => r[0] === '最大堆叠' && r[1] === '64')), 'infobox tab rows');

// 标题
const heads = listHeadings('<div class="mw-parser-output"><h2>生成</h2><h3>自然生成</h3></div>');
assert.ok(heads.length === 2 && heads[1].level === 3 && heads[1].title === '自然生成', 'headings: ' + JSON.stringify(heads));

const wt = wikitextToText('== 生成 ==\n石头生成在 [[主世界]]。');
assert.ok(wt.includes('主世界'), 'wikitext: ' + wt);
console.log('text tests passed');
console.log(nout);
