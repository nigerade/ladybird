import os
import subprocess
import time
import json
import urllib.request
import urllib.error
import sys

WEBDRIVER_PORT = 4447
WEBDRIVER_URL = f"http://127.0.0.1:{WEBDRIVER_PORT}"

def request_webdriver(method, path, data=None, timeout=30):
    url = f"{WEBDRIVER_URL}{path}"
    headers = {'Content-Type': 'application/json'}
    req = urllib.request.Request(url, data=json.dumps(data).encode('utf-8') if data else None, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        return json.loads(e.read().decode('utf-8'))
    except Exception as e:
        return {"value": {"error": str(e)}}

def test_site(site_url):
    print(f"=== TESTANDO SITE: {site_url} ===")
    webdriver_path = "Build/release/bin/WebDriver"
    
    proc = subprocess.Popen(
        [webdriver_path, f"--port={WEBDRIVER_PORT}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=dict(os.environ, LIBGL_ALWAYS_SOFTWARE="0")
    )
    time.sleep(2)
    
    try:
        caps = {
            "capabilities": {
                "alwaysMatch": {
                    "browserName": "ladybird",
                    "ladybird:headless": True
                }
            }
        }
        res = request_webdriver("POST", "/session", caps)
        if "value" not in res or "sessionId" not in res["value"]:
            print(f"Falha ao criar sessão: {res}")
            return
            
        sid = res["value"]["sessionId"]
        print(f"Sessão criada: {sid}")
        
        t0 = time.time()
        print(f"Iniciando navegação para {site_url}...")
        nav_res = request_webdriver("POST", f"/session/{sid}/url", {"url": site_url}, timeout=35)
        elapsed = time.time() - t0
        print(f"Navegação concluída em {elapsed:.2f}s! Resposta: {nav_res}")
        
        source_res = request_webdriver("GET", f"/session/{sid}/source")
        if "value" in source_res and isinstance(source_res["value"], str):
            html = source_res["value"]
            print(f"Tamanho do HTML retornado: {len(html)} bytes")
            if "Aw, Snap!" in html:
                print("DETECÇÃO: Tela Aw Snap! (WebContent Crash)")
            else:
                title_res = request_webdriver("GET", f"/session/{sid}/title")
                print(f"Título: {title_res.get('value')}")
                
    finally:
        proc.terminate()
        proc.wait()
        stderr_output = proc.stderr.read().decode('utf-8', errors='ignore')
        print("\n=== LOGS DE STDERR DO WEBDRIVER / BROWSER ===")
        print(stderr_output[-2000:]) # Last 2000 chars of logs

if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "https://stackoverflow.com"
    test_site(target)
