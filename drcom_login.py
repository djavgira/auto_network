#!/usr/bin/env python3
"""Dr.COM 校园网自动登录 — 配置见 .env 文件"""

import re, sys, os, time, json, base64, socket, urllib.request, urllib.parse, subprocess as sp

# === 加载 .env ===
def load_env():
    cfg = {}
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    try:
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                k, _, v = line.partition("=")
                cfg[k.strip()] = v.strip()
    except FileNotFoundError:
        print(f"错误: 找不到 {env_path}")
        print("请复制 .env.example 为 .env 并填入你的账号密码")
        sys.exit(1)
    return cfg

C = load_env()

ACCOUNT  = C["ACCOUNT"]
PASSWORD = C["PASSWORD"]
CARRIER  = C.get("CARRIER", "0")
GATEWAY  = C.get("GATEWAY", "10.0.1.5:801")
AC_IP    = C.get("AC_IP", "10.32.255.10")
AC_NAME  = C.get("AC_NAME", "HJ-BRAS-ME60-01")
IFACE    = C.get("IFACE", "wan")
INTERVAL = int(C.get("INTERVAL", "30"))

# 内网网关不走代理
urllib.request.install_opener(
    urllib.request.build_opener(urllib.request.ProxyHandler({})))

def ip():
    try:
        r = sp.run(["ip","-4","addr","show",IFACE], capture_output=True, text=True, timeout=5)
        m = re.search(r'inet\s+([\d.]+)', r.stdout)
        if m: return m.group(1)
    except: pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.0.1.5", 801)); x = s.getsockname()[0]; s.close()
        return x
    except: return "0.0.0.0"

def mac():
    try:
        with open(f"/sys/class/net/{IFACE}/address") as f:
            return f.read().strip().replace(":", "").lower()
    except:
        try:
            r = sp.run(["ip","link","show",IFACE], capture_output=True, text=True, timeout=5)
            m = re.search(r'link/ether\s+([0-9a-fA-F:]+)', r.stdout)
            if m: return m.group(1).replace(":", "").lower()
        except: pass
    return "000000000000"

def online():
    try: urllib.request.urlopen("http://detectportal.firefox.com/canonical.html", timeout=5); return True
    except: return False

def login():
    q = urllib.parse.urlencode({
        "callback":"dr1004", "login_method":"1",
        "user_account": f",{CARRIER},{ACCOUNT}",
        "user_password": base64.b64encode(PASSWORD.encode()).decode(),
        "wlan_user_ip": ip(), "wlan_user_mac": mac(), "wlan_user_ipv6":"",
        "wlan_ac_ip": AC_IP, "wlan_ac_name": AC_NAME,
        "jsVersion":"4.2", "terminal_type":"1", "lang":"zh-cn",
        "v": str(int(time.time() * 1000) % 10000),
    })
    url = f"http://{GATEWAY}/eportal/portal/login?{q}&lang=zh"
    try:
        raw = urllib.request.urlopen(urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:152.0) Gecko/20100101 Firefox/152.0",
            "Accept":"*/*", "Accept-Language":"zh-CN,en-US;q=0.9,en;q=0.8",
            "Referer": f"http://{GATEWAY.split(':')[0]}/",
        }), timeout=10).read().decode("utf-8","ignore")
    except Exception as e:
        return False, str(e)
    try:
        m = re.search(r'\((.+)\)\s*;?\s*$', raw)
        r = json.loads(m.group(1)) if m else {}
    except: return False, raw[:60]
    code = str(r.get("result",""))
    ret  = str(r.get("ret_code",""))
    return (code in ("1","ok","success") or ret == "2"), r.get("msg", code)

if "--once" in sys.argv:
    ok, msg = login()
    print(f"[{time.strftime('%H:%M:%S')}] {'✓' if ok else '✗'} {msg}")
    if ok: time.sleep(3); print(f"[{time.strftime('%H:%M:%S')}] 网络{'通' if online() else '不通'}")
    sys.exit(0 if ok else 1)

print(f"[{time.strftime('%H:%M:%S')}] DrCOM {GATEWAY}")
last = 0
while True:
    try:
        if not online() and time.time() - last > INTERVAL * 2:
            print(f"[{time.strftime('%H:%M:%S')}] 断线")
            for _ in range(3):
                ok, msg = login()
                print(f"[{time.strftime('%H:%M:%S')}] {'✓' if ok else '✗'} {msg}")
                if ok: last = time.time(); break
                time.sleep(10)
        time.sleep(INTERVAL)
    except KeyboardInterrupt:
        print(f"[{time.strftime('%H:%M:%S')}] 停止"); break
