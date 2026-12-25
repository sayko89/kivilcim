// Çekirdek testleri: index.html içindeki Core betiğini tarayıcısız çalıştırır.
// node --test tests/core.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8');
const src = html.match(/<script>\s*(\/\* ===== Kıvılcım çekirdek[\s\S]*?)<\/script>/)[1];
const mod = { exports: {} };
new Function('module', src)(mod);
const Core = mod.exports;
const oyun = (startLevel, accuracy) => ({ startLevel, accuracy });

test('puan: seviye ve seriyle artar, seri bonusu 6 adımda durur', () => {
  assert.equal(Core.points(1, 1), 10);
  assert.equal(Core.points(3, 2), 19);
  assert.equal(Core.points(1, 7), 40);
  assert.equal(Core.points(1, 50), 40);
});

test('özet: doğruluk ve tepki süresi', () => {
  const r = Core.summarize({ correct: 3, mistakes: 1, rts: [100, 300], score: 42.4, maxLevel: 2 });
  assert.deepEqual(r, { score: 42, accuracy: 0.75, reactionTime: 200, level: 2, mistakes: 1 });
  assert.equal(Core.summarize({ correct: 0, mistakes: 0, rts: [], score: 0, maxLevel: 1 }).reactionTime, null);
});

test('adaptif zorluk: iki iyi oyun yükseltir, iki kötü oyun düşürür, sınırları aşmaz', () => {
  assert.equal(Core.nextStartLevel(2, [oyun(2, 1)], 8), 2);
  assert.equal(Core.nextStartLevel(2, [oyun(2, 1), oyun(2, 0.95)], 8), 3);
  assert.equal(Core.nextStartLevel(2, [oyun(2, 0.4), oyun(2, 0.5)], 8), 1);
  assert.equal(Core.nextStartLevel(2, [oyun(2, 0.7), oyun(2, 0.8)], 8), 2);
  assert.equal(Core.nextStartLevel(8, [oyun(8, 1), oyun(8, 1)], 8), 8);
  assert.equal(Core.nextStartLevel(1, [oyun(1, 0), oyun(1, 0)], 8), 1);
});

test('adaptif zorluk: seviyeye geri dönünce tek oyun, eski oyunlar yüzünden seviyeyi oynatmaz', () => {
  const h = [oyun(2, 0.5), oyun(2, 0.5), oyun(1, 1), oyun(1, 1), oyun(2, 0.55)];
  assert.equal(Core.nextStartLevel(2, h, 8), 2);
});

test('ayrılma eki', () => {
  assert.deepEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map(Core.fromLevel),
    ["1'den", "2'den", "3'ten", "4'ten", "5'ten", "6'dan", "7'den", "8'den", "9'dan", "10'dan", "11'den", "12'den"]);
});

test('yedek: geçerli kayıtları alır, bozuk ve zararlı olanları atar', () => {
  const iyi = { id: 'r1', gameId: 'rota', score: 10, accuracy: 1, reactionTime: 500, level: 2, startLevel: 1, mistakes: 0, timestamp: 5, input: 'fare', extra: { a: 1, b: '<img>' } };
  const d = Core.parseBackup(JSON.stringify({
    history: [iyi, { ...iyi, gameId: 'yok' }, { ...iyi, score: '<img onerror=x>' }, null, { ...iyi, id: '<b>', input: '<i>' }],
    levels: { rota: 3, yok: 9, ayna: 'x' },
  }), ['rota', 'ayna']);
  assert.equal(d.history.length, 2);
  assert.deepEqual(d.history[0].extra, { a: 1 });
  assert.ok(!JSON.stringify(d).includes('<'));
  assert.deepEqual(d.levels, { rota: 3 });
  for (const kotu of ['', 'merhaba', '[]', '{}', 'null']) assert.equal(Core.parseBackup(kotu, ['rota']), null);
});

test('yedek: aynı kayıtlar iki kez eklenmez, sıra tarihe göredir', () => {
  const a = [{ id: 'x', timestamp: 2 }], b = [{ id: 'y', timestamp: 1 }, { id: 'x', timestamp: 2 }];
  assert.deepEqual(Core.mergeHistory(a, b).map(h => h.id), ['y', 'x']);
});
