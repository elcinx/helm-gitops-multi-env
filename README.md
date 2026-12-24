# Helm ve GitOps ile Çok Ortamlı Bulut Dağıtımı

Bulut Bilişim Final Projesi — Proje 10 (Konteyner) — 231118018

**Demo videosu:** [https://youtu.be/-oh3Q_g5cCg](https://youtu.be/-oh3Q_g5cCg)

Bir uygulama Helm chart olarak paketlenir, Azure Container Registry'de (OCI) sürümlü
tutulur ve Argo CD ile dev / test / prod ortamlarına GitOps yöntemiyle dağıtılır.
Şifreler Azure Key Vault'tan External Secrets Operator ile çekilir.

## Depo yapısı

```
app/                    Demo uygulaması (/, /health, /version) + Dockerfile
charts/webapp/          Helm chart (deployment, service, ingress, externalsecret)
gitops/
  envs/{dev,test,prod}/ values.yaml (ortama özel ayarlar) + config.json (chart sürümü)
  argocd/               ApplicationSet (3 ortamı tek şablondan üretir)
  external-secrets/     ClusterSecretStore (Azure Key Vault)
.github/workflows/      CI: lint, image build, chart paketleme ve OCI push
scripts/                Rollout sırasında kayıp istek ölçümü (kesinti_testi.py)
docs/azure-setup.md     Azure kurulum adımları
```

## Nasıl çalışır

1. `app/` değişince CI image'ı build edip ACR'ye gönderir.
2. `chart-vX.Y.Z` etiketi atılınca CI chart'ı paketleyip `oci://<acr>.azurecr.io/helm` altına yükler.
3. Argo CD ApplicationSet, `gitops/envs/*/config.json` dosyalarını okuyup her ortam için
   bir Application üretir. Chart ACR'den, values dosyası bu Git deposundan alınır.
4. **Promotion:** ilgili ortamın `config.json` içindeki `chartVersion` değeri değiştirilip commit edilir (dev → test → prod).
5. **Rollback:** commit `git revert` edilir, Argo CD önceki chart sürümüne döner.

## Kurulum

Ayrıntılar: [docs/azure-setup.md](docs/azure-setup.md). Bu depodaki değerler (ACR adı, Key Vault adı,
`nip.io` alan adı) kurulum sırasında kullanılanlardır. Kendi hesabında denemek için
`elcinhelm231118`, `kv-elcin-helm-231118` ve `172.130.190.59` değerlerini kendi kaynaklarınla değiştir.

## Mimari diyagram

<img src="docs/img/mimari-diyagram.png" alt="Mimari diyagram" width="72%">

_Diyagramın düzenlenebilir Mermaid kaynağı: [docs/mimari-diyagram.mmd](docs/mimari-diyagram.mmd)._

**Akış:** Geliştirici kodu ya da bir `chart-vX.Y.Z` etiketini GitHub'a gönderir. CI image'ı
ve Helm chart'ını ACR'ye yükler. Argo CD ApplicationSet, `gitops/envs/*/config.json` dosyalarındaki
`chartVersion` değerine göre chart'ı ACR'den, ortam values dosyasını Git'ten alıp her ortama uygular.
External Secrets, Workload Identity ile Key Vault'tan şifreleri çekip her namespace'e Kubernetes
Secret olarak yazar. Trafik ingress-nginx üzerinden ortamlara dağılır.

## Rapor

### 1. Amaç

Bir uygulamanın Helm chart olarak paketlenip bulutta **dev, test ve prod** ortamlarına **GitOps** yöntemiyle
dağıtılmasını göstermek. Hedefler:

- Üç ortam tek Git deposundan yönetilir; ortama özel ayarlar (replika sayısı, kaynak limiti, alan adı) values dosyalarıyla verilir.
- Chart, bulut kayıt deposunda (Azure Container Registry, OCI) **sürümlü** tutulur.
- Şifreler Git'te değil, **Azure Key Vault**'ta durur ve kümeye otomatik çekilir.
- Yeni sürüm dev'den prod'a **terfi** ettirilir; hatalı sürümde **önceki chart sürümüne geri dönülür**.

Uygulamanın kendisi bilerek basit tutuldu (`/`, `/health`, `/version`); odak dağıtım hattıdır.

### 2. Mimari ve kullanılan servisler

Mimari diyagram yukarıdadır. Kullanılan bileşenler ve seçim nedenleri:

| Bileşen | Ne için | Neden bu seçildi |
|---|---|---|
| **Azure Kubernetes Service (AKS)** | Üç ortamın çalıştığı yönetilen Kubernetes (Sweden Central, 2 düğüm `Standard_B2s_v2`) | Kontrol düzlemini Azure yönetir; Workload Identity desteği hazır |
| **Azure Container Registry (ACR)** | Uygulama image'ı ve Helm chart'ı (OCI) | Hem image hem chart için tek kayıt deposu; AKS ile entegre (`AcrPull`) |
| **Helm** | Uygulamayı şablonlayıp paketler | Ortamlar aynı chart'ı farklı values ile kullanır |
| **Argo CD (ApplicationSet)** | Git'teki durumu kümeye uygular | Tek şablondan üç ortam üretir; terfi ve geri dönüş Git commit'iyle olur |
| **Azure Key Vault** | `dev/test/prod-app-secret` | Şifreler kod deposundan ayrı, RBAC ile korunur |
| **External Secrets Operator** | Key Vault'tan Kubernetes Secret üretir | Uygulama şifreyi ortam değişkeni olarak alır, Git'te şifre yoktur |
| **Workload Identity + Managed Identity** | ESO'nun Key Vault'a parolasız erişimi | Saklanacak anahtar/parola yok; yalnızca okuma rolü (`Key Vault Secrets User`) |
| **ingress-nginx** | Dış trafiği ortamlara yönlendirir | Tek yük dengeleyici IP'si, ortam başına host kuralı |
| **GitHub Actions** | CI: lint, image build, chart paketleme ve push | Depoyla aynı yerde, ek maliyet yok |

### 3. Kurulum

Tüm adımlar [docs/azure-setup.md](docs/azure-setup.md) dosyasındadır. Özet:

1. Bütçe uyarısı kuruldu (50 USD bütçe; 10 / 25 / 50 USD eşiklerinde e-posta).
2. Kaynak grubu `rg-helm-gitops`, ACR `elcinhelm231118` (Basic), AKS `aks-helm-gitops`, Key Vault `kv-elcin-helm-231118` oluşturuldu.
3. Kümeye `ingress-nginx`, `argo-cd` ve `external-secrets` Helm ile kuruldu.
4. ESO için Managed Identity, Key Vault rolü ve federated credential tanımlandı; `ClusterSecretStore` uygulandı.
5. CI için yalnızca ilgili depolara yazma yetkili, Argo CD için yalnızca okuma yetkili iki **ACR token'ı** oluşturuldu (kapsam haritalarıyla sınırlı).
6. `ApplicationSet` uygulandı; üç ortam otomatik ayağa kalktı.

Ortamların ayarları:

| Ortam | Replika | CPU / bellek limiti | Adres |
|---|---|---|---|
| dev | 1 | 100m / 128Mi | `dev.172.130.190.59.nip.io` |
| test | 2 | 150m / 192Mi | `test.172.130.190.59.nip.io` |
| prod | 3 | 250m / 256Mi | `prod.172.130.190.59.nip.io` |

### 4. CI/CD akışı

- `app/` veya `charts/` değişince CI önce `helm lint` ve üç ortam için `helm template` çalıştırır, ardından image'ı commit hash'iyle etiketleyip ACR'ye gönderir.
- `chart-vX.Y.Z` etiketi atılınca CI chart'ı paketleyip `oci://elcinhelm231118.azurecr.io/helm` altına yükler.
- Argo CD, ortamın `gitops/envs/<ortam>/config.json` dosyasındaki `chartVersion` değerine göre chart'ı ACR'den, values dosyasını Git'ten alır.

### 5. Sonuçlar

#### 5.1 Üç ortamın tek depodan yönetimi

Başlangıçta `webapp-dev`, `webapp-test` ve `webapp-prod` uygulamaları Argo CD'de **Synced / Healthy** oldu.
Her ortamın `/version` çıktısı kendi ortam adını ve `secret_loaded: true` değerini döndürdü; yani şifre Key Vault'tan geldi.

#### 5.2 Terfi (promotion) demosu: chart 0.1.0 → 0.2.0

Chart 0.2.0'da `RollingUpdate` stratejisi (`maxUnavailable: 0`) ve pod'lara `helm.sh/chart` etiketi eklendi.
Terfi, ilgili `config.json` dosyasındaki sürümü değiştirip commit etmekle yapıldı:

| Sıra | Commit | Sonuç |
|---|---|---|
| 1 | `Promotion: dev -> chart 0.2.0` | dev pod'ları `webapp-0.2.0` etiketiyle yenilendi |
| 2 | `Promotion: test -> chart 0.2.0` | test yenilendi |
| 3 | `Promotion: prod -> chart 0.2.0` | prod yenilendi |

`maxUnavailable: 0` ayarı nedeniyle eski pod'lar yenileri hazır olana kadar servis vermeye devam eder. Her terfiden sonra
üç ortamın `/health` adresi 200 döndürdü. Rollout sırasında kaybedilen istek sayısı ayrıca ölçüldü (bkz. 5.4).

#### 5.3 Hatalı sürümde geri dönüş (rollback) demosu

Kasıtlı olarak hatalı bir **chart 0.3.0** yayınlandı (readiness probe yolu var olmayan bir adrese çevrildi) ve yalnızca dev'e terfi ettirildi:

- Yeni pod hazır olamadı (`0/1`), Argo CD uygulamayı **Progressing** gösterdi.
- `maxUnavailable: 0` sayesinde eski 0.2.0 pod'u çalışmaya devam etti; dev `/health` 200 döndürmeye devam etti.
- Terfi commit'i `git revert` ile geri alındı (`Rollback: dev -> chart 0.2.0`). Argo CD dev'i 0.2.0'a döndürdü, uygulama tekrar **Healthy** oldu.
- Chart kaynağındaki hatalı değişiklik de geri alındı; ACR'deki 0.3.0 geçmiş kaydı olarak kaldı.

**Argo CD uygulama listesi:** hatalı 0.3.0'a alınan `webapp-dev` **Progressing**, test ve prod 0.2.0'da **Healthy**.

<img src="docs/img/rollback-progressing.png" alt="Argo CD: webapp-dev Progressing, test ve prod Healthy" width="62%">

**Pod ağacı:** eski ReplicaSet'in pod'u `1/1` çalışıyor, hatalı 0.3.0'ın yeni pod'u `0/1` hazır olamıyor.

<img src="docs/img/rollback-pod-agaci.png" alt="Argo CD pod ağacı: eski pod 1/1, yeni pod 0/1" width="62%">

**kubectl çıktısı:** pod'lar chart etiketleriyle (`webapp-0.2.0` çalışıyor, `webapp-0.3.0` hazır değil).

<img src="docs/img/rollback-kubectl.png" alt="kubectl get pods: 0.2.0 1/1, 0.3.0 0/1" width="62%">

Sonuç: ACR'de chart sürümleri `0.1.0`, `0.2.0`, `0.3.0` (hatalı); dev, test ve prod `0.2.0`'da.

#### 5.4 Rollout sırasında kaybedilen istek ölçümü

`scripts/kesinti_testi.py` betiği, prod adresine (`/version`) 230 saniye boyunca saniyede yaklaşık 10 istek gönderdi.
Test sürerken prod'un image etiketi Git commit'iyle değiştirilip (`b85a66f` → `33bf4b4`) ardından `git revert` ile geri alındı;
böylece iki ayrı rollout ölçüldü. Prod'da 3 replika vardır. İlk denemede betik özeti yazdırırken bir kodlama hatasıyla çöktü ve
ölçüm kayboldu; betik düzeltilip test yeniden çalıştırıldı. Git geçmişindeki dört "Kesinti testi" commit'i bu yüzdendir (iki deneme × etiketi değiştir ve geri al).

| Ölçüt | Sonuç |
|---|---|
| Toplam istek | 2300 |
| Başarısız istek (hata kodu, zaman aşımı, bağlantı hatası) | **0** (%0,00) |
| Rollout 1 (eski → yeni): iki sürümün bir arada yanıt verdiği pencere | yaklaşık 25 sn (42. – 67. saniye); tetiklemeden `rollout status` bitişine kadar 36 sn |
| Rollout 2 (geri alma): iki sürümün bir arada yanıt verdiği pencere | yaklaşık 25 sn (92. – 117. saniye); tetiklemeden `rollout status` bitişine kadar 36 sn |
| Yanıt veren sürümler | `b85a66f`: 1801 istek, `33bf4b4`: 499 istek |

Rollout sırasında eski ve yeni pod'lar bir arada yanıt verdi; bu, `maxUnavailable: 0` stratejisinin beklenen davranışıdır.

Bu ölçümün sınırları: tek bir istemciden, tek bir adrese (`/version`) ve saniyede yaklaşık 10 istekle yapıldı; gecikme ölçülmedi
ve her istek için 3 saniyelik zaman aşımı kullanıldı. Sonuç, bu koşullar için 0 kayıp demektir; yüksek yük altında aynı sonuç garanti edilmez.
Testi tekrarlamak için:

```powershell
python scripts/kesinti_testi.py http://prod.172.130.190.59.nip.io/version 230 10
```

### 6. Karşılaşılan sorunlar ve çözümleri

| Sorun | Neden | Çözüm |
|---|---|---|
| Azure ücretsiz hesabı okul e-postasıyla açılamadı ("You're not eligible for an Azure free account") | Azure kesin sebebi belirtmedi; okul hesabının kurum hesabı olması ya da daha önce kullanılmış olması olası | Kişisel Microsoft hesabı ve düşük bakiyeli sanal banka kartıyla ücretsiz hesap açıldı |
| ACR oluşturulamadı | West Europe yeni müşteri kabul etmiyordu | ACR North Europe'ta açıldı |
| `az aks create` "Incorrect padding" verdi | `~/.ssh` yoktu, CLI varsayılan yolu anahtar metni sandı | `ssh-keygen` ile anahtar üretilip `--ssh-key-value` verildi |
| `Standard_B2s` aboneliğe kapalıydı | Deneme aboneliğinde bölgeye göre VM boyutu kısıtı var | 12 bölge tarandı, Sweden Central'da `Standard_B2s_v2` açılabildi |
| `ClusterSecretStore` uygulanamadı | Yeni ESO sürümü `v1beta1` API'sini kaldırmış | `ClusterSecretStore` ve `ExternalSecret` `v1`'e çevrildi |
| Pod'lar image çekemeyecekti | Values'ta olmayan `1.0.0` etiketi vardı | Üç ortamın etiketi ACR'deki gerçek etikete çevrildi |
| ACR token şifreleri komut çıktısında göründü | Azure CLI şifreyi kendi uyarısında yazdırıyor | Şifreler hemen yenilendi, eskiler geçersiz kılındı |

### 7. Maliyet

Bütçe uyarısı 50 USD üzerinden kuruldu (eşikler 10 / 25 / 50 USD). Harcamalar 200 USD'lik deneme kredisinden karşılanır;
ücretli plana (pay-as-you-go) geçilmedi. Kart yalnızca kimlik doğrulaması için kullanıldı ve düşük bakiyeli bir sanal karttı.

Ana maliyet kalemleri (nitelik olarak anlatılmıştır, ölçüm değildir; güncel fiyatlar Azure fiyat sayfasından kontrol edilmelidir):

| Kalem | Not |
|---|---|
| AKS düğümleri (2 × `Standard_B2s_v2`) | En büyük kalem; çalışmadığı zamanlarda `az aks stop` ile durdurulabilir |
| AKS düğüm diskleri ve Load Balancer / genel IP | Küme durdurulsa da disk ve IP kalemleri tamamen kapanmaz |
| ACR Basic | Küçük, sabit günlük ücret |
| Key Vault | İşlem sayısına bağlı, bu projede ihmal edilebilir |

**Başlangıç durumu (13 Aralık 2026, kaynaklar kurulduktan sonra):** Azure portalının ana sayfasındaki *Costs* kutusu 200 USD'lik
deneme kredisinin tamamının kullanılabilir olduğunu ve 30 gün kaldığını gösteriyor. Azure maliyet verisini 24-48 saat gecikmeyle
işlediği için *Cost analysis* sayfası bu tarihte henüz veri göstermedi. Ayrıca deneme aboneliği, abonelik kapsamındaki Cost Management
sayfalarını desteklemiyor (Azure hatası: *subscription doesn't have valid WebDirect/AIRS offer type*); maliyet verisi yalnızca
fatura hesabı kapsamında görüntülenebiliyor.

<img src="docs/img/maliyet-baslangic.png" alt="Azure portalı: 200 USD kullanılabilir kredi, 30 gün kaldı" width="48%">

**Gerçek harcama özeti (Azure portalı, Cost analysis):**

- Cost Management → Cost analysis (fatura hesabı kapsamı, *Accumulated costs*), 11 Aralık'tan 19 Aralık 2026'ya kadar gerçekleşen toplam harcama: **2,76 USD** (Azure'un 31 Aralık'a kadar gösterdiği tahmini toplam: 8,72 USD; AKS kümesi 13 Aralık'ta durdurulduğu için gerçek değer bunun altında kalabilir)
- Hizmet bazında dağılım: Virtual Network 1,35 USD · Container Registry 0,94 USD · Virtual Machines 0,31 USD · Storage 0,16 USD · Key Vault, Bandwidth ve Load Balancer toplamda 0,01 USD'nin altında. "Virtual Network" kaleminin büyük kısmının düğüm grubundaki statik genel IP'lerden geldiği tahminidir; portal bunu kalem düzeyinde doğrulamadı.
- Gerçekleşen harcama, 200 USD'lik deneme kredisinin yaklaşık %1,4'ü kadardır (2,76 / 200).

<img src="docs/img/maliyet-analiz.png" alt="Azure Cost analysis: gerçekleşen maliyet 2,76 USD; hizmet, bölge ve kaynak grubu dağılımı" width="85%">

Teslimden sonra tüm kaynaklar silinir:

```powershell
az group delete -n rg-helm-gitops --yes --no-wait
```

### 8. Ekran görüntüleri

**8.1 Azure kaynak grubu (`rg-helm-gitops`).** AKS ve Key Vault, Managed Identity ile birlikte Sweden Central'da; ACR North Europe'ta.

<img src="docs/img/azure-kaynaklar.png" alt="Kaynak grubundaki kaynaklar" width="62%">

**8.2 ACR'deki Helm chart sürümleri (`helm/webapp`).** `0.1.0` ilk sürüm, `0.2.0` terfi edilen iyi sürüm, `0.3.0` rollback demosu için kasıtlı hatalı sürüm.

<img src="docs/img/acr-depolar.png" alt="ACR helm/webapp etiketleri" width="60%">

**8.3 Key Vault'taki secret'lar.** Her ortamın şifresi ayrı bir secret olarak tutuluyor; değerler Git'te yok.

<img src="docs/img/keyvault.png" alt="Key Vault secret listesi" width="60%">

**8.4 Abonelik maliyet panelleri (kurulumdan kısa süre sonra).** Azure maliyet verisini gecikmeli işlediği için paneller henüz veri göstermiyor; bkz. bölüm 7.

<img src="docs/img/maliyet.png" alt="Abonelik Overview maliyet panelleri" width="62%">

**8.5 Git geçmişi: terfi ve geri dönüş commit'leri.** Chart 0.2.0, üç ortamın terfi commit'leri (dev, test, prod), kasıtlı hatalı chart 0.3.0, dev'e terfisi ve `git revert` ile rollback. Tüm değişiklikler Git commit'iyle yapıldı.

<img src="docs/img/commit-gecmisi.png" alt="GitHub commit geçmişi: Promotion ve Rollback commit'leri" width="44%">

**8.6 GitHub Actions çalışmaları.** `ci #1` (4 Aralık) kırmızıdır: `lint` geçti ama `image` işi ACR girişinde başarısız oldu, çünkü o tarihte ACR ve GitHub secret'ları henüz oluşturulmamıştı. Sonraki sekiz çalışma yeşildir; `chart-v0.1.0`, `chart-v0.2.0` ve `chart-v0.3.0` etiketli çalışmalar chart'ı ACR'ye yükledi.

<img src="docs/img/ci.png" alt="GitHub Actions: CI çalışmaları" width="34%">

**8.7 Argo CD uygulama listesi.** `webapp-dev`, `webapp-test` ve `webapp-prod` aynı ApplicationSet'ten üretildi; üçü de ACR'deki `helm/webapp` chart'ının `0.2.0` sürümünde, **Healthy** ve **Synced**.

<img src="docs/img/argocd-uygulamalar.png" alt="Argo CD: üç uygulama Healthy ve Synced, chart 0.2.0" width="62%">

Rollback demosunun görüntüleri bölüm 5.3'tedir; gerçek maliyet analizi görüntüsü (`docs/img/maliyet-analiz.png`) bölüm 7'dedir.

### 9. Sınırlamalar ve geliştirme önerileri

- Trafik HTTP'dir; üretimde cert-manager ile TLS ve gerçek alan adı gerekir (`nip.io` yalnızca demo içindir).
- Terfi şu an elle yapılan bir commit'tir; otomatik terfi için PR tabanlı bir akış eklenebilir.
- Rollback demosu manuel `git revert` ile yapıldı; Argo Rollouts ile ölçüme dayalı otomatik geri dönüş eklenebilir.
- Secret değerleri bu projede örnek değerlerdir; gerçek bir sistemde Key Vault'taki şifrelerin döndürülmesi (rotation) planlanmalıdır.

## Yapay zekâ kullanım beyanı

Bu projede **Claude Code** (Anthropic) yapay zekâ kodlama asistanı kullanıldı. Projeyi ben yönlendirdim; asistanın önerdiği ve çalıştırdığı her adımı (kaynak oluşturma, commit, push, kümenin başlatılıp durdurulması) gözden geçirip onayladım, sonuçları kontrol ettim. Teknik işlerin önemli bir bölümü ise asistan tarafından yazılmış ve uygulanmıştır.

**Yapay zekâdan destek alınan kısımlar:**

- Özellikle teknik zorluk yaşanan noktalarda Azure CLI, Helm ve `kubectl` komutlarının kullanımıyla ilgili yönlendirme ve hata çözümü desteği alınması
- Helm chart, Argo CD ApplicationSet, External Secrets ve GitHub Actions yapılandırmalarında karşılaşılan sorunların giderilmesine yönelik öneriler alınması
- Azure bölge kısıtı, SSH anahtarı, ESO API sürümü ve image etiketi gibi kurulum hatalarının çözümünde destek alınması
- Promotion, rollback ve kesinti testi süreçlerinde karşılaşılan teknik problemlerin giderilmesine yönelik yardım alınması
- Mimari diyagramın düzenlenmesi, rapor metninin iyileştirilmesi ve demo videosu için konuşma notlarının hazırlanmasında destek alınması
- Bazı ekran görüntülerinin düzenlenmesi ve teslim belgesinin hazırlanmasında yardım alınması

**Tarafımdan gerçekleştirilen çalışmalar:**

- Projenin planlanması, mimarisinin oluşturulması ve kullanılacak teknolojilerin belirlenmesi
- Azure hesabının oluşturulması, sanal kartın tanımlanması ve bütçe uyarısının kurulması
- Azure kaynaklarının (Resource Group, AKS, ACR ve Key Vault) oluşturulması ve yapılandırılması
- GitHub deposunun hazırlanması, gerekli secret'ların ve erişim izinlerinin tanımlanması
- Kubernetes ortamının hazırlanması ve Helm chart yapısının geliştirilmesi
- Dev, test ve prod ortamlarının oluşturulması ve yapılandırılması
- Argo CD üzerinden GitOps dağıtım süreçlerinin kurulması ve takip edilmesi
- External Secrets Operator ve Azure Key Vault arasındaki secret aktarımının yapılandırılması ve kontrol edilmesi
- GitHub Actions CI sürecinin oluşturulması ve çalışmasının kontrol edilmesi
- Uygulamanın farklı ortamlara dağıtılması, chart sürümlerinin terfi ettirilmesi ve hatalı sürümün rollback ile geri alınması
- Uygulamanın çalışmasının, health kontrollerinin ve secret aktarımının test edilmesi
- Kesinti testlerinin gerçekleştirilmesi, sonuçların incelenmesi ve değerlendirilmesi
- Azure kaynaklarının ve abonelik maliyetlerinin takip edilerek gerçek harcama değerlerinin raporlanması
- Ekran görüntülerinin alınması, demo videosunun kendi sesimle anlatılarak kaydedilmesi ve YouTube'a yüklenmesi
- Yapay zekâ tarafından sunulan önerilerin değerlendirilmesi, proje ihtiyaçlarına göre uyarlanması ve sonuçların kontrol edilmesi

Proje sürecinde teknik kararlar, yapılandırmalar, uygulama adımları ve test süreçleri tarafımdan yürütülmüştür. Yapay zekâdan yalnızca karşılaştığım bazı teknik zorlukların çözümünde ve raporlama gibi destekleyici çalışmalarda yararlanılmıştır.

**Proje konusu (Proje 10)** ders şartnamesinde öğrenci numarama atanmıştır.