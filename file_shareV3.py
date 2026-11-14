import os
import sys
import io
import json
import socket
import threading
import random
import urllib.parse
import zipfile
from datetime import datetime
from http.server import HTTPServer, SimpleHTTPRequestHandler
import tkinter as tk
from tkinter import filedialog, messagebox, Label, Button, Entry, StringVar, Frame, Radiobutton, IntVar
from tkinter.scrolledtext import ScrolledText
import uuid
import qrcode
from PIL import Image, ImageTk
import webbrowser

# =====================================================================
# AUTOMATIC TERMINAL HIDING ENGINE (only in GUI mode)
# =====================================================================
def hide_current_terminal():
    if len(sys.argv) > 1:
        return
    if sys.platform == "win32":
        if sys.executable.endswith("python.exe") and not sys.argv[0].endswith(".pyw"):
            import subprocess
            pyw_executable = sys.executable.replace("python.exe", "pythonw.exe")
            if os.path.exists(pyw_executable):
                subprocess.Popen([pyw_executable] + sys.argv, creationflags=subprocess.CREATE_NO_WINDOW)
                sys.exit(0)
    elif sys.platform in ["linux", "linux2", "darwin"]:
        if os.environ.get("DETACHED_PROCESS") != "true":
            try:
                pid = os.fork()
                if pid > 0:
                    sys.exit(0)
            except OSError:
                pass
            os.setsid()
            os.environ["DETACHED_PROCESS"] = "true"
            sys.stdout = open(os.devnull, 'w')
            sys.stderr = open(os.devnull, 'w')

hide_current_terminal()

# Global variables
SERVER_PASSWORD = ""
VALID_SESSION = ""
VALID_QR_TOKEN = ""
UI_APP_INSTANCE = None

# =====================================================================
# 1. ENHANCED SECURE HTTP HANDLER (with ZIP & API) — 2026 FRONTEND
# =====================================================================
class SecureBiDirectionalHTTPHandler(SimpleHTTPRequestHandler):

    def log_message(self, format, *args):
        """Suppress default console logging to avoid clutter."""
        pass

    def log_to_ui(self, message):
        global UI_APP_INSTANCE
        if UI_APP_INSTANCE:
            client_ip = self.client_address[0]
            timestamp = datetime.now().strftime("%H:%M:%S")
            UI_APP_INSTANCE.write_log(f"[{timestamp}] [{client_ip}] {message}")

    def _is_authenticated(self):
        cookie_header = self.headers.get('Cookie', '')
        if f"session={VALID_SESSION}" in cookie_header and VALID_SESSION != "":
            return True
        return False

    def _send_login_page(self, error_msg=""):
        self.send_response(200)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.end_headers()
        error_html = f'<div class="error-msg" id="errorMsg">{error_msg}</div>' if error_msg else ''

        html = f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>LAN File Share — Verify</title>
            <style>
                *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
                :root {{
                    --bg: #06070a; --surface: rgba(255,255,255,0.04); --surface-2: rgba(255,255,255,0.07);
                    --border: rgba(255,255,255,0.06); --text: #e8eaed; --text-dim: #6b7280;
                    --accent: #6366f1; --accent-glow: rgba(99,102,241,0.35);
                    --err: #f43f5e; --err-glow: rgba(244,63,94,0.25);
                }}
                body {{
                    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
                    background: var(--bg); color: var(--text); min-height: 100vh;
                    display: flex; align-items: center; justify-content: center; overflow: hidden;
                }}
                .bg-canvas {{ position: fixed; inset: 0; z-index: 0; pointer-events: none; }}
                .orb {{ position: absolute; border-radius: 50%; filter: blur(100px); opacity: .5; will-change: transform; }}
                .orb-1 {{ width: 500px; height: 500px; background: #6366f1; top: -15%; left: -10%; animation: drift 22s ease-in-out infinite alternate; }}
                .orb-2 {{ width: 400px; height: 400px; background: #06b6d4; bottom: -10%; right: -8%; animation: drift 18s ease-in-out infinite alternate-reverse; }}
                .orb-3 {{ width: 350px; height: 350px; background: #8b5cf6; top: 40%; left: 55%; animation: drift 25s ease-in-out infinite alternate; animation-delay: -8s; }}
                @keyframes drift {{
                    0% {{ transform: translate(0,0) scale(1); }}
                    33% {{ transform: translate(40px,-30px) scale(1.06); }}
                    66% {{ transform: translate(-25px,35px) scale(.94); }}
                    100% {{ transform: translate(15px,10px) scale(1.02); }}
                }}
                .noise {{
                    position: fixed; inset: 0; z-index: 1; pointer-events: none; opacity: .035;
                    background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.7' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
                }}
                .login-card {{
                    position: relative; z-index: 2; width: 100%; max-width: 400px; padding: 44px 36px 36px;
                    background: var(--surface); backdrop-filter: blur(40px) saturate(1.6);
                    -webkit-backdrop-filter: blur(40px) saturate(1.6);
                    border: 1px solid var(--border); border-radius: 24px;
                    box-shadow: 0 0 80px rgba(99,102,241,0.08), 0 24px 48px rgba(0,0,0,0.3);
                    animation: cardIn .6s cubic-bezier(.16,1,.3,1) both;
                }}
                @keyframes cardIn {{
                    from {{ opacity: 0; transform: translateY(24px) scale(.96); }}
                    to {{ opacity: 1; transform: translateY(0) scale(1); }}
                }}
                .shield-icon {{
                    width: 56px; height: 56px; margin: 0 auto 20px; border-radius: 16px;
                    background: linear-gradient(135deg, #6366f1, #8b5cf6);
                    display: flex; align-items: center; justify-content: center;
                    font-size: 26px; box-shadow: 0 8px 24px rgba(99,102,241,0.3);
                }}
                .login-card h2 {{ text-align: center; font-size: 22px; font-weight: 700; letter-spacing: -.3px; margin-bottom: 6px; }}
                .login-card .subtitle {{ text-align: center; color: var(--text-dim); font-size: 14px; margin-bottom: 28px; line-height: 1.5; }}
                .pin-row {{ display: flex; gap: 12px; justify-content: center; margin-bottom: 24px; }}
                .pin-digit {{
                    width: 58px; height: 68px; text-align: center; font-size: 28px; font-weight: 700;
                    font-family: 'JetBrains Mono', 'SF Mono', monospace; letter-spacing: 0;
                    background: var(--surface-2); border: 1.5px solid var(--border); border-radius: 14px;
                    color: var(--text); outline: none; caret-color: var(--accent);
                    transition: border-color .2s, box-shadow .2s, background .2s;
                }}
                .pin-digit:focus {{
                    border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-glow);
                    background: rgba(99,102,241,0.06);
                }}
                .pin-digit.shake {{ animation: shake .4s ease; }}
                @keyframes shake {{
                    0%,100% {{ transform: translateX(0); }}
                    20% {{ transform: translateX(-8px); }}
                    40% {{ transform: translateX(8px); }}
                    60% {{ transform: translateX(-5px); }}
                    80% {{ transform: translateX(5px); }}
                }}
                .submit-btn {{
                    width: 100%; padding: 14px; font-size: 15px; font-weight: 600; border: none;
                    border-radius: 14px; cursor: pointer; color: #fff;
                    background: linear-gradient(135deg, #6366f1, #8b5cf6);
                    box-shadow: 0 4px 20px rgba(99,102,241,0.3);
                    transition: transform .15s, box-shadow .2s, opacity .2s;
                }}
                .submit-btn:hover {{ transform: translateY(-1px); box-shadow: 0 6px 28px rgba(99,102,241,0.4); }}
                .submit-btn:active {{ transform: translateY(0) scale(.98); }}
                .error-msg {{
                    text-align: center; color: var(--err); font-size: 13px; font-weight: 600;
                    margin-bottom: 16px; padding: 10px; border-radius: 10px;
                    background: var(--err-glow); border: 1px solid rgba(244,63,94,0.2);
                    animation: fadeIn .3s ease;
                }}
                @keyframes fadeIn {{ from {{ opacity:0; transform:translateY(-6px); }} to {{ opacity:1; transform:translateY(0); }} }}
                .footer-text {{ text-align: center; margin-top: 24px; font-size: 11px; color: var(--text-dim); opacity: .6; }}
            </style>
        </head>
        <body>
            <div class="bg-canvas"><div class="orb orb-1"></div><div class="orb orb-2"></div><div class="orb orb-3"></div></div>
            <div class="noise"></div>
            <div class="login-card">
                <div class="shield-icon">🔒</div>
                <h2>Secure Access</h2>
                <p class="subtitle">Enter the 4-digit PIN displayed on the host device to continue</p>
                {error_html}
                <form id="loginForm" method="POST" action="/login_auth">
                    <input type="hidden" name="password" id="hiddenPin">
                    <div class="pin-row">
                        <input type="text" class="pin-digit" maxlength="1" inputmode="numeric" pattern="[0-9]" autocomplete="off" autofocus>
                        <input type="text" class="pin-digit" maxlength="1" inputmode="numeric" pattern="[0-9]" autocomplete="off">
                        <input type="text" class="pin-digit" maxlength="1" inputmode="numeric" pattern="[0-9]" autocomplete="off">
                        <input type="text" class="pin-digit" maxlength="1" inputmode="numeric" pattern="[0-9]" autocomplete="off">
                    </div>
                    <button type="submit" class="submit-btn">Verify & Continue</button>
                </form>
                <div class="footer-text">LAN File Share · End-to-End Local</div>
            </div>
            <script>
                const digits = document.querySelectorAll('.pin-digit');
                const form = document.getElementById('loginForm');
                const hiddenPin = document.getElementById('hiddenPin');
                digits.forEach((inp, i) => {{
                    inp.addEventListener('input', e => {{
                        const v = e.target.value.replace(/\\D/g,'');
                        e.target.value = v;
                        if (v.length === 1 && i < digits.length - 1) digits[i+1].focus();
                        if (getPin().length === 4) {{ hiddenPin.value = getPin(); form.submit(); }}
                    }});
                    inp.addEventListener('keydown', e => {{
                        if (e.key === 'Backspace' && !inp.value && i > 0) {{ digits[i-1].focus(); digits[i-1].value=''; }}
                    }});
                    inp.addEventListener('paste', e => {{
                        e.preventDefault();
                        const p = (e.clipboardData || window.clipboardData).getData('text').replace(/\\D/g,'').slice(0,4);
                        if (p.length) {{
                            p.split('').forEach((c,j) => {{ if(digits[j]) digits[j].value = c; }});
                            if (p.length === 4) {{ hiddenPin.value = p; form.submit(); }}
                            else digits[p.length].focus();
                        }}
                    }});
                    inp.addEventListener('focus', () => inp.select());
                }});
                function getPin() {{ return Array.from(digits).map(d=>d.value).join(''); }}
                const errEl = document.getElementById('errorMsg');
                if (errEl) {{
                    digits.forEach(d => d.classList.add('shake'));
                    setTimeout(() => digits.forEach(d => d.classList.remove('shake')), 500);
                }}
            </script>
        </body>
        </html>
        """
        self.wfile.write(html.encode('utf-8'))

    def do_GET(self):
        global VALID_QR_TOKEN, VALID_SESSION

        # Silence browser auto-requests to avoid 404 errors
        if self.path in ('/manifest.json', '/favicon.ico', '/sw.js', '/robots.txt'):
            self.send_response(204)
            self.end_headers()
            return

        if self.path.startswith('/qr_login?token='):
            token = self.path.split('=')[1]
            if token and token == VALID_QR_TOKEN:
                VALID_QR_TOKEN = ""
                self.log_to_ui("🔓 Authenticated via QR Code (Token Burned).")
                self.send_response(302)
                self.send_header("Set-Cookie", f"session={VALID_SESSION}; Path=/; HttpOnly")
                self.send_header("Location", "/")
                self.end_headers()
                return
            else:
                self.log_to_ui("❌ Invalid or Expired QR Code attempt.")
                self._send_login_page("❌ QR Code expired or invalid.")
                return

        if not self._is_authenticated():
            self._send_login_page()
            return

        decoded_path = urllib.parse.unquote(self.path)
        requested_item = os.path.basename(decoded_path)

        if requested_item == "":
            self.log_to_ui("Opened/Refreshed Hub dashboard.")
        else:
            self.log_to_ui(f"Requested download for: {requested_item}")

        global UI_APP_INSTANCE
        if UI_APP_INSTANCE and UI_APP_INSTANCE.share_type.get() == 2:
            target_file = os.path.basename(UI_APP_INSTANCE.selected_file.get())
            if self.path == '/' or decoded_path.strip('/') == '':
                self.send_response(200)
                self.send_header("Content-type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(self._generate_web_interface().encode('utf-8'))
                return
            elif requested_item != target_file:
                self.send_error(403, "Access Denied: Operating in Single File Mode.")
                return

        if self.path == '/' or os.path.isdir(self.translate_path(self.path)):
            self.send_response(200)
            self.send_header("Content-type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(self._generate_web_interface().encode('utf-8'))
        else:
            super().do_GET()

    def do_POST(self):
        global SERVER_PASSWORD, VALID_SESSION, UI_APP_INSTANCE
        if self.path == '/login_auth':
            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length).decode('utf-8')
            entered_password = body.split("password=")[1].strip() if "password=" in body else ""

            if entered_password == SERVER_PASSWORD:
                self.log_to_ui("🔒 Access PIN verification SUCCESSFUL.")
                self.send_response(302)
                self.send_header("Set-Cookie", f"session={VALID_SESSION}; Path=/; HttpOnly")
                self.send_header("Location", "/")
                self.end_headers()
            else:
                self.log_to_ui("❌ Access PIN verification FAILED.")
                self._send_login_page("❌ Invalid PIN. Please try again.")
            return

        if not self._is_authenticated():
            self._send_login_page()
            return

        if self.path == '/download_zip':
            content_length = int(self.headers.get('Content-Length', 0))
            raw = self.rfile.read(content_length)
            try:
                data = json.loads(raw)
                selected = data.get('files', [])
                if not selected:
                    self._send_redirect_back("❌ No files selected.")
                    return

                base_dir = self.translate_path('/')
                files_to_zip = []
                for fname in selected:
                    fpath = os.path.join(base_dir, fname)
                    if os.path.isfile(fpath) and not fname.startswith('.'):
                        files_to_zip.append((fname, fpath))
                if not files_to_zip:
                    self._send_redirect_back("❌ No valid files to download.")
                    return

                self.send_response(200)
                self.send_header('Content-Type', 'application/zip')
                self.send_header('Content-Disposition', 'attachment; filename="download.zip"')
                self.end_headers()

                with zipfile.ZipFile(self.wfile, 'w', zipfile.ZIP_DEFLATED) as zf:
                    for arcname, fullpath in files_to_zip:
                        zf.write(fullpath, arcname)
                self.log_to_ui(f"📦 ZIP download created with {len(files_to_zip)} files.")
                return
            except Exception as e:
                self.log_to_ui(f"ZIP creation error: {e}")
                self._send_redirect_back(f"❌ ZIP error: {str(e)}")
                return

        if UI_APP_INSTANCE and UI_APP_INSTANCE.conn_mode.get() == 2:
            self._send_redirect_back("❌ Upload is disabled in One-Way mode.")
            return

        content_type = self.headers.get('Content-Type', '')
        if 'multipart/form-data' not in content_type:
            self._send_redirect_back("❌ Invalid form submission.")
            return

        try:
            boundary = content_type.split("boundary=")[1].encode('utf-8')
            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length)
            parts = body.split(b'--' + boundary)
            uploaded_count = 0

            is_single_file = (UI_APP_INSTANCE.share_type.get() == 2) if UI_APP_INSTANCE else False
            upload_dir = os.path.dirname(UI_APP_INSTANCE.selected_file.get()) if is_single_file else self.translate_path(self.path)

            for part in parts:
                if b'Content-Disposition' in part and b'filename="' in part:
                    headers_part, content_part = part.split(b'\r\n\r\n', 1)
                    headers_text = headers_part.decode('utf-8', errors='ignore')

                    raw_filename = headers_text.split('filename="')[1].split('"')[0]
                    filename = urllib.parse.unquote(os.path.basename(raw_filename))
                    if not filename: continue

                    if content_part.endswith(b'\r\n'): content_part = content_part[:-2]
                    if content_part.endswith(b'--'): content_part = content_part[:-2]

                    save_path = os.path.join(upload_dir, filename)
                    if os.path.exists(save_path):
                        base, ext = os.path.splitext(filename)
                        counter = 1
                        while os.path.exists(os.path.join(upload_dir, f"{base} ({counter}){ext}")):
                            counter += 1
                        save_path = os.path.join(upload_dir, f"{base} ({counter}){ext}")

                    with open(save_path, 'wb') as f:
                        f.write(content_part)

                    self.log_to_ui(f"📥 Successfully uploaded file: {os.path.basename(save_path)}")
                    uploaded_count += 1

            if uploaded_count > 0:
                self._send_redirect_back(f"✅ Successfully uploaded {uploaded_count} file(s)!")
            else:
                self._send_redirect_back("❌ No valid files were uploaded.")
        except Exception as e:
            self.log_to_ui(f"⚠️ Process Error during upload: {str(e)}")
            self._send_redirect_back(f"❌ Server Error: {str(e)}")

    def _send_redirect_back(self, message):
        is_success = message.startswith("✅")
        icon = "✓" if is_success else "✕"
        accent_color = "#10b981" if is_success else "#f43f5e"
        glow = "rgba(16,185,129,.25)" if is_success else "rgba(244,63,94,.25)"

        self.send_response(200)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.end_headers()
        html = f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Status</title>
            <style>
                *,*::before,*::after{{box-sizing:border-box;margin:0;padding:0}}
                body{{font-family:'Inter',-apple-system,sans-serif;background:#06070a;color:#e8eaed;min-height:100vh;display:flex;align-items:center;justify-content:center}}
                .bg-canvas{{position:fixed;inset:0;z-index:0;pointer-events:none}}
                .orb{{position:absolute;border-radius:50%;filter:blur(100px);opacity:.4}}
                .orb-1{{width:400px;height:400px;background:#6366f1;top:-15%;left:-10%;animation:drift 20s ease-in-out infinite alternate}}
                .orb-2{{width:350px;height:350px;background:#06b6d4;bottom:-10%;right:-8%;animation:drift 18s ease-in-out infinite alternate-reverse}}
                @keyframes drift{{0%{{transform:translate(0,0) scale(1)}}50%{{transform:translate(30px,-20px) scale(1.05)}}100%{{transform:translate(-15px,15px) scale(.97)}}}}
                .noise{{position:fixed;inset:0;z-index:1;pointer-events:none;opacity:.03;background-image:url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.7' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")}}
                .card{{position:relative;z-index:2;max-width:380px;width:90%;padding:40px 32px;text-align:center;background:rgba(255,255,255,.04);backdrop-filter:blur(40px) saturate(1.6);-webkit-backdrop-filter:blur(40px) saturate(1.6);border:1px solid rgba(255,255,255,.06);border-radius:24px;box-shadow:0 24px 48px rgba(0,0,0,.3);animation:cardIn .5s cubic-bezier(.16,1,.3,1) both}}
                @keyframes cardIn{{from{{opacity:0;transform:translateY(20px) scale(.96)}}to{{opacity:1;transform:translateY(0) scale(1)}}}}
                .status-icon{{width:64px;height:64px;margin:0 auto 20px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:28px;font-weight:700;background:{accent_color};color:#fff;box-shadow:0 8px 32px {glow};animation:popIn .4s cubic-bezier(.16,1,.3,1) .2s both}}
                @keyframes popIn{{from{{transform:scale(0)}}to{{transform:scale(1)}}}}
                h2{{font-size:18px;font-weight:600;margin-bottom:24px;line-height:1.5}}
                .btn{{display:inline-block;padding:12px 28px;border-radius:12px;font-size:14px;font-weight:600;text-decoration:none;color:#fff;background:linear-gradient(135deg,#6366f1,#8b5cf6);box-shadow:0 4px 16px rgba(99,102,241,.3);transition:transform .15s,box-shadow .2s}}
                .btn:hover{{transform:translateY(-1px);box-shadow:0 6px 24px rgba(99,102,241,.4)}}
                .btn:active{{transform:scale(.97)}}
            </style>
        </head>
        <body>
            <div class="bg-canvas"><div class="orb orb-1"></div><div class="orb orb-2"></div></div>
            <div class="noise"></div>
            <div class="card">
                <div class="status-icon">{icon}</div>
                <h2>{message}</h2>
                <a href="/" class="btn">← Back to File Hub</a>
            </div>
        </body>
        </html>
        """
        self.wfile.write(html.encode('utf-8'))

    def _generate_web_interface(self):
        global UI_APP_INSTANCE
        is_two_way = (UI_APP_INSTANCE.conn_mode.get() == 1) if UI_APP_INSTANCE else True
        is_single_file = (UI_APP_INSTANCE.share_type.get() == 2) if UI_APP_INSTANCE else False

        decoded_path = urllib.parse.unquote(self.path)
        current_relative_path = decoded_path if decoded_path.endswith('/') else decoded_path + '/'
        path = self.translate_path(self.path)

        files_json = []
        back_button_html = ""

        if is_single_file:
            filename = os.path.basename(UI_APP_INSTANCE.selected_file.get()) if UI_APP_INSTANCE else ""
            if filename:
                files_json.append({
                    "name": filename,
                    "type": "file",
                    "size": os.path.getsize(os.path.join(path, filename)),
                    "mtime": os.path.getmtime(os.path.join(path, filename))
                })
            current_relative_path = "[Secure Single File Sandbox]"
        else:
            try:
                raw_list = os.listdir(path)
                raw_list = [f for f in raw_list if not f.startswith('.')]
                dirs = []
                files = []
                for name in raw_list:
                    full = os.path.join(path, name)
                    if os.path.isdir(full):
                        dirs.append(name)
                    else:
                        files.append(name)
                dirs.sort(key=str.lower)
                files.sort(key=str.lower)
                sorted_list = dirs + files
                for name in sorted_list:
                    full = os.path.join(path, name)
                    ftype = "folder" if os.path.isdir(full) else "file"
                    size = os.path.getsize(full) if ftype == "file" else 0
                    mtime = os.path.getmtime(full)
                    files_json.append({"name": name, "type": ftype, "size": size, "mtime": mtime})
            except OSError:
                pass

            if current_relative_path != '/':
                parent_path = os.path.dirname(current_relative_path.rstrip('/'))
                if not parent_path.endswith('/'): parent_path += '/'
                back_button_html = f'<a href="{urllib.parse.quote(parent_path)}" class="back-link"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5M12 19l-7-7 7-7"/></svg> Back</a>'

        upload_section_html = ""
        if is_two_way:
            upload_section_html = """
            <section class="upload-section">
                <div class="section-header">
                    <span class="section-icon">☁️</span>
                    <h3>Upload Files</h3>
                </div>
                <div class="drop-zone" id="dropZone">
                    <div class="drop-zone-inner">
                        <div class="drop-icon">
                            <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
                        </div>
                        <p class="drop-text">Drop files here or <span class="drop-browse">browse</span></p>
                        <p class="drop-hint">Supports multiple files & clipboard paste</p>
                    </div>
                    <input type="file" id="fileInput" multiple>
                </div>
                <ul class="queue-list" id="fileQueue"></ul>
                <div class="progress-wrapper" id="progressContainer" style="display:none">
                    <div class="progress-track"><div class="progress-fill" id="progressFill"></div></div>
                    <span class="progress-label" id="progressText">0%</span>
                </div>
                <button type="button" id="uploadBtn" class="upload-btn" style="display:none">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
                    Upload Files
                </button>
                <div id="uploadStatus" class="upload-status"></div>
            </section>
            """

        mode_label = "Bi-Directional" if is_two_way else "Read-Only"
        mode_cls = "mode-bidi" if is_two_way else "mode-readonly"

        html = f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>LAN File Hub</title>
            <style>
                *,*::before,*::after{{box-sizing:border-box;margin:0;padding:0}}
                :root{{
                    --bg:#06070a;--surface:rgba(255,255,255,.04);--surface-2:rgba(255,255,255,.07);
                    --surface-3:rgba(255,255,255,.10);--border:rgba(255,255,255,.06);
                    --border-hover:rgba(255,255,255,.12);--text:#e8eaed;--text-dim:#6b7280;
                    --text-muted:#4b5563;--accent:#6366f1;--accent2:#8b5cf6;--accent-glow:rgba(99,102,241,.25);
                    --cyan:#22d3ee;--emerald:#10b981;--rose:#f43f5e;--amber:#f59e0b;
                    --radius-sm:8px;--radius-md:12px;--radius-lg:16px;--radius-xl:20px;--radius-2xl:24px;
                    --shadow:0 4px 24px rgba(0,0,0,.2);--shadow-lg:0 12px 40px rgba(0,0,0,.3);
                }}
                body.light{{
                    --bg:#f0f2f5;--surface:rgba(255,255,255,.75);--surface-2:rgba(255,255,255,.85);
                    --surface-3:rgba(255,255,255,.95);--border:rgba(0,0,0,.06);
                    --border-hover:rgba(0,0,0,.12);--text:#0f172a;--text-dim:#64748b;
                    --text-muted:#94a3b8;--accent:#6366f1;--accent2:#8b5cf6;
                    --shadow:0 4px 24px rgba(0,0,0,.06);--shadow-lg:0 12px 40px rgba(0,0,0,.1);
                }}
                body{{
                    font-family:'Inter',-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
                    background:var(--bg);color:var(--text);min-height:100vh;
                    line-height:1.5;transition:background .4s,color .4s;
                }}
                .bg-canvas{{position:fixed;inset:0;z-index:0;pointer-events:none;overflow:hidden}}
                .orb{{position:absolute;border-radius:50%;filter:blur(120px);opacity:.35;will-change:transform}}
                .orb-1{{width:600px;height:600px;background:#6366f1;top:-15%;left:-10%;animation:drift 22s ease-in-out infinite alternate}}
                .orb-2{{width:500px;height:500px;background:#06b6d4;bottom:-12%;right:-8%;animation:drift 19s ease-in-out infinite alternate-reverse}}
                .orb-3{{width:450px;height:450px;background:#8b5cf6;top:35%;left:50%;animation:drift 24s ease-in-out infinite alternate;animation-delay:-9s}}
                body.light .orb{{opacity:.18;filter:blur(140px)}}
                @keyframes drift{{
                    0%{{transform:translate(0,0) scale(1)}}33%{{transform:translate(50px,-35px) scale(1.06)}}
                    66%{{transform:translate(-30px,40px) scale(.94)}}100%{{transform:translate(20px,15px) scale(1.02)}}
                }}
                .noise{{
                    position:fixed;inset:0;z-index:1;pointer-events:none;opacity:.03;
                    background-image:url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.7' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
                }}

                .app{{position:relative;z-index:2;max-width:860px;margin:0 auto;padding:20px 16px 40px}}

                .app-header{{
                    display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;
                    margin-bottom:24px;animation:fadeUp .5s cubic-bezier(.16,1,.3,1) both;
                }}
                .header-left{{display:flex;align-items:center;gap:14px;flex-wrap:wrap}}
                .app-header h1{{font-size:22px;font-weight:700;letter-spacing:-.4px}}
                .mode-badge{{
                    font-size:11px;font-weight:600;padding:4px 12px;border-radius:999px;letter-spacing:.3px;text-transform:uppercase;
                }}
                .mode-bidi{{background:rgba(16,185,129,.12);color:#10b981;border:1px solid rgba(16,185,129,.2)}}
                .mode-readonly{{background:rgba(245,158,11,.12);color:#f59e0b;border:1px solid rgba(245,158,11,.2)}}
                body.light .mode-bidi{{background:rgba(16,185,129,.1);color:#059669}}
                body.light .mode-readonly{{background:rgba(245,158,11,.1);color:#d97706}}
                .header-actions{{display:flex;gap:6px}}
                .icon-btn{{
                    width:38px;height:38px;border:1px solid var(--border);border-radius:var(--radius-md);
                    background:var(--surface);backdrop-filter:blur(12px);cursor:pointer;
                    display:flex;align-items:center;justify-content:center;font-size:16px;
                    transition:background .2s,border-color .2s,transform .15s;color:var(--text);
                }}
                .icon-btn:hover{{background:var(--surface-2);border-color:var(--border-hover)}}
                .icon-btn:active{{transform:scale(.93)}}

                .path-bar{{
                    display:flex;align-items:center;gap:8px;padding:10px 16px;margin-bottom:16px;
                    background:var(--surface);border:1px solid var(--border);border-radius:var(--radius-lg);
                    backdrop-filter:blur(16px);font-size:13px;overflow-x:auto;
                    animation:fadeUp .5s cubic-bezier(.16,1,.3,1) .05s both;
                }}
                .path-bar::-webkit-scrollbar{{height:0}}
                .path-label{{color:var(--text-dim);font-weight:600;white-space:nowrap}}
                .path-value{{font-family:'JetBrains Mono','SF Mono',monospace;color:var(--accent);white-space:nowrap}}
                .back-link{{
                    display:inline-flex;align-items:center;gap:6px;padding:6px 14px;margin-bottom:8px;
                    background:var(--surface);border:1px solid var(--border);border-radius:var(--radius-md);
                    color:var(--text-dim);font-size:13px;font-weight:500;text-decoration:none;
                    transition:background .2s,color .2s,border-color .2s;
                    animation:fadeUp .5s cubic-bezier(.16,1,.3,1) .08s both;
                }}
                .back-link:hover{{background:var(--surface-2);color:var(--text);border-color:var(--border-hover)}}

                .toolbar{{
                    display:flex;gap:8px;margin-bottom:16px;flex-wrap:wrap;
                    animation:fadeUp .5s cubic-bezier(.16,1,.3,1) .1s both;
                }}
                .search-wrapper{{
                    flex:1;min-width:200px;position:relative;display:flex;align-items:center;
                }}
                .search-wrapper svg{{position:absolute;left:12px;color:var(--text-dim);pointer-events:none}}
                .search-input{{
                    width:100%;padding:10px 12px 10px 38px;border:1px solid var(--border);border-radius:var(--radius-md);
                    background:var(--surface);color:var(--text);font-size:14px;outline:none;
                    transition:border-color .2s,box-shadow .2s,background .2s;
                    backdrop-filter:blur(12px);
                }}
                .search-input::placeholder{{color:var(--text-muted)}}
                .search-input:focus{{border-color:var(--accent);box-shadow:0 0 0 3px var(--accent-glow);background:var(--surface-2)}}
                .tool-btn{{
                    padding:8px 14px;border:1px solid var(--border);border-radius:var(--radius-md);
                    background:var(--surface);color:var(--text-dim);font-size:12px;font-weight:600;
                    cursor:pointer;transition:all .2s;white-space:nowrap;backdrop-filter:blur(12px);
                }}
                .tool-btn:hover{{background:var(--surface-2);color:var(--text);border-color:var(--border-hover)}}
                .tool-btn:active{{transform:scale(.96)}}
                .tool-btn.sort-active{{background:var(--accent);color:#fff;border-color:var(--accent)}}
                .tool-btn.group-active{{background:var(--amber);color:#000;border-color:var(--amber)}}
                .sort-arrow{{font-size:10px;margin-left:2px}}

                .view-toggle{{display:flex;border:1px solid var(--border);border-radius:var(--radius-md);overflow:hidden}}
                .view-btn{{
                    padding:8px 10px;border:none;background:var(--surface);color:var(--text-dim);
                    cursor:pointer;transition:all .2s;display:flex;align-items:center;justify-content:center;
                }}
                .view-btn:hover{{color:var(--text)}}
                .view-btn.active{{background:var(--accent);color:#fff}}
                .view-btn svg{{width:16px;height:16px}}

                .file-container{{animation:fadeUp .5s cubic-bezier(.16,1,.3,1) .15s both}}
                .file-grid{{
                    display:grid;gap:10px;
                    grid-template-columns:repeat(auto-fill,minmax(170px,1fr));
                }}
                .file-container.list-view .file-grid{{
                    grid-template-columns:1fr;gap:4px;
                }}

                .file-card{{
                    position:relative;padding:20px 14px 14px;border:1px solid var(--border);border-radius:var(--radius-lg);
                    background:var(--surface);backdrop-filter:blur(16px);cursor:pointer;
                    transition:transform .2s cubic-bezier(.16,1,.3,1),border-color .2s,box-shadow .2s,background .2s;
                    display:flex;flex-direction:column;align-items:center;text-align:center;gap:6px;
                }}
                .file-card:hover{{transform:translateY(-2px);border-color:var(--border-hover);box-shadow:var(--shadow);background:var(--surface-2)}}
                .file-card:active{{transform:translateY(0) scale(.98)}}
                .file-card .card-cb{{
                    position:absolute;top:8px;left:8px;width:18px;height:18px;accent-color:var(--accent);
                    cursor:pointer;z-index:2;
                }}
                .file-card .card-icon{{font-size:36px;line-height:1;margin-bottom:4px;pointer-events:none}}
                .file-card .card-name{{
                    font-size:13px;font-weight:500;word-break:break-word;line-height:1.3;
                    display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;pointer-events:none;
                }}
                .file-card .card-meta{{font-size:11px;color:var(--text-dim);pointer-events:none}}
                .file-card.folder-card{{border-color:rgba(245,158,11,.15)}}
                .file-card.folder-card:hover{{border-color:rgba(245,158,11,.3);box-shadow:0 4px 20px rgba(245,158,11,.08)}}

                .file-container.list-view .file-card{{
                    flex-direction:row;padding:10px 14px;text-align:left;gap:12px;align-items:center;
                }}
                .file-container.list-view .file-card .card-cb{{position:static;flex-shrink:0}}
                .file-container.list-view .file-card .card-icon{{font-size:22px;margin:0;flex-shrink:0}}
                .file-container.list-view .file-card .card-name{{flex:1;min-width:0;-webkit-line-clamp:1}}
                .file-container.list-view .file-card .card-meta{{flex-shrink:0;font-size:12px}}

                .empty-state{{
                    text-align:center;padding:48px 20px;color:var(--text-dim);
                    animation:fadeUp .4s ease both;
                }}
                .empty-icon{{font-size:48px;margin-bottom:12px;opacity:.5}}
                .empty-title{{font-size:16px;font-weight:600;margin-bottom:4px;color:var(--text)}}
                .empty-sub{{font-size:13px}}

                .selection-bar{{
                    display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-top:16px;
                    padding:14px 18px;background:var(--surface);border:1px solid var(--border);
                    border-radius:var(--radius-lg);backdrop-filter:blur(16px);
                    animation:fadeUp .5s cubic-bezier(.16,1,.3,1) .2s both;
                }}
                .sel-count{{font-size:13px;color:var(--text-dim);font-weight:500;flex:1}}
                .action-btn{{
                    padding:9px 18px;border:none;border-radius:var(--radius-md);font-size:13px;
                    font-weight:600;cursor:pointer;transition:all .2s;display:inline-flex;
                    align-items:center;gap:6px;
                }}
                .action-btn:active{{transform:scale(.96)}}
                .action-btn.primary{{background:linear-gradient(135deg,#6366f1,#8b5cf6);color:#fff;box-shadow:0 4px 16px rgba(99,102,241,.25)}}
                .action-btn.primary:hover{{box-shadow:0 6px 24px rgba(99,102,241,.35);transform:translateY(-1px)}}
                .action-btn.primary:disabled{{opacity:.4;cursor:not-allowed;transform:none;box-shadow:none}}
                .action-btn.secondary{{background:var(--surface-2);color:var(--text);border:1px solid var(--border)}}
                .action-btn.secondary:hover{{background:var(--surface-3);border-color:var(--border-hover)}}

                .upload-section{{
                    margin-top:24px;padding:24px;background:var(--surface);border:1px solid var(--border);
                    border-radius:var(--radius-xl);backdrop-filter:blur(16px);
                    animation:fadeUp .5s cubic-bezier(.16,1,.3,1) .25s both;
                }}
                .section-header{{display:flex;align-items:center;gap:8px;margin-bottom:16px}}
                .section-icon{{font-size:20px}}
                .section-header h3{{font-size:15px;font-weight:600}}
                .drop-zone{{
                    position:relative;border:2px dashed var(--border);border-radius:var(--radius-lg);
                    padding:32px 20px;text-align:center;cursor:pointer;
                    transition:border-color .3s,background .3s,box-shadow .3s;
                }}
                .drop-zone:hover,.drop-zone.dragover{{
                    border-color:var(--accent);background:rgba(99,102,241,.04);
                    box-shadow:0 0 0 4px var(--accent-glow);
                }}
                .drop-zone-inner{{pointer-events:none}}
                .drop-icon{{color:var(--text-dim);margin-bottom:8px}}
                .drop-text{{font-size:14px;color:var(--text-dim);margin-bottom:2px}}
                .drop-browse{{color:var(--accent);font-weight:600}}
                .drop-hint{{font-size:12px;color:var(--text-muted)}}
                .drop-zone input[type="file"]{{position:absolute;inset:0;opacity:0;cursor:pointer}}
                .queue-list{{list-style:none;margin:10px 0}}
                .queue-item{{
                    display:flex;align-items:center;justify-content:space-between;gap:10px;
                    padding:8px 12px;background:var(--surface-2);border-radius:var(--radius-sm);
                    margin-bottom:4px;font-size:13px;animation:fadeUp .25s ease both;
                }}
                .queue-item-name{{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
                .remove-btn{{
                    background:none;border:none;color:var(--rose);cursor:pointer;font-size:16px;
                    padding:2px 6px;border-radius:6px;transition:background .2s;
                }}
                .remove-btn:hover{{background:rgba(244,63,94,.1)}}
                .progress-wrapper{{margin:10px 0;display:flex;align-items:center;gap:10px}}
                .progress-track{{
                    flex:1;height:8px;background:var(--surface-3);border-radius:999px;overflow:hidden;
                }}
                .progress-fill{{
                    height:100%;width:0%;border-radius:999px;
                    background:linear-gradient(90deg,#6366f1,#22d3ee);
                    transition:width .2s;position:relative;
                }}
                .progress-fill::after{{
                    content:'';position:absolute;inset:0;
                    background:linear-gradient(90deg,transparent,rgba(255,255,255,.2),transparent);
                    animation:shimmer 1.5s infinite;
                }}
                @keyframes shimmer{{0%{{transform:translateX(-100%)}}100%{{transform:translateX(100%)}}}}
                .progress-label{{font-size:12px;color:var(--text-dim);font-weight:600;min-width:36px;text-align:right}}
                .upload-btn{{
                    width:100%;padding:12px;border:none;border-radius:var(--radius-md);
                    background:linear-gradient(135deg,#10b981,#059669);color:#fff;font-size:14px;
                    font-weight:600;cursor:pointer;display:flex;align-items:center;justify-content:center;
                    gap:8px;transition:all .2s;box-shadow:0 4px 16px rgba(16,185,129,.25);margin-top:8px;
                }}
                .upload-btn:hover{{transform:translateY(-1px);box-shadow:0 6px 24px rgba(16,185,129,.35)}}
                .upload-btn:active{{transform:scale(.98)}}
                .upload-status{{margin-top:8px;font-size:13px;text-align:center}}

                .toast-container{{position:fixed;bottom:20px;right:20px;z-index:9999;display:flex;flex-direction:column;gap:8px}}
                .toast{{
                    padding:12px 20px;background:var(--surface-3);border:1px solid var(--border);
                    border-radius:var(--radius-md);color:var(--text);font-size:13px;font-weight:500;
                    backdrop-filter:blur(20px);box-shadow:var(--shadow-lg);
                    transform:translateX(120%);transition:transform .35s cubic-bezier(.16,1,.3,1);
                    max-width:320px;
                }}
                .toast.show{{transform:translateX(0)}}

                .app-footer{{
                    text-align:center;margin-top:32px;font-size:11px;color:var(--text-muted);
                    animation:fadeUp .5s cubic-bezier(.16,1,.3,1) .3s both;
                }}

                @keyframes fadeUp{{
                    from{{opacity:0;transform:translateY(16px)}}to{{opacity:1;transform:translateY(0)}}
                }}
                @keyframes cardEnter{{
                    from{{opacity:0;transform:translateY(10px) scale(.96)}}to{{opacity:1;transform:translateY(0) scale(1)}}
                }}

                @media(max-width:600px){{
                    .app{{padding:14px 10px 32px}}
                    .app-header h1{{font-size:18px}}
                    .file-grid{{grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:8px}}
                    .file-card{{padding:16px 10px 12px}}
                    .file-card .card-icon{{font-size:28px}}
                    .file-card .card-name{{font-size:12px}}
                    .toolbar{{gap:6px}}
                    .selection-bar{{padding:10px 14px}}
                    .action-btn{{padding:8px 14px;font-size:12px}}
                }}
                @media(max-width:380px){{
                    .file-grid{{grid-template-columns:repeat(2,1fr)}}
                }}

                ::-webkit-scrollbar{{width:6px;height:6px}}
                ::-webkit-scrollbar-track{{background:transparent}}
                -webkit-scrollbar-thumb{{background:var(--border);border-radius:999px}}
                ::-webkit-scrollbar-thumb:hover{{background:var(--border-hover)}}
            </style>
        </head>
        <body>
            <div class="bg-canvas"><div class="orb orb-1"></div><div class="orb orb-2"></div><div class="orb orb-3"></div></div>
            <div class="noise"></div>

            <div class="app">
                <header class="app-header">
                    <div class="header-left">
                        <h1>🌐 LAN File Hub</h1>
                        <span class="mode-badge {mode_cls}">{mode_label}</span>
                    </div>
                    <div class="header-actions">
                        <div class="view-toggle">
                            <button class="view-btn active" id="gridViewBtn" title="Grid View">
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg>
                            </button>
                            <button class="view-btn" id="listViewBtn" title="List View">
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/><line x1="3" y1="6" x2="3.01" y2="6"/><line x1="3" y1="12" x2="3.01" y2="12"/><line x1="3" y1="18" x2="3.01" y2="18"/></svg>
                            </button>
                        </div>
                        <button class="icon-btn" id="themeToggle" title="Toggle theme">🌙</button>
                    </div>
                </header>

                <div class="path-bar">
                    <span class="path-label">📂</span>
                    <span class="path-value">{current_relative_path}</span>
                </div>

                {back_button_html}

                <div class="toolbar">
                    <div class="search-wrapper">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
                        <input type="text" id="searchInput" class="search-input" placeholder="Search files and folders...">
                    </div>
                    <button class="tool-btn sort-active" id="sortNameBtn">Name<span class="sort-arrow">↑</span></button>
                    <button class="tool-btn" id="sortSizeBtn">Size<span class="sort-arrow"></span></button>
                    <button class="tool-btn" id="sortDateBtn">Date<span class="sort-arrow"></span></button>
                    <button class="tool-btn" id="groupTypeBtn">Group</button>
                </div>

                <div class="file-container" id="fileContainer">
                    <div class="file-grid" id="fileGrid"></div>
                </div>

                <div class="selection-bar">
                    <span class="sel-count" id="selCount">No files selected</span>
                    <button class="action-btn primary" id="dlSelectedBtn" disabled>
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
                        Download Selected
                    </button>
                    <button class="action-btn secondary" id="dlAllBtn">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
                        All ZIP
                    </button>
                </div>

                {upload_section_html}

                <footer class="app-footer">LAN File Share · Hamidreza Mehrabadi</footer>
            </div>

            <div class="toast-container" id="toastContainer"></div>

            <script>
                const fileData = {json.dumps(files_json)};
                let currentSort = 'name', sortAsc = true, groupByType = false, currentView = 'grid';

                function getFileIcon(name, type) {{
                    if (type === 'folder') return {{ icon: '📁', cls: 'folder-card' }};
                    const ext = name.lastIndexOf('.') > 0 ? name.slice(name.lastIndexOf('.')+1).toLowerCase() : '';
                    const map = {{
                        jpg:'🖼️',jpeg:'🖼️',png:'🖼️',gif:'🖼️',svg:'🖼️',webp:'🖼️',bmp:'🖼️',ico:'🖼️',
                        mp4:'🎬',avi:'🎬',mkv:'🎬',mov:'🎬',wmv:'🎬',flv:'🎬',webm:'🎬',
                        mp3:'🎵',wav:'🎵',flac:'🎵',aac:'🎵',ogg:'🎵',m4a:'🎵',wma:'🎵',
                        pdf:'📕',doc:'📝',docx:'📝',odt:'📝',rtf:'📝',
                        xls:'📊',xlsx:'📊',csv:'📊',ods:'📊',
                        ppt:'📋',pptx:'📋',odp:'📋',
                        zip:'📦',rar:'📦','7z':'📦',tar:'📦',gz:'📦',bz2:'📦',xz:'📦',
                        js:'⚡',ts:'⚡',py:'🐍',html:'🌐',css:'🎨',json:'📋',xml:'📋',
                        txt:'📄',md:'📝',log:'📄',ini:'⚙️',cfg:'⚙️',yml:'⚙️',yaml:'⚙️',toml:'⚙️',
                        exe:'⚙️',msi:'⚙️',dmg:'⚙️',deb:'⚙️',apk:'📱',iso:'💿',
                        sql:'🗄️',db:'🗄️',sqlite:'🗄️',
                    }};
                    return {{ icon: map[ext] || '📄', cls: '' }};
                }}

                function formatSize(b) {{
                    if(b<1024) return b+' B';
                    if(b<1048576) return (b/1024).toFixed(1)+' KB';
                    if(b<1073741824) return (b/1048576).toFixed(1)+' MB';
                    return (b/1073741824).toFixed(2)+' GB';
                }}
                function formatDate(ts) {{
                    const d = new Date(ts*1000);
                    const now = new Date();
                    const diff = now - d;
                    if(diff < 60000) return 'Just now';
                    if(diff < 3600000) return Math.floor(diff/60000)+'m ago';
                    if(diff < 86400000) return Math.floor(diff/3600000)+'h ago';
                    if(diff < 604800000) return Math.floor(diff/86400000)+'d ago';
                    return d.toLocaleDateString(undefined,{{month:'short',day:'numeric'}});
                }}

                /* === UPDATE SORT BUTTON UI === */
                function updateSortButtons() {{
                    const sortBtns = [
                        {{ id:'sortNameBtn', key:'name', label:'Name' }},
                        {{ id:'sortSizeBtn', key:'size', label:'Size' }},
                        {{ id:'sortDateBtn', key:'date', label:'Date' }}
                    ];
                    sortBtns.forEach(sb => {{
                        const btn = document.getElementById(sb.id);
                        const isActive = currentSort === sb.key;
                        btn.classList.toggle('sort-active', isActive);
                        const arrowSpan = btn.querySelector('.sort-arrow');
                        if (isActive) {{
                            arrowSpan.textContent = sortAsc ? '↑' : '↓';
                        }} else {{
                            arrowSpan.textContent = '';
                        }}
                    }});
                    document.getElementById('groupTypeBtn').classList.toggle('group-active', groupByType);
                }}

                /* === RENDER === */
                function renderFiles(data) {{
                    const grid = document.getElementById('fileGrid');
                    grid.innerHTML = '';
                    if(data.length === 0) {{
                        grid.innerHTML = '<div class="empty-state"><div class="empty-icon">📂</div><div class="empty-title">No files found</div><div class="empty-sub">This directory is empty or no results match your search</div></div>';
                        updateSelection();
                        return;
                    }}
                    data.forEach((item, i) => {{
                        const {{icon, cls}} = getFileIcon(item.name, item.type);
                        const enc = encodeURIComponent(item.name);
                        const href = item.type === 'folder' ? enc+'/' : enc;
                        const isFile = item.type === 'file';

                        const card = document.createElement('div');
                        card.className = 'file-card' + (cls ? ' '+cls : '');
                        card.dataset.href = href;
                        card.dataset.type = item.type;
                        card.style.animation = 'cardEnter .35s cubic-bezier(.16,1,.3,1) '+(i*0.03)+'s both';

                        const cbHtml = isFile
                            ? '<input type="checkbox" class="card-cb" data-name="'+item.name.replace(/"/g,'&quot;')+'">'
                            : '';

                        const meta = isFile
                            ? formatSize(item.size)+' · '+formatDate(item.mtime)
                            : 'Folder';

                        card.innerHTML = cbHtml
                            +'<span class="card-icon">'+icon+'</span>'
                            +'<span class="card-name">'+item.name+'</span>'
                            +'<span class="card-meta">'+meta+'</span>';

                        grid.appendChild(card);
                    }});
                    updateSelection();
                }}

                /* === EVENT DELEGATION FOR FILE GRID === */
                document.getElementById('fileGrid').addEventListener('click', function(e) {{
                    /* Checkbox clicked — toggle it, do NOT navigate */
                    if (e.target.classList.contains('card-cb')) {{
                        /* Let the browser toggle the checkbox naturally */
                        e.stopPropagation();
                        updateSelection();
                        return;
                    }}
                    /* Card clicked (not checkbox) — navigate or download */
                    const card = e.target.closest('.file-card');
                    if (!card) return;
                    const href = card.dataset.href;
                    const type = card.dataset.type;
                    if (type === 'folder') {{
                        window.location.href = href;
                    }} else {{
                        const a = document.createElement('a');
                        a.href = href; a.download = '';
                        document.body.appendChild(a); a.click(); a.remove();
                    }}
                }});

                /* === FILTER & SORT === */
                function filterAndSort() {{
                    let arr = [...fileData];
                    const q = document.getElementById('searchInput').value.trim().toLowerCase();
                    if(q) arr = arr.filter(f => f.name.toLowerCase().includes(q));
                    arr.sort((a,b) => {{
                        if(a.type==='folder'&&b.type==='file') return -1;
                        if(a.type==='file'&&b.type==='folder') return 1;
                        if(currentSort==='name') return a.name.localeCompare(b.name)*(sortAsc?1:-1);
                        if(currentSort==='size') {{
                            if(a.type==='folder') return -1; if(b.type==='folder') return 1;
                            return (a.size-b.size)*(sortAsc?1:-1);
                        }}
                        if(currentSort==='date') return (a.mtime-b.mtime)*(sortAsc?1:-1);
                        return 0;
                    }});
                    if(groupByType) {{
                        const folders = arr.filter(f=>f.type==='folder');
                        const files = arr.filter(f=>f.type==='file');
                        const groups = {{}};
                        files.forEach(f => {{
                            const ext = f.name.lastIndexOf('.')>0 ? f.name.slice(f.name.lastIndexOf('.')).toLowerCase() : '_other';
                            if(!groups[ext]) groups[ext]=[];
                            groups[ext].push(f);
                        }});
                        const sorted = [];
                        Object.keys(groups).sort().forEach(ext => sorted.push(...groups[ext].sort((a,b)=>a.name.localeCompare(b.name))));
                        arr = folders.concat(sorted);
                    }}
                    renderFiles(arr);
                    updateSortButtons();
                }}

                document.getElementById('searchInput').addEventListener('input', filterAndSort);

                ['sortNameBtn','sortSizeBtn','sortDateBtn'].forEach(id => {{
                    document.getElementById(id).addEventListener('click', () => {{
                        const s = id.replace('sort','').replace('Btn','').toLowerCase();
                        if(currentSort===s) sortAsc=!sortAsc;
                        else {{ currentSort=s; sortAsc=true; }}
                        filterAndSort();
                    }});
                }});
                document.getElementById('groupTypeBtn').addEventListener('click', () => {{
                    groupByType=!groupByType;
                    filterAndSort();
                }});

                /* === VIEW TOGGLE === */
                const container = document.getElementById('fileContainer');
                document.getElementById('gridViewBtn').addEventListener('click', () => {{
                    currentView='grid'; container.classList.remove('list-view');
                    document.getElementById('gridViewBtn').classList.add('active');
                    document.getElementById('listViewBtn').classList.remove('active');
                }});
                document.getElementById('listViewBtn').addEventListener('click', () => {{
                    currentView='list'; container.classList.add('list-view');
                    document.getElementById('listViewBtn').classList.add('active');
                    document.getElementById('gridViewBtn').classList.remove('active');
                }});

                /* === SELECTION === */
                function getSelected() {{ return Array.from(document.querySelectorAll('.card-cb:checked')).map(c=>c.dataset.name); }}
                function updateSelection() {{
                    const n = getSelected().length;
                    const btn = document.getElementById('dlSelectedBtn');
                    const count = document.getElementById('selCount');
                    btn.disabled = n===0;
                    count.textContent = n ? n+' file'+(n>1?'s':'')+' selected' : 'No files selected';
                }}

                document.getElementById('dlSelectedBtn').addEventListener('click', () => {{
                    const s = getSelected(); if(s.length) downloadZip(s);
                }});
                document.getElementById('dlAllBtn').addEventListener('click', () => {{
                    const all = fileData.filter(f=>f.type==='file').map(f=>f.name);
                    if(!all.length) {{ showToast('No files to download'); return; }}
                    downloadZip(all);
                }});

                async function downloadZip(names) {{
                    try {{
                        const r = await fetch('/download_zip', {{
                            method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{files:names}})
                        }});
                        if(!r.ok) throw new Error('Server error');
                        const blob = await r.blob();
                        const url = URL.createObjectURL(blob);
                        const a = document.createElement('a'); a.href=url; a.download='download.zip';
                        document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
                        showToast('📦 ZIP downloaded with '+names.length+' file'+(names.length>1?'s':''));
                    }} catch(e) {{ showToast('❌ ZIP download failed'); }}
                }}

                /* === UPLOAD === */
                const fileInput = document.getElementById('fileInput');
                if(fileInput) {{
                    let dtContainer = new DataTransfer();
                    const fileQueue = document.getElementById('fileQueue');
                    const uploadBtn = document.getElementById('uploadBtn');
                    const dropZone = document.getElementById('dropZone');
                    const progressContainer = document.getElementById('progressContainer');
                    const progressFill = document.getElementById('progressFill');
                    const progressText = document.getElementById('progressText');
                    const uploadStatus = document.getElementById('uploadStatus');

                    fileInput.addEventListener('change', () => {{
                        for(let f of fileInput.files) dtContainer.items.add(f);
                        fileInput.files = dtContainer.files; renderQueue();
                    }});

                    ['dragenter','dragover'].forEach(ev => dropZone.addEventListener(ev, e => {{ e.preventDefault(); dropZone.classList.add('dragover'); }}));
                    ['dragleave','drop'].forEach(ev => dropZone.addEventListener(ev, e => {{ e.preventDefault(); dropZone.classList.remove('dragover'); }}));
                    dropZone.addEventListener('drop', e => {{
                        const files = e.dataTransfer.files;
                        for(let f of files) dtContainer.items.add(f);
                        fileInput.files = dtContainer.files; renderQueue();
                    }});

                    window.removeFile = function(i) {{
                        const nd = new DataTransfer();
                        const files = fileInput.files;
                        for(let j=0;j<files.length;j++) if(j!==i) nd.items.add(files[j]);
                        dtContainer=nd; fileInput.files=dtContainer.files; renderQueue();
                    }};

                    function renderQueue() {{
                        fileQueue.innerHTML='';
                        const files = fileInput.files;
                        if(!files.length) {{ uploadBtn.style.display='none'; return; }}
                        uploadBtn.style.display='flex';
                        for(let i=0;i<files.length;i++) {{
                            const li = document.createElement('li');
                            li.className='queue-item';
                            li.style.animationDelay=(i*0.03)+'s';
                            li.innerHTML='<span class="queue-item-name">📄 '+files[i].name+'</span><button class="remove-btn" onclick="removeFile('+i+')">✕</button>';
                            fileQueue.appendChild(li);
                        }}
                    }}

                    uploadBtn.addEventListener('click', () => {{
                        const files = fileInput.files;
                        if(!files.length) return;
                        const formData = new FormData();
                        for(let f of files) formData.append('files',f);
                        const xhr = new XMLHttpRequest();
                        xhr.open('POST','/',true);
                        xhr.upload.addEventListener('progress', e => {{
                            if(e.lengthComputable) {{
                                const pct = Math.round(e.loaded/e.total*100);
                                progressContainer.style.display='flex';
                                progressFill.style.width=pct+'%';
                                progressText.textContent=pct+'%';
                            }}
                        }});
                        xhr.addEventListener('load', () => {{
                            if(xhr.status===200) {{
                                progressContainer.style.display='none';
                                uploadStatus.innerHTML='<span style="color:var(--emerald)">✅ Upload successful!</span>';
                                dtContainer=new DataTransfer(); fileInput.files=dtContainer.files; renderQueue();
                                setTimeout(()=>location.reload(),1200);
                            }} else uploadStatus.innerHTML='<span style="color:var(--rose)">❌ Upload failed</span>';
                        }});
                        xhr.addEventListener('error', () => uploadStatus.innerHTML='<span style="color:var(--rose)">❌ Network error</span>');
                        xhr.send(formData);
                    }});
                }}

                /* === PASTE UPLOAD === */
                document.addEventListener('paste', async e => {{
                    const items = e.clipboardData.items;
                    for(let item of items) {{
                        if(item.type.startsWith('image/')) {{
                            e.preventDefault();
                            const blob = item.getAsFile();
                            const fd = new FormData();
                            fd.append('files', blob, 'clipboard_image.png');
                            try {{
                                const r = await fetch('/', {{method:'POST',body:fd}});
                                if(r.ok) {{ showToast('🖼️ Image pasted & uploaded!'); setTimeout(()=>location.reload(),1000); }}
                                else showToast('❌ Image upload failed');
                            }} catch(err) {{ showToast('❌ Upload error'); }}
                            break;
                        }}
                    }}
                }});

                /* === THEME === */
                const themeBtn = document.getElementById('themeToggle');
                const prefersDark = window.matchMedia('(prefers-color-scheme:dark)').matches;
                if(localStorage.getItem('theme')==='light' || (localStorage.getItem('theme')===null && !prefersDark)) {{
                    document.body.classList.add('light'); themeBtn.textContent='☀️';
                }}
                themeBtn.addEventListener('click', () => {{
                    document.body.classList.toggle('light');
                    const isLight = document.body.classList.contains('light');
                    themeBtn.textContent = isLight ? '☀️' : '🌙';
                    localStorage.setItem('theme', isLight ? 'light' : 'dark');
                }});

                /* === TOAST === */
                function showToast(msg) {{
                    const container = document.getElementById('toastContainer');
                    const toast = document.createElement('div');
                    toast.className='toast'; toast.textContent=msg;
                    container.appendChild(toast);
                    requestAnimationFrame(()=>requestAnimationFrame(()=>toast.classList.add('show')));
                    setTimeout(()=>{{
                        toast.classList.remove('show');
                        setTimeout(()=>toast.remove(),400);
                    }},2800);
                }}

                /* === INIT === */
                filterAndSort();
            </script>
        </body>
        </html>
        """
        return html


# =====================================================================
# 2. MODERNIZED DESKTOP INTERFACE (GUI + Headless support)
# =====================================================================
class FileShareApp:
    def __init__(self, root):
        global UI_APP_INSTANCE
        UI_APP_INSTANCE = self

        self.root = root
        self.root.title("LAN Secure File Share Tool v4.0")
        self.root.geometry("680x820")
        self.root.resizable(True, True)
        self.root.configure(bg="#f8fafc")

        self.directory = StringVar()
        self.port = StringVar(value="8000")
        self.ip_address = StringVar(value="...")

        self.conn_mode = IntVar(value=1)
        self.share_type = IntVar(value=1)

        self.selected_file = StringVar()
        self.server_pass_var = StringVar(value="••••")

        self.hide_timer_id = None
        self.qr_timer_id = None
        self.qr_window = None

        self.setup_ui()
        self.update_ip()

        self.conn_mode.trace("w", self.on_conn_mode_change)
        self.share_type.trace("w", self.on_share_type_change)

        self.server_thread = None
        self.httpd = None

        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def write_log(self, text):
        self.log_box.config(state="normal")
        self.log_box.insert("end", text + "\n")
        self.log_box.see("end")
        self.log_box.config(state="disabled")

    def update_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            self.ip_address.set(ip)
        except:
            self.ip_address.set("127.0.0.1")

    def setup_ui(self):
        self.canvas = tk.Canvas(self.root, bg="#f8fafc", highlightthickness=0)
        self.scrollbar = tk.Scrollbar(self.root, orient="vertical", command=self.canvas.yview)

        self.main_frame = Frame(self.canvas, bg="#f8fafc", padx=25, pady=15)
        self.main_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.create_window((0, 0), window=self.main_frame, anchor="nw", width=650)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.root.bind_all("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-1*(e.delta/120)), "units"))
        self.root.bind_all("<Button-4>", lambda e: self.canvas.yview_scroll(-1, "units"))
        self.root.bind_all("<Button-5>", lambda e: self.canvas.yview_scroll(1, "units"))

        Label(self.main_frame, text="1. CONNECTION DIRECTION MODE", bg="#f8fafc", fg="#64748b", font=("sans-serif", 9, "bold")).grid(row=0, column=0, sticky="w", pady=(0,4))
        self.mode_frame = Frame(self.main_frame, bg="#ffffff", bd=1, relief="solid", padx=15, pady=8)
        self.mode_frame.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0,10))
        self.cmb1 = Radiobutton(self.mode_frame, text="Two-Way Mode (view, download & UPLOAD)", variable=self.conn_mode, value=1, bg="#ffffff", fg="#0f172a")
        self.cmb1.pack(anchor="w", pady=2)
        self.cmb2 = Radiobutton(self.mode_frame, text="One-Way Mode (view & download only)", variable=self.conn_mode, value=2, bg="#ffffff", fg="#0f172a")
        self.cmb2.pack(anchor="w", pady=2)

        Label(self.main_frame, text="2. SHARE SCOPE TARGET", bg="#f8fafc", fg="#64748b", font=("sans-serif", 9, "bold")).grid(row=2, column=0, sticky="w", pady=(4,4))
        self.scope_frame = Frame(self.main_frame, bg="#ffffff", bd=1, relief="solid", padx=15, pady=8)
        self.scope_frame.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(0,10))
        self.rb1 = Radiobutton(self.scope_frame, text="Share Full Directory/Folder", variable=self.share_type, value=1, bg="#ffffff", fg="#0f172a")
        self.rb1.pack(anchor="w", pady=2)
        self.rb2 = Radiobutton(self.scope_frame, text="Share Single Isolated File Only", variable=self.share_type, value=2, bg="#ffffff", fg="#0f172a")
        self.rb2.pack(anchor="w", pady=2)

        Label(self.main_frame, text="3. TARGET RESOURCE PATH", bg="#f8fafc", fg="#64748b", font=("sans-serif", 9, "bold")).grid(row=4, column=0, sticky="w", pady=(4,4))
        self.path_wrapper = Frame(self.main_frame, bg="#f8fafc")
        self.path_wrapper.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(0,10))
        self.dir_frame = Frame(self.path_wrapper, bg="#f8fafc")
        self.dir_frame.pack(fill="x")
        self.dir_entry = Entry(self.dir_frame, textvariable=self.directory, font=("sans-serif",10))
        self.dir_entry.pack(side="left", ipady=5, expand=True, fill="x")
        self.dir_button = Button(self.dir_frame, text="Browse Folder", command=self.select_directory, font=("sans-serif",9,"bold"), bg="#cbd5e1", bd=0, padx=14)
        self.dir_button.pack(side="left", padx=(8,0), ipady=4)
        self.file_frame = Frame(self.path_wrapper, bg="#f8fafc")
        self.file_entry = Entry(self.file_frame, textvariable=self.selected_file, font=("sans-serif",10))
        self.file_entry.pack(side="left", ipady=5, expand=True, fill="x")
        self.file_button = Button(self.file_frame, text="Browse File", command=self.select_single_file, font=("sans-serif",9,"bold"), bg="#cbd5e1", bd=0, padx=14)
        self.file_button.pack(side="left", padx=(8,0), ipady=4)

        middle_grid = Frame(self.main_frame, bg="#f8fafc")
        middle_grid.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(4,10))
        net_card = Frame(middle_grid, bg="#ffffff", bd=1, relief="solid", padx=15, pady=12)
        net_card.pack(side="left", expand=True, fill="both", padx=(0,6))
        Label(net_card, text="NETWORK CONFIG", bg="#ffffff", fg="#64748b", font=("sans-serif",8,"bold")).pack(anchor="w", pady=(0,6))
        f_p = Frame(net_card, bg="#ffffff"); f_p.pack(fill="x", pady=2)
        Label(f_p, text="Port:", bg="#ffffff").pack(side="left")
        self.port_entry = Entry(f_p, textvariable=self.port, width=8, font=("sans-serif",9,"bold"), justify="center")
        self.port_entry.pack(side="left", padx=5)
        f_ip = Frame(net_card, bg="#ffffff"); f_ip.pack(fill="x", pady=4)
        Label(f_ip, text="Local IP:", bg="#ffffff").pack(side="left")
        Entry(f_ip, textvariable=self.ip_address, width=14, font=("sans-serif",9,"bold"), fg="#3b82f6", state="readonly", bd=0, bg="#ffffff").pack(side="left")
        sec_card = Frame(middle_grid, bg="#fff1f2", bd=1, relief="solid", padx=15, pady=10)
        sec_card.pack(side="left", expand=True, fill="both", padx=(6,0))
        Label(sec_card, text="🔒 SECURITY CLIENT PIN", bg="#fff1f2", fg="#e11d48", font=("sans-serif",8,"bold")).pack(anchor="w", pady=(0,2))
        pin_ctrls = Frame(sec_card, bg="#fff1f2"); pin_ctrls.pack(fill="x", pady=2)
        self.pin_entry = Entry(pin_ctrls, textvariable=self.server_pass_var, width=6, font=("monospace",18,"bold"), fg="#e11d48", state="readonly", bd=0, bg="#fff1f2", justify="center")
        self.pin_entry.pack(side="left")
        self.toggle_btn = Button(pin_ctrls, text="👁️ Show (2s)", font=("sans-serif",8,"bold"), bg="#fecdd3", fg="#9f1239", bd=0, padx=8, pady=4, command=self.show_pin_temporary)
        self.toggle_btn.pack(side="left", padx=5)
        self.qr_btn = Button(sec_card, text="📱 10s QR Login", font=("sans-serif",8,"bold"), bg="#cbd5e1", fg="#0f172a", bd=0, pady=4, command=self.show_qr_temporary, state="disabled")
        self.qr_btn.pack(fill="x", pady=(8,0))

        Label(self.main_frame, text="4. LIVE ACCESS URL", bg="#f8fafc", fg="#64748b", font=("sans-serif",9,"bold")).grid(row=7, column=0, sticky="w", pady=(4,4))
        url_frame = Frame(self.main_frame, bg="#ffffff", bd=1, relief="solid", padx=4, pady=4)
        url_frame.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(0,12))
        self.url_entry = Entry(url_frame, font=("monospace",11), state="readonly", bd=0, fg="#2563eb", bg="#ffffff")
        self.url_entry.pack(side="left", expand=True, fill="x", padx=10, ipady=4)
        self.copy_btn = Button(url_frame, text="📋 Copy Link", font=("sans-serif",9,"bold"), bg="#3b82f6", fg="white", bd=0, padx=15, command=self.copy_url_to_clipboard)
        self.copy_btn.pack(side="right", ipady=4)

        btn_frame = Frame(self.main_frame, bg="#f8fafc")
        btn_frame.grid(row=9, column=0, columnspan=2, sticky="ew", pady=(4,8))
        self.toggle_srv_btn = Button(btn_frame, text="Start Secure Server 🚀", bg="#10b981", fg="white", font=("sans-serif",12,"bold"), command=self.toggle_server, bd=0, height=2)
        self.toggle_srv_btn.pack(side="left", expand=True, fill="x", padx=(0,4))
        self.cli_help_btn = Button(btn_frame, text="ℹ️ CLI Help", font=("sans-serif",9,"bold"), bg="#64748b", fg="white", command=self.show_cli_help, bd=0, padx=14, pady=8)
        self.cli_help_btn.pack(side="right")

        self.status_frame = Frame(self.main_frame, bg="#f8fafc")
        self.status_frame.grid(row=10, column=0, columnspan=2, pady=2)
        self.status_dot = Label(self.status_frame, text="●", bg="#f8fafc", fg="#ef4444", font=("sans-serif",14))
        self.status_dot.pack(side="left", padx=2)
        self.status_label = Label(self.status_frame, text="Server Offline", bg="#f8fafc", fg="#64748b", font=("sans-serif",9,"bold"))
        self.status_label.pack(side="left", padx=2)

        Label(self.main_frame, text="🖥️ LIVE LOG CONSOLE", bg="#f8fafc", fg="#64748b", font=("sans-serif",9,"bold")).grid(row=11, column=0, sticky="w", pady=(10,4))
        self.log_box = ScrolledText(self.main_frame, height=6, font=("sans-serif",9), bg="#0f172a", fg="#38bdf8", state="disabled", wrap="word")
        self.log_box.grid(row=12, column=0, columnspan=2, sticky="ew")
        self.write_log("Ready. Use GUI or CLI. See 'CLI Help' for headless mode.")

        Label(self.main_frame, text="Developed by: Hamidreza Mehrabadi", bg="#f8fafc", fg="#94a3b8", font=("sans-serif",8,"italic")).grid(row=13, column=0, columnspan=2, pady=(10,0), sticky="e")

        self.file_frame.pack_forget()

    def show_cli_help(self):
        help_win = tk.Toplevel(self.root)
        help_win.title("Command Line Help")
        help_win.geometry("620x400")
        help_win.configure(bg="#1e1e1e")
        help_win.resizable(False, False)

        header = tk.Label(help_win, text=" Headless Mode Usage ", font=("Consolas", 12, "bold"), bg="#1e1e1e", fg="#ffffff")
        header.pack(pady=(10,5))

        text_frame = Frame(help_win, bg="#1e1e1e")
        text_frame.pack(fill="both", expand=True, padx=10, pady=(0,10))

        help_text = """Run the script with arguments to start server without GUI.

python file_shareV3.py --path /shared/folder --port 8080 --mode 2 --password 1234

Options:
  --path <path>        Directory or file to share (required)
  --port <port>        Server port (default 8000)
  --mode <1|2>         1=Two-Way, 2=One-Way (default 1)
  --password <pin>     Set a 4-digit PIN (random if not set)
  --singlefile         Share a single file instead of directory
  --help               Show this help

Examples:
  python file_shareV3.py --path ./docs --port 9000 --mode 2
  python file_shareV3.py --path ./report.pdf --singlefile --port 8000 --password 5678
"""

        txt = ScrolledText(text_frame, font=("Consolas", 11), bg="#2d2d2d", fg="#dcdcdc", insertbackground="white", wrap="word", bd=0, padx=10, pady=10)
        txt.insert("1.0", help_text)
        txt.config(state="disabled")
        txt.pack(fill="both", expand=True)

        close_btn = Button(help_win, text="Close", command=help_win.destroy, bg="#3b82f6", fg="white", font=("sans-serif", 10, "bold"), bd=0, padx=20, pady=5)
        close_btn.pack(pady=(0,10))

    def toggle_server(self):
        if self.httpd and self.server_thread and self.server_thread.is_alive():
            self.stop_server()
        else:
            self.start_server()

    def on_conn_mode_change(self, *args): pass
    def on_share_type_change(self, *args):
        if self.share_type.get() == 2:
            self.dir_frame.pack_forget()
            self.file_frame.pack(fill="x")
            self.selected_file.set('')
        else:
            self.file_frame.pack_forget()
            self.dir_frame.pack(fill="x")
            self.directory.set('')

    def show_pin_temporary(self):
        global SERVER_PASSWORD
        if not SERVER_PASSWORD:
            messagebox.showwarning("Server Offline", "Please start the secure server first!")
            return
        if self.hide_timer_id: self.root.after_cancel(self.hide_timer_id)
        self.server_pass_var.set(SERVER_PASSWORD)
        self.toggle_btn.config(text="🔓 Revealed", bg="#9ec5fe", fg="#0a3622")
        self.hide_timer_id = self.root.after(2000, self.mask_pin_again)

    def mask_pin_again(self):
        self.server_pass_var.set("••••")
        self.toggle_btn.config(text="👁️ Show (2s)", bg="#fecdd3", fg="#9f1239")
        self.hide_timer_id = None

    def show_qr_temporary(self):
        global SERVER_PASSWORD, VALID_QR_TOKEN
        if not SERVER_PASSWORD:
            messagebox.showwarning("Server Offline", "Please start the secure server first!")
            return
        if self.qr_timer_id: self.root.after_cancel(self.qr_timer_id)
        if self.qr_window and self.qr_window.winfo_exists():
            self.qr_window.destroy()

        VALID_QR_TOKEN = str(uuid.uuid4())
        qr_url = f"http://{self.ip_address.get()}:{self.port.get()}/qr_login?token={VALID_QR_TOKEN}"

        qr = qrcode.QRCode(version=1, box_size=6, border=2)
        qr.add_data(qr_url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")

        self.qr_window = tk.Toplevel(self.root)
        self.qr_window.title("Scan to Login")
        self.qr_window.geometry("250x300")
        self.qr_window.configure(bg="white")
        self.qr_window.resizable(False, False)
        self.qr_window.attributes('-topmost', True)

        self.qr_photo = ImageTk.PhotoImage(img)
        tk.Label(self.qr_window, image=self.qr_photo, bg="white").pack(pady=10)
        self.qr_time_label = tk.Label(self.qr_window, text="Expires in 10s", fg="red", bg="white", font=("sans-serif", 12, "bold"))
        self.qr_time_label.pack()
        self.qr_countdown(10)

    def qr_countdown(self, seconds_left):
        global VALID_QR_TOKEN
        if not self.qr_window or not self.qr_window.winfo_exists():
            VALID_QR_TOKEN = ""
            return
        if seconds_left > 0:
            self.qr_time_label.config(text=f"Expires in {seconds_left}s")
            self.qr_timer_id = self.root.after(1000, self.qr_countdown, seconds_left - 1)
        else:
            self.qr_time_label.config(text="Expired!")
            VALID_QR_TOKEN = ""
            self.root.after(500, self.qr_window.destroy)

    def copy_url_to_clipboard(self):
        url_text = self.url_entry.get().strip()
        if url_text and url_text != "...":
            self.root.clipboard_clear()
            self.root.clipboard_append(url_text)
            self.root.update()
            self.copy_btn.config(text="✨ Copied!", bg="#10b981")
            self.root.after(1500, lambda: self.copy_btn.config(text="📋 Copy Link", bg="#3b82f6"))

    def select_directory(self):
        if self.httpd and self.server_thread and self.server_thread.is_alive():
            messagebox.showwarning("Server Running", "Stop the server before changing path.")
            return
        folder = filedialog.askdirectory(title="Select Shared Folder")
        if folder: self.directory.set(folder); self.selected_file.set("")

    def select_single_file(self):
        if self.httpd and self.server_thread and self.server_thread.is_alive():
            messagebox.showwarning("Server Running", "Stop the server before changing path.")
            return
        file_path = filedialog.askopenfilename(title="Select Shared File")
        if file_path: self.selected_file.set(file_path); self.directory.set("")

    def _set_config_widgets_state(self, state):
        for widget in (self.cmb1, self.cmb2, self.rb1, self.rb2,
                       self.dir_entry, self.dir_button,
                       self.file_entry, self.file_button,
                       self.port_entry):
            widget.config(state=state)

    def start_server(self):
        global SERVER_PASSWORD, VALID_SESSION
        if self.server_thread and self.server_thread.is_alive():
            messagebox.showinfo("Info", "Server already running.")
            return
        if self.share_type.get() == 1 and not self.directory.get():
            messagebox.showerror("Error", "Select a directory.")
            return
        elif self.share_type.get() == 2 and not self.selected_file.get():
            messagebox.showerror("Error", "Select a file.")
            return
        try:
            port = int(self.port.get())
        except ValueError:
            messagebox.showerror("Error", "Invalid port.")
            return

        SERVER_PASSWORD = f"{random.randint(1000, 9999)}"
        VALID_SESSION = os.urandom(16).hex()

        os.chdir(self.directory.get() if self.share_type.get() == 1 else os.path.dirname(self.selected_file.get()))
        self.httpd = HTTPServer(('0.0.0.0', port), SecureBiDirectionalHTTPHandler)
        self.server_thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.server_thread.start()

        self.url_entry.config(state="normal")
        self.url_entry.delete(0, "end")
        self.url_entry.insert(0, f"http://{self.ip_address.get()}:{port}/")
        self.url_entry.config(state="readonly")

        self.status_dot.config(fg="#10b981")
        self.status_label.config(text="Server Online")
        self.toggle_srv_btn.config(text="Stop Server", bg="#ef4444", fg="white")
        self._set_config_widgets_state("disabled")
        self.qr_btn.config(state="normal")
        self.write_log(f"Server started on port {port}. Scope: {'Directory' if self.share_type.get()==1 else 'File'}")

    def stop_server(self):
        if self.httpd:
            self.httpd.shutdown()
            self.httpd = None
        if self.server_thread and self.server_thread.is_alive():
            self.server_thread.join(timeout=2)
        self.server_thread = None
        if self.qr_window and self.qr_window.winfo_exists():
            self.qr_window.destroy()
            self.qr_window = None
        if self.qr_timer_id:
            self.root.after_cancel(self.qr_timer_id)
            self.qr_timer_id = None

        self.toggle_srv_btn.config(text="Start Secure Server 🚀", bg="#10b981", fg="white")
        self.status_dot.config(fg="#ef4444")
        self.status_label.config(text="Server Offline")
        self.url_entry.config(state="normal")
        self.url_entry.delete(0, "end")
        self.url_entry.insert(0, "...")
        self.url_entry.config(state="readonly")
        self._set_config_widgets_state("normal")
        self.qr_btn.config(state="disabled")
        self.write_log("Server stopped.")

    def on_closing(self):
        if self.httpd and self.server_thread and self.server_thread.is_alive():
            if messagebox.askokcancel("Quit", "Server is running. Stop it and exit?"):
                self.stop_server()
                self.root.destroy()
        else:
            self.root.destroy()


# =====================================================================
# HEADLESS MODE (Command Line Interface)
# =====================================================================
def parse_args():
    import argparse
    parser = argparse.ArgumentParser(description="LAN File Share Headless Server")
    parser.add_argument("--path", required=True, help="Directory or file to share")
    parser.add_argument("--port", type=int, default=8000, help="Server port (default 8000)")
    parser.add_argument("--mode", type=int, choices=[1,2], default=1, help="1=Two-Way, 2=One-Way")
    parser.add_argument("--password", type=str, default=None, help="4-digit PIN (random if not set)")
    parser.add_argument("--singlefile", action="store_true", help="Share a single file instead of directory")
    return parser.parse_args()

def run_headless(args):
    global SERVER_PASSWORD, VALID_SESSION, UI_APP_INSTANCE
    if args.singlefile:
        if not os.path.isfile(args.path):
            print(f"Error: '{args.path}' is not a file.")
            sys.exit(1)
        os.chdir(os.path.dirname(args.path))
        class FakeApp:
            share_type = IntVar(value=2)
            selected_file = StringVar(value=args.path)
            conn_mode = IntVar(value=args.mode)
            def write_log(self, msg): print(msg)
        UI_APP_INSTANCE = FakeApp()
    else:
        if not os.path.isdir(args.path):
            print(f"Error: '{args.path}' is not a directory.")
            sys.exit(1)
        os.chdir(args.path)
        class FakeApp:
            share_type = IntVar(value=1)
            selected_file = StringVar(value="")
            conn_mode = IntVar(value=args.mode)
            def write_log(self, msg): print(msg)
        UI_APP_INSTANCE = FakeApp()

    SERVER_PASSWORD = args.password if args.password else f"{random.randint(1000, 9999)}"
    VALID_SESSION = os.urandom(16).hex()

    port = args.port
    httpd = HTTPServer(('0.0.0.0', port), SecureBiDirectionalHTTPHandler)
    print(f"Server started on port {port}")
    print(f"Access PIN: {SERVER_PASSWORD}")
    print(f"URL: http://{socket.gethostbyname(socket.gethostname())}:{port}/")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        httpd.shutdown()

if __name__ == "__main__":
    if len(sys.argv) > 1:
        hide_current_terminal()
        args = parse_args()
        run_headless(args)
    else:
        root = tk.Tk()
        app = FileShareApp(root)
        root.mainloop()
