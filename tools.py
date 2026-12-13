"""Read-only hardware inspection tools. The LLM can only pick a tool by name."""
import glob, json, os, re, shutil, subprocess

USE_SUDO = False  # turned on by the --sudo flag, used ONLY for dmidecode

# Allow-list: fixed commands. Nothing typed by the user or the LLM goes into them.
COMMANDS = {
    "lscpu": ["lscpu"],
    "free": ["free", "-h"],
    "lsblk": ["lsblk", "-J", "-d", "-o", "NAME,SIZE,TYPE,TRAN,ROTA,MODEL"],
    "lspci": ["lspci"],
    "dmidecode": ["dmidecode", "-t", "memory"],
}

def run(key):
    cmd = COMMANDS[key]
    path = shutil.which(cmd[0]) or shutil.which(cmd[0], path="/usr/sbin:/sbin")
    if not path:
        return None, f"'{cmd[0]}' is not installed"
    cmd = [path] + cmd[1:]
    if key == "dmidecode" and os.geteuid() != 0:
        if not USE_SUDO:
            return None, "needs root: run 'sudo -v', then start with --sudo"
        cmd = ["sudo", "-n"] + cmd
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=10,
                           env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, str(e)
    if p.returncode != 0:
        return None, p.stderr.strip() or f"exit code {p.returncode}"
    return p.stdout, None

def fields(text):
    """'Key: value' lines -> dict."""
    pairs = (line.split(":", 1) for line in text.splitlines() if ":" in line)
    return {k.strip(): v.strip() for k, v in pairs}

def get_cpu():
    out, err = run("lscpu")
    if err:
        return {"error": err}
    f = fields(out)
    keys = ["Model name", "Architecture", "CPU(s)", "Core(s) per socket",
            "Thread(s) per core", "CPU max MHz"]
    return {k: f[k] for k in keys if k in f}

def to_gb(size):
    m = re.match(r"(\d+)\s*(MB|GB|TB)", size or "")
    return int(m[1]) * {"MB": 1 / 1024, "GB": 1, "TB": 1024}[m[2]] if m else 0

def parse_dmidecode(text):
    slots, max_gb = [], 0
    for block in text.split("\n\n"):
        f = fields(block)
        if "\nPhysical Memory Array\n" in block:
            max_gb += to_gb(f.get("Maximum Capacity"))
        elif "\nMemory Device\n" in block:
            slots.append({"slot": f.get("Locator"), "size": f.get("Size"),
                          "type": f.get("Type"), "speed": f.get("Speed"),
                          "form_factor": f.get("Form Factor")})
    if not slots:
        return {"error": "RAM slot details are not available on this system"}
    used = [s for s in slots if to_gb(s["size"])]
    return {"total_slots": len(slots), "used_slots": len(used),
            "free_slots": len(slots) - len(used),
            "installed_gb": sum(to_gb(s["size"]) for s in used),
            "board_max_gb": max_gb or None, "slots": slots,
            "note": "Reported by firmware; can be wrong."}

def get_memory():
    result = {}
    try:
        with open("/proc/meminfo") as fh:
            kb = int(fields(fh.read())["MemTotal"].split()[0])
        result["usable_ram_gib"] = round(kb / 1024 ** 2, 1)
    except (OSError, KeyError, ValueError) as e:
        result["usable_ram_error"] = str(e)
    out, err = run("free")
    if not err:
        row = out.splitlines()[1].split()
        result["current_usage"] = {"total": row[1], "used": row[2], "available": row[-1]}
    out, err = run("dmidecode")
    result["slot_details"] = {"error": err} if err else parse_dmidecode(out)
    return result

def get_storage():
    out, err = run("lsblk")
    if err:
        return {"error": err}
    disks = [d for d in json.loads(out)["blockdevices"] if d["type"] == "disk"]
    for d in disks:
        ssd = str(d.pop("rota")) in ("False", "0")
        d["kind"] = "NVMe SSD" if d["tran"] == "nvme" else "SSD/flash" if ssd else "HDD"
    return {"disks": disks}

def get_gpu():
    out, err = run("lspci")
    if err:
        return {"error": err}
    gpus = [l.split(": ", 1)[1] for l in out.splitlines()
            if re.search(r"VGA|3D controller|Display controller", l)]
    return {"gpus": gpus}

def get_battery():
    def read(folder, name):
        try:
            with open(os.path.join(folder, name)) as fh:
                return fh.read().strip()
        except OSError:
            return None
    found = []
    for b in glob.glob("/sys/class/power_supply/BAT*"):
        info = {"charge_percent": read(b, "capacity"), "status": read(b, "status")}
        for kind in ("energy", "charge"):
            full, design = read(b, kind + "_full"), read(b, kind + "_full_design")
            if full and design and int(design):
                info["health_percent"] = round(100 * int(full) / int(design))
        found.append(info)
    return {"batteries": found} if found else {"error": "no battery detected"}

TOOLS = {
    "get_cpu": (get_cpu, "Processor model, cores, threads, speed"),
    "get_memory": (get_memory, "RAM size, slots used/free, maximum upgrade"),
    "get_storage": (get_storage, "Disks: size, model, NVMe/SSD/HDD"),
    "get_gpu": (get_gpu, "Graphics cards"),
    "get_battery": (get_battery, "Battery charge and health"),
}
