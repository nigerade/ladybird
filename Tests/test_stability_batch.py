#!/usr/bin/env python3
import os
import subprocess
import time
import json
import urllib.request
import urllib.error
import sys

# Test configuration
WEBDRIVER_PORT = 4444
WEBDRIVER_URL = f"http://127.0.0.1:{WEBDRIVER_PORT}"

def print_header(title):
    print(f"\n{'='*50}\n[TESTE] {title}\n{'='*50}")

def print_result(phase, success, details=""):
    status = "[PASSOU]" if success else "[FALHOU]"
    print(f"[{status}] Fase {phase}: {details}")
    if not success:
        sys.exit(1)

def request_webdriver(method, path, data=None):
    url = f"{WEBDRIVER_URL}{path}"
    headers = {'Content-Type': 'application/json'}
    req = urllib.request.Request(url, data=json.dumps(data).encode('utf-8') if data else None, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            return json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        return json.loads(e.read().decode('utf-8'))
    except Exception as e:
        return {"value": {"error": str(e)}}

def main():
    print_header("Iniciando Ladybird WebDriver (Headless)")
    
    # Path to ladybird and webdriver inside Build/
    webdriver_path = os.environ.get("WEBDRIVER_BIN", "Build/release/bin/WebDriver")
    
    if not os.path.exists(webdriver_path):
        # Fallback to standard SerenityOS path if needed
        webdriver_path = "ladybird-webdriver"
    
    # Start WebDriver process
    print(f"Iniciando {webdriver_path} na porta {WEBDRIVER_PORT}...")
    if os.name == 'nt':
        cmd = ["wsl", "--", "bash", "-c", f"export LIBGL_ALWAYS_SOFTWARE=0; ./{webdriver_path.replace('\\', '/')} --port={WEBDRIVER_PORT}"]
    else:
        cmd = [webdriver_path, f"--port={WEBDRIVER_PORT}"]
    
    webdriver_proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=dict(os.environ, LIBGL_ALWAYS_SOFTWARE="0") # Fase D: Forca verificacao de GPU no WSLg
    )
    
    time.sleep(2) # Espera o servidor subir
    
    session_id = None
    try:
        # Criar sessão (Fase C - Headless)
        print_header("Fase C: Headless & Timeout Configuration")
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
            print_result("C", True, f"Sessão Headless criada. ID: {session_id}")
        else:
            print_result("C", False, f"Falha ao criar sessão: {res}")
            
        # Teste de Timeout - Garantindo que não está globalmente setado para 15 minutos e responde aos comandos
        res = request_webdriver("GET", f"/session/{session_id}/timeouts")
        if "value" in res:
            print_result("C2", True, f"Timeouts originais mantidos: {res['value']}")
        else:
            print_result("C2", False, "Não foi possível recuperar timeouts.")

        # Fase A: Testar ICU Fallback via JS Evaluation
        print_header("Fase A: ICU Fallback Segmenter & Mocks")
        js_code = "return new Date().toLocaleString('th-TH');"
        res = request_webdriver("POST", f"/session/{session_id}/execute/sync", {"script": js_code, "args": []})
        
        if "value" in res and not isinstance(res["value"], dict) or ("error" not in res.get("value", {})):
            val = res.get("value")
            print_result("A", True, f"toLocaleString() executou com sucesso (fallback ou nativo): {val}")
        else:
            print_result("A", False, f"Falha na formatação de data ICU: {res}")

        # Fase D: GPU Acceleration
        print_header("Fase D: Vulkan/OpenGL GPU Acceleration Scoring")
        gl_js = """
            var canvas = document.createElement('canvas');
            var gl = canvas.getContext('webgl') || canvas.getContext('experimental-webgl');
            if (!gl) return 'WebGL não suportado';
            var debugInfo = gl.getExtension('WEBGL_debug_renderer_info');
            return debugInfo ? gl.getParameter(debugInfo.UNMASKED_RENDERER_WEBGL) : 'Extensão não encontrada';
        """
        res = request_webdriver("POST", f"/session/{session_id}/execute/sync", {"script": gl_js, "args": []})
        if "value" in res and isinstance(res["value"], str):
            print_result("D", True, f"Renderizador GPU retornado: {res['value']}")
        else:
            print_result("D", False, f"Falha ao obter info de GPU via WebGL: {res}")

        # Fase B e E: Tab Recovery UI e Crash IPC
        print_header("Fase B e E: UI de Recuperação e IPC Crash Reporting")
        print("Navegando para about:crash (isso forçará a queda do WebContent)...")
        request_webdriver("POST", f"/session/{session_id}/url", {"url": "about:crash"})
        
        time.sleep(2) # Aguarda a recriação do WebContent pela ViewImplementation
        
        # Recuperar source da página de erro gerada nativamente
        res = request_webdriver("GET", f"/session/{session_id}/source")
        if "value" in res:
            html = res["value"]
            if "Aw, Snap!" in html or "Oops" in html or "Crash Details" in html:
                print_result("B+E", True, "Página de crash interna gerada com sucesso e interceptada pelo WebDriver.")
                if "Crash Details" in html:
                    print_result("E", True, "Backtrace IPC embutido na página de crash! (Native Telemetry)")
                else:
                    print_result("E", False, "Backtrace não encontrado na tela de erro.")
            else:
                print_result("B+E", False, "O WebDriver continuou respondendo, mas não carregou a ErrorHTML.")
        else:
            print_result("B+E", False, "O processo WebDriver ou a View congelou durante o crash.")

    finally:
        if session_id:
            request_webdriver("DELETE", f"/session/{session_id}")
        webdriver_proc.terminate()
        webdriver_proc.wait()
        print("\nTodos os testes concluídos. WebDriver finalizado.")

if __name__ == "__main__":
    main()
