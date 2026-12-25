"""Tarayıcı testleri: 37 oyunu hızlandırılmış saatle sonuç ekranına kadar oynatır, düzeltilen hataları yeniden dener.

    pip install playwright && python -m playwright install chromium
    python tests/oyunlar.py
"""
import functools, http.server, json, pathlib, sys, threading
from playwright.sync_api import sync_playwright

KOK = pathlib.Path(__file__).resolve().parent.parent
hatalar = []


def kontrol(ad, sonuc, ayrinti=""):
    print(("  geçti  " if sonuc else "  KALDI  ") + ad + (f"  ({ayrinti})" if ayrinti != "" else ""))
    if not sonuc:
        hatalar.append(ad)


class Sessiz(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


sunucu = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Sessiz, directory=str(KOK)))
threading.Thread(target=sunucu.serve_forever, daemon=True).start()
ADRES = f"http://127.0.0.1:{sunucu.server_port}/"

# Sahte saat: zamanlayıcıları, animasyon karelerini ve performance.now()'ı elle ilerletir.
SAAT = """(() => {
  let t = 0, id = 1; const q = new Map();
  performance.now = () => t;
  window.setTimeout = (f, ms = 0) => (q.set(id, { f, at: t + Math.max(0, ms) }), id++);
  window.clearTimeout = window.cancelAnimationFrame = i => { q.delete(i); };
  window.requestAnimationFrame = f => (q.set(id, { f: () => f(t), at: t + 40 }), id++);
  window.ilerle = ms => {
    const son = t + ms;
    for (;;) {
      let k = null, v = null;
      for (const [i, x] of q) if (x.at <= son && (!v || x.at < v.at)) { k = i; v = x; }
      if (!v) break;
      q.delete(k); t = Math.max(t, v.at); v.f();
    }
    t = son;
  };
})()"""

# Bulmaca türü oyunlar çözülür, diğerlerinde bot rastgele seçenek işaretler.
BOT = """window.bot = () => {
  if (!document.querySelector('.play')) return;
  const ad = document.querySelector('.gname').textContent, st = document.querySelector('.stage');
  const tus = k => document.dispatchEvent(new KeyboardEvent('keydown', { key: k, bubbles: true }));
  const rast = a => a[Math.floor(Math.random() * a.length)];
  if (ad.startsWith('Sudoku')) {
    const b = [...st.querySelectorAll('.sc')], i = b.findIndex(x => !x.textContent);
    if (i >= 0) { b[i].click(); tus(String(st.__test[i])); } return;
  }
  if (ad.startsWith('Kelime')) {
    const c = [...document.querySelectorAll('.clues button:not(.done)')];
    if (c.length) document.querySelector('#hintb').click(); return;
  }
  if (ad.startsWith('Labirent')) {
    const { N, best, pos = 0 } = st.__test, i = best.indexOf(pos), n = best[i + 1];
    if (i >= 0 && n != null) tus({ 1: 'ArrowRight', [-1]: 'ArrowLeft', [N]: 'ArrowDown', [-N]: 'ArrowUp' }[n - pos]);
    else tus(rast(['ArrowRight', 'ArrowLeft', 'ArrowDown', 'ArrowUp'])); return;
  }
  if (ad.startsWith('Hanoi')) {
    if (!window.hamle) { window.hamle = []; const n = st.querySelectorAll('.disk').length;
      (function t(k, a, b, c) { if (k) { t(k - 1, a, c, b); hamle.push(a, b); t(k - 1, c, b, a); } })(n, '1', '3', '2'); }
    if (hamle.length) tus(hamle.shift()); return;
  }
  if (ad.startsWith('Sayı Avı')) {
    const s = [...st.querySelectorAll('.sq:not(.done)')].sort((a, b) => a.dataset.v - b.dataset.v)[0]; if (s) s.click(); return;
  }
  const b = [...document.querySelectorAll('.pbody button:not(:disabled):not(#skip), .loc')];
  if (b.length) { const x = rast(b); x.dispatchEvent(new MouseEvent('click', { bubbles: true, detail: 0 })); }
}"""

with sync_playwright() as p:
    tarayici = p.chromium.launch()

    def sayfa(saat=False, **k):
        c = tarayici.new_context(viewport={"width": 390, "height": 844}, service_workers="block", **k)
        c.route("**/*", lambda r: r.continue_() if r.request.url.startswith(ADRES) else r.abort())
        g = c.new_page()
        g.js = []
        g.on("pageerror", lambda e: g.js.append(str(e)))
        g.on("console", lambda m: g.js.append(m.text) if m.type == "error" and "ERR_FAILED" not in m.text else None)
        g.on("dialog", lambda d: d.accept())
        if saat:
            g.add_init_script(SAAT)
        g.goto(ADRES)
        return g

    def basla(g, oyun, seviye=1):
        g.evaluate("([i,l])=>{window.hamle=null;K.S.levels[i]=l;K.S.seen[i]=true;K.home()}", [oyun, seviye])
        g.evaluate("i=>document.querySelector(`[data-play=${i}]`).click()", oyun)
        g.evaluate("document.querySelector('#go').click()")

    print("Oyunlar (en düşük ve en yüksek seviye, sonuç ekranına kadar)")
    g = sayfa(saat=True)
    g.evaluate(BOT)
    oyunlar = g.evaluate("[...document.querySelectorAll('[data-play]')].map(b=>b.dataset.play)")
    kontrol("37 oyun listeleniyor", len(oyunlar) == 37, len(oyunlar))
    for o in oyunlar:
        for sv in (1, 99):
            basla(g, o, sv)
            bitti = g.evaluate("""() => { for (let i = 0; i < 3000; i++) { bot(); ilerle(400);
                if (document.querySelector('main.result')) return true; } return false; }""")
            kayit = g.evaluate("K.S.history[K.S.history.length-1]")
            tamam = bitti and kayit["gameId"] == o and 0 <= kayit["accuracy"] <= 1 and kayit["score"] >= 0 and not g.js
            if sv == 99 or not tamam:
                kontrol(o, tamam, "; ".join(g.js) if g.js else ("" if bitti else f"seviye {sv} bitmedi"))
            g.js.clear()
    for ekran in ("progress", "settings"):
        g.evaluate("e=>document.querySelector(`[data-go=${e}]`).click()", ekran)
    kontrol("ilerleme ve ayarlar ekranı hatasız", not g.js, "; ".join(g.js))

    print("Duraklatma")
    g = sayfa(saat=True)
    basla(g, "hesap")
    g.evaluate("ilerle(5000)")
    once = g.evaluate("getComputedStyle(document.querySelector('.bar i')).transform")
    g.keyboard.press("Escape")
    g.evaluate("ilerle(120000)")
    kontrol("Esc süreyi durdurur ve soruyu gizler", g.evaluate("!!document.querySelector('.play.frozen')")
            and g.evaluate("getComputedStyle(document.querySelector('.stage')).visibility") == "hidden"
            and g.evaluate("getComputedStyle(document.querySelector('.bar i')).transform") == once)
    g.evaluate("document.querySelector('#cont').click()")
    g.evaluate("ilerle(20000)")
    kontrol("devam edince kalan süre korunur", g.evaluate("!!document.querySelector('.play:not(.frozen)')"))
    g.evaluate("ilerle(25000)")
    kontrol("süre sonunda oyun biter", g.evaluate("!!document.querySelector('main.result')"))
    g = sayfa(saat=True)
    basla(g, "rota")
    g.evaluate("ilerle(1000)")
    g.evaluate("Object.defineProperty(document,'hidden',{value:true,configurable:true});document.dispatchEvent(new Event('visibilitychange'))")
    g.evaluate("ilerle(60000)")
    kontrol("sekme değişince oyun kendiliğinden durur", g.locator(".play.frozen").count() == 1 and g.locator(".rc.on").count() == 4)
    g.evaluate("document.querySelector('#cont').click()")
    g.evaluate("ilerle(4500)")
    kontrol("rota kalan süre dolunca kaybolur", g.locator(".rc.on").count() == 0)

    print("Düzeltilen hatalar")
    g = sayfa(reduced_motion="reduce")
    basla(g, "pusula")
    g.wait_for_timeout(1700)
    kontrol("Pusula: hareket azaltma açıkken komutlar görünür",
            g.evaluate("[...document.querySelectorAll('.steps2 span')].every(e=>getComputedStyle(e).opacity==='1')"))
    g = sayfa()
    basla(g, "ton", 5)
    g.evaluate("""()=>{const t=[...document.querySelectorAll('.tc')],r=e=>e.style.background,odd=t.find(e=>t.filter(x=>r(x)===r(e)).length===1);
        t.find(e=>e!==odd).click();odd.click()}""")
    kontrol("Farklı Ton: cevap gösterildikten sonra puan alınmaz", g.inner_text(".score") == "0", g.inner_text(".score"))
    g = sayfa()
    basla(g, "rakam")
    g.evaluate("window.g=[];new MutationObserver(()=>{const c=document.querySelector('.stage .bigch');if(c)g.push(c.textContent)}).observe(document.querySelector('.stage'),{childList:true})")
    g.wait_for_selector(".nk", timeout=20000)
    for d in [*g.evaluate("window.g"), "Backspace"]:
        g.keyboard.press(d)
    g.wait_for_timeout(500)
    kontrol("Rakam Dizisi: eksik cevap doğru sayılmaz", g.inner_text(".score") == "0")
    g = sayfa()
    basla(g, "kule")
    for t in "13" "12" "32" "13" "21" "23" "13":
        g.keyboard.press(t)
    skor = g.inner_text(".score")
    for t in "3113":
        g.keyboard.press(t)
    kontrol("Hanoi: bitince ikinci kez puan alınmaz", g.inner_text(".score") == skor != "0", skor)
    g = sayfa()
    g.evaluate("K.S.settings.cb=false")
    g.click("[data-go=settings]"); g.click("#wipe"); g.click("[data-go=settings]"); g.click("#s2")
    basla(g, "anlam")
    kontrol("Veriler silindikten sonra renk körü modu çalışır", g.locator(".spatial").count() == 1)
    g = sayfa(saat=True)
    basla(g, "paraustu", 7)
    dogru = True
    for _ in range(9):
        m = g.evaluate("[...document.querySelectorAll('.receipt div')].map(d=>[...d.children].map(x=>x.textContent))")
        para = lambda s: round(float(s.replace(" TL", "").replace(",", ".")) * 100)
        ur = sum(para(v) for a, v in m if a not in ("İndirim", "Toplam", "Verilen"))
        ind = next((int(v[1:]) for a, v in m if a == "İndirim"), 0)
        ust = para(next(v for a, v in m if a == "Verilen")) - ur * (100 - ind) / 100
        sec = [para(b) for b in g.evaluate("[...document.querySelectorAll('.opt')].map(b=>b.dataset.v/100+' TL')")]
        if ust not in sec:
            dogru = False
            break
        g.keyboard.press(str(sec.index(ust) + 1))
        g.evaluate("ilerle(2500)")
    kontrol("Para Üstü: indirimli sorunun tam sonucu seçeneklerde", dogru and g.evaluate("K.S") is not None)

    print("Yedekleme")
    g = sayfa()
    g.evaluate("K.S.history.push({id:'r1',userId:'u',gameId:'rota',score:77,accuracy:1,reactionTime:9,level:2,startLevel:1,mistakes:0,timestamp:Date.now(),input:'fare',extra:{}});K.S.levels.rota=4")
    g.click("[data-go=settings]")
    with g.expect_download() as d:
        g.click("#exp")
    yol = d.value.path()
    h = sayfa()
    h.click("[data-go=settings]")
    for beklenen in ("1 yeni kayıt", "0 yeni kayıt"):
        h.set_input_files("#impf", files=[{"name": "y.json", "mimeType": "application/json", "buffer": pathlib.Path(yol).read_bytes()}])
        h.wait_for_function("b=>document.querySelector('#impmsg').textContent.startsWith(b)", arg=beklenen, timeout=5000)
    kontrol("yedek başka tarayıcıya aktarılır", h.evaluate("K.S.history[0].score===77&&K.S.levels.rota===4"))
    h.set_input_files("#impf", files=[{"name": "y.json", "mimeType": "application/json", "buffer": b"bozuk"}])
    h.wait_for_function("document.querySelector('#impmsg').textContent.includes('yedeği değil')", timeout=5000)
    kontrol("bozuk dosya veriyi değiştirmez", h.evaluate("K.S.history.length") == 1)

    print("Çevrimdışı")
    c = tarayici.new_context()
    c.route("**/fonts.g*/**", lambda r: r.abort())
    g = c.new_page()
    g.goto(ADRES)
    g.evaluate("navigator.serviceWorker.ready")
    g.wait_for_function("navigator.serviceWorker.controller")
    c.set_offline(True)
    sunucu.shutdown(); sunucu.server_close()
    g.reload()
    kontrol("bağlantı yokken uygulama açılır", g.locator(".gcard").count() == 37)
    tarayici.close()

print(f"\n{len(hatalar)} test kaldı: {', '.join(hatalar)}" if hatalar else "\nHepsi geçti.")
sys.exit(bool(hatalar))
