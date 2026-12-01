"""Script de teste de carga para demonstrar o escalonamento automático (HPA).

Dispara 150 requisições POST concorrentes (20 threads simultâneas) contra o
API Gateway exposto via NodePort no Kubernetes (`http://localhost:30080/api/auditar`),
gerando fila no RabbitMQ e elevando a CPU do `worker-auditoria` acima de 50%.
"""

import urllib.request
import json
import concurrent.futures

def send_request(i):
    """Envia uma requisição de auditoria e retorna o código de status HTTP."""
    req = urllib.request.Request(
        "http://localhost:30080/api/auditar",
        data=json.dumps({"url": "https://example.com", "site_type": "ecommerce"}).encode(),
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req) as resp:
        return resp.status

if __name__ == "__main__":
    print("Disparando 150 requisições simultâneas...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
        results = list(ex.map(send_request, range(150)))
    print(f"Concluído! Respostas HTTP 200: {results.count(200)}/{len(results)}")
