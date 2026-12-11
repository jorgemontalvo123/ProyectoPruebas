from conexion import *
import routes.productos
import routes.usuarios
import routes.clientes
import routes.ventas

@app.route("/uploads/<nombre>")
def uploads(nombre):
    return send_from_directory(app.config['CARPETAU'],nombre)

@app.route("/")
def raiz():
    return render_template("index.html")

@app.route("/principal")
def principal():
    if session.get('login')==True:
        nombre = session.get('nombre')
        rol = session.get("rol")
        return render_template("principal.html", nombre=nombre, rol=rol)
    else:
        return redirect("/")

if __name__=="__main__":
    app.run(host="0.0.0.0",port="5080",debug=True)