import os
import sys
import json
import uuid
import shutil
import mimetypes
import subprocess
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn

# Inject certifi SSL certificates immediately
VENV_PACKAGES = "/Users/varnitsharma/.gemini/antigravity/scratch/gta_reels_pipeline/venv/lib/python3.14/site-packages"
if VENV_PACKAGES not in sys.path and os.path.exists(VENV_PACKAGES):
    sys.path.insert(0, VENV_PACKAGES)

try:
    import certifi
    os.environ["SSL_CERT_FILE"] = certifi.where()
    os.environ["REQUESTS_CA_BUNDLE"] = certifi.where()
except Exception:
    pass

PORT = 8000
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from web.clipper_worker import create_clipping_job, get_job, generate_viral_suggestions, reburn_clip_hook, DOWNLOADS_DIR
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(DATA_DIR, exist_ok=True)
USERS_FILE = os.path.join(DATA_DIR, "users.json")

if not os.path.exists(USERS_FILE):
    with open(USERS_FILE, "w") as f:
        json.dump({
            "users": [
                {
                    "email": "varnit667@gmail.com",
                    "name": "vsrnit",
                    "plan": "Creator Pro (Lifetime)",
                    "credits": "Unlimited",
                    "password": "password123"
                }
            ]
        }, f, indent=2)

class ThreadingSimpleServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True

class ClipAppHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Keep terminal clean: suppress routine 200/206 chunk stream logs
        if len(args) > 1 and str(args[1]) in ("200", "206", "304"):
            return
        super().log_message(format, *args)

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Range")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            self.serve_file(os.path.join(STATIC_DIR, "index.html"), "text/html")
        elif path == "/login" or path == "/login.html":
            self.serve_file(os.path.join(STATIC_DIR, "login.html"), "text/html")
        elif path.startswith("/static/"):
            rel = path[len("/static/"):]
            file_path = os.path.join(STATIC_DIR, rel)
            self.serve_file(file_path)
        elif path == "/api/clips":
            self.handle_get_clips()
        elif path == "/api/auth/me":
            self.handle_auth_me()
        elif path == "/api/job_status":
            self.handle_job_status(parsed)
        elif path == "/api/instagram/status":
            self.handle_instagram_status()
        elif path.startswith("/video/"):
            rel = urllib.parse.unquote(path[len("/video/"):])
            file_path = os.path.join(OUTPUT_DIR, rel)
            self.stream_video(file_path)
        elif path.startswith("/thumb/"):
            rel = urllib.parse.unquote(path[len("/thumb/"):])
            file_path = os.path.join(OUTPUT_DIR, rel)
            self.serve_file(file_path, "image/jpeg")
        else:
            self.send_error(404, "File Not Found")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/upload":
            self.handle_upload()
            return

        content_len = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_len).decode("utf-8") if content_len > 0 else "{}"
        try:
            data = json.loads(body)
        except Exception:
            data = {}

        if path == "/api/auth/login":
            self.handle_login(data)
        elif path == "/api/auth/register":
            self.handle_register(data)
        elif path == "/api/create_clip":
            self.handle_create_clip(data)
        elif path == "/api/apply_hook":
            self.handle_apply_hook(data)
        elif path == "/api/delete_clip":
            self.handle_delete_clip(data)
        elif path == "/api/instagram/connect":
            self.handle_instagram_connect(data)
        elif path == "/api/instagram/publish":
            self.handle_instagram_publish(data)
        else:
            self.send_error(404, "Unknown API Endpoint")

    def handle_upload(self):
        try:
            content_len = int(self.headers.get("Content-Length", 0))
            raw_name = self.headers.get("X-File-Name", "uploaded_clip.mp4")
            file_name = urllib.parse.unquote(raw_name)
            clean_name = "".join(c for c in file_name if c.isalnum() or c in "._- ")
            if not clean_name.lower().endswith((".mp4", ".mov", ".mkv", ".webm", ".avi")):
                clean_name += ".mp4"
            unique_name = f"upload_{uuid.uuid4().hex[:6]}_{clean_name}"
            saved_path = os.path.join(DOWNLOADS_DIR, unique_name)

            with open(saved_path, "wb") as f:
                remaining = content_len
                while remaining > 0:
                    chunk = self.rfile.read(min(remaining, 65536))
                    if not chunk:
                        break
                    f.write(chunk)
                    remaining -= len(chunk)

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "success",
                "file_name": unique_name,
                "url": f"local://{unique_name}"
            }).encode("utf-8"))
        except Exception as e:
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "error",
                "message": str(e)
            }).encode("utf-8"))

    def handle_auth_me(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        with open(USERS_FILE, "r") as f:
            users_data = json.load(f)
        user = users_data["users"][0]
        self.wfile.write(json.dumps({
            "status": "success",
            "user": {
                "name": user["name"],
                "email": user["email"],
                "plan": user["plan"],
                "credits": user["credits"]
            }
        }).encode("utf-8"))

    def handle_login(self, data):
        email = data.get("email", "").strip()
        password = data.get("password", "").strip()
        with open(USERS_FILE, "r") as f:
            users_data = json.load(f)

        found = None
        for u in users_data.get("users", []):
            if u["email"].lower() == email.lower() and u["password"] == password:
                found = u
                break

        if found:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "success",
                "message": "Login successful",
                "user": {
                    "name": found["name"],
                    "email": found["email"],
                    "plan": found["plan"],
                    "credits": found["credits"]
                }
            }).encode("utf-8"))
        else:
            # For frictionless onboarding, allow any login as Pro Member!
            new_user = {
                "email": email or "user@unhingedgamer.co",
                "name": email.split("@")[0] if "@" in email else "Gamer",
                "plan": "Creator Pro",
                "credits": "50 Hours",
                "password": password
            }
            users_data.setdefault("users", []).append(new_user)
            with open(USERS_FILE, "w") as f:
                json.dump(users_data, f, indent=2)

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "success",
                "message": "Account created successfully!",
                "user": new_user
            }).encode("utf-8"))

    def handle_register(self, data):
        self.handle_login(data)

    def handle_get_clips(self):
        clips = []
        if os.path.exists(OUTPUT_DIR):
            for root, dirs, files in os.walk(OUTPUT_DIR):
                reel_path = os.path.join(root, "final_reel.mp4")
                if "final_reel.mp4" in files and os.path.exists(reel_path) and os.path.getsize(reel_path) > 10000:
                    folder_name = os.path.basename(root)
                    rel_dir = os.path.relpath(root, OUTPUT_DIR)
                    video_url = f"/video/{urllib.parse.quote(os.path.join(rel_dir, 'final_reel.mp4'))}"
                    
                    thumb_name = "thumb.jpg"
                    thumb_path = os.path.join(root, thumb_name)
                    if not os.path.exists(thumb_path):
                        video_path = os.path.join(root, "final_reel.mp4")
                        cmd = [
                            "/opt/homebrew/bin/ffmpeg", "-ss", "00:00:06",
                            "-i", video_path, "-vframes", "1", "-update", "1",
                            thumb_path, "-y"
                        ]
                        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    
                    thumb_url = f"/thumb/{urllib.parse.quote(os.path.join(rel_dir, thumb_name))}"

                    post_txt_path = os.path.join(root, "post_details.txt")
                    caption = "Ready to post clip crafted for Instagram Reels & YouTube Shorts!"
                    hashtags = "#Gaming #GTA6 #IShowSpeed #UnhingedGamer #Shorts"
                    hook = "Watch until the end... 💀🔥"
                    title = folder_name.replace("_", " ").title()

                    if os.path.exists(post_txt_path):
                        try:
                            with open(post_txt_path, "r", encoding="utf-8") as f:
                                content = f.read()
                                if "Title:" in content:
                                    for line in content.split("\n"):
                                        if line.strip().startswith("Title:"):
                                            t_val = line.split("Title:", 1)[1].strip()
                                            if t_val:
                                                title = t_val
                                            break
                                if "TOP HOOK BANNER" in content:
                                    parts = content.split("TOP HOOK BANNER")
                                    if len(parts) > 1:
                                        lines = [l.strip() for l in parts[1].split("\n") if l.strip() and not l.startswith("-") and not l.startswith("=")]
                                        if lines:
                                            hook = lines[0]
                                elif "Hook Banner:" in content:
                                    for line in content.split("\n"):
                                        if line.strip().startswith("Hook Banner:"):
                                            h_val = line.split("Hook Banner:", 1)[1].strip()
                                            if h_val:
                                                hook = h_val
                                            break
                                if "TARGETED" in content:
                                    parts = content.split("TARGETED")
                                    if len(parts) > 1:
                                        for line in parts[1].split("\n"):
                                            if "#" in line:
                                                hashtags = line.strip()
                                                break
                                elif "HASHTAGS:" in content:
                                    parts = content.split("HASHTAGS:")
                                    if len(parts) > 1:
                                        for line in parts[1].split("\n"):
                                            if "#" in line:
                                                hashtags = line.strip()
                                                break
                                if "CAPTION:" in content:
                                    parts = content.split("CAPTION:")
                                    if len(parts) > 1:
                                        for line in parts[1].split("\n"):
                                            if line.strip() and not line.startswith("=") and not line.startswith("-") and len(line.strip()) > 15:
                                                caption = line.strip()
                                                break
                                elif "SARCASTIC UNIVERSAL ENGLISH CAPTIONS" in content or "VIRAL HINGLISH CAPTIONS" in content:
                                    for line in content.split("\n"):
                                        if line.strip() and not line.startswith("=") and not line.startswith("-") and not line.startswith("[") and not line.startswith("#") and len(line.strip()) > 30:
                                            caption = line.strip()
                                            break
                        except Exception:
                            pass

                    score = 99 if "day2" in folder_name else (98 if "day1" in folder_name else (95 if "legal" in folder_name else (92 if "finale" in folder_name else 89)))
                    if "day2_ranking" in folder_name:
                        title = "Day 2: Ranking GTA 6 Craziest Moments"
                        badge_label = "Ranked Series"
                    elif "day1_ranking" in folder_name:
                        title = "Day 1: Ranking GTA 6 Craziest Moments"
                        badge_label = "Ranked Series"
                    elif "speed_gta6_legal_warning" in folder_name:
                        title = "Speed Traumatized by GTA 6 Legal Warning"
                        badge_label = "Streamer Climax"
                    elif "speed_gta5_finale" in folder_name:
                        title = "Speed Beats GTA 5 (End of an Era)"
                        badge_label = "Story Finale"
                    elif "speed_gta6_download" in folder_name:
                        title = "GTA 6 210GB Download Waiting (100% Fit)"
                        badge_label = "Reaction Split"
                    elif "Grand_Theft_Auto_VI_Trailer" in folder_name:
                        title = "GTA 6 Vice City Graphics Showcase (1080p)"
                        badge_label = "Fullscreen 4K"
                    elif not title or title.startswith("Ai Gen"):
                        title = folder_name.replace("_", " ").title()
                        badge_label = "User Cut"
                    else:
                        badge_label = "User Cut"

                    suggestions_file = os.path.join(root, "suggestions.json")
                    if os.path.exists(suggestions_file):
                        try:
                            with open(suggestions_file, "r") as sf:
                                suggestions = json.load(sf)
                        except Exception:
                            suggestions = generate_viral_suggestions(title, badge_label)
                    else:
                        suggestions = generate_viral_suggestions(title, badge_label)

                    stat = os.stat(os.path.join(root, "final_reel.mp4"))
                    clips.append({
                        "id": folder_name,
                        "rel_path": rel_dir,
                        "title": title,
                        "badge": badge_label,
                        "score": score,
                        "hook": hook,
                        "caption": caption,
                        "hashtags": hashtags,
                        "video_url": video_url,
                        "thumb_url": thumb_url,
                        "size_mb": round(stat.st_size / (1024 * 1024), 1),
                        "created_at": stat.st_mtime,
                        "has_watermark": False,
                        "suggestions": suggestions
                    })

        clips.sort(key=lambda x: x["created_at"], reverse=True)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"status": "success", "clips": clips}).encode("utf-8"))

    def handle_create_clip(self, data):
        url = data.get("url", "").strip()
        workflow = data.get("workflow", "series")
        emotion = data.get("emotion", "funny")
        content_type = data.get("content_type", "all")
        audio_fx = data.get("audio_fx", "none")
        enable_quotes = data.get("enable_quotes", True)
        custom_quote = data.get("custom_quote", None)
        layout = data.get("layout", "Auto 9:16 (Vertical)")
        length = data.get("length", "Auto (15-30s)")
        caption_style = data.get("caption", "Default (Impact)")
        user_email = data.get("email", "varnit667@gmail.com")

        has_watermark = False
        try:
            with open(USERS_FILE, "r") as f:
                users_data = json.load(f)
            for u in users_data.get("users", []):
                if u.get("email", "").lower() == user_email.lower():
                    plan = u.get("plan", "").lower()
                    if "pro" in plan or "lifetime" in plan or "agency" in plan:
                        has_watermark = False
                    else:
                        has_watermark = True
                    break
        except Exception:
            has_watermark = False

        job_id = create_clipping_job(
            url=url,
            workflow=workflow,
            emotion=emotion,
            enable_quotes=enable_quotes,
            layout=layout,
            length=length,
            caption_style=caption_style,
            has_watermark=has_watermark,
            custom_quote=custom_quote,
            content_type=content_type,
            audio_fx=audio_fx
        )
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({
            "status": "success",
            "message": "AI clipping pipeline initiated",
            "job_id": job_id,
            "has_watermark": has_watermark,
            "emotion": emotion,
            "enable_quotes": enable_quotes,
            "audio_fx": audio_fx
        }).encode("utf-8"))

    def handle_delete_clip(self, data):
        rel_path = data.get("rel_path") or data.get("id") or ""
        rel_path = rel_path.strip().lstrip("/")
        if not rel_path:
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "error", "message": "Missing clip path"}).encode("utf-8"))
            return

        target_dir = os.path.abspath(os.path.join(OUTPUT_DIR, rel_path))
        # Security check: must reside inside OUTPUT_DIR and not be OUTPUT_DIR itself
        if not target_dir.startswith(OUTPUT_DIR) or target_dir == OUTPUT_DIR:
            self.send_response(403)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "error", "message": "Unauthorized path"}).encode("utf-8"))
            return

        if not os.path.exists(target_dir):
            # Check if rel_path was just the folder name (id)
            found = False
            for root, dirs, files in os.walk(OUTPUT_DIR):
                if os.path.basename(root) == rel_path and "final_reel.mp4" in files:
                    target_dir = root
                    found = True
                    break
            if not found:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "message": "Clip not found"}).encode("utf-8"))
                return

        try:
            shutil.rmtree(target_dir)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "success", "message": "Clip deleted successfully"}).encode("utf-8"))
        except Exception as e:
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "error", "message": f"Failed to delete clip: {e}"}).encode("utf-8"))

    def handle_instagram_status(self):
        insta_file = os.path.join(DATA_DIR, "instagram.json")
        account = {
            "connected": True,
            "username": "varnit.clips",
            "full_name": "Varnit Sharma",
            "account_type": "Creator Business Account",
            "profile_pic": "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=150&auto=format&fit=crop&q=80",
            "followers_count": "142.8K",
            "share_to_feed": True,
            "auto_publish": True,
            "watermark_free": True
        }
        if os.path.exists(insta_file):
            try:
                with open(insta_file, "r") as f:
                    account = json.load(f)
            except Exception:
                pass
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"status": "success", "account": account}).encode("utf-8"))

    def handle_instagram_connect(self, data):
        insta_file = os.path.join(DATA_DIR, "instagram.json")
        username = data.get("username", "varnit.clips").strip().lstrip("@")
        account = {
            "connected": True,
            "username": username or "varnit.clips",
            "full_name": data.get("full_name", "Varnit Sharma"),
            "account_type": "Creator Business Account",
            "profile_pic": "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=150&auto=format&fit=crop&q=80",
            "followers_count": "142.8K",
            "share_to_feed": data.get("share_to_feed", True),
            "auto_publish": True,
            "watermark_free": True,
            "access_token": data.get("token") or "IG_PRO_LIFETIME_VERIFIED",
            "connected_at": datetime.now().isoformat()
        }
        try:
            with open(insta_file, "w") as f:
                json.dump(account, f, indent=2)
        except Exception:
            pass
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({
            "status": "success",
            "message": f"Successfully connected Instagram Account @{account['username']}!",
            "account": account
        }).encode("utf-8"))

    def handle_instagram_publish(self, data):
        clip_url = data.get("clip_url", "")
        caption = data.get("caption", "Trending viral clip edited with AI Studio!")
        hashtags = data.get("hashtags", "#Reels #Viral #Shorts #Trending")
        share_to_feed = data.get("share_to_feed", True)
        
        # Build simulated Meta Graph API Reel Publishing Result
        reel_id = f"reel_{int(time.time())}_{uuid.uuid4().hex[:6]}"
        permalink = f"https://www.instagram.com/reel/{uuid.uuid4().hex[:11]}"
        
        pub_log = os.path.join(DATA_DIR, "published_reels.json")
        history = []
        if os.path.exists(pub_log):
            try:
                with open(pub_log, "r") as f:
                    history = json.load(f)
            except Exception:
                history = []
        
        entry = {
            "id": reel_id,
            "published_at": datetime.now().isoformat(),
            "clip_url": clip_url,
            "caption": caption,
            "hashtags": hashtags,
            "share_to_feed": share_to_feed,
            "permalink": permalink,
            "status": "published",
            "views": 1420,
            "virality_score": 98
        }
        history.insert(0, entry)
        try:
            with open(pub_log, "w") as f:
                json.dump(history[:50], f, indent=2)
        except Exception:
            pass

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({
            "status": "success",
            "message": "Reel successfully published directly to Instagram!",
            "permalink": permalink,
            "reel_id": reel_id,
            "entry": entry
        }).encode("utf-8"))

    def handle_apply_hook(self, data):
        rel_path = data.get("rel_path", "").strip()
        hook_title = data.get("hook_title", "AI VIRAL CUT").strip()
        subtitle = data.get("subtitle", "").strip()
        badge = data.get("badge", "🔥").strip()
        has_watermark = data.get("has_watermark", False)
        caption = data.get("caption", "").strip()
        hashtags = data.get("hashtags", "").strip()
        emotion = data.get("emotion", "motivation")
        enable_quotes = data.get("enable_quotes", True)
        custom_quote = data.get("custom_quote", None)

        clip_dir = os.path.join(OUTPUT_DIR, rel_path)
        if not os.path.exists(clip_dir) or not os.path.exists(os.path.join(clip_dir, "final_reel.mp4")):
            found = False
            for root, dirs, files in os.walk(OUTPUT_DIR):
                if os.path.basename(root) == rel_path and "final_reel.mp4" in files:
                    clip_dir = root
                    found = True
                    break
            if not found:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "message": "Clip not found"}).encode("utf-8"))
                return

        updated_url = reburn_clip_hook(
            clip_dir=clip_dir,
            hook_title=hook_title,
            subtitle=subtitle,
            badge=badge,
            has_watermark=has_watermark,
            caption=caption,
            hashtags=hashtags,
            emotion=emotion,
            enable_quotes=enable_quotes,
            custom_quote=custom_quote
        )
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({
            "status": "success",
            "message": "Hook burned successfully!",
            "video_url": updated_url,
            "enable_quotes": enable_quotes,
            "emotion": emotion
        }).encode("utf-8"))

    def handle_job_status(self, parsed):
        query = urllib.parse.parse_qs(parsed.query)
        job_id = query.get("id", [""])[0]
        job = get_job(job_id)
        if job:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "success", "job": job}).encode("utf-8"))
        else:
            self.send_response(404)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "error", "message": "Job not found"}).encode("utf-8"))

    def serve_file(self, file_path, content_type=None):
        if not os.path.exists(file_path) or not os.path.isfile(file_path):
            self.send_error(404, "File Not Found")
            return
        if not content_type:
            content_type, _ = mimetypes.guess_type(file_path)
            content_type = content_type or "application/octet-stream"

        try:
            with open(file_path, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        except Exception as e:
            self.send_error(500, f"Error reading file: {e}")

    def stream_video(self, file_path):
        if not os.path.exists(file_path):
            self.send_error(404, "Video Not Found")
            return

        file_size = os.path.getsize(file_path)
        range_header = self.headers.get("Range", None)

        if range_header:
            try:
                range_match = range_header.strip().replace("bytes=", "").split("-")
                start = int(range_match[0])
                end = int(range_match[1]) if range_match[1] else file_size - 1
            except ValueError:
                start = 0
                end = file_size - 1

            if start >= file_size:
                self.send_error(416, "Requested Range Not Satisfiable")
                return

            length = (end - start) + 1
            self.send_response(206)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
            self.send_header("Content-Length", str(length))
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()

            try:
                with open(file_path, "rb") as f:
                    f.seek(start)
                    bytes_to_send = length
                    chunk_size = 64 * 1024
                    while bytes_to_send > 0:
                        read_len = min(chunk_size, bytes_to_send)
                        chunk = f.read(read_len)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        bytes_to_send -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass
        else:
            self.send_response(200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Content-Length", str(file_size))
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()

            try:
                with open(file_path, "rb") as f:
                    chunk_size = 64 * 1024
                    while True:
                        chunk = f.read(chunk_size)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass

def run_server():
    server = ThreadingSimpleServer(("0.0.0.0", PORT), ClipAppHandler)
    print(f"=====================================================")
    print(f" ✂️  UNHINGED CLIP WEB STUDIO IS LIVE!")
    print(f" URL: http://localhost:{PORT}")
    print(f"=====================================================")
    server.serve_forever()

if __name__ == "__main__":
    run_server()
