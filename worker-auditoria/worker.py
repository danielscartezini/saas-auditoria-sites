import os, json, time, math
import pika, httpx, psycopg2
from bs4 import BeautifulSoup
from prometheus_client import start_http_server, Counter, Histogram

RABBIT_URL = os.getenv("RABBIT_URL", "amqp://guest:guest@rabbitmq:5672/")
DB_URL = os.getenv("DB_URL", "postgresql://postgres:postgres@postgres:5432/auditoria")
SCORE_URL = os.getenv("SCORE_URL", "http://score-service:8001/calculate")

AUDITS_PROCESSED = Counter("audits_processed_total", "Total de sites auditados")
AUDIT_DURATION = Histogram("audit_duration_seconds", "Tempo gasto na auditoria")

def get_db():
    while True:
        try:
            return psycopg2.connect(DB_URL)
        except Exception:
            time.sleep(2)

def init_db():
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

def simulate_cpu_load():
    for i in range(1, 150000):
        math.sqrt(i)

def process_audit(ch, method, properties, body):
    with AUDIT_DURATION.time():
        payload = json.loads(body)
        audit_id = payload["id"]
        url = payload["url"]
        site_type = payload["site_type"]

        simulate_cpu_load()

        has_ssl = url.startswith("https://")
        has_title = False
        has_meta_desc = False
        has_sitemap = False
        load_time_ms = 500.0

        try:
            start = time.time()
            resp = httpx.get(url, timeout=5.0, follow_redirects=True)
            load_time_ms = (time.time() - start) * 1000
            soup = BeautifulSoup(resp.text, "html.parser")
            has_title = bool(soup.title and soup.title.string)
            has_meta_desc = bool(soup.find("meta", attrs={"name": "description"}))

            base_url = url.rstrip("/")
            sm = httpx.get(f"{base_url}/sitemap.xml", timeout=3.0)
            has_sitemap = (sm.status_code == 200)
        except Exception:
            load_time_ms = 2500.0

        score_resp = httpx.post(SCORE_URL, json={
            "url": url,
            "site_type": site_type,
            "has_ssl": has_ssl,
            "has_title": has_title,
            "has_meta_desc": has_meta_desc,
            "has_sitemap": has_sitemap,
            "load_time_ms": load_time_ms
        }, timeout=5.0).json()

        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE audits SET status = %s, score = %s, result = %s WHERE id = %s",
                ("CONCLUIDO", score_resp["score"], json.dumps(score_resp), audit_id)
            )
        conn.commit()
        conn.close()

        AUDITS_PROCESSED.inc()
        ch.basic_ack(delivery_tag=method.delivery_tag)

if __name__ == "__main__":
    start_http_server(8002)
    init_db()
    while True:
        try:
            connection = pika.BlockingConnection(pika.URLParameters(RABBIT_URL))
            channel = connection.channel()
            channel.queue_declare(queue="audit_queue", durable=True)
            channel.basic_qos(prefetch_count=1)
            channel.basic_consume(queue="audit_queue", on_message_callback=process_audit)
            print("Worker aguardando mensagens...")
            channel.start_consuming()
        except Exception as e:
            print(f"Reconectando ao RabbitMQ: {e}")
            time.sleep(3)
