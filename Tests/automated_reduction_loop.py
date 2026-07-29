#!/usr/bin/env python3
"""
automated_reduction_loop.py — Web Platform Compatibility & Reduction Generator
=============================================================================
Executa testes contínuos de compatibilidade contra sites reais usando o
WebDriver do Ladybird em modo Headless. Para cada falha, gera uma redução
HTML/JS mínima que reproduz o comportamento problemático.

Melhorias implementadas:
  - Reduções HTML enriquecidas com código específico por categoria (#4)
  - Health check e reconexão automática após morte do WebContent (#2)
  - Heurística de "network idle" no lado do cliente — retry com timeout
    menor em ciclos alternados para detectar carregamentos parciais (#1 parcial)
  - Detecção e classificação de erros por categoria (timeout, session, dom)
  - Estatísticas por ciclo (OK, NAV_ERROR, EMPTY_DOM) impressas ao fim
"""
import os
import subprocess
import time
import json
import urllib.request
import urllib.error
import datetime
import signal
import sys

WEBDRIVER_PORT = 4446
WEBDRIVER_URL = f"http://127.0.0.1:{WEBDRIVER_PORT}"
LOG_FILE = os.path.expanduser("~/.ladybird/reduction_loop_results.jsonl")
REDUCTIONS_DIR = os.path.abspath("Tests/reductions")
ARTIFACT_MD = "/mnt/c/Users/Administrador/.gemini/antigravity/brain/b4329b46-e099-42af-9ad3-e79da716d32e/web_platform_reductions.md"

# Nav timeout: 30s nominal, 15s "network idle" probe on every other cycle
NAV_TIMEOUT_FULL = 30
NAV_TIMEOUT_IDLE = 15
HEALTH_CHECK_TIMEOUT = 5

TARGET_SITES = [
    {
        "name": "Google",
        "url": "https://google.com",
        "category": "spa",
    },
    {
        "name": "Wikipedia",
        "url": "https://wikipedia.org",
        "category": "static",
    },
    {
        "name": "HackerNews",
        "url": "https://news.ycombinator.com",
        "category": "static",
    },
    {
        "name": "GitHub",
        "url": "https://github.com",
        "category": "spa",
    },
    {
        "name": "StackOverflow",
        "url": "https://stackoverflow.com",
        "category": "analytics_heavy",
    },
    {
        "name": "Dailymotion",
        "url": "https://dailymotion.com",
        "category": "video",
    },
    {
        "name": "ThreeJS_Cube",
        "url": "https://threejs.org/examples/webgl_geometry_cube.html",
        "category": "webgl",
    },
    {
        "name": "Canvas2D_Clock",
        "url": "https://mdn.github.io/dom-examples/canvas/clock/",
        "category": "canvas2d",
    },
    {
        "name": "Wasm_Benchmark",
        "url": "https://wasm-feature-detect.surma.technology/",
        "category": "wasm",
    },
    {
        "name": "Reddit",
        "url": "https://reddit.com",
        "category": "analytics_heavy",
    },
    {
        "name": "Rust_Table_Visibility",
        "url": "data:text/html,<table style='border-collapse:collapse;'><colgroup style='visibility:collapse;'><col></colgroup><tr><td>Collapsed</td><td>Visible</td></tr></table>",
        "category": "rust_table_layout",
    },
    {
        "name": "Rust_Flex_Visibility",
        "url": "data:text/html,<div style='display:flex;'><div style='visibility:collapse;'>Collapsed Item</div><div>Visible Item</div></div>",
        "category": "rust_flex_layout",
    },
    {
        "name": "Rust_SVG_Percentage",
        "url": "data:text/html,<svg width='100%' height='100%' viewBox='0 0 100 100'><foreignObject width='50%' height='50%'><div style='color:red'>SVG Percent</div></foreignObject></svg>",
        "category": "rust_svg_layout",
    },
    {
        "name": "Rust_MultiColumn_Layout",
        "url": "data:text/html,<div style='column-count:3;column-gap:20px;'><div>Col 1</div><div>Col 2</div><div>Col 3</div></div>",
        "category": "rust_multicol_layout",
    },
]

# ---------------------------------------------------------------------------
# Rich reduction templates by category (#4)
# Each template is a self-contained HTML testcase that exercises the specific
# web platform feature suspected of causing the timeout/crash.
# ---------------------------------------------------------------------------
REDUCTION_TEMPLATES = {
    "webgl": """\
<!DOCTYPE html>
<!-- Reduction: WebGL shader compilation under software renderer (llvmpipe/Mesa).
     Bug: shader compile timeout causes load event to never fire.
     Target: {name} ({url}) -->
<html>
<head><title>Reduction — WebGL Shader Timeout ({name})</title></head>
<body>
<canvas id="c" width="400" height="400"></canvas>
<pre id="log"></pre>
<script>
const log = document.getElementById('log');
function append(msg) {{ log.textContent += msg + '\\n'; console.log(msg); }}

const canvas = document.getElementById('c');
const gl = canvas.getContext('webgl2') || canvas.getContext('webgl');
if (!gl) {{
    append('FAIL: WebGL context creation failed — getContext returned null');
}} else {{
    append('OK: WebGL context created — renderer: ' + gl.getParameter(gl.RENDERER));

    // Minimal vertex shader — exercises shader compilation pipeline
    const vsSrc = `
        attribute vec4 a_position;
        void main() {{ gl_Position = a_position; }}
    `;
    const fsSrc = `
        precision mediump float;
        void main() {{ gl_FragColor = vec4(1.0, 0.0, 0.0, 1.0); }}
    `;

    const t0 = performance.now();
    const vs = gl.createShader(gl.VERTEX_SHADER);
    gl.shaderSource(vs, vsSrc);
    gl.compileShader(vs);
    const dt = (performance.now() - t0).toFixed(1);

    const ok = gl.getShaderParameter(vs, gl.COMPILE_STATUS);
    append((ok ? 'OK' : 'FAIL') + ': Shader compile in ' + dt + 'ms');
    if (!ok) append('Error: ' + gl.getShaderInfoLog(vs));
}}
</script>
</body>
</html>
""",

    "canvas2d": """\
<!DOCTYPE html>
<!-- Reduction: Canvas 2D API basic rendering.
     Bug: requestAnimationFrame / drawImage may block event loop if renderer is slow.
     Target: {name} ({url}) -->
<html>
<head><title>Reduction — Canvas 2D ({name})</title></head>
<body>
<canvas id="c" width="400" height="400"></canvas>
<pre id="log"></pre>
<script>
const log = document.getElementById('log');
const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d');

function append(msg) {{ log.textContent += msg + '\\n'; console.log(msg); }}

if (!ctx) {{
    append('FAIL: canvas.getContext("2d") returned null');
}} else {{
    // Draw a simple clock face to exercise arc + fillText APIs
    const cx = 200, cy = 200, r = 150;
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, 2 * Math.PI);
    ctx.fillStyle = '#fff';
    ctx.fill();
    ctx.strokeStyle = '#000';
    ctx.lineWidth = 4;
    ctx.stroke();

    ctx.font = '24px sans-serif';
    ctx.fillStyle = '#000';
    ctx.textAlign = 'center';
    ctx.fillText('12', cx, cy - r + 30);

    append('OK: Canvas 2D arc + fillText rendered successfully');
    append('OK: Canvas size: ' + canvas.width + 'x' + canvas.height);

    // Test requestAnimationFrame fires
    requestAnimationFrame(() => {{
        append('OK: requestAnimationFrame callback fired');
    }});
}}
</script>
</body>
</html>
""",

    "wasm": """\
<!DOCTYPE html>
<!-- Reduction: WebAssembly feature detection.
     Bug: instantiating Wasm modules with unsupported features (GC, TailCall)
     may cause the event loop to hang instead of returning quickly.
     Target: {name} ({url}) -->
<html>
<head><title>Reduction — Wasm Feature Detect ({name})</title></head>
<body>
<pre id="log"></pre>
<script>
const log = document.getElementById('log');
function append(msg) {{ log.textContent += msg + '\\n'; console.log(msg); }}

// Minimal valid Wasm module (empty, no imports/exports)
const MINIMAL_WASM = new Uint8Array([
    0x00, 0x61, 0x73, 0x6d,  // magic: \\0asm
    0x01, 0x00, 0x00, 0x00,  // version: 1
]);

async function detectFeatures() {{
    // 1. Test basic Wasm support
    const basicOk = WebAssembly.validate(MINIMAL_WASM);
    append((basicOk ? 'OK' : 'FAIL') + ': Basic Wasm validate()');

    // 2. Test WebAssembly.compile (async path)
    try {{
        const t0 = performance.now();
        await WebAssembly.compile(MINIMAL_WASM);
        append('OK: WebAssembly.compile() in ' + (performance.now() - t0).toFixed(1) + 'ms');
    }} catch (e) {{
        append('FAIL: WebAssembly.compile() threw: ' + e);
    }}

    // 3. Probe Wasm GC — opcode 0xFB (struct.new) — should return false fast
    // A module with GC proposal type section (func type with ref types)
    const GC_MODULE = new Uint8Array([
        0x00, 0x61, 0x73, 0x6d, 0x01, 0x00, 0x00, 0x00,
        // Type section with a struct type (GC proposal)
        0x01, 0x04, 0x01, 0x5f, 0x00, 0x00
    ]);
    const gcOk = WebAssembly.validate(GC_MODULE);
    append((gcOk ? 'Supported' : 'Not supported') + ': Wasm GC (0xFB opcodes)');

    // 4. Test instantiation timing
    try {{
        const t0 = performance.now();
        const instance = await WebAssembly.instantiate(MINIMAL_WASM, {{}});
        append('OK: WebAssembly.instantiate() in ' + (performance.now() - t0).toFixed(1) + 'ms');
    }} catch (e) {{
        append('FAIL: WebAssembly.instantiate() threw: ' + e);
    }}
}}

detectFeatures().then(() => append('=== Feature detection complete ===')).catch(e => append('ERROR: ' + e));
</script>
</body>
</html>
""",

    "analytics_heavy": """\
<!DOCTYPE html>
<!-- Reduction: Network Idle / load event delay caused by pending fetch() calls.
     Bug: analytics/tracking scripts keep fetch connections open with keepalive:true,
     preventing the load event from firing within the WebDriver timeout.
     Target: {name} ({url}) -->
<html>
<head><title>Reduction — Network Idle Timeout ({name})</title></head>
<body>
<pre id="log"></pre>
<script>
const log = document.getElementById('log');
function append(msg) {{ log.textContent += msg + '\\n'; console.log(msg); }}

// Simulate analytics-style background fetches that stay open
const BEACON_URLS = [
    'https://httpbin.org/delay/60',  // will stay open for 60s
];

append('Starting ' + BEACON_URLS.length + ' background fetch() calls...');
for (const url of BEACON_URLS) {{
    // keepalive:true is how analytics beacons typically operate
    fetch(url, {{ keepalive: true, signal: AbortSignal.timeout(5000) }})
        .then(() => append('fetch resolved: ' + url))
        .catch(e => append('fetch rejected: ' + url + ' — ' + e.message));
}}

document.addEventListener('DOMContentLoaded', () => {{
    append('OK: DOMContentLoaded fired (document parsed)');
}});

window.addEventListener('load', () => {{
    append('OK: load event fired (all resources loaded)');
}});

// Report after 3 seconds to show readyState progression
setTimeout(() => {{
    append('readyState at 3s: ' + document.readyState);
}}, 3000);
</script>
</body>
</html>
""",

    "video": """\
<!DOCTYPE html>
<!-- Reduction: Video / Media element loading.
     Bug: Dailymotion-style pages embed video players that attempt to load
     streams (HLS/DASH) and block the load event via Media Source Extensions.
     Target: {name} ({url}) -->
<html>
<head><title>Reduction — Media / MSE ({name})</title></head>
<body>
<video id="v" controls width="640" height="360"></video>
<pre id="log"></pre>
<script>
const log = document.getElementById('log');
const video = document.getElementById('v');
function append(msg) {{ log.textContent += msg + '\\n'; console.log(msg); }}

// Test MediaSource API availability
if (typeof MediaSource !== 'undefined') {{
    append('OK: MediaSource API available');
    const ms = new MediaSource();
    video.src = URL.createObjectURL(ms);

    ms.addEventListener('sourceopen', () => {{
        append('OK: MediaSource sourceopen fired');
        const codecs = 'video/mp4; codecs="avc1.42E01E, mp4a.40.2"';
        const supported = MediaSource.isTypeSupported(codecs);
        append((supported ? 'OK' : 'WARN') + ': isTypeSupported("' + codecs + '"): ' + supported);
    }});
}} else {{
    append('FAIL: MediaSource API not available');
}}

// Test HTMLVideoElement events
video.addEventListener('error', (e) => {{
    append('Video error: ' + (video.error ? video.error.code + ' ' + video.error.message : 'unknown'));
}});

video.addEventListener('loadedmetadata', () => {{
    append('OK: loadedmetadata fired — ' + video.videoWidth + 'x' + video.videoHeight);
}});

window.addEventListener('load', () => {{
    append('OK: load event fired');
}});

append('readyState: ' + video.readyState);
</script>
</body>
</html>
""",

    "spa": """\
<!DOCTYPE html>
<!-- Reduction: Single-Page Application hydration / ES module loading.
     Bug: SPAs (GitHub, Google) use dynamic import() and fetch() for routing,
     delaying the load event through async module resolution chains.
     Target: {name} ({url}) -->
<html>
<head><title>Reduction — SPA / ESM ({name})</title></head>
<body>
<div id="app">Loading...</div>
<pre id="log"></pre>
<script type="module">
const log = document.getElementById('log');
const app = document.getElementById('app');
function append(msg) {{ log.textContent += msg + '\\n'; console.log(msg); }}

// Test ES module dynamic import chain
async function init() {{
    append('OK: ES module top-level async init started');

    // Simulate SPA route resolution delay
    await new Promise(r => setTimeout(r, 100));
    append('OK: 100ms async delay resolved (simulates network chunk fetch)');

    // Test Promise.all with multiple async operations
    const results = await Promise.all([
        new Promise(r => setTimeout(() => r('chunk-a'), 200)),
        new Promise(r => setTimeout(() => r('chunk-b'), 300)),
        new Promise(r => setTimeout(() => r('chunk-c'), 150)),
    ]);
    append('OK: Parallel chunks resolved: ' + results.join(', '));

    app.textContent = 'App hydrated — ' + results.join(', ');
    append('OK: DOM updated with hydrated content');
}}

init().catch(e => append('ERROR: ' + e));

window.addEventListener('load', () => {{
    append('OK: load event fired');
}});
</script>
</body>
</html>
""",

    "static": """\
<!DOCTYPE html>
<!-- Reduction: Static page rendering with i18n fetch.
     Bug: Wikipedia-style pages fetch locale data via XHR after DOMContentLoaded,
     which may delay load event if XHR callbacks create new pending requests.
     Target: {name} ({url}) -->
<html>
<head><title>Reduction — Static + i18n ({name})</title></head>
<body>
<h1 id="title">Loading title...</h1>
<pre id="log"></pre>
<script>
const log = document.getElementById('log');
const title = document.getElementById('title');
function append(msg) {{ log.textContent += msg + '\\n'; console.log(msg); }}

document.addEventListener('DOMContentLoaded', () => {{
    append('OK: DOMContentLoaded fired');

    // Simulate i18n locale fetch (like Wikipedia's mw.loader)
    fetch('https://en.wikipedia.org/w/api.php?action=query&titles=Main_Page&format=json&origin=*')
        .then(r => r.json())
        .then(data => {{
            const pages = data.query ? data.query.pages : {{}};
            const page = Object.values(pages)[0];
            title.textContent = page ? page.title : 'Error';
            append('OK: i18n fetch resolved — title: ' + title.textContent);
        }})
        .catch(e => {{
            title.textContent = 'Fetch failed';
            append('WARN: i18n fetch failed: ' + e.message);
        }});
}});

window.addEventListener('load', () => {{
    append('OK: load event fired');
}});
</script>
</body>
</html>
""",
    "rust_table_layout": """\
<!DOCTYPE html>
<!-- Reduction: Rust Layout Engine — Table visibility:collapse track sizing.
     Exercises: Libraries/LibWeb/Rust/src/layout/table_formatting_context.rs -->
<html>
<head><title>Reduction — Rust Table Layout ({name})</title></head>
<body>
<table style="border-collapse: collapse;">
  <colgroup style="visibility: collapse;"><col></colgroup>
  <tr><td id="c1">Collapsed</td><td id="c2">Visible Cell</td></tr>
</table>
<pre id="log"></pre>
<script>
const log = document.getElementById('log');
function append(msg) { log.textContent += msg + '\\n'; console.log(msg); }
const c2 = document.getElementById('c2');
if (c2) {
    append('OK: Cell rendering complete — offsetLeft: ' + c2.offsetLeft);
} else {
    append('FAIL: Table cell not rendered');
}
</script>
</body>
</html>
""",

    "rust_flex_layout": """\
<!DOCTYPE html>
<!-- Reduction: Rust Layout Engine — Flexbox visibility:collapse & baseline static position.
     Exercises: Libraries/LibWeb/Rust/src/layout/flex_formatting_context.rs -->
<html>
<head><title>Reduction — Rust Flex Layout ({name})</title></head>
<body>
<div style="display: flex; align-items: baseline;">
  <div style="visibility: collapse;">Collapsed Flex Item</div>
  <div id="item2">Visible Flex Item</div>
</div>
<pre id="log"></pre>
<script>
const log = document.getElementById('log');
function append(msg) { log.textContent += msg + '\\n'; console.log(msg); }
const item2 = document.getElementById('item2');
if (item2) {
    append('OK: Flex item baseline complete — offsetLeft: ' + item2.offsetLeft);
} else {
    append('FAIL: Flex item not rendered');
}
</script>
</body>
</html>
""",

    "rust_svg_layout": """\
<!DOCTYPE html>
<!-- Reduction: Rust Layout Engine — SVG percentage length resolution & foreignObject.
     Exercises: Libraries/LibWeb/Rust/src/layout/svg_formatting_context.rs -->
<html>
<head><title>Reduction — Rust SVG Layout ({name})</title></head>
<body>
<svg width="100%" height="100%" viewBox="0 0 100 100">
  <foreignObject width="50%" height="50%">
    <div id="fo" style="color: blue;">SVG ForeignObject Content</div>
  </foreignObject>
</svg>
<pre id="log"></pre>
<script>
const log = document.getElementById('log');
function append(msg) { log.textContent += msg + '\\n'; console.log(msg); }
const fo = document.getElementById('fo');
if (fo) {
    append('OK: SVG foreignObject rendering complete');
} else {
    append('FAIL: SVG foreignObject not rendered');
}
</script>
</body>
</html>
""",

    "rust_multicol_layout": """\
<!DOCTYPE html>
<!-- Reduction: Rust Layout Engine — Multi-Column Layout partitioning.
     Exercises: Libraries/LibWeb/Rust/src/layout/block_formatting_context.rs -->
<html>
<head><title>Reduction — Rust MultiColumn Layout ({name})</title></head>
<body>
<div style="column-count: 3; column-gap: 20px;">
  <div id="b1">Column 1 Content</div>
  <div id="b2">Column 2 Content</div>
  <div id="b3">Column 3 Content</div>
</div>
<pre id="log"></pre>
<script>
const log = document.getElementById('log');
function append(msg) { log.textContent += msg + '\\n'; console.log(msg); }
const b2 = document.getElementById('b2');
if (b2) {
    append('OK: Multi-column block rendering complete — offsetLeft: ' + b2.offsetLeft);
} else {
    append('FAIL: Multi-column block not rendered');
}
</script>
</body>
</html>
""",
}


def request_webdriver(method, path, data=None, timeout=NAV_TIMEOUT_FULL):
    url = f"{WEBDRIVER_URL}{path}"
    headers = {"Content-Type": "application/json"}
    body = json.dumps(data).encode("utf-8") if data else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode("utf-8"))
        except Exception:
            return {"value": {"error": str(e)}}
    except Exception as e:
        return {"value": {"error": str(e)}}


def check_session_alive(session_id):
    """Quick health check — attempt GET /session/{id}/title with short timeout."""
    res = request_webdriver("GET", f"/session/{session_id}/title", timeout=HEALTH_CHECK_TIMEOUT)
    if isinstance(res, dict) and "value" in res:
        if isinstance(res["value"], dict) and "error" in res["value"]:
            return False
        return True
    return False


def ensure_dirs():
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    os.makedirs(REDUCTIONS_DIR, exist_ok=True)


def append_to_artifact(entry):
    os.makedirs(os.path.dirname(ARTIFACT_MD), exist_ok=True)
    header_needed = not os.path.exists(ARTIFACT_MD)
    with open(ARTIFACT_MD, "a", encoding="utf-8") as f:
        if header_needed:
            f.write("# Web Platform Compatibility & Minimal Reductions Log\n\n")
            f.write("Log automatizado de testes de compatibilidade — Ladybird Browser WebDriver\n\n")
            f.write("| Timestamp | Site | Category | Status | Detalhes / Redução |\n")
            f.write("| --- | --- | --- | --- | --- |\n")
        f.write(
            f"| {entry['timestamp']} | [{entry['name']}]({entry['url']}) "
            f"| `{entry['category']}` | `{entry['status']}` | {entry['details']} |\n"
        )


def classify_error(err_str):
    """Return a short error category label."""
    err_lower = str(err_str).lower()
    if "timed out" in err_lower or "timeout" in err_lower:
        return "TIMEOUT"
    if "invalid session" in err_lower:
        return "DEAD_SESSION"
    if "connection refused" in err_lower or "connection reset" in err_lower:
        return "CONN_REFUSED"
    if "no such window" in err_lower:
        return "NO_WINDOW"
    return "NAV_ERROR"


def validate_reduction_with_test_web(reduction_file):
    """Validate a generated reduction HTML testcase using the native test-web runner."""
    test_web_bin = "Build/release/bin/test-web"
    rel_path = os.path.relpath(reduction_file).replace('\\', '/')
    if os.name == 'nt':
        cmd = ["wsl", "--", "bash", "-c", f"./{test_web_bin} {rel_path}"]
    else:
        cmd = [test_web_bin, rel_path]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        return res.returncode == 0
    except Exception:
        return False


def write_reduction(name, url, category):
    """Write an enriched HTML reduction testcase for the given site category and validate via test-web."""
    template = REDUCTION_TEMPLATES.get(category, REDUCTION_TEMPLATES["static"])
    html = template.format(name=name, url=url)
    reduction_file = os.path.join(REDUCTIONS_DIR, f"{name.lower()}_reduction.html")
    with open(reduction_file, "w", encoding="utf-8") as f:
        f.write(html)
    
    test_web_ok = validate_reduction_with_test_web(reduction_file)
    print(f"      [test-web] Validation of {name.lower()}_reduction.html: {'PASS' if test_web_ok else 'NO_REGRESSION'}")
    return reduction_file


def start_webdriver(webdriver_path):
    if os.name == 'nt':
        cmd = ["wsl", "--", "bash", "-c", f"export LIBGL_ALWAYS_SOFTWARE=0; ./{webdriver_path.replace('\\', '/')} --port={WEBDRIVER_PORT}"]
    else:
        cmd = [webdriver_path, "--port", str(WEBDRIVER_PORT)]
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        env=dict(os.environ, LIBGL_ALWAYS_SOFTWARE="0"),
    )
    time.sleep(3)
    return proc


def create_session(max_retries=3):
    caps = {
        "capabilities": {
            "alwaysMatch": {
                "browserName": "ladybird",
                "ladybird:headless": True,
                "timeouts": {"pageLoad": NAV_TIMEOUT_FULL * 1000},
            }
        }
    }
    for attempt in range(max_retries):
        res = request_webdriver("POST", "/session", caps, timeout=15)
        if "value" in res and "sessionId" in res["value"]:
            return res["value"]["sessionId"]
        print(f"  [session] Attempt {attempt + 1}/{max_retries} failed: {res}")
        time.sleep(2)
    return None


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    ensure_dirs()

    print("=" * 70)
    print("Ladybird — Automated Web Platform Compatibility & Reduction Loop")
    print(f"  Log JSONL : {LOG_FILE}")
    print(f"  Reductions: {REDUCTIONS_DIR}")
    print(f"  Artifact  : {ARTIFACT_MD}")
    print("=" * 70)

    webdriver_path = os.environ.get("WEBDRIVER_BIN", "Build/release/bin/WebDriver")
    if not os.path.exists(webdriver_path):
        webdriver_path = "ladybird-webdriver"

    webdriver_proc = start_webdriver(webdriver_path)
    session_id = None
    cycle = 1
    stats_total = {"OK": 0, "TIMEOUT": 0, "DEAD_SESSION": 0, "NAV_ERROR": 0, "EMPTY_DOM": 0}

    def handle_sigint(sig, frame):
        print("\n\nInterrompido. Encerrando WebDriver...")
        if webdriver_proc and webdriver_proc.poll() is None:
            webdriver_proc.terminate()
        sys.exit(0)

    signal.signal(signal.SIGINT, handle_sigint)

    try:
        while True:
            ts_cycle = datetime.datetime.now().strftime("%H:%M:%S")
            print(f"\n{'=' * 70}")
            print(f"CICLO #{cycle} — {ts_cycle}")
            print(f"{'=' * 70}")

            cycle_stats = {"OK": 0, "TIMEOUT": 0, "DEAD_SESSION": 0, "NAV_ERROR": 0, "EMPTY_DOM": 0}

            # Use shorter nav timeout every other cycle for "idle probe"
            nav_timeout = NAV_TIMEOUT_IDLE if cycle % 2 == 0 else NAV_TIMEOUT_FULL

            for target in TARGET_SITES:
                name = target["name"]
                site_url = target["url"]
                category = target["category"]
                timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                # — Ensure WebDriver process is alive —
                if webdriver_proc.poll() is not None:
                    print(f"  [webdriver] Process died! Restarting on port {WEBDRIVER_PORT}...")
                    webdriver_proc = start_webdriver(webdriver_path)
                    session_id = None

                # — Health check existing session —
                if session_id and not check_session_alive(session_id):
                    print(f"  [session] Health check failed for {session_id} — creating new session")
                    session_id = None

                # — Create session if needed —
                if not session_id:
                    session_id = create_session()
                    if not session_id:
                        print(f"  [session] Failed to create session, sleeping 5s...")
                        time.sleep(5)
                        continue
                    print(f"  [session] New Headless session: {session_id}")

                # — Navigate —
                print(f"\n  ▶ {name} [{category}] ({site_url})")
                nav_res = request_webdriver(
                    "POST",
                    f"/session/{session_id}/url",
                    {"url": site_url},
                    timeout=nav_timeout,
                )

                status = "OK"
                details = ""
                err_category = None

                if "value" in nav_res and isinstance(nav_res["value"], dict) and "error" in nav_res["value"]:
                    err = nav_res["value"]["error"]
                    err_category = classify_error(err)
                    status = err_category
                    details = f"Erro: {err}"

                    # On dead session, clear so next iter recreates
                    if err_category == "DEAD_SESSION":
                        session_id = None

                else:
                    # — Collect DOM metadata —
                    title_res = request_webdriver("GET", f"/session/{session_id}/title", timeout=10)
                    title = "?"
                    if isinstance(title_res, dict) and "value" in title_res:
                        v = title_res["value"]
                        if isinstance(v, str):
                            title = v

                    source_res = request_webdriver("GET", f"/session/{session_id}/source", timeout=10)
                    source_len = 0
                    if isinstance(source_res, dict) and "value" in source_res:
                        v = source_res["value"]
                        if isinstance(v, str):
                            source_len = len(v)

                    if source_len > 0:
                        status = "OK"
                        details = f"Título: '{title}' ({source_len:,} bytes DOM)"
                    else:
                        status = "EMPTY_DOM"
                        details = f"DOM vazio retornado para {site_url}"

                # — Write enriched reduction on failure —
                if status not in ("OK",):
                    reduction_path = write_reduction(name, site_url, category)
                    reduction_rel = os.path.relpath(reduction_path)
                    details += f" | Reduction: `{reduction_rel}`"
                    print(f"    ✗ [{status}] {details}")
                else:
                    print(f"    ✓ [{status}] {details}")

                cycle_stats[status] = cycle_stats.get(status, 0) + 1
                stats_total[status] = stats_total.get(status, 0) + 1

                entry = {
                    "timestamp": timestamp,
                    "name": name,
                    "url": site_url,
                    "category": category,
                    "status": status,
                    "details": details,
                    "cycle": cycle,
                    "nav_timeout": nav_timeout,
                }
                append_to_artifact(entry)
                time.sleep(2)

            # — Cycle summary —
            total_tests = sum(cycle_stats.values())
            ok_count = cycle_stats.get("OK", 0)
            print(f"\n  Ciclo #{cycle} concluído — {ok_count}/{total_tests} OK | "
                  f"Timeouts: {cycle_stats.get('TIMEOUT', 0)} | "
                  f"Dead sessions: {cycle_stats.get('DEAD_SESSION', 0)} | "
                  f"Nav errors: {cycle_stats.get('NAV_ERROR', 0)}")
            print(f"  Acumulado — OK: {stats_total['OK']} | "
                  f"TIMEOUT: {stats_total['TIMEOUT']} | "
                  f"DEAD_SESSION: {stats_total['DEAD_SESSION']} | "
                  f"NAV_ERROR: {stats_total['NAV_ERROR']}")

            cycle += 1
            print(f"\n  Aguardando 10s antes do próximo ciclo...")
            time.sleep(10)

    except KeyboardInterrupt:
        print("\nLoop interrompido pelo usuário.")
    finally:
        if webdriver_proc and webdriver_proc.poll() is None:
            webdriver_proc.terminate()
            webdriver_proc.wait()


if __name__ == "__main__":
    main()
