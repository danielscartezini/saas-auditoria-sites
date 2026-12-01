"""Score Service — motor de cálculo de pontuação e checklist do LaunchCheck SaaS.

Microsserviço stateless responsável por receber os indicadores técnicos coletados
pelo Worker de Auditoria, calcular a nota final (0 a 100) e gerar recomendações
personalizadas conforme o tipo de site (`institucional`, `ecommerce` ou `blog`).
"""

from fastapi import FastAPI
from pydantic import BaseModel
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI(title="Score Service")
# Expõe métricas HTTP padrão para coleta pelo Prometheus em /metrics
Instrumentator().instrument(app).expose(app)

class AuditData(BaseModel):
    """Indicadores técnicos enviados pelo Worker para cálculo da pontuação."""
    url: str
    site_type: str
    has_ssl: bool
    has_title: bool
    has_meta_desc: bool
    has_sitemap: bool
    load_time_ms: float

@app.get("/health")
def health():
    """Endpoint de healthcheck utilizado pela livenessProbe do Kubernetes."""
    return {"status": "ok"}

@app.post("/calculate")
def calculate_score(data: AuditData):
    """Calcula a pontuação (0..100) e monta o checklist dinâmico de pré-lançamento."""
    score = 100
    checklist = []

    # Verificação de HTTPS/SSL (-30 pontos em caso de falha)
    if not data.has_ssl:
        score -= 30
        checklist.append({"item": "Certificado SSL (HTTPS)", "status": "FALHA", "dica": "Ative HTTPS antes do lançamento."})
    else:
        checklist.append({"item": "Certificado SSL (HTTPS)", "status": "OK", "dica": "Configurado corretamente."})

    # Verificação de tags básicas de SEO (-25 pontos se faltar title ou meta description)
    if not data.has_title or not data.has_meta_desc:
        score -= 25
        checklist.append({"item": "SEO Básico (Title/Meta)", "status": "FALHA", "dica": "Adicione tags title e meta description."})
    else:
        checklist.append({"item": "SEO Básico (Title/Meta)", "status": "OK", "dica": "Tags presentes."})

    # Verificação de sitemap.xml (-20 pontos se ausente)
    if not data.has_sitemap:
        score -= 20
        checklist.append({"item": "Arquivo sitemap.xml", "status": "FALHA", "dica": "Gere um sitemap.xml na raiz."})
    else:
        checklist.append({"item": "Arquivo sitemap.xml", "status": "OK", "dica": "Sitemap encontrado."})

    # Verificação de velocidade de resposta (-25 pontos se acima de 1500ms)
    if data.load_time_ms > 1500:
        score -= 25
        checklist.append({"item": "Velocidade de Resposta", "status": "ALERTA", "dica": f"Tempo alto ({data.load_time_ms:.0f}ms). Otimize imagens/cache."})
    else:
        checklist.append({"item": "Velocidade de Resposta", "status": "OK", "dica": f"Rápido ({data.load_time_ms:.0f}ms)."})

    # Itens adicionais de checklist manual conforme o perfil do site
    if data.site_type == "ecommerce":
        checklist.append({"item": "Checklist E-commerce", "status": "PENDENTE", "dica": "Valide gateway de pagamento em produção."})
    elif data.site_type == "blog":
        checklist.append({"item": "Checklist Blog", "status": "PENDENTE", "dica": "Verifique feed RSS e compartilhamento social."})

    return {"url": data.url, "site_type": data.site_type, "score": max(score, 0), "checklist": checklist}
