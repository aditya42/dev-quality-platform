"""Isolated checkout fixture served on an ephemeral loopback port for each shard."""
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

app = FastAPI()


@app.get("/", response_class=HTMLResponse)
def shop():
    return """<h1>Notebook</h1><button onclick="cart.textContent='1 item'">Add</button>
    <output id="cart">Empty</output>
    <button onclick="fetch('/pay',{method:'POST'}).then(r=>r.json()).then(
      data=>receipt.textContent=data.status)">Pay</button><p id="receipt"></p>"""


@app.get("/catalog")
def catalog():
    return {"product": "Notebook", "price": 125}


@app.get("/orders")
def orders():
    raise HTTPException(401, "Sign in")


@app.post("/pay")
def pay(stock: int = 1, declined: bool = False):
    if stock < 1:
        raise HTTPException(409, "No stock")
    if declined:
        raise HTTPException(402, "Declined")
    return {"status": "Paid"}
