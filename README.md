# 🚀 LaunchCheck SaaS — Checklist e Auditoria para Lançamento de Sites

## 👥 Integrantes da Equipe
* **Integrante 1:** Daniel Scartezini
* **Integrante 2:** Lucas Abrantes
* **Integrante 3:** Eduardo Sebben
* **Integrante 4:** Guilherme Soato

---

## 📌 Projeto Selecionado
**Projeto 17 — SaaS de checklist e auditoria para lançamento de sites**

### Descrição do Projeto
O **LaunchCheck SaaS** é uma aplicação web construída em **Python 3.12** com arquitetura de microsserviços conteinerizados em **Docker**, orquestração e escalabilidade horizontal automática em **Kubernetes (HPA)** e observabilidade em tempo real via **Prometheus** e **Grafana**.

O usuário informa a URL de um site e o seu tipo (**Institucional**, **E-commerce** ou **Blog**). A plataforma realiza automaticamente uma auditoria técnica pré-lançamento — verificando protocolo HTTPS/SSL, tags básicas de SEO (`<title>` e `<meta name="description">`), existência de `/sitemap.xml` e tempo de resposta HTTP —, calcula uma nota de **0 a 100** e gera um checklist personalizado com recomendações.

### Motivos e Justificativa Técnica da Escolha
A auditoria técnica de sites exige requisições externas de rede, parsing de HTML e processamento de regras de negócio que podem variar em latência e consumo de CPU, não devendo bloquear a interface do usuário.

Essa característica torna o Projeto 17 ideal para demonstrar os pilares de **DevOps** em ambiente de microsserviços:
1. **Desacoplamento orientado a eventos:** o **API Gateway** registra a solicitação no **PostgreSQL**, publica a tarefa na fila durável do **RabbitMQ** e responde imediatamente ao usuário.
2. **Escalabilidade elástica (Kubernetes HPA):** os **Workers de Auditoria** consomem a fila de forma assíncrona e escalam automaticamente de **1 até 5 réplicas** conforme a utilização de CPU ultrapassa 50%.
3. **Separação de responsabilidades:** o **Score Service** isola o motor de regras de pontuação e recomendações específicas por tipo de site.
4. **Observabilidade completa:** os três microsserviços expõem endpoints `/metrics` coletados pelo **Prometheus** a cada 5 segundos e visualizados no **Grafana**.

---

## 🏗️ Diagramas de Arquitetura em UML

### 1. Diagrama de Implantação e Componentes (UML)

```mermaid
flowchart LR
    User(["«actor»<br/>Usuário / Load Test"])

    subgraph Cluster["«executionEnvironment» Cluster Kubernetes / Rede Docker"]
        subgraph AppLayer["«node» Camada de Microsserviços"]
            API["«microservice»<br/>API Gateway<br/>FastAPI :8000<br/>(NodePort :30080)"]
            Worker["«microservice»<br/>Worker de Auditoria<br/>Python :8002<br/>(Replicas: 1..5)"]
            Score["«microservice»<br/>Score Service<br/>FastAPI :8001"]
            HPA["«autoscaler»<br/>HorizontalPodAutoscaler<br/>CPU Target: 50%"]
        end

        subgraph InfraLayer["«node» Camada de Dados e Mensageria"]
            DB[("«database»<br/>PostgreSQL 16<br/>:5432")]
            MQ[["«message broker»<br/>RabbitMQ 3<br/>AMQP :5672 / UI :15672"]]
        end

        subgraph ObsLayer["«node» Camada de Observabilidade"]
            Prom["«monitoring»<br/>Prometheus<br/>:9090 (NodePort :30090)"]
            Grafana["«dashboard»<br/>Grafana<br/>:3000 (NodePort :30030)"]
        end
    end

    Target(("«external»<br/>Site Auditado<br/>HTTP/HTTPS"))

    User -->|"HTTP REST / Web"| API
    API -->|"INSERT / SELECT (SQL)"| DB
    API -->|"Publish audit_queue (AMQP)"| MQ
    MQ -->|"Consume (prefetch=1)"| Worker
    Worker -->|"GET URL + /sitemap.xml"| Target
    Worker -->|"POST /calculate (HTTP)"| Score
    Worker -->|"UPDATE status/score (SQL)"| DB
    HPA -.->|"Escala 1..5 pods"| Worker

    Prom -->|"Scrape /metrics (5s)"| API
    Prom -->|"Scrape /metrics (5s)"| Worker
    Prom -->|"Scrape /metrics (5s)"| Score
    Grafana -->|"PromQL"| Prom
```

### 2. Diagrama de Sequência — Fluxo Assíncrono de Auditoria (UML)

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuário / Browser
    participant API as API Gateway (:8000)
    participant DB as PostgreSQL (:5432)
    participant MQ as RabbitMQ (audit_queue)
    participant W as Worker Auditoria (:8002)
    participant S as Site Alvo
    participant SC as Score Service (:8001)

    U->>API: POST /api/auditar {url, site_type}
    API->>DB: INSERT INTO audits (status='PROCESSANDO')
    DB-->>API: audit_id
    API->>MQ: Publish {id, url, site_type} (durable)
    API-->>U: 200 OK {id, status: "PROCESSANDO"}

    MQ->>W: Entrega mensagem (basic_consume)
    activate W
    W->>W: simulate_cpu_load() (carga p/ HPA)
    W->>S: GET {url} + GET {url}/sitemap.xml
    S-->>W: HTML + status_code + tempo (ms)
    W->>W: Parse HTML (BeautifulSoup: title e meta description)
    W->>SC: POST /calculate {métricas coletadas}
    SC-->>W: {score: 0..100, checklist: [...]}
    W->>DB: UPDATE audits SET status='CONCLUIDO', score, result
    W->>MQ: basic_ack(delivery_tag)
    deactivate W

    loop Polling a cada 3s
        U->>API: GET /api/auditorias
        API->>DB: SELECT últimas 15 auditorias
        DB-->>API: Registros atualizados
        API-->>U: JSON com status, nota e checklist
    end
```

---

## 📁 Estrutura do Repositório

```text
saas-auditoria-sites/
├── api-gateway/
│   ├── main.py                # Interface Web + API REST + Produtor RabbitMQ + /metrics
│   ├── requirements.txt       # Dependências Python (FastAPI, Uvicorn, Pika, Psycopg2, Prometheus)
│   └── Dockerfile             # Imagem Python 3.12-slim expondo porta 8000
├── worker-auditoria/
│   ├── worker.py              # Consumidor RabbitMQ + Crawler HTTP/HTML + Métricas (:8002)
│   ├── requirements.txt       # Dependências Python (Pika, HTTPX, BeautifulSoup4, Psycopg2, Prometheus)
│   └── Dockerfile             # Imagem Python 3.12-slim expondo porta 8002
├── score-service/
│   ├── main.py                # API de cálculo de pontuação (0..100) e checklist dinâmico + /metrics
│   ├── requirements.txt       # Dependências Python (FastAPI, Uvicorn, Pydantic, Prometheus)
│   └── Dockerfile             # Imagem Python 3.12-slim expondo porta 8001
├── k8s/
│   ├── 01-infra.yaml          # Deployments e Services ClusterIP: PostgreSQL e RabbitMQ
│   ├── 02-apps.yaml           # Deployments, Probes, Resources e Services dos 3 microsserviços
│   ├── 03-hpa.yaml            # HorizontalPodAutoscaler (1 a 5 réplicas em 50% CPU)
│   └── 04-observability.yaml  # ConfigMap, Deployments e Services NodePort: Prometheus e Grafana
├── observability/
│   └── prometheus.yml         # Configuração de scrape a cada 5s dos 3 microsserviços
├── docker-compose.yml         # Orquestração local completa com os 7 serviços
├── load_test.py               # Script de teste de carga (150 requisições simultâneas)
└── README.md                  # Documentação completa do projeto
```

---

## 📚 Documentação do Código e dos Microsserviços

### 1. API Gateway (`api-gateway/main.py`)
Responsável por servir o dashboard web, receber solicitações de auditoria, persistir o estado inicial no PostgreSQL e enfileirar as mensagens no RabbitMQ.

* **Variáveis de ambiente:**
  * `RABBIT_URL` (padrão: `amqp://guest:guest@rabbitmq:5672/`)
  * `DB_URL` (padrão: `postgresql://postgres:postgres@postgres:5432/auditoria`)
* **Inicialização (`startup`):** aguarda a disponibilidade do PostgreSQL em loop de retry e cria automaticamente a tabela `audits`:
  ```sql
  CREATE TABLE IF NOT EXISTS audits (
      id SERIAL PRIMARY KEY,
      url TEXT,
      site_type TEXT,
      status TEXT,
      score INT,
      result JSONB
  );
  ```
* **Endpoints expostos (porta `8000`):**

| Método | Rota | Descrição |
| :--- | :--- | :--- |
| `GET` | `/` | Interface web (HTML/JS) com formulário de auditoria e atualização automática a cada 3s. |
| `POST` | `/api/auditar` | Cria registro com status `PROCESSANDO` e publica tarefa na fila `audit_queue`. |
| `GET` | `/api/auditorias` | Retorna as 15 últimas auditorias ordenadas da mais recente para a mais antiga. |
| `GET` | `/health` | Healthcheck utilizado pela `livenessProbe` do Kubernetes (`{"status": "ok"}`). |
| `GET` | `/metrics` | Métricas HTTP expostas via `prometheus-fastapi-instrumentator`. |

* **Exemplo de requisição (`POST /api/auditar`):**
  ```json
  {
    "url": "https://example.com",
    "site_type": "ecommerce"
  }
  ```

---

### 2. Worker de Auditoria (`worker-auditoria/worker.py`)
Consumidor assíncrono conectado à fila `audit_queue` (com `durable=True` e `prefetch_count=1` para distribuição equilibrada entre réplicas).

* **Variáveis de ambiente:**
  * `RABBIT_URL` (padrão: `amqp://guest:guest@rabbitmq:5672/`)
  * `DB_URL` (padrão: `postgresql://postgres:postgres@postgres:5432/auditoria`)
  * `SCORE_URL` (padrão: `http://score-service:8001/calculate`)
* **Etapas executadas em `process_audit`:**
  1. Mede a duração total da execução no histograma `audit_duration_seconds`.
  2. Executa `simulate_cpu_load()` (150.000 iterações de `math.sqrt`) para gerar carga previsível de CPU e validar o acionamento do HPA sob concorrência.
  3. Verifica se a URL utiliza `https://` (`has_ssl`).
  4. Realiza `GET` real na URL informada via `httpx` (timeout de 5s, seguindo redirecionamentos) e mede o tempo de resposta em milissegundos (`load_time_ms`).
  5. Analisa o HTML retornado com `BeautifulSoup` para validar `<title>` (`has_title`) e `<meta name="description">` (`has_meta_desc`).
  6. Consulta `{url}/sitemap.xml` (timeout de 3s) e verifica retorno HTTP `200` (`has_sitemap`). Em caso de erro de rede/timeout, registra fallback de `load_time_ms = 2500.0`.
  7. Envia os dados coletados ao **Score Service** (`POST /calculate`).
  8. Atualiza a linha correspondente na tabela `audits` para `CONCLUIDO` com `score` e `result` (JSONB), incrementa `audits_processed_total` e envia `basic_ack` ao RabbitMQ.
* **Métricas customizadas (porta `8002`):**
  * `audits_processed_total` *(Counter)* — total acumulado de sites auditados.
  * `audit_duration_seconds` *(Histogram)* — distribuição do tempo de processamento por auditoria.

---

### 3. Score Service (`score-service/main.py`)
Serviço sem estado (*stateless*) que concentra as regras de negócio de cálculo da nota e geração do checklist.

* **Endpoints expostos (porta `8001`):**
  * `POST /calculate` — recebe os indicadores técnicos e retorna `{url, site_type, score, checklist}`.
  * `GET /health` — healthcheck (`{"status": "ok"}`).
  * `GET /metrics` — métricas HTTP para o Prometheus.
* **Critérios de pontuação (base inicial: `100` pontos, mínimo `0`):**

| Critério avaliado | Penalidade | Condição de falha / alerta |
| :--- | :---: | :--- |
| **Certificado SSL (HTTPS)** | `-30` | URL não inicia com `https://` |
| **SEO Básico (`<title>` e `meta description`)** | `-25` | Ausência de `<title>` ou `<meta name="description">` |
| **Arquivo `sitemap.xml`** | `-20` | `{url}/sitemap.xml` não retorna HTTP `200` |
| **Velocidade de Resposta** | `-25` | Tempo de resposta superior a `1500ms` |
| **Checklist específico por tipo** | `0` | Adiciona item `PENDENTE` para `ecommerce` (gateway de pagamento) ou `blog` (feed RSS e compartilhamento social) |

---

### 4. Teste de Carga (`load_test.py`)
Script em Python (biblioteca padrão `urllib.request` + `concurrent.futures.ThreadPoolExecutor`) que dispara **150 requisições `POST` simultâneas** (20 threads concorrentes) contra `http://localhost:30080/api/auditar` para gerar fila no RabbitMQ, elevar o consumo de CPU do `worker-auditoria` e demonstrar o escalonamento horizontal automático do Kubernetes (HPA).

---

## 🐳 Configuração Docker e ☸️ Kubernetes

### Imagens Docker Hub Utilizadas
* **Infraestrutura e Observabilidade (imagens oficiais do Docker Hub):**
  * `postgres:16-alpine`
  * `rabbitmq:3-management-alpine`
  * `prom/prometheus:latest`
  * `grafana/grafana:latest`
* **Imagem base dos microsserviços:** `python:3.12-slim` (em todos os `Dockerfile`s, com instalação via `pip install --no-cache-dir -r requirements.txt`).

### Manifestos Kubernetes (`k8s/`)
* **[`k8s/01-infra.yaml`](k8s/01-infra.yaml):** provisiona os Deployments e Services (`ClusterIP`) do **PostgreSQL** (`5432`) e **RabbitMQ** (`5672` AMQP e `15672` Management), acessíveis internamente pelo DNS do cluster (`postgres` e `rabbitmq`).
* **[`k8s/02-apps.yaml`](k8s/02-apps.yaml):** provisiona `score-service`, `worker-auditoria` e `api-gateway` com:
  * `livenessProbe` HTTP em `/health` no `api-gateway` e `score-service`;
  * `resources.requests` e `resources.limits` (CPU e memória) — requisito obrigatório para o HPA calcular o percentual de utilização de CPU;
  * Exposição do `api-gateway` via `Service` do tipo `NodePort` na porta `30080`.
* **[`k8s/03-hpa.yaml`](k8s/03-hpa.yaml):** configura o `HorizontalPodAutoscaler` (`autoscaling/v2`) mirando o `Deployment/worker-auditoria`, com `minReplicas: 1`, `maxReplicas: 5` e meta de `averageUtilization: 50%` de CPU.
* **[`k8s/04-observability.yaml`](k8s/04-observability.yaml):** cria o `ConfigMap` (`prometheus-config`) montado em `/etc/prometheus`, o `Deployment` + `NodePort` (`30090`) do **Prometheus** e o `Deployment` + `NodePort` (`30030`) do **Grafana**.

---

## 📊 Observabilidade (Prometheus e Grafana)

O arquivo [`observability/prometheus.yml`](observability/prometheus.yml) (replicado no `ConfigMap` do Kubernetes) coleta métricas a cada **5 segundos** dos três jobs:
* `api-gateway:8000/metrics`
* `score-service:8001/metrics`
* `worker-auditoria:8002/metrics`

### Configurando o Dashboard no Grafana
1. Acesse o Grafana (`http://localhost:3000` no Docker Compose ou `http://localhost:30030` no Kubernetes) com login **`admin`** / senha **`admin`**.
2. Vá em **Connections → Data sources → Add data source → Prometheus**.
3. Informe a URL `http://prometheus:9090` e clique em **Save & test**.
4. Crie painéis usando queries PromQL como:
   * `audits_processed_total` (total de auditorias concluídas pelos workers)
   * `rate(audit_duration_seconds_sum[1m]) / rate(audit_duration_seconds_count[1m])` (tempo médio de auditoria)
   * `rate(http_requests_total[1m])` (taxa de requisições por segundo na API)

---

## ⚙️ Como Executar

### 1. Execução Local com Docker Compose
```bash
docker compose up --build -d
```

| Serviço | Endereço Local | Credenciais |
| :--- | :--- | :--- |
| **Aplicação Web (LaunchCheck SaaS)** | `http://localhost:8000` | — |
| **Score Service (Swagger)** | `http://localhost:8001/docs` | — |
| **RabbitMQ Management** | `http://localhost:15672` | `guest` / `guest` |
| **Prometheus** | `http://localhost:9090` | — |
| **Grafana** | `http://localhost:3000` | `admin` / `admin` |

Para encerrar os containers:
```bash
docker compose down
```

### 2. Implantação no Kubernetes (Minikube / Docker Desktop)
1. Faça o build e envie as imagens dos 3 microsserviços para o **Docker Hub**, substituindo `SEU_USUARIO` nos comandos abaixo e no arquivo `k8s/02-apps.yaml`:
```bash
docker build -t SEU_USUARIO/api-gateway:v1 ./api-gateway && docker push SEU_USUARIO/api-gateway:v1
docker build -t SEU_USUARIO/worker-auditoria:v1 ./worker-auditoria && docker push SEU_USUARIO/worker-auditoria:v1
docker build -t SEU_USUARIO/score-service:v1 ./score-service && docker push SEU_USUARIO/score-service:v1
```
2. Habilite o `metrics-server` (necessário para o HPA):
   * **No Minikube:**
     ```bash
     minikube addons enable metrics-server
     ```
   * **No Docker Desktop:**
     ```bash
     kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
     kubectl patch deployment metrics-server -n kube-system --type='json' -p='[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'
     ```
3. Aplique os manifestos Kubernetes e acompanhe os pods:
```bash
kubectl apply -f k8s/
kubectl get pods,svc,hpa
```

| Serviço (Kubernetes NodePort) | Endereço | Credenciais |
| :--- | :--- | :--- |
| **Aplicação Web** | `http://localhost:30080` | — |
| **Prometheus** | `http://localhost:30090` | — |
| **Grafana** | `http://localhost:30030` | `admin` / `admin` |

### 3. Teste de Escalabilidade Automática (HPA)
Em um terminal, monitore o escalonamento do `worker-auditoria` em tempo real:
```bash
kubectl get hpa -w
```
Em outro terminal, execute o script de carga:
```bash
python3 load_test.py
```
O HPA elevará o número de réplicas do `worker-auditoria` (até o máximo de 5 pods) enquanto houver carga acima de 50% de CPU, reduzindo novamente após o processamento da fila.
