import pytest
from datetime import date
import mysql.connector

# Importar app, rutas y modelos del proyecto
import app as main_app
from conexion import app, mi_db, mi_cursor
from models.clientes import mis_clientes
from models.ventas import mis_ventas

# IDs reservados para las pruebas del Integrante 1 (evita colisiones con datos reales)
TEST_CLIENTES_IDS = ["999001", "999002", "999003", "999004", "999005"]
TEST_PRODUCTO_ID = "P999"


def limpiar_datos_prueba():
    """Elimina registros residuales de pruebas respetando llaves foráneas."""
    mi_db.commit()  # Asegura estado consistente de lectura
    placeholders = ",".join(["%s"] * len(TEST_CLIENTES_IDS))

    # 1. Eliminar detalles de venta asociados a ventas de clientes de prueba
    mi_cursor.execute(f"""
        DELETE dv FROM detalle_venta dv
        INNER JOIN ventas v ON dv.num_venta = v.num_venta
        WHERE v.id_cliente IN ({placeholders})
    """, tuple(TEST_CLIENTES_IDS))

    # 2. Eliminar ventas de clientes de prueba
    mi_cursor.execute(f"DELETE FROM ventas WHERE id_cliente IN ({placeholders})", tuple(TEST_CLIENTES_IDS))

    # 3. Eliminar clientes de prueba
    mi_cursor.execute(f"DELETE FROM clientes WHERE id_cliente IN ({placeholders})", tuple(TEST_CLIENTES_IDS))

    # 4. Eliminar producto auxiliar de prueba si existe
    mi_cursor.execute("DELETE FROM productos WHERE id_producto = %s", (TEST_PRODUCTO_ID,))

    mi_db.commit()


@pytest.fixture(autouse=True)
def aislar_base_de_datos():
    """Fixture automática que garantiza BD limpia ANTES y DESPUÉS de cada test."""
    limpiar_datos_prueba()
    yield
    limpiar_datos_prueba()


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
            "INSERT INTO productos (id_producto, nombre, precio, stock, activo) VALUES (%s, %s, %s, %s, 1)",
            (TEST_PRODUCTO_ID, "Producto Test Integracion", precio, stock)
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
        mi_cursor.execute("SELECT num_venta FROM ventas WHERE id_cliente = %s ORDER BY num_venta DESC LIMIT 1", ("999001",))
        venta = mi_cursor.fetchone()
        assert venta is not None, "No se creó la cabecera de la venta."
        num_venta = venta[0]

        # Paso 3: Intentar agregar 3 unidades ($50.000 x 3 = $150.000 > cupo $100.000)
        self.client.post(f"/detalleventa/{num_venta}/agregar", data={
            "id_producto": TEST_PRODUCTO_ID,
            "cantidad": "3"
        }, follow_redirects=True)

        # Verificar en BD que no se insertó el ítem ni se alteró el saldo del cliente
        cliente_post = mis_clientes.consultar_id("999001")[0]
        mi_cursor.execute("SELECT COUNT(*) FROM detalle_venta WHERE num_venta = %s", (num_venta,))
        cantidad_detalles = mi_cursor.fetchone()[0]

        assert float(cliente_post[3]) == 0.0, "El saldo del cliente cambió pese a exceder el cupo."
        assert cantidad_detalles == 0, "Se insertó el detalle superando el cupo disponible."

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
        mi_cursor.execute("SELECT COUNT(*) FROM ventas WHERE id_cliente = %s", ("999002",))
        ventas_creadas = mi_cursor.fetchone()[0]

        assert ventas_creadas == 0, "El sistema permitió asociar una nueva venta a un cliente inactivo."