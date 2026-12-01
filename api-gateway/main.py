"""API Gateway e interface web do LaunchCheck SaaS.

Responsável por:
- Servir o dashboard web para solicitação e acompanhamento de auditorias;
- Persistir o registro inicial das auditorias no PostgreSQL;
- Publicar tarefas de auditoria na fila durável `audit_queue` do RabbitMQ;
- Expor endpoints de healthcheck (`/health`) e métricas Prometheus (`/metrics`).
"""

import os, json, time
import pika, psycopg2
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI(title="Site Launch Audit SaaS")
# Instrumenta automaticamente métricas HTTP (latência, contagem e status) em /metrics
Instrumentator().instrument(app).expose(app)

RABBIT_URL = os.getenv("RABBIT_URL", "amqp://guest:guest@rabbitmq:5672/")
DB_URL = os.getenv("DB_URL", "postgresql://postgres:postgres@postgres:5432/auditoria")

class AuditRequest(BaseModel):
    """Payload recebido para iniciar uma nova auditoria de site."""
    url: str
    site_type: str = "institucional"

def get_db():
    """Abre e retorna uma conexão com o banco PostgreSQL."""
    return psycopg2.connect(DB_URL)

@app.on_event("startup")
def startup():
    """Garante a criação da tabela `audits` aguardando o PostgreSQL ficar disponível."""
    while True:
        try:
            conn = get_db()
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS audits (
                        id SERIAL PRIMARY KEY,
                        url TEXT,
                        site_type TEXT,
                        status TEXT,
                        score INT,
                        result JSONB
                    );
                """)
            conn.commit()
            conn.close()
            break
        except Exception:
            time.sleep(2)

@app.get("/health")
def health():
    """Endpoint de verificação de saúde utilizado pela livenessProbe do Kubernetes."""
    return {"status": "ok"}

@app.post("/api/auditar")
def create_audit(req: AuditRequest):
    """Registra uma auditoria como PROCESSANDO no banco e publica a tarefa no RabbitMQ."""
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO audits (url, site_type, status) VALUES (%s, %s, %s) RETURNING id",
            (req.url, req.site_type, "PROCESSANDO")
        )
        audit_id = cur.fetchone()[0]
    conn.commit()
    conn.close()

    # Publica a mensagem de forma persistente (delivery_mode=2) em fila durável
    connection = pika.BlockingConnection(pika.URLParameters(RABBIT_URL))
    channel = connection.channel()
    channel.queue_declare(queue="audit_queue", durable=True)
    channel.basic_publish(
        exchange="",
        routing_key="audit_queue",
        body=json.dumps({"id": audit_id, "url": req.url, "site_type": req.site_type}),
        properties=pika.BasicProperties(delivery_mode=2)
    )
    connection.close()
    return {"id": audit_id, "status": "PROCESSANDO"}

@app.get("/api/auditorias")
def list_audits():
    """Retorna as 15 auditorias mais recentes ordenadas por ID decrescente."""
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute("SELECT id, url, site_type, status, score, result FROM audits ORDER BY id DESC LIMIT 15")
        rows = cur.fetchall()
    conn.close()
    return [{"id": r[0], "url": r[1], "site_type": r[2], "status": r[3], "score": r[4], "result": r[5]} for r in rows]

@app.get("/", response_class=HTMLResponse)
def dashboard():
    """Serve a interface HTML do painel LaunchCheck SaaS com polling a cada 3 segundos."""
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>LaunchCheck SaaS - Auditoria de Sites</title>
        <style>
            body { font-family: Arial, sans-serif; max-width: 850px; margin: 40px auto; background: #f4f6f9; }
            .card { background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 6px rgba(0,0,0,0.1); margin-bottom: 20px; }
            input, select, button { padding: 10px; font-size: 15px; margin-right: 8px; }
            button { background: #2563eb; color: white; border: none; border-radius: 4px; cursor: pointer; }
            .badge { padding: 4px 8px; border-radius: 4px; font-weight: bold; }
            .ok { background: #dcfce7; color: #166534; }
            .proc { background: #fef9c3; color: #854d0e; }
        </style>
    </head>
    <body>
        <div class="card">
            <h2>🚀 LaunchCheck SaaS — Auditoria Pré-Lançamento</h2>
            <input id="url" type="text" placeholder="https://example.com" size="35" value="https://example.com"/>
            <select id="type">
                <option value="institucional">Institucional</option>
                <option value="ecommerce">E-commerce</option>
                <option value="blog">Blog</option>
            </select>
            <button onclick="auditar()">Auditar Site</button>
        </div>
        <div class="card">
            <h3>Últimas Auditorias <button onclick="carregar()" style="font-size:12px;padding:5px;">Atualizar</button></h3>
            <div id="lista"></div>
        </div>
        <script>
            async function auditar() {
                const url = document.getElementById('url').value;
                const site_type = document.getElementById('type').value;
                await fetch('/api/auditar', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({url, site_type})
                });
                carregar();
            }
            async function carregar() {
                const res = await fetch('/api/auditorias');
                const data = await res.json();
                document.getElementById('lista').innerHTML = data.map(a => `
                    <div style="border-bottom:1px solid #eee; padding:10px 0;">
                        <strong>#${a.id} - ${a.url}</strong> (${a.site_type})
                        <span class="badge ${a.status === 'CONCLUIDO' ? 'ok' : 'proc'}">${a.status}</span>
                        ${a.score !== null ? `<strong>Nota: ${a.score}/100</strong>` : ''}
                        ${a.result ? `<ul>${a.result.checklist.map(c => `<li><b>${c.item}:</b> [${c.status}] ${c.dica}</li>`).join('')}</ul>` : ''}
                    </div>
                `).join('');
            }
            carregar();
            setInterval(carregar, 3000);
        </script>
    </body>
    </html>
    """
