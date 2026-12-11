from conexion import *
from models.usuarios import mis_usuarios

@app.route("/login", methods=["POST"])
def login():
    usuario = request.form["usuario"]
    contrasena = request.form["contrasena"]
    resultado = mis_usuarios.login(usuario,contrasena)
    if resultado[0]:
        session["login"] = True
        session["usuario"] = resultado[1]
        session["nombre"] = resultado[2]
        session["rol"] = resultado[3]
        return redirect("/principal")
    else:
        return render_template("index.html",msg=resultado[1])

@app.route("/usuarios")
def usuarios():
    if session.get('login')==True:
        resultado = mis_usuarios.consultar()
        return render_template("usuarios.html", usr = resultado)
    else:
        return redirect("/")

@app.route("/agregausuario")
def agregausuario():
     datos = ["","","","o"]
     return render_template("agregausuario.html", datos=datos)

@app.route("/guardausuario", methods=["POST"])
def guardausuario():
    usuario = request.form["usuario"]
    nombre = request.form["nombre"]
    contrasena = request.form["contrasena"]
    rol = request.form["rol"]
    resultado = mis_usuarios.consultar_id(usuario)
    if len(resultado)==0:
        mis_usuarios.agregar([usuario,nombre,contrasena,rol])
        return redirect("/usuarios")
    else:
        datos = ["Usuario ya existe",nombre,contrasena,rol]
        return render_template("agregausuario.html", datos=datos)

@app.route("/modificausuario/<usuario>")
def modificausuario(usuario):
    resultado = mis_usuarios.consultar_id(usuario)[0]
    return render_template("modificausuario.html",datos=resultado)

@app.route("/actualizausuario", methods=["POST"])
def actualizausuario():
    usuario = request.form["usuario"]
    nombre = request.form["nombre"]
    contrasena = request.form["contrasena"]
    rol = request.form["rol"]
    mis_usuarios.modificar([usuario,nombre,contrasena,rol])
    return redirect("/usuarios")

@app.route("/eliminausuario/<id>")
def eliminausuario(id):
    mis_usuarios.eliminar(id)
    return redirect("/usuarios")
