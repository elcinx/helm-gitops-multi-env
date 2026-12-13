"""Rollout sırasında kaybedilen istek sayısını ölçer.

Verilen adrese belirli bir süre boyunca saniyede ~N istek gönderir ve her yanıtı kaydeder.
Test sürerken başka bir terminalden/commit ile ortamın image etiketi ya da chart sürümü
değiştirilir. Sonunda toplam, başarısız istek sayısı ve görülen sürümler yazdırılır.

Kullanım:
    python scripts/kesinti_testi.py http://prod.172.130.190.59.nip.io/version 180 10
                                    <adres>                                   <sn> <istek/sn>
"""
import json
import sys
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

# Windows konsolunda Türkçe karakterler için çıktıyı UTF-8 yap
sys.stdout.reconfigure(encoding="utf-8")

url = sys.argv[1]
sure = float(sys.argv[2]) if len(sys.argv) > 2 else 120
hiz = float(sys.argv[3]) if len(sys.argv) > 3 else 10
zaman_asimi = 3

sonuclar = []  # (zaman, durum, sürüm)


def istek(t0):
    ts = time.time() - t0
    try:
        with urllib.request.urlopen(url, timeout=zaman_asimi) as r:
            govde = json.loads(r.read().decode())
            return ts, r.status, govde.get("version", "?")
    except urllib.error.HTTPError as e:
        return ts, e.code, "-"
    except Exception as e:  # zaman aşımı, bağlantı hatası vb.
        return ts, type(e).__name__, "-"


t0 = time.time()
gelecekler = []
with ThreadPoolExecutor(max_workers=32) as havuz:
    sayac = 0
    while time.time() - t0 < sure:
        gelecekler.append(havuz.submit(istek, t0))
        sayac += 1
        bekle = t0 + sayac / hiz - time.time()
        if bekle > 0:
            time.sleep(bekle)
    sonuclar = [g.result() for g in gelecekler]

sonuclar.sort()
toplam = len(sonuclar)
basarisiz = [s for s in sonuclar if s[1] != 200]
surumler = Counter(s[2] for s in sonuclar if s[1] == 200)

# Her sürümün ilk ve son görüldüğü an. Rollout sırasında eski ve yeni pod'lar bir arada
# çalıştığı için iki sürüm bir süre iç içe görünür; bu pencere rollout süresini gösterir.
gecisler = {}
for ts, durum, surum in sonuclar:
    if durum == 200:
        ilk, _ = gecisler.get(surum, (ts, ts))
        gecisler[surum] = (round(ilk, 1), round(ts, 1))

print(f"Adres            : {url}")
print(f"Süre / hız       : {sure:.0f} sn, ~{hiz:.0f} istek/sn")
print(f"Toplam istek     : {toplam}")
print(f"Başarısız istek  : {len(basarisiz)}  (%{100 * len(basarisiz) / max(toplam, 1):.2f})")
print(f"Görülen sürümler : {dict(surumler)}")
print(f"Sürüm (ilk, son) : {gecisler}")
if basarisiz:
    print("Başarısız istekler (ilk 10):")
    for ts, durum, _ in basarisiz[:10]:
        print(f"  t={ts:.1f}s  durum={durum}")
