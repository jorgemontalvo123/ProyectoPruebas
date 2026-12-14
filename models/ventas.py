from conexion import *

class Ventas:
    def consultar(self):
        sql = """
            SELECT v.num_venta, v.id_cliente, c.nombre, v.fecha, v.credito, v.total, v.valor_pagado 
            FROM venta v 
            INNER JOIN clientes c ON v.id_cliente = c.id_cliente 
            ORDER BY v.num_venta DESC
        """
        mi_cursor.execute(sql)
        return mi_cursor.fetchall()

    def consultar_detalle(self, num_venta):
        sql = """
            SELECT d.id_producto, p.nombre, d.cantidad, d.precio, (d.cantidad * d.precio) AS subtotal, p.stock 
            FROM detalle_venta d 
            INNER JOIN productos p ON d.id_producto = p.id_producto 
            WHERE d.num_venta = %s
        """
        mi_cursor.execute(sql, (num_venta,))
        return mi_cursor.fetchall()

    def consultar_item_detalle(self, num_venta, id_producto):
        sql = "SELECT num_venta, id_producto, cantidad, precio FROM detalle_venta WHERE num_venta = %s AND id_producto = %s"
        mi_cursor.execute(sql, (num_venta, id_producto))
        return mi_cursor.fetchone()

    def consultar_venta_id(self, num_venta):
        sql = """
            SELECT v.num_venta, v.id_cliente, c.nombre, v.fecha, v.credito, v.total, v.valor_pagado 
            FROM venta v 
            INNER JOIN clientes c ON v.id_cliente = c.id_cliente 
            WHERE v.num_venta = %s
        """
        mi_cursor.execute(sql, (num_venta,))
        return mi_cursor.fetchall()

    def obtener_siguiente_numero(self):
        sql = "SELECT COALESCE(MAX(num_venta), 0) + 1 FROM venta"
        mi_cursor.execute(sql)
        return mi_cursor.fetchone()[0]

    def _obtener_precio_y_stock_bd(self, id_producto):
        mi_cursor.execute("SELECT precio, stock, nombre FROM productos WHERE id_producto = %s AND activo = 1", (id_producto,))
        fila = mi_cursor.fetchone()
        if not fila:
            raise ValueError(f"El producto '{id_producto}' no existe o está inactivo.")
        return int(fila[0]), int(fila[1]), fila[2]

    def _verificar_cupo_cliente(self, id_cliente, deuda_requerida, deuda_liberada=0):
        mi_cursor.execute("SELECT cupo_credito, saldo, nombre FROM clientes WHERE id_cliente = %s AND activo = 1", (id_cliente,))
        cliente = mi_cursor.fetchone()
        if not cliente:
            raise ValueError("El cliente seleccionado no existe o está inactivo.")
        
        cupo = int(cliente[0])
        saldo_actual = max(0, int(cliente[1]) - int(deuda_liberada))
        disponible = cupo - saldo_actual

        if int(deuda_requerida) > disponible:
            raise ValueError(
                f"Cupo insuficiente para {cliente[2]}. Cupo disponible: ${disponible}, crédito requerido: ${deuda_requerida}."
            )

    def _recalcular_venta(self, num_venta):
        venta_actual = self.consultar_venta_id(num_venta)[0]
        id_cliente = venta_actual[1]
        credito = int(venta_actual[4])
        total_anterior = int(venta_actual[5])
        valor_pagado = int(venta_actual[6])

        # Sumar el valor real de los productos incluidos en la venta
        mi_cursor.execute("SELECT COALESCE(SUM(cantidad * precio), 0) FROM detalle_venta WHERE num_venta = %s", (num_venta,))
        nuevo_total = int(mi_cursor.fetchone()[0])

        if credito == 0:
            nuevo_pagado = nuevo_total
        else:
            nuevo_pagado = valor_pagado
            deuda_anterior = max(0, total_anterior - valor_pagado)
            deuda_nueva = max(0, nuevo_total - nuevo_pagado)
            diferencia_saldo = deuda_nueva - deuda_anterior

            if diferencia_saldo > 0:
                self._verificar_cupo_cliente(id_cliente, deuda_nueva, deuda_anterior)

            mi_cursor.execute(
                "UPDATE clientes SET saldo = GREATEST(0, saldo + %s) WHERE id_cliente = %s",
                (diferencia_saldo, id_cliente)
            )

        mi_cursor.execute(
            "UPDATE venta SET total = %s, valor_pagado = %s WHERE num_venta = %s",
            (nuevo_total, nuevo_pagado, num_venta)
        )

    def _revertir_efectos(self, num_venta):
        detalles_previos = self.consultar_detalle(num_venta)
        for det in detalles_previos:
            mi_cursor.execute(
                "UPDATE productos SET stock = stock + %s WHERE id_producto = %s",
                (int(det[2]), det[0])
            )

        venta_previa = self.consultar_venta_id(num_venta)
        if venta_previa:
            v = venta_previa[0]
            if int(v[4]) == 1:
                pendiente_prev = max(0, int(v[5]) - int(v[6]))
                if pendiente_prev > 0:
                    mi_cursor.execute(
                        "UPDATE clientes SET saldo = GREATEST(0, saldo - %s) WHERE id_cliente = %s",
                        (pendiente_prev, v[1])
                    )

    def registrar(self, id_cliente, fecha, credito, valor_pagado, items):
        credito = int(credito)
        valor_pagado = int(valor_pagado)
        total_calculado = 0
        items_validados = []

        # 1. Consultar precio oficial y stock de cada producto en la BD
        for item in items:
            id_prod = item["id_producto"]
            cant = int(item["cantidad"])
            if cant <= 0:
                raise ValueError("La cantidad debe ser mayor a cero.")

            precio_bd, stock_bd, nombre_prod = self._obtener_precio_y_stock_bd(id_prod)
            if cant > stock_bd:
                raise ValueError(f"Stock insuficiente para '{nombre_prod}'. Disponible: {stock_bd}.")

            subtotal = precio_bd * cant
            total_calculado += subtotal
            items_validados.append((id_prod, cant, precio_bd))

        # 2. Validar modalidad de pago y cupo disponible (cupo_credito - saldo)
        if credito == 0:
            valor_pagado = total_calculado
            deuda_nueva = 0
        else:
            deuda_nueva = max(0, total_calculado - valor_pagado)
            self._verificar_cupo_cliente(id_cliente, deuda_nueva)

        # 3. Guardar venta, detalle, actualizar stock y saldo del cliente
        num_venta = self.obtener_siguiente_numero()
        mi_cursor.execute(
            "INSERT INTO venta (num_venta, id_cliente, fecha, credito, total, valor_pagado) VALUES (%s, %s, %s, %s, %s, %s)",
            (num_venta, id_cliente, fecha, credito, total_calculado, valor_pagado)
        )

        for id_prod, cant, precio_bd in items_validados:
            mi_cursor.execute(
                "INSERT INTO detalle_venta (num_venta, id_producto, cantidad, precio) VALUES (%s, %s, %s, %s)",
                (num_venta, id_prod, cant, precio_bd)
            )
            mi_cursor.execute("UPDATE productos SET stock = stock - %s WHERE id_producto = %s", (cant, id_prod))

        if credito == 1 and deuda_nueva > 0:
            mi_cursor.execute("UPDATE clientes SET saldo = saldo + %s WHERE id_cliente = %s", (deuda_nueva, id_cliente))

        mi_db.commit()
        return num_venta

    def modificar(self, num_venta, id_cliente, fecha, credito, valor_pagado, items):
        credito = int(credito)
        valor_pagado = int(valor_pagado)
        venta_anterior = self.consultar_venta_id(num_venta)[0]
        detalles_anteriores = {d[0]: int(d[2]) for d in self.consultar_detalle(num_venta)}

        total_calculado = 0
        items_validados = []

        # 1. Consultar precio oficial en BD y validar stock (bodega + reservado en esta venta)
        for item in items:
            id_prod = item["id_producto"]
            cant = int(item["cantidad"])
            if cant <= 0:
                raise ValueError("La cantidad debe ser mayor a cero.")

            precio_bd, stock_bd, nombre_prod = self._obtener_precio_y_stock_bd(id_prod)
            stock_disponible = stock_bd + detalles_anteriores.get(id_prod, 0)
            if cant > stock_disponible:
                raise ValueError(f"Stock insuficiente para '{nombre_prod}'. Disponible: {stock_disponible}.")

            total_calculado += precio_bd * cant
            items_validados.append((id_prod, cant, precio_bd))

        # 2. Verificar cupo disponible del cliente antes de modificar
        deuda_liberada = 0
        if int(venta_anterior[4]) == 1 and venta_anterior[1] == id_cliente:
            deuda_liberada = max(0, int(venta_anterior[5]) - int(venta_anterior[6]))

        if credito == 0:
            valor_pagado = total_calculado
            deuda_nueva = 0
        else:
            deuda_nueva = max(0, total_calculado - valor_pagado)
            self._verificar_cupo_cliente(id_cliente, deuda_nueva, deuda_liberada)

        # 3. Revertir efectos previos y aplicar nuevos valores
        self._revertir_efectos(num_venta)
        mi_cursor.execute("DELETE FROM detalle_venta WHERE num_venta = %s", (num_venta,))
        mi_cursor.execute(
            "UPDATE venta SET id_cliente = %s, fecha = %s, credito = %s, total = %s, valor_pagado = %s WHERE num_venta = %s",
            (id_cliente, fecha, credito, total_calculado, valor_pagado, num_venta)
        )

        for id_prod, cant, precio_bd in items_validados:
            mi_cursor.execute(
                "INSERT INTO detalle_venta (num_venta, id_producto, cantidad, precio) VALUES (%s, %s, %s, %s)",
                (num_venta, id_prod, cant, precio_bd)
            )
            mi_cursor.execute("UPDATE productos SET stock = stock - %s WHERE id_producto = %s", (cant, id_prod))

        if credito == 1 and deuda_nueva > 0:
            mi_cursor.execute("UPDATE clientes SET saldo = saldo + %s WHERE id_cliente = %s", (deuda_nueva, id_cliente))

        mi_db.commit()

    def eliminar(self, num_venta):
        self._revertir_efectos(num_venta)
        mi_cursor.execute("DELETE FROM detalle_venta WHERE num_venta = %s", (num_venta,))
        mi_cursor.execute("DELETE FROM venta WHERE num_venta = %s", (num_venta,))
        mi_db.commit()

    # --- MÉTODOS CRUD PARA DETALLE DE VENTA CON PRECIO DE BD Y VALIDACIÓN DE CUPO ---

    def agregar_item_detalle(self, num_venta, id_producto, cantidad):
        cantidad = int(cantidad)
        if cantidad <= 0:
            raise ValueError("La cantidad debe ser mayor a cero.")

        # Consultar precio oficial y stock desde la tabla productos
        precio_bd, stock_bd, nombre_prod = self._obtener_precio_y_stock_bd(id_producto)
        if cantidad > stock_bd:
            raise ValueError(f"Stock insuficiente para '{nombre_prod}'. Disponible: {stock_bd}.")

        # Verificar si la venta es a crédito y si el cliente tiene cupo para este incremento
        venta_actual = self.consultar_venta_id(num_venta)[0]
        if int(venta_actual[4]) == 1:
            incremento_valor = precio_bd * cantidad
            deuda_actual = max(0, int(venta_actual[5]) - int(venta_actual[6]))
            self._verificar_cupo_cliente(venta_actual[1], deuda_actual + incremento_valor, deuda_actual)

        existente = self.consultar_item_detalle(num_venta, id_producto)
        try:
            if existente:
                mi_cursor.execute(
                    "UPDATE detalle_venta SET cantidad = cantidad + %s, precio = %s WHERE num_venta = %s AND id_producto = %s",
                    (cantidad, precio_bd, num_venta, id_producto)
                )
            else:
                mi_cursor.execute(
                    "INSERT INTO detalle_venta (num_venta, id_producto, cantidad, precio) VALUES (%s, %s, %s, %s)",
                    (num_venta, id_producto, cantidad, precio_bd)
                )

            mi_cursor.execute("UPDATE productos SET stock = stock - %s WHERE id_producto = %s", (cantidad, id_producto))
            self._recalcular_venta(num_venta)
            mi_db.commit()
        except Exception:
            mi_db.rollback()
            raise

    def modificar_item_detalle(self, num_venta, id_producto, nueva_cantidad):
        nueva_cantidad = int(nueva_cantidad)
        if nueva_cantidad <= 0:
            raise ValueError("La cantidad debe ser mayor a cero.")

        item_actual = self.consultar_item_detalle(num_venta, id_producto)
        if not item_actual:
            raise ValueError("El producto no pertenece a esta venta.")

        cantidad_anterior = int(item_actual[2])
        diferencia_cantidad = nueva_cantidad - cantidad_anterior

        # Consultar precio vigente y stock en la BD
        precio_bd, stock_bd, nombre_prod = self._obtener_precio_y_stock_bd(id_producto)
        if diferencia_cantidad > stock_bd:
            raise ValueError(f"Stock insuficiente para '{nombre_prod}'. Disponible adicional: {stock_bd}.")

        # Verificar cupo si aumenta el valor en una venta a crédito
        venta_actual = self.consultar_venta_id(num_venta)[0]
        if int(venta_actual[4]) == 1:
            subtotal_anterior = cantidad_anterior * int(item_actual[3])
            subtotal_nuevo = nueva_cantidad * precio_bd
            nuevo_total_estimado = int(venta_actual[5]) - subtotal_anterior + subtotal_nuevo
            deuda_actual = max(0, int(venta_actual[5]) - int(venta_actual[6]))
            deuda_nueva = max(0, nuevo_total_estimado - int(venta_actual[6]))
            if deuda_nueva > deuda_actual:
                self._verificar_cupo_cliente(venta_actual[1], deuda_nueva, deuda_actual)

        mi_cursor.execute(
            "UPDATE detalle_venta SET cantidad = %s, precio = %s WHERE num_venta = %s AND id_producto = %s",
            (nueva_cantidad, precio_bd, num_venta, id_producto)
        )
        mi_cursor.execute(
            "UPDATE productos SET stock = stock - %s WHERE id_producto = %s",
            (diferencia_cantidad, id_producto)
        )
        self._recalcular_venta(num_venta)
        mi_db.commit()

    def eliminar_item_detalle(self, num_venta, id_producto):
        item_actual = self.consultar_item_detalle(num_venta, id_producto)
        if item_actual:
            cantidad_anterior = int(item_actual[2])
            mi_cursor.execute(
                "DELETE FROM detalle_venta WHERE num_venta = %s AND id_producto = %s",
                (num_venta, id_producto)
            )
            mi_cursor.execute(
                "UPDATE productos SET stock = stock + %s WHERE id_producto = %s",
                (cantidad_anterior, id_producto)
            )
            self._recalcular_venta(num_venta)
            mi_db.commit()
        
    def registrar_cabecera(self, id_cliente, fecha, credito):
        credito = int(credito)
        # Verificar que el cliente exista y esté activo
        mi_cursor.execute("SELECT cupo_credito, saldo, nombre FROM clientes WHERE id_cliente = %s AND activo = 1", (id_cliente,))
        cliente = mi_cursor.fetchone()
        if not cliente:
            raise ValueError("El cliente seleccionado no existe o está inactivo.")

        # Si es a crédito, verificar que tenga cupo disponible mayor a 0
        if credito == 1:
            disponible = int(cliente[0]) - int(cliente[1])
            if disponible <= 0:
                raise ValueError(f"El cliente {cliente[2]} no tiene cupo de crédito disponible ($0).")

        num_venta = self.obtener_siguiente_numero()
        mi_cursor.execute(
            "INSERT INTO venta (num_venta, id_cliente, fecha, credito, total, valor_pagado) VALUES (%s, %s, %s, %s, 0, 0)",
            (num_venta, id_cliente, fecha, credito)
        )
        mi_db.commit()
        return num_venta

mis_ventas = Ventas()
