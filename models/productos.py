from conexion import *

class Productos:
    def consultar(self):
        sql = "SELECT * FROM productos WHERE activo=1"
        mi_cursor.execute(sql)
        resultado = mi_cursor.fetchall()
        return resultado
    
    def consultar_id(self,id):
        sql = f"SELECT * FROM productos WHERE id_producto='{id}'"
        mi_cursor.execute(sql)
        resultado = mi_cursor.fetchall()
        return resultado

    def agregar(self,nuevo_producto):
        nuevonombre=""
        if nuevo_producto[4].filename != "":
            nombref,extension = os.path.splitext(nuevo_producto[4].filename)
            nuevonombre = "P" + nuevo_producto[0] + extension
            nuevo_producto[4].save("uploads/"+nuevonombre)
        sql = f"INSERT INTO productos (id_producto,nombre,precio,stock,foto,activo) VALUES ('{nuevo_producto[0]}','{nuevo_producto[1]}',{nuevo_producto[2]},{nuevo_producto[3]},'{nuevonombre}',1)"
        mi_cursor.execute(sql)
        mi_db.commit()
    
    def modificar(self,nuevo_producto):
        sql = f"UPDATE productos SET nombre='{nuevo_producto[1]}', precio={nuevo_producto[2]}, stock={nuevo_producto[3]} WHERE id_producto='{nuevo_producto[0]}'"
        mi_cursor.execute(sql)
        mi_db.commit()
        if nuevo_producto[4].filename != "":
            sql=f"SELECT foto FROM productos WHERE id_producto='{nuevo_producto[0]}'"
            mi_cursor.execute(sql)
            foto_vieja = mi_cursor.fetchall()[0][0]
            if foto_vieja!="":
                os.remove(os.path.join(app.config['CARPETAU'],foto_vieja))
            nombref,extension = os.path.splitext(nuevo_producto[4].filename)
            nuevonombre = "P" + nuevo_producto[0] + extension
            nuevo_producto[4].save("uploads/"+nuevonombre)
            sql = f"UPDATE productos SET foto='{nuevonombre}' WHERE id_producto='{nuevo_producto[0]}'"
            mi_cursor.execute(sql)
            mi_db.commit()
            
    def eliminar(self,id):
        sql = f"UPDATE productos SET activo=0 WHERE id_producto='{id}'"
        mi_cursor.execute(sql)
        mi_db.commit()

mis_productos = Productos()
