import pytest
from datetime import date
from io import BytesIO
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from werkzeug.datastructures import FileStorage
import mysql.connector

# Importar app, rutas y modelos del proyecto
import app as main_app
from conexion import app, mi_db, mi_cursor
from models.clientes import mis_clientes
from models.productos import mis_productos
from models.ventas import mis_ventas

# IDs reservados para las pruebas del Integrante 1 (evita colisiones con datos reales)
TEST_CLIENTES_IDS_I1 = ["999001", "999002", "999003", "999004", "999005"]
TEST_PRODUCTO_ID_I1 = "P999"

# IDs reservados para las pruebas del Integrante 2 (Productos, Precios y Stock)
TEST_CLIENTES_IDS_I2 = ["999101", "999102", "999103", "999104", "999105"]
TEST_PRODUCTOS_IDS_I2 = ["P99901", "P99902", "P99903", "P99904", "P99905", "P99906"]


def limpiar_datos_prueba():
    """Elimina registros residuales de pruebas respetando llaves foráneas."""
    mi_db.commit()  # Asegura estado consistente de lectura

    # Orden FK: detalle_venta -> venta -> clientes, productos
    # --- Limpieza Integrante 1 ---
    placeholders_i1 = ",".join(["%s"] * len(TEST_CLIENTES_IDS_I1))

    mi_cursor.execute(f"""
        DELETE dv FROM detalle_venta dv
        INNER JOIN venta v ON dv.num_venta = v.num_venta
        WHERE v.id_cliente IN ({placeholders_i1})
    """, tuple(TEST_CLIENTES_IDS_I1))

    mi_cursor.execute(f"DELETE FROM venta WHERE id_cliente IN ({placeholders_i1})", tuple(TEST_CLIENTES_IDS_I1))
    mi_cursor.execute(f"DELETE FROM clientes WHERE id_cliente IN ({placeholders_i1})", tuple(TEST_CLIENTES_IDS_I1))
    mi_cursor.execute("DELETE FROM productos WHERE id_producto = %s", (TEST_PRODUCTO_ID_I1,))

    # --- Limpieza Integrante 2 ---
    placeholders_i2 = ",".join(["%s"] * len(TEST_CLIENTES_IDS_I2))
    placeholders_p_i2 = ",".join(["%s"] * len(TEST_PRODUCTOS_IDS_I2))

    mi_cursor.execute(f"""
        DELETE dv FROM detalle_venta dv
        INNER JOIN venta v ON dv.num_venta = v.num_venta
        WHERE v.id_cliente IN ({placeholders_i2})
    """, tuple(TEST_CLIENTES_IDS_I2))

    mi_cursor.execute(f"DELETE FROM venta WHERE id_cliente IN ({placeholders_i2})", tuple(TEST_CLIENTES_IDS_I2))
    mi_cursor.execute(f"DELETE FROM clientes WHERE id_cliente IN ({placeholders_i2})", tuple(TEST_CLIENTES_IDS_I2))
    mi_cursor.execute(f"DELETE FROM productos WHERE id_producto IN ({placeholders_p_i2})", tuple(TEST_PRODUCTOS_IDS_I2))

    mi_db.commit()


@pytest.fixture
def aislar_base_de_datos():
    """Limpia los identificadores reservados de Clientes y Productos."""
    limpiar_datos_prueba()
    yield
    limpiar_datos_prueba()


@pytest.mark.usefixtures("aislar_base_de_datos")
class TestClientesYBase:
    """Suite de pruebas para Clientes y Arquitectura Base (Integrante 1)."""

    @classmethod
    def setup_class(cls):
        """Configuración inicial de la clase de pruebas y cliente Flask."""
        app.config["TESTING"] = True
        cls.client = app.test_client()
        limpiar_datos_prueba()

    @classmethod
    def teardown_class(cls):
        """Limpieza final al terminar toda la suite de la clase."""
        limpiar_datos_prueba()

    def _iniciar_sesion_simulada(self):
        """Simula session['login'] = True requerida por las rutas de Flask."""
        with self.client.session_transaction() as sess:
            sess["login"] = True
            sess["usuario"] = "admin_test"

    def _crear_producto_auxiliar(self, precio=50000, stock=10):
        """Inserta un producto temporal en la tabla productos para pruebas de integración."""
        mi_cursor.execute(
            "INSERT INTO productos (id_producto, nombre, precio, stock, foto, activo) VALUES (%s, %s, %s, %s, %s, 1)",
            (TEST_PRODUCTO_ID_I1, "Producto Test Integracion", precio, stock, "test.png")
        )
        mi_db.commit()

    # =========================================================================
    # PRUEBAS UNITARIAS (4 CASOS)
    # =========================================================================

    def test_pu01_registro_exitoso_y_rechazo_duplicado(self):
        """PU-01: Registro exitoso de cliente y rechazo al intentar duplicar id_cliente."""
        # 1. Registro exitoso usando el formato de lista de Clientes.agregar([id, nombre, cupo, saldo])
        mis_clientes.agregar(["999001", "Carlos Perez", 500000, 0])

        cliente = mis_clientes.consultar_id("999001")
        assert len(cliente) == 1
        assert cliente[0][0] == "999001"
        assert cliente[0][1] == "Carlos Perez"
        assert int(cliente[0][4]) == 1  # activo = 1

        # 2. Intento de duplicar el mismo id_cliente debe lanzar IntegrityError de MySQL
        with pytest.raises(mysql.connector.Error):
            mis_clientes.agregar(["999001", "Carlos Duplicado", 200000, 0])
        mi_db.rollback()

    def test_pu02_listado_solo_clientes_activos(self):
        """PU-02: Listado de clientes verificando que solo retorne registros con activo = 1."""
        mis_clientes.agregar(["999002", "Cliente Activo", 300000, 0])
        mis_clientes.agregar(["999003", "Cliente Inactivo", 300000, 0])

        # Marcar como inactivo (activo = 0) el cliente 999003
        mi_cursor.execute("UPDATE clientes SET activo = 0 WHERE id_cliente = %s", ("999003",))
        mi_db.commit()

        clientes_activos = mis_clientes.consultar()
        ids_retornados = [c[0] for c in clientes_activos]

        assert "999002" in ids_retornados
        assert "999003" not in ids_retornados

    def test_pu03_borrado_logico_cliente(self):
        """PU-03: Borrado lógico verificando que cambie estado a activo = 0 sin borrar físicamente."""
        mis_clientes.agregar(["999004", "Cliente Borrado Logico", 400000, 0])

        # Ejecutar método eliminar() del modelo
        mis_clientes.eliminar("999004")

        # consultar_id() consulta sin filtro de activo, permitiendo verificar que el registro físico persiste
        registro = mis_clientes.consultar_id("999004")
        assert len(registro) == 1, "El registro fue eliminado físicamente en lugar de borrado lógico."
        assert int(registro[0][4]) == 0, "El campo activo no cambió a 0."

    def test_pu04_calculo_unitario_cupo_disponible(self):
        """PU-04: Cálculo unitario de cupo disponible (cupo_credito - saldo)."""
        mis_clientes.agregar(["999005", "Cliente Cupo", 1000000, 350000])

        cliente = mis_clientes.consultar_id("999005")[0]
        cupo_credito = float(cliente[2])
        saldo = float(cliente[3])
        cupo_disponible = cupo_credito - saldo

        assert cupo_disponible == 650000.0
        mis_ventas._verificar_cupo_cliente("999005", 650000)
        with pytest.raises(ValueError, match=r"Cupo disponible: \$650000"):
            mis_ventas._verificar_cupo_cliente("999005", 650001)

    # =========================================================================
    # PRUEBAS DE INTEGRACIÓN (2 FLUJOS END-TO-END)
    # =========================================================================

    def test_pi01_flujo_crear_cliente_endpoint_y_restriccion_cupo_credito(self):
        """
        PI-01: Crear cliente vía endpoint /guardacliente, asignar cupo de $100.000
        y verificar restricción al intentar una venta a crédito de $150.000.
        """
        self._iniciar_sesion_simulada()
        self._crear_producto_auxiliar(precio=50000, stock=10)
        fecha_hoy = date.today().strftime("%Y-%m-%d")

        # Paso 1: Crear cliente vía endpoint POST /guardacliente
        resp_cliente = self.client.post("/guardacliente", data={
            "id": "999001",
            "nombre": "Cliente Integracion Cupo",
            "cupo": "100000",
            "saldo": "0"
        }, follow_redirects=True)
        assert resp_cliente.status_code == 200

        # Paso 2: Crear cabecera de venta a crédito (credito = "1") vía POST /guardaventa
        resp_venta = self.client.post("/guardaventa", data={
            "id_cliente": "999001",
            "fecha": fecha_hoy,
            "credito": "1"
        }, follow_redirects=True)
        assert resp_venta.status_code == 200

        # Obtener num_venta recién creado
        mi_cursor.execute("SELECT num_venta FROM venta WHERE id_cliente = %s ORDER BY num_venta DESC LIMIT 1", ("999001",))
        venta = mi_cursor.fetchone()
        assert venta is not None, "No se creó la cabecera de la venta."
        num_venta = venta[0]

        # Paso 3: Intentar agregar 3 unidades ($50.000 x 3 = $150.000 > cupo $100.000)
        rechazo = self.client.post(f"/detalleventa/{num_venta}/agregar", data={
            "id_producto": TEST_PRODUCTO_ID_I1,
            "cantidad": "3"
        })
        assert rechazo.status_code == 302
        assert "Cupo insuficiente" in parse_qs(urlsplit(rechazo.location).query)["error"][0]

        # Verificar en BD que no se insertó el ítem ni se alteró el saldo del cliente
        cliente_post = mis_clientes.consultar_id("999001")[0]
        mi_cursor.execute("SELECT COUNT(*) FROM detalle_venta WHERE num_venta = %s", (num_venta,))
        cantidad_detalles = mi_cursor.fetchone()[0]

        assert float(cliente_post[3]) == 0.0, "El saldo del cliente cambió pese a exceder el cupo."
        assert cantidad_detalles == 0, "Se insertó el detalle superando el cupo disponible."
        mi_cursor.execute("SELECT total, valor_pagado FROM venta WHERE num_venta = %s", (num_venta,))
        assert mi_cursor.fetchone() == (0, 0)
        mi_cursor.execute("SELECT stock FROM productos WHERE id_producto = %s", (TEST_PRODUCTO_ID_I1,))
        assert mi_cursor.fetchone()[0] == 10

    def test_pi02_flujo_borrado_logico_impide_nuevas_ventas(self):
        """
        PI-02: Realizar borrado lógico de un cliente vía /eliminacliente/<id>
        y comprobar que el sistema impida asociarle nuevas ventas en /guardaventa.
        """
        self._iniciar_sesion_simulada()
        fecha_hoy = date.today().strftime("%Y-%m-%d")

        # Paso 1: Crear cliente vía endpoint /guardacliente
        self.client.post("/guardacliente", data={
            "id": "999002",
            "nombre": "Cliente Para Eliminar",
            "cupo": "500000",
            "saldo": "0"
        }, follow_redirects=True)

        # Paso 2: Ejecutar borrado lógico vía GET /eliminacliente/999002
        self.client.get("/eliminacliente/999002", follow_redirects=True)

        # Confirmar que activo = 0 en BD
        cliente_bd = mis_clientes.consultar_id("999002")[0]
        assert int(cliente_bd[4]) == 0

        # Paso 3: Intentar crear una venta asociada al cliente inactivo 999002
        self.client.post("/guardaventa", data={
            "id_cliente": "999002",
            "fecha": fecha_hoy,
            "credito": "0"
        }, follow_redirects=True)

        # Verificar que NO se haya creado ninguna venta para el cliente inactivo
        mi_cursor.execute("SELECT COUNT(*) FROM venta WHERE id_cliente = %s", ("999002",))
        ventas_creadas = mi_cursor.fetchone()[0]

        assert ventas_creadas == 0, "El sistema permitió asociar una nueva venta a un cliente inactivo."


@pytest.mark.usefixtures("aislar_base_de_datos")
class TestProductosPreciosStock:
    """Suite de pruebas para Productos, Precios y Stock (Integrante 2)."""

    @classmethod
    def setup_class(cls):
        """Configuración inicial de la clase de pruebas y cliente Flask."""
        app.config["TESTING"] = True
        cls.client = app.test_client()
        limpiar_datos_prueba()

    @classmethod
    def teardown_class(cls):
        """Limpieza final al terminar toda la suite de la clase."""
        limpiar_datos_prueba()

    def _iniciar_sesion_simulada(self):
        """Simula session['login'] = True requerida por las rutas de Flask."""
        with self.client.session_transaction() as sess:
            sess["login"] = True
            sess["usuario"] = "admin_test"

    def _crear_cliente_auxiliar(self, id_cliente="999101", cupo=500000, saldo=0):
        """Inserta un cliente temporal para pruebas de integración."""
        mi_cursor.execute(
            "INSERT INTO clientes (id_cliente, nombre, cupo_credito, saldo, activo) VALUES (%s, %s, %s, %s, 1)",
            (id_cliente, "Cliente Test Integracion", cupo, saldo)
        )
        mi_db.commit()

    def _crear_producto_auxiliar(self, id_producto="P99901", precio=25000, stock=20):
        """Inserta un producto temporal en la tabla productos para pruebas de integración."""
        mi_cursor.execute(
            "INSERT INTO productos (id_producto, nombre, precio, stock, foto, activo) VALUES (%s, %s, %s, %s, %s, 1)",
            (id_producto, "Producto Test Stock", precio, stock, "test.png")
        )
        mi_db.commit()

    # =========================================================================
    # PRUEBAS UNITARIAS (4 CASOS) - Integrante 2
    # =========================================================================

    def test_pu05_precio_unitario_desde_bd_ignora_precio_cliente(self):
        """
        PU-05: Consulta de precio unitario desde la tabla productos,
        validando que se ignore cualquier precio manipulado enviado desde el cliente/petición.
        """
        # Insertar producto con precio oficial $25.000
        self._crear_producto_auxiliar(id_producto="P99901", precio=25000, stock=10)
        # Crear cliente auxiliar para cumplir FK en venta.id_cliente
        self._crear_cliente_auxiliar(id_cliente="999101", cupo=500000, saldo=0)

        # Simular intento de compra enviando precio manipulado $100 (ej. desde frontend malicioso)
        # El modelo Ventas.registrar() debe consultar precio en BD y usar $25.000, no $100
        items_con_precio_manipulado = [
            {"id_producto": "P99901", "cantidad": 2, "precio": 100}  # precio manipulado
        ]

        # Registrar venta al contado (credito=0) - el modelo debe usar precio de BD
        num_venta = mis_ventas.registrar(
            id_cliente="999101",
            fecha=date.today().strftime("%Y-%m-%d"),
            credito=0,
            valor_pagado=0,
            items=items_con_precio_manipulado
        )

        # Verificar en BD que el detalle se guardó con precio oficial $25.000 (NO $100)
        mi_cursor.execute("SELECT precio FROM detalle_venta WHERE num_venta = %s AND id_producto = %s", (num_venta, "P99901"))
        precio_guardado = mi_cursor.fetchone()[0]

        # Verificar que el total de la venta sea 2 * 25000 = 50000 (NO 2 * 100 = 200)
        mi_cursor.execute("SELECT total FROM venta WHERE num_venta = %s", (num_venta,))
        total_venta = mi_cursor.fetchone()[0]

        assert int(precio_guardado) == 25000, f"Precio guardado {precio_guardado} difiere del precio oficial 25000"
        assert int(total_venta) == 50000, f"Total venta {total_venta} debería ser 50000 (2 * 25000)"

    def test_pu06_rechazo_cantidad_supera_stock_disponible(self):
        """
        PU-06: Validación de rechazo cuando la cantidad solicitada supera el stock disponible.
        """
        # Producto con stock 5
        self._crear_producto_auxiliar(id_producto="P99902", precio=10000, stock=5)
        self._crear_cliente_auxiliar(id_cliente="999102")

        # Intentar vender 6 unidades (supera stock de 5)
        items = [{"id_producto": "P99902", "cantidad": 6}]

        with pytest.raises(ValueError) as exc_info:
            mis_ventas.registrar(
                id_cliente="999102",
                fecha=date.today().strftime("%Y-%m-%d"),
                credito=0,
                valor_pagado=0,
                items=items
            )

        assert "Stock insuficiente" in str(exc_info.value)
        assert "Disponible: 5" in str(exc_info.value)

        # Verificar que NO se creó venta ni detalle, y stock intacto
        mi_cursor.execute("SELECT COUNT(*) FROM venta WHERE id_cliente = %s", ("999102",))
        assert mi_cursor.fetchone()[0] == 0

        mi_cursor.execute("SELECT stock FROM productos WHERE id_producto = %s", ("P99902",))
        assert mi_cursor.fetchone()[0] == 5

    def test_pu07_rechazo_cantidades_invalidas_negativas_o_cero(self):
        """
        PU-07: Validación de rechazo ante cantidades inválidas (negativas o iguales a cero).
        """
        self._crear_producto_auxiliar(id_producto="P99903", precio=15000, stock=10)
        self._crear_cliente_auxiliar(id_cliente="999103")

        # Caso 1: Cantidad cero
        items_cero = [{"id_producto": "P99903", "cantidad": 0}]
        with pytest.raises(ValueError) as exc_info:
            mis_ventas.registrar("999103", date.today().strftime("%Y-%m-%d"), 0, 0, items_cero)
        assert "mayor a cero" in str(exc_info.value).lower()

        # Caso 2: Cantidad negativa
        items_neg = [{"id_producto": "P99903", "cantidad": -3}]
        with pytest.raises(ValueError) as exc_info:
            mis_ventas.registrar("999103", date.today().strftime("%Y-%m-%d"), 0, 0, items_neg)
        assert "mayor a cero" in str(exc_info.value).lower()

        # Verificar que no hay ventas creadas ni stock alterado
        mi_cursor.execute("SELECT COUNT(*) FROM venta WHERE id_cliente = %s", ("999103",))
        assert mi_cursor.fetchone()[0] == 0

        mi_cursor.execute("SELECT stock FROM productos WHERE id_producto = %s", ("P99903",))
        assert mi_cursor.fetchone()[0] == 10

    def test_pu08_actualizacion_directa_inventario_en_bodega(self):
        """
        PU-08: Actualización directa de inventario en bodega (modificar stock de producto).
        """
        # Insertar producto con stock inicial 10
        mi_cursor.execute(
            "INSERT INTO productos (id_producto, nombre, precio, stock, foto, activo) VALUES (%s, %s, %s, %s, %s, 1)",
            ("P99904", "Producto Stock Directo", 20000, 10, "test.png")
        )
        mi_db.commit()

        # Verificar stock inicial
        mi_cursor.execute("SELECT stock FROM productos WHERE id_producto = %s", ("P99904",))
        assert mi_cursor.fetchone()[0] == 10

        # Registrar una entrada de 15 unidades a través del modelo de bodega.
        mis_productos.modificar(["P99904", "Producto Stock Directo", 20000, 25, FileStorage(filename="")])

        # Verificar stock actualizado (10 + 15 = 25)
        mi_cursor.execute("SELECT stock FROM productos WHERE id_producto = %s", ("P99904",))
        assert mi_cursor.fetchone()[0] == 25

        # Registrar una salida de 8 unidades con el mismo método.
        mis_productos.modificar(["P99904", "Producto Stock Directo", 20000, 17, FileStorage(filename="")])

        # Verificar stock final (25 - 8 = 17)
        mi_cursor.execute("SELECT stock FROM productos WHERE id_producto = %s", ("P99904",))
        assert mi_cursor.fetchone()[0] == 17

    # =========================================================================
    # PRUEBAS DE INTEGRACIÓN (2 FLUJOS END-TO-END) - Integrante 2
    # =========================================================================

    def test_pi03_flujo_3_venta_al_contado_descuento_stock_sin_alterar_saldo(self):
        """
        PI-03: Flujo 3 - Venta al contado (credito = 0), verificando el descuento exacto
        en la tabla productos y que el saldo del cliente no se altere.
        """
        self._iniciar_sesion_simulada()

        # Preparar: cliente con cupo $100.000, saldo 0; producto $20.000 stock 10
        self._crear_cliente_auxiliar(id_cliente="999104", cupo=100000, saldo=0)
        resp_producto = self.client.post("/guardaproducto", data={
            "id": "P99905",
            "nombre": "Producto Test Contado",
            "precio": "20000",
            "stock": "10",
            "foto": (BytesIO(), ""),
        })
        assert (resp_producto.status_code, resp_producto.location) == (302, "/productos")
        fecha_hoy = date.today().strftime("%Y-%m-%d")

        # Paso 1: Crear cabecera de venta al contado (credito = "0")
        resp_venta = self.client.post("/guardaventa", data={
            "id_cliente": "999104",
            "fecha": fecha_hoy,
            "credito": "0"
        }, follow_redirects=True)
        assert resp_venta.status_code == 200

        # Obtener num_venta creado
        mi_cursor.execute("SELECT num_venta FROM venta WHERE id_cliente = %s ORDER BY num_venta DESC LIMIT 1", ("999104",))
        venta = mi_cursor.fetchone()
        assert venta is not None
        num_venta = venta[0]

        # Paso 2: Agregar 3 unidades del producto ($20.000 x 3 = $60.000)
        resp_detalle = self.client.post(f"/detalleventa/{num_venta}/agregar", data={
            "id_producto": "P99905",
            "cantidad": "3"
        }, follow_redirects=True)
        # follow_redirects=True: la respuesta final es la página de detalle (200), no el redirect (302)
        assert resp_detalle.status_code == 200

        # Verificaciones en BD:
        # 1. Stock descontado exactamente: 10 -> 7
        mi_cursor.execute("SELECT stock FROM productos WHERE id_producto = %s", ("P99905",))
        stock_final = mi_cursor.fetchone()[0]
        assert int(stock_final) == 7, f"Stock debería ser 7 (10 - 3), pero es {stock_final}"

        # 2. Total de la venta = 60.000 (precio BD * cantidad)
        mi_cursor.execute("SELECT total, valor_pagado FROM venta WHERE num_venta = %s", (num_venta,))
        venta_bd = mi_cursor.fetchone()
        assert int(venta_bd[0]) == 60000, f"Total debería ser 60000, es {venta_bd[0]}"
        assert int(venta_bd[1]) == 60000, f"Valor pagado (contado) debería ser 60000, es {venta_bd[1]}"

        # 3. Saldo del cliente NO alterado (permanece en 0)
        mi_cursor.execute("SELECT saldo FROM clientes WHERE id_cliente = %s", ("999104",))
        saldo_cliente = mi_cursor.fetchone()[0]
        assert int(saldo_cliente) == 0, f"Saldo cliente no debe cambiar en venta al contado, es {saldo_cliente}"

        # 4. Detalle guardado con precio oficial de BD ($20.000)
        mi_cursor.execute("SELECT precio, cantidad FROM detalle_venta WHERE num_venta = %s AND id_producto = %s", (num_venta, "P99905"))
        detalle = mi_cursor.fetchone()
        assert int(detalle[0]) == 20000, f"Precio en detalle debería ser 20000 (oficial), es {detalle[0]}"
        assert int(detalle[1]) == 3, f"Cantidad en detalle debería ser 3, es {detalle[1]}"

    def test_pi06_flujo_opcional_intento_agregar_item_sin_stock_en_venta_abierta(self):
        """
        PI-06: Flujo opcional - Intento de agregar un ítem sin stock suficiente en una venta abierta,
        verificando que no haya descuentos parciales ni corrupción de datos.
        """
        self._iniciar_sesion_simulada()

        # Preparar: cliente, producto con stock 2 (insuficiente para 5)
        # Usar P99906 exclusivo para evitar colisiones con otros tests
        self._crear_cliente_auxiliar(id_cliente="999105", cupo=200000, saldo=0)
        self._crear_producto_auxiliar(id_producto="P99906", precio=30000, stock=2)
        fecha_hoy = date.today().strftime("%Y-%m-%d")

        # Paso 1: Crear cabecera de venta
        resp_venta = self.client.post("/guardaventa", data={
            "id_cliente": "999105",
            "fecha": fecha_hoy,
            "credito": "0"
        }, follow_redirects=True)
        assert resp_venta.status_code == 200

        mi_cursor.execute("SELECT num_venta FROM venta WHERE id_cliente = %s ORDER BY num_venta DESC LIMIT 1", ("999105",))
        num_venta = mi_cursor.fetchone()[0]

        # Paso 2: Agregar 2 unidades (stock exacto disponible) - DEBE FUNCIONAR
        resp_ok = self.client.post(f"/detalleventa/{num_venta}/agregar", data={
            "id_producto": "P99906",
            "cantidad": "2"
        }, follow_redirects=True)
        # follow_redirects=True: la respuesta final es la página de detalle (200), no el redirect (302)
        assert resp_ok.status_code == 200

        # Verificar: stock bajó a 0, venta tiene 1 ítem con 2 unidades
        mi_cursor.execute("SELECT stock FROM productos WHERE id_producto = %s", ("P99906",))
        assert mi_cursor.fetchone()[0] == 0

        mi_cursor.execute("SELECT COUNT(*) FROM detalle_venta WHERE num_venta = %s", (num_venta,))
        assert mi_cursor.fetchone()[0] == 1

        # Paso 3: Intentar agregar 3 unidades más (stock insuficiente: 0 disponible) - DEBE FALLAR
        resp_fail = self.client.post(f"/detalleventa/{num_venta}/agregar", data={
            "id_producto": "P99906",
            "cantidad": "3"
        }, follow_redirects=True)
        # follow_redirects=True: la respuesta final es la página de detalle con error (200), no el redirect (302)
        assert resp_fail.status_code == 200
        assert "Stock insuficiente" in resp_fail.get_data(as_text=True)

        # El endpoint redirige con error, pero lo importante es verificar BD:
        # - NO se debe haber insertado un segundo detalle ni modificado el existente parcialmente
        # - Stock debe seguir en 0 (no negativo)
        # - Total de venta no debe haber cambiado
        mi_cursor.execute("SELECT stock FROM productos WHERE id_producto = %s", ("P99906",))
        assert mi_cursor.fetchone()[0] == 0, "Stock no debe volverse negativo"

        mi_cursor.execute("SELECT COUNT(*) FROM detalle_venta WHERE num_venta = %s", (num_venta,))
        assert mi_cursor.fetchone()[0] == 1, "No debe crearse segundo detalle ni duplicar"

        mi_cursor.execute("SELECT cantidad FROM detalle_venta WHERE num_venta = %s AND id_producto = %s", (num_venta, "P99906"))
        assert mi_cursor.fetchone()[0] == 2, "Cantidad original no debe corromperse"

        mi_cursor.execute("SELECT total FROM venta WHERE num_venta = %s", (num_venta,))
        assert mi_cursor.fetchone()[0] == 60000, "Total no debe cambiar (2 * 30000 = 60000)"

        # Saldo cliente intacto (venta al contado)
        mi_cursor.execute("SELECT saldo FROM clientes WHERE id_cliente = %s", ("999105",))
        assert mi_cursor.fetchone()[0] == 0


@pytest.fixture
def datos_ventas():
    sufijo = uuid4().hex[:12]
    cliente, producto_a, producto_b = (prefijo + sufijo for prefijo in ("C3-", "A3-", "B3-"))
    try:
        mi_cursor.execute(
            "INSERT INTO clientes (id_cliente, nombre, cupo_credito, saldo, activo) VALUES (%s, %s, 100000, 5000, 1)",
            (cliente, "Cliente Ventas de Prueba"),
        )
        mi_cursor.executemany(
            "INSERT INTO productos (id_producto, nombre, precio, stock, foto, activo) VALUES (%s, %s, %s, %s, '', 1)",
            [(producto_a, "Producto A", 10000, 10), (producto_b, "Producto B", 15000, 8)],
        )
        mi_db.commit()
        yield cliente, producto_a, producto_b
    finally:
        mi_db.rollback()
        mi_cursor.execute(
            "DELETE dv FROM detalle_venta dv JOIN venta v ON dv.num_venta = v.num_venta WHERE v.id_cliente = %s",
            (cliente,),
        )
        mi_cursor.execute("DELETE FROM venta WHERE id_cliente = %s", (cliente,))
        mi_cursor.execute("DELETE FROM productos WHERE id_producto IN (%s, %s)", (producto_a, producto_b))
        mi_cursor.execute("DELETE FROM clientes WHERE id_cliente = %s", (cliente,))
        mi_db.commit()


@pytest.fixture
def cliente_flask(monkeypatch):
    monkeypatch.setitem(app.config, "TESTING", True)
    with app.test_client() as cliente:
        yield cliente


def iniciar_sesion_ventas(cliente_flask):
    with cliente_flask.session_transaction() as sesion:
        sesion.update(login=True, usuario="admin_test", nombre="Operador de pruebas", rol="a")


def ventas_de_cliente(cliente):
    mi_cursor.execute("SELECT num_venta FROM venta WHERE id_cliente = %s", (cliente,))
    return [registro[0] for registro in mi_cursor.fetchall()]


def abrir_venta_a_credito(cliente_flask, cliente, fecha):
    respuesta = cliente_flask.post("/guardaventa", data={"id_cliente": cliente, "fecha": fecha, "credito": "1"})
    assert (respuesta.status_code, respuesta.location) == (302, "/ventas")
    num_venta, = ventas_de_cliente(cliente)
    return num_venta


def comprobar_estado_venta(num_venta, datos, fecha, total, detalles, existencias, saldo, cupo=100000, precio_a=10000):
    cliente, producto_a, producto_b = datos
    mi_cursor.execute(
        "SELECT id_cliente, fecha, credito, total, valor_pagado FROM venta WHERE num_venta = %s",
        (num_venta,),
    )
    assert mi_cursor.fetchone() == (cliente, fecha, 1, total, 0), "Cabecera de venta"

    mi_cursor.execute(
        "SELECT id_producto, cantidad, precio FROM detalle_venta WHERE num_venta = %s ORDER BY id_producto",
        (num_venta,),
    )
    assert mi_cursor.fetchall() == detalles, "Filas del detalle de venta"

    mi_cursor.execute(
        "SELECT id_producto, precio, stock FROM productos WHERE id_producto IN (%s, %s) ORDER BY id_producto",
        (producto_a, producto_b),
    )
    assert mi_cursor.fetchall() == [
        (producto_a, precio_a, existencias[0]), (producto_b, 15000, existencias[1]),
    ], "Precios y existencias de los dos productos"

    mi_cursor.execute("SELECT cupo_credito, saldo, activo FROM clientes WHERE id_cliente = %s", (cliente,))
    assert mi_cursor.fetchone() == (cupo, saldo, 1), "Cupo, saldo y estado del cliente"


class TestVentasCabeceraDetalle:
    def test_pu09_registrar_cabecera_inicializa_totales(self, datos_ventas):
        cliente, _, _ = datos_ventas
        fecha = date(2026, 11, 25)
        num_venta = mis_ventas.registrar_cabecera(cliente, fecha.isoformat(), 1)

        assert ventas_de_cliente(cliente) == [num_venta]
        comprobar_estado_venta(num_venta, datos_ventas, fecha, 0, [], (10, 8), 5000)

    def test_pu10_calcular_subtotales_y_total_del_detalle(self, datos_ventas):
        cliente, producto_a, producto_b = datos_ventas
        items = [{"id_producto": producto_a, "cantidad": 2}, {"id_producto": producto_b, "cantidad": 3}]
        num_venta = mis_ventas.registrar(cliente, "2026-11-25", 0, 0, items)

        detalles = {
            id_producto: (cantidad, precio, subtotal)
            for id_producto, _, cantidad, precio, subtotal, _ in mis_ventas.consultar_detalle(num_venta)
        }
        assert detalles == {producto_a: (2, 10000, 20000), producto_b: (3, 15000, 45000)}
        mi_cursor.execute("SELECT total, valor_pagado FROM venta WHERE num_venta = %s", (num_venta,))
        assert mi_cursor.fetchone() == (65000, 65000)

    def test_pu11_validar_credito_frente_al_saldo_pendiente(self, datos_ventas):
        cliente, _, producto_b = datos_ventas
        mi_cursor.execute("UPDATE clientes SET cupo_credito = 31000 WHERE id_cliente = %s", (cliente,))
        mi_db.commit()
        items = [{"id_producto": producto_b, "cantidad": 2}]

        with pytest.raises(ValueError, match=r"Cupo disponible: \$26000, crédito requerido: \$26001"):
            mis_ventas.registrar(cliente, "2026-11-25", 1, 3999, items)
        assert ventas_de_cliente(cliente) == []

        num_venta = mis_ventas.registrar(cliente, "2026-11-25", 1, 4000, items)
        mi_cursor.execute("SELECT credito, total, valor_pagado FROM venta WHERE num_venta = %s", (num_venta,))
        assert mi_cursor.fetchone() == (1, 30000, 4000)
        mi_cursor.execute("SELECT saldo FROM clientes WHERE id_cliente = %s", (cliente,))
        assert mi_cursor.fetchone() == (31000,)

    def test_pu12_respuestas_http_de_rutas_ventas(self, cliente_flask, monkeypatch):
        registrar = Mock(return_value=12)
        agregar = Mock(side_effect=ValueError("Cupo insuficiente"))
        monkeypatch.setattr(mis_ventas, "registrar_cabecera", registrar)
        monkeypatch.setattr(mis_ventas, "agregar_item_detalle", agregar)
        cabecera = {"id_cliente": "C3", "fecha": "2026-11-25", "credito": "1"}

        sin_sesion = cliente_flask.post("/guardaventa", data=cabecera)
        assert (sin_sesion.status_code, sin_sesion.location) == (302, "/")
        registrar.assert_not_called()

        iniciar_sesion_ventas(cliente_flask)
        metodo_incorrecto = cliente_flask.get("/guardaventa")
        assert metodo_incorrecto.status_code == 405
        assert "POST" in metodo_incorrecto.headers["Allow"]
        registrar.assert_not_called()

        exito = cliente_flask.post("/guardaventa", data=cabecera)
        assert (exito.status_code, exito.location) == (302, "/ventas")
        registrar.assert_called_once_with("C3", "2026-11-25", "1")

        rechazo = cliente_flask.post("/detalleventa/12/agregar", data={"id_producto": "A3", "cantidad": "2"})
        destino = urlsplit(rechazo.location)
        assert (rechazo.status_code, destino.path) == (302, "/detalleventa/12")
        assert parse_qs(destino.query) == {"error": ["Cupo insuficiente"]}
        agregar.assert_called_once_with(12, "A3", 2)

    def test_pi04_flujo_4_ciclo_de_vida_venta_a_credito(self, cliente_flask, datos_ventas):
        cliente, producto_a, producto_b = datos_ventas
        fecha = date(2026, 11, 25)
        iniciar_sesion_ventas(cliente_flask)
        num_venta = abrir_venta_a_credito(cliente_flask, cliente, fecha.isoformat())
        ruta = f"/detalleventa/{num_venta}"
        comprobar_estado_venta(num_venta, datos_ventas, fecha, 0, [], (10, 8), 5000)

        respuesta = cliente_flask.post(f"{ruta}/agregar", data={"id_producto": producto_a, "cantidad": "2"})
        assert (respuesta.status_code, respuesta.location) == (302, ruta)
        detalle_a = (producto_a, 2, 10000)
        comprobar_estado_venta(num_venta, datos_ventas, fecha, 20000, [detalle_a], (8, 8), 25000)

        respuesta = cliente_flask.post(f"{ruta}/agregar", data={"id_producto": producto_b, "cantidad": "1"})
        assert (respuesta.status_code, respuesta.location) == (302, ruta)
        detalle_b = (producto_b, 1, 15000)
        comprobar_estado_venta(num_venta, datos_ventas, fecha, 35000, [detalle_a, detalle_b], (8, 7), 40000)

        respuesta = cliente_flask.post(f"{ruta}/modificar", data={"id_producto": producto_a, "cantidad": "3"})
        assert (respuesta.status_code, respuesta.location) == (302, ruta)
        detalle_a_modificado = (producto_a, 3, 10000)
        comprobar_estado_venta(num_venta, datos_ventas, fecha, 45000, [detalle_a_modificado, detalle_b], (7, 7), 50000)

        respuesta = cliente_flask.get(f"{ruta}/eliminar/{producto_b}")
        assert (respuesta.status_code, respuesta.location) == (302, ruta)
        comprobar_estado_venta(num_venta, datos_ventas, fecha, 30000, [detalle_a_modificado], (7, 8), 35000)

    def test_pi05_flujo_5_rechazo_segundo_item_preserva_estado(self, cliente_flask, datos_ventas):
        cliente, producto_a, producto_b = datos_ventas
        mi_cursor.execute("UPDATE clientes SET cupo_credito = 50000 WHERE id_cliente = %s", (cliente,))
        mi_db.commit()
        fecha = date(2026, 11, 25)
        iniciar_sesion_ventas(cliente_flask)
        num_venta = abrir_venta_a_credito(cliente_flask, cliente, fecha.isoformat())
        ruta = f"/detalleventa/{num_venta}"
        comprobar_estado_venta(num_venta, datos_ventas, fecha, 0, [], (10, 8), 5000, cupo=50000)

        respuesta = cliente_flask.post(f"{ruta}/agregar", data={"id_producto": producto_a, "cantidad": "2"})
        assert (respuesta.status_code, respuesta.location) == (302, ruta)
        detalle_previo = [(producto_a, 2, 10000)]
        comprobar_estado_venta(num_venta, datos_ventas, fecha, 20000, detalle_previo, (8, 8), 25000, cupo=50000)

        # B tiene stock para 2 unidades, pero $30.000 adicionales superan el cupo restante de $25.000.
        rechazo = cliente_flask.post(f"{ruta}/agregar", data={"id_producto": producto_b, "cantidad": "2"})
        destino = urlsplit(rechazo.location)
        assert (rechazo.status_code, destino.path) == (302, ruta)
        assert "Cupo insuficiente" in parse_qs(destino.query)["error"][0]
        pagina = cliente_flask.get(rechazo.location)
        assert pagina.status_code == 200
        assert "Cupo insuficiente" in pagina.get_data(as_text=True)
        comprobar_estado_venta(num_venta, datos_ventas, fecha, 20000, detalle_previo, (8, 8), 25000, cupo=50000)

    def test_rechazo_cupo_tras_cambio_de_precio_revierte_la_operacion(self, cliente_flask, datos_ventas):
        cliente, producto_a, _ = datos_ventas
        mi_cursor.execute("UPDATE clientes SET cupo_credito = 50000 WHERE id_cliente = %s", (cliente,))
        mi_db.commit()
        fecha = date(2026, 11, 25)
        iniciar_sesion_ventas(cliente_flask)
        num_venta = abrir_venta_a_credito(cliente_flask, cliente, fecha.isoformat())
        ruta = f"/detalleventa/{num_venta}"

        respuesta = cliente_flask.post(f"{ruta}/agregar", data={"id_producto": producto_a, "cantidad": "2"})
        assert (respuesta.status_code, respuesta.location) == (302, ruta)
        mi_cursor.execute("UPDATE productos SET precio = 20000 WHERE id_producto = %s", (producto_a,))
        mi_db.commit()

        # El recálculo de las 3 unidades al precio vigente supera el cupo disponible.
        rechazo = cliente_flask.post(f"{ruta}/agregar", data={"id_producto": producto_a, "cantidad": "1"})
        destino = urlsplit(rechazo.location)
        assert (rechazo.status_code, destino.path) == (302, ruta)
        assert "Cupo insuficiente" in parse_qs(destino.query)["error"][0]
        detalle_previo = [(producto_a, 2, 10000)]
        comprobar_estado_venta(
            num_venta, datos_ventas, fecha, 20000, detalle_previo, (8, 8), 25000, cupo=50000, precio_a=20000,
        )

        # Una operación posterior confirma su propia transacción.
        mis_ventas.registrar_cabecera(cliente, fecha.isoformat(), 0)
        comprobar_estado_venta(
            num_venta, datos_ventas, fecha, 20000, detalle_previo, (8, 8), 25000, cupo=50000, precio_a=20000,
        )
