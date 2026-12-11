from conexion import *
from models.productos import mis_productos

@app.route("/productos")
def productos():
    if session.get('login')==True:
        resultado = mis_productos.consultar()
        return render_template("productos.html", pds = resultado)
    else:
        return redirect("/")

@app.route("/agregaproducto")
def agregaproducto():
     datos = ["","",0,0]
     return render_template("agregaproducto.html", datos=datos)

@app.route("/guardaproducto", methods=["POST"])
def guardaproducto():
    id = request.form["id"]
    nombre = request.form["nombre"]
    precio = request.form["precio"]
    stock = request.form["stock"]
    foto = request.files["foto"]
    resultado = mis_productos.consultar_id(id)
    if len(resultado)==0:
        mis_productos.agregar([id,nombre,precio,stock,foto])
        return redirect("/productos")
    else:
        datos = ["Id ya existe",nombre,precio,stock]
        return render_template("agregaproducto.html", datos=datos)

@app.route("/modificaproducto/<id>")
def modificaproducto(id):
    resultado = mis_productos.consultar_id(id)[0]
    return render_template("modificaproducto.html",datos=resultado)

@app.route("/actualizaproducto", methods=["POST"])
def actualizaproducto():
    id = request.form["id"]
    nombre = request.form["nombre"]
    precio = request.form["precio"]
    stock = request.form["stock"]
    foto = request.files["foto"]
    mis_productos.modificar([id,nombre,precio,stock,foto])
    return redirect("/productos")

@app.route("/eliminaproducto/<id>")
def eliminaproducto(id):
    mis_productos.eliminar(id)
    return redirect("/productos")
