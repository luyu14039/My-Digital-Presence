from flask import Flask, jsonify
try:
    from flask_cors import CORS
except ImportError:
    print("⚠️ 缺少 flask-cors 库，请运行: pip install flask-cors")
    exit(1)

app = Flask(__name__)
# 允许所有域名跨域访问 (CORS)，这对 GitHub Pages 至关重要
CORS(app) 

@app.route('/')
def home():
    return "<h1>Local Server is Running!</h1><p>If you see this from the public URL, FRP is working.</p>"

@app.route('/api/status/now')
def status():
    return jsonify({
        "status": "Verified",
        "message": "FRP Tunnel & CORS are working perfectly!",
        "device": "Your PC"
    })

if __name__ == '__main__':
    print("-------------------------------------------------------")
    print("🚀 验证服务器已启动 (Verification Server Started)")
    print("📡 本地地址: http://127.0.0.1:5000")
    print("-------------------------------------------------------")
    print("请配置樱花 FRP 隧道指向本地端口 [5000] (TCP/HTTP)")
    print("Waiting for requests...")
    print("-------------------------------------------------------")
    app.run(host='0.0.0.0', port=5000)
