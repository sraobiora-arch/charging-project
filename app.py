from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
import requests
import os

app = Flask(__name__)
CORS(app)  # 允许前端跨域访问

# ========== 配置区域 ==========
# ⚠️ Cookie 里包含你的登录信息，请不要对外泄露这个文件。
COOKIE = "ASP.NET_SessionId=pifh555cgk0430ticfegjb5e; .ASPXAUTH=256E8D16FF908210FEAA14EB468BEC68A83A9AE20C294571DCE5AB8468B14332472551FEA2446F7245203DF52DAFC45FF1E6BAC2B7BC90922AF286E9DC12AB6F97FF9D9C69F692528D88F822B104BDD8F8524E1EF884759C39ED6AF2EA83EC9180E0284EADD4356033D8C842E13E219CF84F15AC51B44429E7D448537FB47E5C963BA6EE6C40D601A3D240A1E7FAD2FF4164B34EF825B8DAA65F5AD014ED3ED1A003326227FA8DD4C3B84673B75F263C"

# 请求头（模仿浏览器）
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 13; SM-G998B) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/112.0.0.0 Mobile Safari/537.36",
    "Cookie": COOKIE,
    "Referer": "http://www.vyeah.com.cn/Member/Index?company=vyeah",
}

# GetDeviceList 的特殊版本号（这些版本只有“充电/空闲”状态，没有总口数量）
SPECIAL_VERSION_SET = {"257", "1281", "1537", "2049", "5121"}
# =============================


def fetch_device_list(area_name: str, device_no: str = ""):
    """
    调用 /Member/GetDeviceList 接口，返回解析后的设备列表。
    这个接口直接返回 JSON，比解析 HTML 稳定。
    """
    # 优先用 https，和浏览器访问一致
    url = "https://www.vyeah.com.cn/Member/GetDeviceList/"
    page = 1
    page_size = 50
    devices = []

    while True:
        data = {
            "sAreaName": area_name,
            "s_DeviceNo": device_no,
            "iPage": page,
            "iPageSize": page_size,
        }
        try:
            # 显式禁用系统/Charles 代理，直接连维岳服务器
            resp = requests.post(
                url,
                headers=HEADERS,
                data=data,
                timeout=20,  # 给它更长一点时间
                proxies={"http": None, "https": None},
            )
            print(f"GetDeviceList 第 {page} 页，状态码:", resp.status_code)
            if resp.status_code != 200:
                print(f"请求失败，状态码: {resp.status_code}")
                break
            try:
                d_info = resp.json()
            except ValueError as e:
                print("解析 JSON 失败:", e)
                break
        except Exception as e:
            print(f"网络错误(调用 GetDeviceList 失败): {e}")
            break

        if not isinstance(d_info, list) or len(d_info) == 0:
            # 没有更多数据了
            break

        for item in d_info:
            name = str(item.get("DeviceNote", "未知设备")).strip()
            s_version = str(item.get("sVersion", "")).strip()

            # 默认从 iPortNum / iUsingCount 计算
            try:
                total = int(item.get("iPortNum", 0) or 0)
            except (TypeError, ValueError):
                total = 0

            try:
                using = int(item.get("iUsingCount", 0) or 0)
            except (TypeError, ValueError):
                using = 0

            # 对于特殊版本，如果没有口数量，就按 1 个口处理
            if s_version in SPECIAL_VERSION_SET and total == 0:
                relay_state = int(item.get("RelayState", 0) or 0)
                total = 1
                using = 1 if relay_state == 4 else 0

            online = bool(item.get("bOnline", False))

            devices.append(
                {
                    "name": name,
                    "total": total,
                    "using": using,
                    "online": online,
                }
            )

        # 如果本页数量小于 page_size，说明已经是最后一页
        if len(d_info) < page_size:
            break

        page += 1

    return devices


@app.route("/api/stations", methods=["GET"])
def get_stations():
    """给前端用的 API：返回 JSON 数组"""
    area_name = "上海大学宝山校区"

    devices = fetch_device_list(area_name)
    if not devices:
        return jsonify([])  # 空数组，前端会显示“暂无充电桩数据”
    return jsonify(devices)


@app.route("/", methods=["GET"])
def index():
    """返回前端页面，方便用 http://localhost:5000 直接访问"""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return send_from_directory(base_dir, "index.html")


if __name__ == "__main__":
    # 通过 python app.py 启动服务
    # 前端直接访问 http://localhost:5000 即可
    app.run(host="0.0.0.0", port=5000, debug=True)