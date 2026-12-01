import ast
import operator
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Callable
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx


_TIMEZONE_FALLBACKS = {
    "UTC": timezone.utc,
    "Etc/UTC": timezone.utc,
    "Asia/Shanghai": timezone(timedelta(hours=8), name="Asia/Shanghai"),
    "Asia/Hong_Kong": timezone(timedelta(hours=8), name="Asia/Hong_Kong"),
    "Asia/Singapore": timezone(timedelta(hours=8), name="Asia/Singapore"),
    "Asia/Tokyo": timezone(timedelta(hours=9), name="Asia/Tokyo"),
}


def get_time(arguments: dict[str, Any]) -> dict[str, str]:
    requested_timezone = str(arguments.get("timezone", "Asia/Shanghai")).strip() or "Asia/Shanghai"
    try:
        try:
            tz = ZoneInfo(requested_timezone)
        except ZoneInfoNotFoundError:
            tz = _TIMEZONE_FALLBACKS[requested_timezone]
        current = datetime.now(tz)
    except KeyError as exc:
        raise ValueError(f"不支持的时区：{requested_timezone}") from exc
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"不支持的时区：{requested_timezone}") from exc
    return {
        "timezone": requested_timezone,
        "iso_time": current.isoformat(),
        "formatted_time": current.strftime("%Y-%m-%d %H:%M:%S"),
    }


_WEATHER_CODES = {
    0: "晴",
    1: "大致晴朗",
    2: "局部多云",
    3: "阴",
    45: "雾",
    48: "冻雾",
    51: "小毛毛雨",
    53: "毛毛雨",
    55: "大毛毛雨",
    61: "小雨",
    63: "中雨",
    65: "大雨",
    71: "小雪",
    73: "中雪",
    75: "大雪",
    80: "小阵雨",
    81: "中阵雨",
    82: "强阵雨",
    95: "雷雨",
    96: "雷雨伴小冰雹",
    99: "雷雨伴大冰雹",
}

_NATIONWIDE_LOCATIONS = [
    {"region": "北京", "city": "北京", "latitude": 39.9042, "longitude": 116.4074},
    {"region": "天津", "city": "天津", "latitude": 39.0842, "longitude": 117.2009},
    {"region": "河北", "city": "石家庄", "latitude": 38.0428, "longitude": 114.5149},
    {"region": "山西", "city": "太原", "latitude": 37.8706, "longitude": 112.5489},
    {"region": "内蒙古", "city": "呼和浩特", "latitude": 40.8426, "longitude": 111.7492},
    {"region": "辽宁", "city": "沈阳", "latitude": 41.8057, "longitude": 123.4315},
    {"region": "吉林", "city": "长春", "latitude": 43.8171, "longitude": 125.3235},
    {"region": "黑龙江", "city": "哈尔滨", "latitude": 45.8038, "longitude": 126.5349},
    {"region": "上海", "city": "上海", "latitude": 31.2304, "longitude": 121.4737},
    {"region": "江苏", "city": "南京", "latitude": 32.0603, "longitude": 118.7969},
    {"region": "浙江", "city": "杭州", "latitude": 30.2741, "longitude": 120.1551},
    {"region": "安徽", "city": "合肥", "latitude": 31.8206, "longitude": 117.2272},
    {"region": "福建", "city": "福州", "latitude": 26.0745, "longitude": 119.2965},
    {"region": "江西", "city": "南昌", "latitude": 28.6829, "longitude": 115.8582},
    {"region": "山东", "city": "济南", "latitude": 36.6512, "longitude": 117.1201},
    {"region": "河南", "city": "郑州", "latitude": 34.7466, "longitude": 113.6254},
    {"region": "湖北", "city": "武汉", "latitude": 30.5928, "longitude": 114.3055},
    {"region": "湖南", "city": "长沙", "latitude": 28.2282, "longitude": 112.9388},
    {"region": "广东", "city": "广州", "latitude": 23.1291, "longitude": 113.2644},
    {"region": "广西", "city": "南宁", "latitude": 22.8170, "longitude": 108.3669},
    {"region": "海南", "city": "海口", "latitude": 20.0440, "longitude": 110.1983},
    {"region": "重庆", "city": "重庆", "latitude": 29.5630, "longitude": 106.5516},
    {"region": "四川", "city": "成都", "latitude": 30.5728, "longitude": 104.0668},
    {"region": "贵州", "city": "贵阳", "latitude": 26.6470, "longitude": 106.6302},
    {"region": "云南", "city": "昆明", "latitude": 25.0389, "longitude": 102.7183},
    {"region": "西藏", "city": "拉萨", "latitude": 29.6520, "longitude": 91.1721},
    {"region": "陕西", "city": "西安", "latitude": 34.3416, "longitude": 108.9398},
    {"region": "甘肃", "city": "兰州", "latitude": 36.0611, "longitude": 103.8343},
    {"region": "青海", "city": "西宁", "latitude": 36.6171, "longitude": 101.7782},
    {"region": "宁夏", "city": "银川", "latitude": 38.4872, "longitude": 106.2309},
    {"region": "新疆", "city": "乌鲁木齐", "latitude": 43.8256, "longitude": 87.6168},
    {"region": "香港", "city": "香港", "latitude": 22.3193, "longitude": 114.1694},
    {"region": "澳门", "city": "澳门", "latitude": 22.1987, "longitude": 113.5439},
    {"region": "台湾", "city": "台北", "latitude": 25.0330, "longitude": 121.5654},
]

_PROVINCE_CAPITALS = {
    "河北": "石家庄", "山西": "太原", "内蒙古": "呼和浩特", "辽宁": "沈阳", "吉林": "长春", "黑龙江": "哈尔滨",
    "江苏": "南京", "浙江": "杭州", "安徽": "合肥", "福建": "福州", "江西": "南昌", "山东": "济南",
    "河南": "郑州", "湖北": "武汉", "湖南": "长沙", "广东": "广州", "广西": "南宁", "海南": "海口",
    "四川": "成都", "贵州": "贵阳", "云南": "昆明", "西藏": "拉萨", "陕西": "西安", "甘肃": "兰州",
    "青海": "西宁", "宁夏": "银川", "新疆": "乌鲁木齐", "北京": "北京", "天津": "天津", "上海": "上海",
    "重庆": "重庆", "香港": "香港", "澳门": "澳门", "台湾": "台北",
}

def _open_meteo_weather(location: str, latitude: float, longitude: float) -> dict[str, Any]:
    response = httpx.get(
        "http://api.open-meteo.com/v1/forecast",
        params={
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
            "timezone": "Asia/Shanghai",
        },
        timeout=10,
        trust_env=False,
    )
    response.raise_for_status()
    payload = response.json()
    current = payload.get("current") or {}
    units = payload.get("current_units") or {}
    if not current:
        raise ValueError(f"天气服务没有返回 {location} 的实时数据")
    code = int(current.get("weather_code", -1))
    return {
        "location": location,
        "timezone": payload.get("timezone", "Asia/Shanghai"),
        "observed_at": current.get("time"),
        "condition": _WEATHER_CODES.get(code, "未知天气"),
        "temperature": float(current["temperature_2m"]) if current.get("temperature_2m") is not None else None,
        "temperature_unit": units.get("temperature_2m", "°C"),
        "apparent_temperature": current.get("apparent_temperature"),
        "humidity": current.get("relative_humidity_2m"),
        "humidity_unit": units.get("relative_humidity_2m", "%"),
        "wind_speed": current.get("wind_speed_10m"),
        "wind_speed_unit": units.get("wind_speed_10m", "km/h"),
        "source": "Open-Meteo",
    }


def lookup_weather(arguments: dict[str, Any]) -> dict[str, Any]:
    location = str(arguments.get("location", "")).strip()
    if not location or len(location) > 100:
        raise ValueError("城市或地点长度必须为 1-100")

    known_location = next((item for item in _NATIONWIDE_LOCATIONS if item["city"] == location), None)
    if known_location:
        try:
            return _open_meteo_weather(location, known_location["latitude"], known_location["longitude"])
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            pass

    try:
        geocode = httpx.get(
            "http://geocoding-api.open-meteo.com/v1/search",
            params={"name": location, "count": 1, "language": "zh", "format": "json"},
            timeout=10,
            trust_env=False,
        )
        geocode.raise_for_status()
        places = geocode.json().get("results") or []
        if not places:
            raise ValueError(f"找不到地点：{location}")

        place = places[0]
        forecast = httpx.get(
            "http://api.open-meteo.com/v1/forecast",
            params={
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
                "timezone": "auto",
            },
            timeout=10,
            trust_env=False,
        )
        forecast.raise_for_status()
        payload = forecast.json()
        current = payload.get("current") or {}
        units = payload.get("current_units") or {}
        code = int(current.get("weather_code", -1))
        return {
            "location": place.get("name", location),
            "country": place.get("country", ""),
            "timezone": payload.get("timezone", ""),
            "observed_at": current.get("time"),
            "condition": _WEATHER_CODES.get(code, "未知天气"),
            "temperature": current.get("temperature_2m"),
            "temperature_unit": units.get("temperature_2m", "°C"),
            "apparent_temperature": current.get("apparent_temperature"),
            "humidity": current.get("relative_humidity_2m"),
            "humidity_unit": units.get("relative_humidity_2m", "%"),
            "wind_speed": current.get("wind_speed_10m"),
            "wind_speed_unit": units.get("wind_speed_10m", "km/h"),
            "source": "Open-Meteo",
        }
    except httpx.HTTPError as exc:
        raise ValueError(f"天气服务暂时不可用：{exc}") from exc


def weather_nationwide(arguments: dict[str, Any]) -> dict[str, Any]:
    cities = []
    try:
        response = httpx.get(
            "http://api.open-meteo.com/v1/forecast",
            params={
                "latitude": ",".join(str(item["latitude"]) for item in _NATIONWIDE_LOCATIONS),
                "longitude": ",".join(str(item["longitude"]) for item in _NATIONWIDE_LOCATIONS),
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
                "timezone": "Asia/Shanghai",
            },
            timeout=20,
            trust_env=False,
        )
        response.raise_for_status()
        payloads = response.json()
        if isinstance(payloads, dict):
            payloads = [payloads]
        for location, payload in zip(_NATIONWIDE_LOCATIONS, payloads):
            current = payload.get("current") or {}
            units = payload.get("current_units") or {}
            code = int(current.get("weather_code", -1))
            cities.append({
                "region": location["region"],
                "location": location["city"],
                "timezone": payload.get("timezone", "Asia/Shanghai"),
                "observed_at": current.get("time"),
                "condition": _WEATHER_CODES.get(code, "未知天气"),
                "temperature": float(current["temperature_2m"]) if current.get("temperature_2m") is not None else None,
                "temperature_unit": units.get("temperature_2m", "°C"),
                "humidity": current.get("relative_humidity_2m"),
                "humidity_unit": units.get("relative_humidity_2m", "%"),
                "wind_speed": current.get("wind_speed_10m"),
                "wind_speed_unit": units.get("wind_speed_10m", "km/h"),
                "source": "Open-Meteo",
            })
    except Exception as exc:
        cities = [{"region": item["region"], "city": item["city"], "error": str(exc)} for item in _NATIONWIDE_LOCATIONS]
    successful = sum(1 for city in cities if "error" not in city)
    return {"source": "Open-Meteo", "count": len(cities), "successful": successful, "failed": len(cities) - successful, "cities": cities}


def detect_builtin_request(text: str, allowed_tools: set[str]) -> tuple[str, dict[str, Any]] | None:
    """Detect simple time/weather requests so they work without an LLM round-trip."""
    content = text.strip()
    if "time_query" in allowed_tools and re.search(r"现在几点|几点了|当前时间|现在时间|北京时间|当地时间|时间是多少", content):
        return "time_query", {"timezone": "Asia/Shanghai"}
    if "weather_nationwide" in allowed_tools and re.search(r"天气|气温|温度|下雨|降雨|风速|湿度", content):
        if "weather_nationwide" in allowed_tools and re.search(r"全国|各省|所有省|全中国", content):
            return "weather_nationwide", {}
        matched = next((name for name in sorted(_PROVINCE_CAPITALS, key=len, reverse=True) if name in content), None)
        if matched:
            return "weather_lookup", {"location": _PROVINCE_CAPITALS[matched]}
        cities = {item["city"] for item in _NATIONWIDE_LOCATIONS}
        matched_city = next((city for city in sorted(cities, key=len, reverse=True) if city in content), None)
        return "weather_lookup", {"location": matched_city or "北京"}
    return None


_OPS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.Pow: operator.pow, ast.Mod: operator.mod,
}


def calculate(arguments: dict[str, Any]) -> dict[str, float | str]:
    expression = str(arguments.get("expression", "")).strip()
    if not expression or len(expression) > 200:
        raise ValueError("expression 长度必须为 1-200")

    def evaluate(node: ast.AST) -> float:
        if isinstance(node, ast.Expression): return evaluate(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)): return float(node.value)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = evaluate(node.operand); return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            left, right = evaluate(node.left), evaluate(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 10: raise ValueError("指数过大")
            return _OPS[type(node.op)](left, right)
        raise ValueError("只支持数字、括号和 + - * / % ** 运算")

    value = evaluate(ast.parse(expression, mode="eval"))
    return {"expression": expression, "result": value}


TOOLS: dict[str, dict[str, Any]] = {
    "time_query": {"description": "查询指定时区的当前时间，默认北京时间", "schema": {"type": "object", "properties": {"timezone": {"type": "string", "description": "IANA 时区，例如 Asia/Shanghai 或 UTC", "default": "Asia/Shanghai"}}}, "handler": get_time},
    "calculator": {"description": "执行安全数学计算，不支持代码或函数调用", "schema": {"type": "object", "properties": {"expression": {"type": "string"}}, "required": ["expression"]}, "handler": calculate},
    "weather_nationwide": {"description": "批量查询全国省级区域代表城市的当前天气", "schema": {"type": "object", "properties": {}}, "handler": weather_nationwide},
}


def list_tools() -> list[dict[str, Any]]:
    return [{"name": name, "description": item["description"], "schema": item["schema"]} for name, item in TOOLS.items()]


def execute_tool(name: str, arguments: dict[str, Any]) -> Any:
    if name not in TOOLS:
        raise ValueError("工具未注册或无权使用")
    return TOOLS[name]["handler"](arguments)
