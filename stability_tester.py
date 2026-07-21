import subprocess
import os
import time
from datetime import datetime

CRASH_DIR = "crash_reports"
URL_FILE = "url_list.txt"
TIMEOUT_SECS = 45

if not os.path.exists(CRASH_DIR):
    os.makedirs(CRASH_DIR)

def load_urls():
    if not os.path.exists(URL_FILE):
        return []
    with open(URL_FILE, "r") as f:
        return [line.strip() for line in f if line.strip()]

def main():
    urls = load_urls()
    if not urls:
        print("Nenhuma URL encontrada.")
        return

    iteration = 1
    
    # Loop infinito, pois o objetivo é teste contínuo.
    while True:
        print(f"--- Iniciando iteração {iteration} ---")
        for url in urls:
            print(f"Testando: {url}")
            
            # Matamos instâncias antigas por segurança
            subprocess.run(["killall", "-9", "Ladybird", "WebContent", "RequestServer", "ImageDecoder", "Compositor"], stderr=subprocess.DEVNULL)
            
            command = ["./Build/release/bin/Ladybird", "--headless", "--timeout-multiplier", "3.0", url]
            
            start_time = time.time()
            
            # WSL GPU passthrough environment
            env = os.environ.copy()
            env["LIBGL_ALWAYS_SOFTWARE"] = "0"
            env["MESA_GL_VERSION_OVERRIDE"] = "4.6"
            env["MESA_GLSL_VERSION_OVERRIDE"] = "460"
            env["MESA_D3D12_DEFAULT_ADAPTER_NAME"] = "NVIDIA"

            try:
                result = subprocess.run(command, capture_output=True, text=True, timeout=TIMEOUT_SECS, env=env)
                
                # Checamos o código de saída
                if result.returncode != 0:
                    # Em caso de erro/crash, salvamos o relatório e paramos.
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    report_path = os.path.join(CRASH_DIR, f"crash_{timestamp}.log")
                    
                    with open(report_path, "w") as f:
                        f.write(f"URL: {url}\n")
                        f.write(f"Return Code: {result.returncode}\n")
                        f.write("=== STDOUT ===\n")
                        f.write(result.stdout)
                        f.write("\n=== STDERR ===\n")
                        f.write(result.stderr)
                    
                    print(f"CRASH DETECTADO na URL {url}! Código: {result.returncode}")
                    print(f"Log salvo em: {report_path}")
                    print("Encerrando o loop para análise e refinamento.")
                    return # Interrompe o loop
                    
                else:
                    duration = time.time() - start_time
                    print(f"Sucesso: {url} (Tempo: {duration:.2f}s)")
                    
            except subprocess.TimeoutExpired as e:
                # Timeout não é um crash necessariamente, pode ser só lentidão, mas se preferir investigar, pode logar.
                # Aqui consideramos timeout como um comportamento OK de página pesada.
                print(f"Timeout (>{TIMEOUT_SECS}s): {url}")
                
        iteration += 1

if __name__ == "__main__":
    main()
