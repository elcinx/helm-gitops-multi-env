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

Ayrıntılar: [docs/azure-setup.md](docs/azure-setup.md). Bu depodaki değerler (ACR adı, Key Vault adı,
`nip.io` alan adı) kurulum sırasında kullanılanlardır. Kendi hesabında denemek için
`elcinhelm231118`, `kv-elcin-helm-231118` ve `172.130.190.59` değerlerini kendi kaynaklarınla değiştir.

## Mimari diyagram

```mermaid
flowchart TB
    dev["Geliştirici"]
    user["Kullanıcı<br/>dev / test / prod .nip.io"]

    subgraph GH["GitHub"]
        repo["Git deposu<br/>app/ · charts/ · gitops/envs/"]
        ci["GitHub Actions CI<br/>lint · image build · chart paketleme"]
    end

    subgraph AZ["Azure · rg-helm-gitops"]
        acr[("ACR<br/>webapp image<br/>helm/webapp chart 0.1.0 · 0.2.0 · 0.3.0")]

        subgraph AKS["AKS · Sweden Central"]
            argo["Argo CD<br/>ApplicationSet"]
            ing["ingress-nginx"]
            eso["External Secrets<br/>Operator"]
            subgraph NS["Namespace'ler"]
                direction LR
                d["dev<br/>1 replika"]
                t["test<br/>2 replika"]
                p["prod<br/>3 replika"]
                d -->|"terfi"| t -->|"terfi"| p
            end
        end

        mi["Managed Identity<br/>Key Vault Secrets User"]
        kv[("Key Vault<br/>dev / test / prod-app-secret")]
    end

    dev -->|"commit / chart-v* etiketi"| repo
    repo -->|"tetikler"| ci
    ci -->|"docker push · helm push OCI"| acr
    repo -->|"values + chartVersion"| argo
    acr -->|"chart çekilir"| argo
    argo -->|"sync"| NS
    user --> ing --> NS
    eso -->|"Workload Identity"| mi
    mi -->|"secret okur"| kv
    eso -->|"Kubernetes Secret"| NS
```

**Akış:** Geliştirici kodu ya da bir `chart-vX.Y.Z` etiketini GitHub'a gönderir. CI image'ı
ve Helm chart'ını ACR'ye yükler. Argo CD ApplicationSet, `gitops/envs/*/config.json` dosyalarındaki
`chartVersion` değerine göre chart'ı ACR'den, ortam values dosyasını Git'ten alıp her ortama uygular.
External Secrets, Workload Identity ile Key Vault'tan şifreleri çekip her namespace'e Kubernetes
Secret olarak yazar. Trafik ingress-nginx üzerinden ortamlara dağılır.

## Rapor

_TODO: Amaç, mimari, servisler, sonuçlar, maliyet, ekran görüntüleri, harcama özeti._

## Yapay zekâ kullanım beyanı

_TODO: Hangi araçlar hangi kısımlarda kullanıldı._
