from conexion import *

class Usuarios:
    def login(self,usuario,contrasena):
        sql = f"SELECT nombre,contrasena,rol FROM usuarios WHERE usuario='{usuario}'"
        mi_cursor.execute(sql)
        resultado = mi_cursor.fetchall()
        if len(resultado)==0:
            return [False,"Credenciales incorrectas"]
        else:
            cifrada = hashlib.sha512(contrasena.encode("UTF-8")).hexdigest()
            if cifrada==resultado[0][1]:
                return [True,usuario,resultado[0][0],resultado[0][2]]
            else:
                return [False,"Credenciales incorrectas"]

    def consultar(self):
        sql = "SELECT * FROM usuarios WHERE activo=1"
        mi_cursor.execute(sql)
        resultado = mi_cursor.fetchall()
        return resultado

    def consultar_id(self,usuario):
        sql = f"SELECT * FROM usuarios WHERE usuario='{usuario}'"
        mi_cursor.execute(sql)
        resultado = mi_cursor.fetchall()
        return resultado

    def agregar(self,nuevo_usuario):
        cifrada=hashlib.sha512(nuevo_usuario[2].encode("UTF-8")).hexdigest()
        sql = f"INSERT INTO usuarios (usuario,nombre,contrasena,rol,activo) VALUES ('{nuevo_usuario[0]}','{nuevo_usuario[1]}','{cifrada}','{nuevo_usuario[3]}',1)"
        mi_cursor.execute(sql)
        mi_db.commit()

    def modificar(self,nuevo_usuario):
        cifrada=hashlib.sha512(nuevo_usuario[2].encode("UTF-8")).hexdigest()
        sql = f"UPDATE usuarios SET nombre='{nuevo_usuario[1]}', contrasena='{cifrada}', rol='{nuevo_usuario[3]}' WHERE usuario='{nuevo_usuario[0]}'"
        mi_cursor.execute(sql)
        mi_db.commit()

    def eliminar(self,usuario):
        sql = f"UPDATE usuarios SET activo=0 WHERE usuario='{usuario}'"
        mi_cursor.execute(sql)
        mi_db.commit()


mis_usuarios = Usuarios()