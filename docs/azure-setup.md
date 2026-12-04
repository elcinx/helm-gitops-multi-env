# Azure kurulum adımları (PowerShell)

Önce `az login`. Bütçe uyarısını (Portal > Cost Management > Budgets: $10/$25/$50) **ilk iş** kur.
Adlar küresel benzersiz olmalı; `REPLACE_*` değerlerini kendine göre seç.

```powershell
$RG="rg-helm-gitops"; $LOC="westeurope"
$ACR="REPLACE_ACR_NAME"; $AKS="aks-helm-gitops"; $KV="REPLACE_KEYVAULT_NAME"

az group create -n $RG -l $LOC
az acr create -g $RG -n $ACR --sku Basic
az aks create -g $RG -n $AKS --node-count 2 --node-vm-size Standard_B2s `
  --attach-acr $ACR --enable-oidc-issuer --enable-workload-identity --generate-ssh-keys
az aks get-credentials -g $RG -n $AKS

# Key Vault + üç ortamın secret'ı
az keyvault create -g $RG -n $KV --enable-rbac-authorization true
az keyvault secret set --vault-name $KV -n dev-app-secret  --value "dev-gizli-deger"
az keyvault secret set --vault-name $KV -n test-app-secret --value "test-gizli-deger"
az keyvault secret set --vault-name $KV -n prod-app-secret --value "prod-gizli-deger"
```

## Cluster bileşenleri

```powershell
# Ingress
helm upgrade --install ingress-nginx ingress-nginx --repo https://kubernetes.github.io/ingress-nginx `
  -n ingress-nginx --create-namespace

# Argo CD
helm upgrade --install argocd argo-cd --repo https://argoproj.github.io/argo-helm -n argocd --create-namespace

# External Secrets Operator
helm upgrade --install external-secrets external-secrets --repo https://charts.external-secrets.io `
  -n external-secrets --create-namespace
```

## ESO -> Key Vault yetkisi (Workload Identity)

1. Bir Azure AD uygulaması / user-assigned managed identity oluştur, Key Vault üzerinde
   `Key Vault Secrets User` rolünü ver.
2. AKS OIDC issuer ile `system:serviceaccount:external-secrets:external-secrets` için federated credential ekle.
3. `external-secrets` ServiceAccount'una `azure.workload.identity/client-id` annotation'ı ekle
   (ESO Helm değerleri: `serviceAccount.annotations`).
4. `kubectl apply -f gitops/external-secrets/clustersecretstore.yaml`

## Argo CD'ye OCI chart deposunu tanıt

ACR token'ı oluştur, sonra Argo CD'ye OCI Helm repo olarak ekle:

```powershell
argocd repo add REPLACE_ACR_NAME.azurecr.io/helm --type helm --name acr --enable-oci `
  --username <token-adi> --password <token-sifresi>
```

## GitHub ayarları

- Repository variable: `ACR_NAME`
- Repository secrets: `ACR_USERNAME`, `ACR_PASSWORD` (ACR token / service principal)

## Uygulamayı devreye alma

```powershell
kubectl apply -f gitops/argocd/applicationset.yaml
```

## İş bitince temizlik

```powershell
az group delete -n $RG --yes --no-wait
```

Küme çalışmadığı zamanlarda maliyeti düşürmek için: `az aks stop -g $RG -n $AKS` / `az aks start ...`
