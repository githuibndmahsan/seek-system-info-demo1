from flask import Flask, render_template_string, jsonify
import psutil
import platform
import subprocess
import re

app = Flask(__name__)

# Helper to run system_profiler commands
def run_system_profiler(data_type):
    try:
        result = subprocess.run(['system_profiler', data_type, '-detailLevel', 'basic'], 
                                capture_output=True, text=True, timeout=10)
        return result.stdout
    except:
        return ""

def get_processor_info():
    output = run_system_profiler('SPHardwareDataType')
    info = {
        "name": "Unknown",
        "cores": "Unknown",
        "threads": "Unknown",
        "speed_mhz": "Unknown",
        "architecture": "64-bit"  # Macs are all 64-bit
    }
    for line in output.split('\n'):
        if 'Chip:' in line or 'Processor Name:' in line:
            info["name"] = line.split(':')[-1].strip()
        if 'Total Number of Cores:' in line:
            cores_str = line.split(':')[-1].strip()
            # e.g., "8 (4 performance and 4 efficiency)"
            match = re.search(r'(\d+)', cores_str)
            if match:
                info["cores"] = match.group(1)
        if 'Processor Speed:' in line:
            speed_str = line.split(':')[-1].strip()
            info["speed_mhz"] = speed_str
    # Get threads from sysctl
    try:
        threads = subprocess.check_output(['sysctl', '-n', 'hw.logicalcpu'], text=True).strip()
        info["threads"] = threads
    except:
        info["threads"] = info["cores"]
    return info

def get_ram_info():
    mem = psutil.virtual_memory()
    total_gb = round(mem.total / (1024**3), 2)
    available_gb = round(mem.available / (1024**3), 2)
    used_percent = mem.percent
    
    # Get RAM type and speed from system_profiler
    output = run_system_profiler('SPMemoryDataType')
    ram_type = "Unknown"
    ram_speed = "Unknown"
    slots_used = 0
    for line in output.split('\n'):
        if 'Type:' in line:
            ram_type = line.split(':')[-1].strip()
        if 'Speed:' in line:
            ram_speed = line.split(':')[-1].strip()
        if 'Size:' in line:
            slots_used += 1
    return {
        "total_gb": total_gb,
        "available_gb": available_gb,
        "used_percent": used_percent,
        "type": ram_type,
        "speed": ram_speed,
        "slots_used": slots_used
    }

def get_storage_info():
    disks = []
    partitions = []
    output = run_system_profiler('SPStorageDataType')
    current_disk = {}
    for line in output.split('\n'):
        if 'Physical Drive:' in line:
            if current_disk:
                disks.append(current_disk)
            current_disk = {}
        if 'Model:' in line:
            current_disk['model'] = line.split(':')[-1].strip()
        if 'Capacity:' in line:
            current_disk['size_gb'] = line.split(':')[-1].strip()
        if 'Serial Number:' in line:
            current_disk['serial'] = line.split(':')[-1].strip()
    if current_disk:
        disks.append(current_disk)
    
    # Partitions from psutil
    for part in psutil.disk_partitions():
        try:
            usage = psutil.disk_usage(part.mountpoint)
            partitions.append({
                "device": part.device,
                "mount": part.mountpoint,
                "total_gb": round(usage.total / (1024**3), 2),
                "free_gb": round(usage.free / (1024**3), 2),
                "used_percent": usage.percent
            })
        except:
            pass
    return {"disks": disks, "partitions": partitions}

def get_gpu_info():
    output = run_system_profiler('SPDisplaysDataType')
    gpus = []
    current_gpu = {}
    for line in output.split('\n'):
        if 'Chipset Model:' in line:
            if current_gpu:
                gpus.append(current_gpu)
            current_gpu = {"name": line.split(':')[-1].strip()}
        if 'VRAM (Total):' in line:
            current_gpu['vram'] = line.split(':')[-1].strip()
        if 'Resolution:' in line:
            current_gpu['resolution'] = line.split(':')[-1].strip()
        if 'Metal Support:' in line:
            current_gpu['driver'] = line.split(':')[-1].strip()
    if current_gpu:
        gpus.append(current_gpu)
    if not gpus:
        gpus.append({"name": "Integrated Graphics", "vram": "Shared", "driver": "Apple"})
    return gpus

def get_motherboard_info():
    # On Mac, motherboard info is limited
    output = run_system_profiler('SPHardwareDataType')
    info = {"manufacturer": "Apple", "product": "Mac", "serial": "Unknown", "version": "Unknown"}
    for line in output.split('\n'):
        if 'Model Name:' in line:
            info["product"] = line.split(':')[-1].strip()
        if 'Model Identifier:' in line:
            info["version"] = line.split(':')[-1].strip()
        if 'Serial Number (system):' in line:
            info["serial"] = line.split(':')[-1].strip()
    return info

def get_windows_info():
    # macOS equivalent
    return {
        "edition": f"macOS {platform.mac_ver()[0]}",
        "version": platform.version(),
        "build": platform.release(),
        "install_date": "N/A (macOS)",
        "last_boot": "N/A"
    }

def get_network_info():
    import socket
    hostname = socket.gethostname()
    ip = socket.gethostbyname(hostname)
    mac = "Unknown"
    try:
        result = subprocess.run(['ifconfig', 'en0'], capture_output=True, text=True)
        for line in result.stdout.split('\n'):
            if 'ether' in line:
                mac = line.split()[1]
                break
    except:
        pass
    return {"hostname": hostname, "ip": ip, "mac": mac}

# HTML template (same as before but with slight text changes)
HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>System Audit - macOS Real Hardware</title>
    <style>
        *{margin:0;padding:0;box-sizing:border-box;}
        body{font-family:'Segoe UI',sans-serif;background:linear-gradient(135deg,#0f0c29,#302b63);padding:20px;}
        .container{max-width:1400px;margin:0 auto;background:rgba(255,255,255,0.95);border-radius:20px;padding:25px;box-shadow:0 20px 60px rgba(0,0,0,0.3);}
        h1{text-align:center;color:#2c3e50;}
        .button-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:15px;margin:20px 0;}
        .btn{background:linear-gradient(135deg,#667eea,#764ba2);color:white;border:none;padding:12px;border-radius:10px;cursor:pointer;font-weight:bold;}
        .btn:hover{transform:translateY(-2px);}
        .output-area{background:#1e1e1e;color:#d4d4d4;border-radius:15px;padding:20px;font-family:monospace;font-size:13px;min-height:500px;overflow-y:auto;white-space:pre-wrap;}
        .status-bar{background:#2c3e50;color:white;padding:12px;border-radius:10px;margin-top:20px;text-align:center;}
        .compliance-card{background:linear-gradient(135deg,#667eea,#764ba2);color:white;padding:15px;border-radius:10px;margin-top:20px;text-align:center;}
    </style>
</head>
<body>
<div class="container">
    <h1>🔧 System Hardware Audit (macOS - Real Data)</h1>
    <div class="button-grid">
        <button class="btn" onclick="fetchData('processor')">🖥️ Processor</button>
        <button class="btn" onclick="fetchData('ram')">💾 RAM</button>
        <button class="btn" onclick="fetchData('storage')">💽 Storage</button>
        <button class="btn" onclick="fetchData('gpu')">🎮 Graphics</button>
        <button class="btn" onclick="fetchData('motherboard')">📺 Motherboard</button>
        <button class="btn" onclick="fetchData('windows')">🪟 OS Info</button>
        <button class="btn" onclick="fetchData('network')">🌐 Network</button>
        <button class="btn btn-primary" onclick="fetchData('all')">📋 Complete Report</button>
        <button class="btn btn-success" onclick="exportReport()">💾 Export</button>
        <button class="btn btn-warning" onclick="clearOutput()">🗑️ Clear</button>
    </div>
    <div class="output-area" id="output">Click any button to fetch REAL system information from this Mac...</div>
    <div class="status-bar" id="status">✅ Ready</div>
    <div class="compliance-card" id="compliance">📊 Checking system compliance...</div>
</div>
<script>
    async function fetchData(type) {
        document.getElementById('status').innerHTML = '🔄 Fetching '+type+'...';
        try {
            const resp = await fetch('/api/'+type);
            const data = await resp.json();
            displayData(type, data);
            document.getElementById('status').innerHTML = '✅ '+type+' retrieved';
        } catch(e) {
            document.getElementById('output').innerHTML += '\\n❌ Error: '+e.message+'\\n';
        }
    }
    function displayData(type, data) {
        const out = document.getElementById('output');
        let text = '\\n'+'='.repeat(80)+'\\n📌 '+type.toUpperCase()+'\\n'+'='.repeat(80)+'\\n';
        if(type==='processor') text += `Name: ${data.name}\\nCores: ${data.cores}\\nThreads: ${data.threads}\\nSpeed: ${data.speed_mhz}\\nArchitecture: ${data.architecture}\\n`;
        else if(type==='ram') {
            text += `Total: ${data.total_gb} GB\\nAvailable: ${data.available_gb} GB\\nUsed: ${data.used_percent}%\\nType: ${data.type}\\nSpeed: ${data.speed}\\nSlots Used: ${data.slots_used}\\n`;
            let comp = data.total_gb>=16 ? '✅ Compliant' : '⚠️ Upgrade to 16GB';
            document.getElementById('compliance').innerHTML = `📊 RAM: ${data.total_gb} GB - ${comp}`;
        }
        else if(type==='storage') {
            text += `Disks:\\n`; data.disks.forEach(d=>{text+=`  - ${d.model||'?'} : ${d.size_gb||'?'} (${d.serial||'N/A'})\\n`;});
            text += `\\nPartitions:\\n`; data.partitions.forEach(p=>{text+=`  ${p.device} (${p.mount}) : ${p.total_gb} GB total, ${p.free_gb} GB free\\n`;});
        }
        else if(type==='gpu') data.forEach(g=>{text+=`Name: ${g.name}\\nVRAM: ${g.vram}\\nDriver: ${g.driver}\\nResolution: ${g.resolution}\\n\\n`;});
        else if(type==='motherboard') text += `Manufacturer: ${data.manufacturer}\\nProduct: ${data.product}\\nSerial: ${data.serial}\\nVersion: ${data.version}\\n`;
        else if(type==='windows') text += `Edition: ${data.edition}\\nVersion: ${data.version}\\nBuild: ${data.build}\\n`;
        else if(type==='network') text += `Hostname: ${data.hostname}\\nIP: ${data.ip}\\nMAC: ${data.mac}\\n`;
        text += '='.repeat(80)+'\\n';
        out.innerHTML += text;
        out.scrollTop = out.scrollHeight;
    }
    async function fetchSequential() {
        const types = ['processor','ram','storage','gpu','motherboard','windows','network'];
        for(let t of types) { await fetchData(t); await new Promise(r=>setTimeout(r,300)); }
        document.getElementById('output').innerHTML += '\\n✅ Complete audit finished.\\n';
    }
    function clearOutput() { document.getElementById('output').innerHTML = ''; }
    function exportReport() {
        const content = document.getElementById('output').innerText;
        if(!content) return alert('No data');
        const blob = new Blob([content], {type:'text/plain'});
        const link = document.createElement('a');
        link.href = URL.createObjectURL(blob);
        link.download = `System_Report_${new Date().toISOString()}.txt`;
        link.click();
    }
    window.onload = () => fetchSequential();
</script>
</body>
</html>
"""

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/api/processor')
def api_processor():
    return jsonify(get_processor_info())

@app.route('/api/ram')
def api_ram():
    return jsonify(get_ram_info())

@app.route('/api/storage')
def api_storage():
    return jsonify(get_storage_info())

@app.route('/api/gpu')
def api_gpu():
    return jsonify(get_gpu_info())

@app.route('/api/motherboard')
def api_motherboard():
    return jsonify(get_motherboard_info())

@app.route('/api/windows')
def api_windows():
    return jsonify(get_windows_info())

@app.route('/api/network')
def api_network():
    return jsonify(get_network_info())

@app.route('/api/all')
def api_all():
    return jsonify({
        "processor": get_processor_info(),
        "ram": get_ram_info(),
        "storage": get_storage_info(),
        "gpu": get_gpu_info(),
        "motherboard": get_motherboard_info(),
        "windows": get_windows_info(),
        "network": get_network_info()
    })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080, debug=True)
    