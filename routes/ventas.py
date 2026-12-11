from datetime import date
import json
from conexion import *
from models.ventas import mis_ventas
from models.clientes import mis_clientes
from models.productos import mis_productos

@app.route("/ventas")
def ventas():
    if session.get('login') == True:
        resultado = mis_ventas.consultar()
        return render_template("ventas.html", vts=resultado)
    else:
        return redirect("/")

@app.route("/agregaventa")
def agregaventa():
    if session.get('login') == True:
        clientes = mis_clientes.consultar()
        fecha_hoy = date.today().strftime("%Y-%m-%d")
        num_venta = mis_ventas.obtener_siguiente_numero()
        return render_template(
            "agregaventa.html",
            clientes=clientes,
            fecha_hoy=fecha_hoy,
            num_venta=num_venta,
            error=""
        )
    else:
        return redirect("/")

@app.route("/guardaventa", methods=["POST"])
def guardaventa():
    if session.get('login') == True:
        id_cliente = request.form["id_cliente"]
        fecha = request.form["fecha"]
        credito = request.form.get("credito", "0")

        try:
            mis_ventas.registrar_cabecera(id_cliente, fecha, credito)
            return redirect("/ventas")
        except ValueError as err:
            clientes = mis_clientes.consultar()
            num_venta = mis_ventas.obtener_siguiente_numero()
            return render_template(
                "agregaventa.html",
                clientes=clientes,
                fecha_hoy=fecha,
                num_venta=num_venta,
                error=str(err)
            )
    else:
        return redirect("/")
            
@app.route("/modificaventa/<int:num_venta>")
def modificaventa(num_venta):
    if session.get('login') == True:
        cabecera = mis_ventas.consultar_venta_id(num_venta)
        detalles = mis_ventas.consultar_detalle(num_venta)
        clientes = mis_clientes.consultar()
        productos = mis_productos.consultar()

        items_iniciales = [
            {
                "id_producto": d[0],
                "nombre": d[1],
                "cantidad": int(d[2]),
                "precio": int(d[3])
            }
            for d in detalles
        ]

        return render_template(
            "modificaventa.html",
            venta=cabecera[0],
            items_iniciales=json.dumps(items_iniciales),
            clientes=clientes,
            productos=productos,
            error=""
        )
    else:
        return redirect("/")

@app.route("/actualizaventa", methods=["POST"])
def actualizaventa():
    if session.get('login') == True:
        num_venta = int(request.form["num_venta"])
        id_cliente = request.form["id_cliente"]
        fecha = request.form["fecha"]
        credito = request.form.get("credito", "0")
        valor_pagado = request.form.get("valor_pagado", "0")
        items_raw = request.form.get("items_json", "").strip()
        items = json.loads(items_raw) if items_raw else []

        try:
            if not items:
                raise ValueError("La venta debe tener al menos un producto en el detalle.")
            mis_ventas.modificar(num_venta, id_cliente, fecha, credito, valor_pagado, items)
            return redirect("/ventas")
        except ValueError as err:
            cabecera = mis_ventas.consultar_venta_id(num_venta)
            clientes = mis_clientes.consultar()
            productos = mis_productos.consultar()
            return render_template(
                "modificaventa.html",
                venta=cabecera[0],
                items_iniciales=json.dumps(items),
                clientes=clientes,
                productos=productos,
                error=str(err)
            )
    else:
        return redirect("/")

@app.route("/eliminaventa/<int:num_venta>")
def eliminaventa(num_venta):
    if session.get('login') == True:
        mis_ventas.eliminar(num_venta)
        return redirect("/ventas")
    else:
        return redirect("/")

# --- RUTAS PARA DETALLE DE VENTA ---

@app.route("/detalleventa/<int:num_venta>")
def detalleventa(num_venta):
    if session.get('login') == True:
        cabecera = mis_ventas.consultar_venta_id(num_venta)
        detalles = mis_ventas.consultar_detalle(num_venta)
        productos = mis_productos.consultar()
        error = request.args.get("error", "")
        return render_template(
            "detalleventa.html",
            venta=cabecera[0],
            detalles=detalles,
            productos=productos,
            error=error
        )
    else:
        return redirect("/")

@app.route("/detalleventa/<int:num_venta>/agregar", methods=["POST"])
def agregardetalleventa(num_venta):
    if session.get('login') == True:
        id_producto = request.form["id_producto"]
        cantidad = int(request.form["cantidad"])
        try:
            mis_ventas.agregar_item_detalle(num_venta, id_producto, cantidad)
            return redirect(f"/detalleventa/{num_venta}")
        except ValueError as err:
            return redirect(f"/detalleventa/{num_venta}?error={err}")
    else:
        return redirect("/")

@app.route("/detalleventa/<int:num_venta>/modificar", methods=["POST"])
def modificardetalleventa(num_venta):
    if session.get('login') == True:
        id_producto = request.form["id_producto"]
        cantidad = int(request.form["cantidad"])
        try:
            mis_ventas.modificar_item_detalle(num_venta, id_producto, cantidad)
            return redirect(f"/detalleventa/{num_venta}")
        except ValueError as err:
            return redirect(f"/detalleventa/{num_venta}?error={err}")
    else:
        return redirect("/")

@app.route("/detalleventa/<int:num_venta>/eliminar/<id_producto>")
def eliminardetalleventa(num_venta, id_producto):
    if session.get('login') == True:
        mis_ventas.eliminar_item_detalle(num_venta, id_producto)
        return redirect(f"/detalleventa/{num_venta}")
    else:
        return redirect("/")