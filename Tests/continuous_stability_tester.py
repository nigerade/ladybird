#!/usr/bin/env python3
import os
import subprocess
import time
import json
import urllib.request
import urllib.error
import sys
import datetime

# Test configuration
WEBDRIVER_PORT = 4445
WEBDRIVER_URL = f"http://127.0.0.1:{WEBDRIVER_PORT}"
LOG_FILE = os.path.expanduser("~/.ladybird/continuous_test_results.jsonl")

TOP_SITES = [
    "https://google.com",
    "https://wikipedia.org",
    "https://github.com",
    "https://reddit.com",
    "https://news.ycombinator.com",
    "https://stackoverflow.com",
    "https://amazon.com",
    "https://youtube.com",
    "https://bing.com",
    "https://yahoo.com"
]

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

def log_result(site, status, details=""):
    result = {
        "timestamp": datetime.datetime.now().isoformat(),
        "url": site,
        "status": status,
        "details": details
    }
    print(f"[{result['timestamp']}] {site} -> {status} ({details})")
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(result) + "\n")

def main():
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    print(f"Iniciando Continuous Stability Tester.\nLogs sendo gravados em: {LOG_FILE}\n")
    
    webdriver_path = os.environ.get("WEBDRIVER_BIN", "Build/release/bin/WebDriver")
    if not os.path.exists(webdriver_path):
        webdriver_path = "ladybird-webdriver"

    print(f"Iniciando {webdriver_path} na porta {WEBDRIVER_PORT}...")
    webdriver_proc = subprocess.Popen(
        [webdriver_path, "--port", str(WEBDRIVER_PORT)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        env=dict(os.environ, LIBGL_ALWAYS_SOFTWARE="0") 
    )
    
    time.sleep(3) # Espera o servidor subir
    
    session_id = None
    try:
        if webdriver_proc.poll() is not None:
            err = webdriver_proc.stderr.read().decode('utf-8')
            print(f"WebDriver crashou na inicialização! Erro: {err}")
            sys.exit(1)
            
        caps = {
            "capabilities": {
                "alwaysMatch": {
                    "browserName": "ladybird",
                    "ladybird:headless": True
                }
            }
        }
        res = request_webdriver("POST", "/session", caps)
        if "value" in res and "sessionId" in res["value"]:
            session_id = res["value"]["sessionId"]
            print(f"Sessão Headless criada. ID: {session_id}")
        else:
            err = ""
            if webdriver_proc.poll() is not None:
                err = webdriver_proc.stderr.read().decode('utf-8')
            print(f"Falha ao criar sessão WebDriver: {res}\nStderr: {err}")
            sys.exit(1)
            
        print("Entrando no loop infinito de testes... Pressione Ctrl+C para parar.")
        
        cycle = 1
        while True:
            print(f"\n--- Ciclo {cycle} ---")
            for site in TOP_SITES:
                print(f"Testando: {site}")
                
                # Check if WebDriver process is alive, restart if dead
                if webdriver_proc.poll() is not None:
                    print("WebDriver foi encerrado/creshou. Reiniciando processo WebDriver...")
                    webdriver_proc = subprocess.Popen(
                        [webdriver_path, "--port", str(WEBDRIVER_PORT)],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.PIPE,
                        env=dict(os.environ, LIBGL_ALWAYS_SOFTWARE="0") 
                    )
                    time.sleep(3)
                    session_id = None

                # Check if we need to establish/re-establish a session
                if not session_id:
                    caps = {
                        "capabilities": {
                            "alwaysMatch": {
                                "browserName": "ladybird",
                                "ladybird:headless": True
                            }
                        }
                    }
                    res = request_webdriver("POST", "/session", caps)
                    if "value" in res and "sessionId" in res["value"]:
                        session_id = res["value"]["sessionId"]
                    else:
                        print(f"Erro ao criar sessão ({res}). Reiniciando o processo WebDriver para estado limpo...")
                        if webdriver_proc and webdriver_proc.poll() is None:
                            webdriver_proc.terminate()
                            webdriver_proc.wait()
                        webdriver_proc = subprocess.Popen(
                            [webdriver_path, "--port", str(WEBDRIVER_PORT)],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE,
                            env=dict(os.environ, LIBGL_ALWAYS_SOFTWARE="0") 
                        )
                        time.sleep(3)
                        res = request_webdriver("POST", "/session", caps)
                        if "value" in res and "sessionId" in res["value"]:
                            session_id = res["value"]["sessionId"]
                        else:
                            log_result(site, "FATAL", f"Não foi possível reinstanciar sessão após restart: {res}")
                            time.sleep(5)
                            continue

                # Navigate to site
                nav_res = request_webdriver("POST", f"/session/{session_id}/url", {"url": site}, timeout=20)
                
                # Check for WebDriver error / Timeout
                if "value" in nav_res and isinstance(nav_res["value"], dict) and "error" in nav_res["value"]:
                    err = str(nav_res["value"]["error"])
                    log_result(site, "ERROR", err)
                    if any(k in err.lower() for k in ["invalid session id", "no such window", "connection refused", "timed out"]):
                        print(f"Detectado erro de sessão ou timeout ({err}). Resetando sessão WebDriver...")
                        session_id = None
                    continue
                
                # Check page source to see if it crashed
                source_res = request_webdriver("GET", f"/session/{session_id}/source")
                if "value" in source_res and isinstance(source_res["value"], str):
                    html = source_res["value"]
                    if "Aw, Snap!" in html or "Oops" in html or "Crash Details" in html:
                        log_result(site, "CRASH", "IPC Crash Page Detectada")
                    else:
                        title_res = request_webdriver("GET", f"/session/{session_id}/title")
                        title = title_res.get("value", "") if isinstance(title_res.get("value"), str) else ""
                        log_result(site, "SUCCESS", f"Título: {title.strip()}")
                else:
                    err_msg = source_res.get("value", {}).get("error", "") if isinstance(source_res.get("value"), dict) else ""
                    if "invalid session id" in str(err_msg).lower() or "connection refused" in str(err_msg).lower():
                        session_id = None
                    log_result(site, "UNKNOWN_ERROR", f"Não foi possível recuperar source: {err_msg}")
                
                # Wait between requests
                time.sleep(2)
            
            cycle += 1
            
    except KeyboardInterrupt:
        print("\nInterrompido pelo usuário.")
    finally:
        if session_id:
            request_webdriver("DELETE", f"/session/{session_id}")
        webdriver_proc.terminate()
        webdriver_proc.wait()
        print("WebDriver finalizado.")

if __name__ == "__main__":
    main()
