from conexion import *

class Clientes:
    def consultar(self):
        sql = "SELECT * FROM clientes WHERE activo=1"
        mi_cursor.execute(sql)
        resultado = mi_cursor.fetchall()
        return resultado
    
    def consultar_id(self,id):
        sql = f"SELECT * FROM clientes WHERE id_cliente='{id}'"
        mi_cursor.execute(sql)
        resultado = mi_cursor.fetchall()
        return resultado

    def agregar(self,nuevo_cliente):
        sql = f"INSERT INTO clientes (id_cliente,nombre,cupo_credito,saldo,activo) VALUES ('{nuevo_cliente[0]}','{nuevo_cliente[1]}',{nuevo_cliente[2]},{nuevo_cliente[3]},1)"
        mi_cursor.execute(sql)
        mi_db.commit()
    
    def modificar(self,nuevo_cliente):
        sql = f"UPDATE clientes SET nombre='{nuevo_cliente[1]}', cupo_credito={nuevo_cliente[2]}, saldo={nuevo_cliente[3]} WHERE id_cliente='{nuevo_cliente[0]}'"
        mi_cursor.execute(sql)
        mi_db.commit()
            
    def eliminar(self,id):
        sql = f"UPDATE clientes SET activo=0 WHERE id_cliente='{id}'"
        mi_cursor.execute(sql)
        mi_db.commit()

mis_clientes = Clientes()
