from flask import jsonify

from conexion import *
from models.clientes import mis_clientes

@app.route("/clientes")
def clientes():
    if session.get('login')==True:
        resultado = mis_clientes.consultar()
        return render_template("clientes.html", clt = resultado)
    else:
        return redirect("/")

@app.route("/agregacliente")
def agregacliente():
     datos = ["","",0,0]
     return render_template("agregacliente.html", datos=datos)

@app.route("/guardacliente", methods=["POST"])
def guardacliente():
    id = request.form["id"]
    nombre = request.form["nombre"]
    cupo = request.form["cupo"]
    saldo = request.form["saldo"]
    resultado = mis_clientes.consultar_id(id)
    if len(resultado)==0:
        mis_clientes.agregar([id,nombre,cupo,saldo])
        return redirect("/clientes")
    else:
        datos = ["Id ya existe",nombre,cupo,saldo]
        return render_template("agregacliente.html", datos=datos)

@app.route("/modificacliente/<id>")
def modificacliente(id):
    resultado = mis_clientes.consultar_id(id)[0]
    return render_template("modificacliente.html",datos=resultado)

@app.route("/actualizacliente", methods=["POST"])
def actualizacliente():
    id = request.form["id"]
    nombre = request.form["nombre"]
    cupo = request.form["cupo"]
    saldo = request.form["saldo"]
    mis_clientes.modificar([id,nombre,cupo,saldo])
    return redirect("/clientes")

@app.route("/eliminacliente/<id>")
def eliminacliente(id):
    mis_clientes.eliminar(id)
    return redirect("/clientes")

@app.route("/consulta_id/<id>")
def consulta_id(id):
    cliente = mis_clientes.consultar_id(id)
    if len(cliente)==0:
        return jsonify({"mensaje":"No Existe"})
    else:
        return jsonify({"mensaje":"Existe","nombre":cliente[0][1],"cupo":cliente[0][2]})
    