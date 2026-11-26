# 🚀 LaunchCheck SaaS — Checklist e Auditoria para Lançamento de Sites

## 👥 Integrantes da Equipe
* Integrante 1: [Nome Completo]
* Integrante 2: [Nome Completo]
* Integrante 3: [Nome Completo]
* Integrante 4: [Nome Completo]

---

## 📌 Projeto Selecionado
**Projeto 17 — SaaS de checklist e auditoria para lançamento de sites**

### Justificativa Técnica da Escolha
A auditoria técnica de sites pré-lançamento (verificação de SSL/HTTPS, tags de SEO, `sitemap.xml` e tempo de resposta) exige requisições externas de rede e processamento que não devem bloquear a experiência do usuário na interface web. 

Essa característica torna o problema ideal para uma **arquitetura orientada a eventos com microsserviços desacoplados**:
1. O **API Gateway** recebe a URL e responde imediatamente ao usuário, publicando a tarefa em uma fila (**RabbitMQ**).
2. Os **Workers de Auditoria** consomem a fila de forma assíncrona e possuem escalabilidade horizontal automática (**HPA no Kubernetes**), multiplicando o número de réplicas conforme a demanda de auditorias aumenta.
3. O **Score Service** isola as regras de negócio de pontuação e geração de recomendações personalizadas por tipo de site.
4. Toda a arquitetura é monitorada em tempo real via **Prometheus** e **Grafana**.

---

## 🏗️ Arquitetura e Diagrama UML (Implantação / Componentes)

```mermaid
flowchart LR
    User([Usuário / Teste de Carga]) -->|HTTP :30080| API[API Gateway<br/>FastAPI]
    API -->|Grava Status| DB[(PostgreSQL)]
    API -->|Publica Tarefa| MQ[[RabbitMQ<br/>Fila de Auditoria]]
    MQ -->|Consome| Worker[Worker de Auditoria<br/>Escalável via HPA 1..5]
    Worker -->|Solicita Nota| Score[Score Service<br/>FastAPI]
    Worker -->|Atualiza Resultado| DB
    Prom[Prometheus] -->|Coleta /metrics| API
    Prom -->|Coleta /metrics| Worker
    Prom -->|Coleta /metrics| Score
    Grafana[Grafana :30030] -->|Consulta| Prom
```

---

## 📁 Estrutura do Repositório

```text
saas-auditoria-sites/
├── api-gateway/          # Interface Web + API REST + Produtor RabbitMQ
├── worker-auditoria/     # Consumidor da fila + Crawler de validação + Métricas
├── score-service/        # Motor de cálculo de pontuação e checklist dinâmico
├── k8s/                  # Manifestos Kubernetes (Infra, Apps, HPA e Observabilidade)
├── observability/        # Configuração de scrape do Prometheus
├── docker-compose.yml    # Orquestração local com Docker Compose
├── load_test.py          # Script de teste de carga para demonstrar HPA
└── README.md
```

---

## ⚙️ Como Executar

### 1. Teste Local com Docker Compose
```bash
docker compose up --build -d
```
* **Aplicação Web:** `http://localhost:8000`
* **RabbitMQ Management:** `http://localhost:15672` (`guest` / `guest`)
* **Prometheus:** `http://localhost:9090`
* **Grafana:** `http://localhost:3000` (`admin` / `admin`)

### 2. Implantação no Kubernetes (Minikube / Docker Desktop)
1. Substitua `SEU_USUARIO` nos arquivos de `k8s/02-apps.yaml` pelo seu usuário do Docker Hub após enviar as imagens:
```bash
docker build -t SEU_USUARIO/api-gateway:v1 ./api-gateway && docker push SEU_USUARIO/api-gateway:v1
docker build -t SEU_USUARIO/worker-auditoria:v1 ./worker-auditoria && docker push SEU_USUARIO/worker-auditoria:v1
docker build -t SEU_USUARIO/score-service:v1 ./score-service && docker push SEU_USUARIO/score-service:v1
```
2. Habilite o metrics-server (se estiver usando Minikube) e aplique os manifestos:
```bash
minikube addons enable metrics-server
kubectl apply -f k8s/
```
* **Aplicação Web (NodePort):** `http://localhost:30080`
* **Prometheus (NodePort):** `http://localhost:30090`
* **Grafana (NodePort):** `http://localhost:30030`

### 3. Teste de Escalabilidade (HPA)
Em um terminal, acompanhe o escalonamento automático:
```bash
kubectl get hpa -w
```
Em outro terminal, execute o script de carga:
```bash
python3 load_test.py
```
