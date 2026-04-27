from flask import Flask, request, Response
import ast
import json
import operator
import urllib.parse
import urllib.request

app = Flask(__name__)

def respond(value):
    wants_xml = "xml" in request.headers.get("Accept", "").lower()
    if wants_xml:
        return Response(f"<result>{value}</result>", content_type="application/xml")
    return Response(json.dumps(value), content_type="application/json")

def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "muni-homework/1.0"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode("utf-8"))

def airport_temp(iata):
    iata = iata.upper()
    airport_url = f"https://airport-data.com/api/ap_info.json?iata={urllib.parse.quote(iata)}"
    data = get_json(airport_url)

    lat = data.get("latitude")
    lon = data.get("longitude")
    if lat is None or lon is None:
        raise ValueError("Unknown airport")

    weather_url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        "&current=temperature_2m"
        "&temperature_unit=celsius"
    )
    weather = get_json(weather_url)
    return float(weather["current"]["temperature_2m"])

def stock_price(symbol):
    symbol = symbol.upper()
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}"
    data = get_json(url)

    result = data["chart"]["result"][0]
    meta = result["meta"]

    price = meta.get("regularMarketPrice")
    if price is None:
        price = meta.get("previousClose")
    if price is None:
        raise ValueError("Unknown stock")

    return float(price)

OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

def safe_eval(expr):
    def eval_node(node):
        if isinstance(node, ast.Expression):
            return eval_node(node.body)

        if isinstance(node, ast.Constant):
            if isinstance(node.value, int):
                return node.value
            raise ValueError("Only integer constants are allowed")

        if isinstance(node, ast.BinOp):
            op_type = type(node.op)
            if op_type not in OPS:
                raise ValueError("Unsupported operator")
            return OPS[op_type](eval_node(node.left), eval_node(node.right))

        if isinstance(node, ast.UnaryOp):
            op_type = type(node.op)
            if op_type not in OPS:
                raise ValueError("Unsupported unary operator")
            return OPS[op_type](eval_node(node.operand))

        raise ValueError("Unsupported expression")

    tree = ast.parse(expr, mode="eval")
    return eval_node(tree)

@app.route("/", methods=["GET"])
def index():
    params = [
        "queryAirportTemp",
        "queryStockPrice",
        "queryEval",
    ]

    present = [p for p in params if request.args.get(p) is not None]

    if len(present) != 1:
        return respond(None)

    try:
        if present[0] == "queryAirportTemp":
            return respond(airport_temp(request.args["queryAirportTemp"]))

        if present[0] == "queryStockPrice":
            return respond(stock_price(request.args["queryStockPrice"]))

        if present[0] == "queryEval":
            return respond(safe_eval(request.args["queryEval"]))

    except Exception:
        return respond(None)

    return respond(None)