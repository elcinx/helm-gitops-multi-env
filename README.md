# Helm ve GitOps ile Çok Ortamlı Bulut Dağıtımı

Bulut Bilişim Final Projesi — Proje 10 (Konteyner) — 231118018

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

Ayrıntılar: [docs/azure-setup.md](docs/azure-setup.md). `REPLACE_*` yer tutucularını
kendi değerlerinle doldur (`grep -r REPLACE_ .`).

## Mimari diyagram

_TODO (Faz 6)_

## Rapor

_TODO: Amaç, mimari, servisler, sonuçlar, maliyet, ekran görüntüleri, harcama özeti._

## Yapay zekâ kullanım beyanı

_TODO: Hangi araçlar hangi kısımlarda kullanıldı._
