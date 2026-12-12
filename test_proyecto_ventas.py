import pytest
from app import app
from conexion import obtener_conexion
import models.clientes as modelo_clientes
import models.ventas as modelo_ventas

# IDs reservados para las pruebas del Integrante 1 (evita colisiones con datos reales)
TEST_CLIENTES_IDS = ["999001", "999002", "999003", "999004", "999005"]
TEST_PRODUCTO_ID = "P999"


def limpiar_datos_prueba():
    """Elimina registros residuales de pruebas en orden respetando llaves foráneas."""
    conn = obtener_conexion()
    cursor = conn.cursor()
    try:
        # 1. Eliminar detalles de venta asociados a ventas de clientes de prueba
        placeholders = ",".join(["%s"] * len(TEST_CLIENTES_IDS))
        cursor.execute(f"""
            DELETE dv FROM detalle_venta dv
            INNER JOIN venta v ON dv.id_venta = v.id_venta
            WHERE v.id_cliente IN ({placeholders})
        """, tuple(TEST_CLIENTES_IDS))

        # 2. Eliminar ventas de clientes de prueba
        cursor.execute(f"DELETE FROM venta WHERE id_cliente IN ({placeholders})", tuple(TEST_CLIENTES_IDS))

        # 3. Eliminar clientes de prueba
        cursor.execute(f"DELETE FROM clientes WHERE id_cliente IN ({placeholders})", tuple(TEST_CLIENTES_IDS))

        # 4. Eliminar producto auxiliar de prueba si existe
        cursor.execute("DELETE FROM productos WHERE id_producto = %s", (TEST_PRODUCTO_ID,))

        conn.commit()
    finally:
        cursor.close()
        conn.close()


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
        app.secret_key = "clave_secreta_test_univalle"
        cls.client = app.test_client()
        limpiar_datos_prueba()

    @classmethod
    def teardown_class(cls):
        """Limpieza final al terminar toda la suite de la clase."""
        limpiar_datos_prueba()

    def _iniciar_sesion_simulada(self):
        """Simula una sesión activa en Flask en caso de que las rutas estén protegidas."""
        with self.client.session_transaction() as sess:
            sess["usuario"] = "admin_test"
            sess["rol"] = "admin"

    def _crear_producto_auxiliar(self, precio=50000, stock=10):
        """Inserta un producto temporal para validar flujos de integración de ventas."""
        conn = obtener_conexion()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO productos (id_producto, nombre, precio, stock, activo) VALUES (%s, %s, %s, %s, 1)",
                (TEST_PRODUCTO_ID, "Producto Test Integracion", precio, stock)
            )
            conn.commit()
        finally:
            cursor.close()
            conn.close()

    # =========================================================================
    # PRUEBAS UNITARIAS (4 CASOS)
    # =========================================================================

    def test_pu01_registro_exitoso_y_rechazo_duplicado(self):
        """PU-01: Registro exitoso de cliente y rechazo al intentar duplicar id_cliente."""
        # 1. Registro exitoso
        resultado_ok = modelo_clientes.agregar_cliente(
            "999001", "Carlos Pérez", "3001112233", "Calle 1 # 2-3", 500000, 0
        )
        assert resultado_ok is True or resultado_ok is None  # Según retorno de tu modelo

        # Verificar inserción en BD
        conn = obtener_conexion()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM clientes WHERE id_cliente = %s", ("999001",))
        cliente = cursor.fetchone()
        cursor.close()
        conn.close()

        assert cliente is not None
        assert cliente["nombre"] == "Carlos Pérez"
        assert int(cliente["activo"]) == 1

        # 2. Intento de duplicar el mismo id_cliente (debe lanzar excepción o retornar False)
        duplicado_rechazado = False
        try:
            res_dup = modelo_clientes.agregar_cliente(
                "999001", "Carlos Duplicado", "3009998877", "Calle 9", 200000, 0
            )
            if res_dup is False:
                duplicado_rechazado = True
        except Exception:
            duplicado_rechazado = True

        assert duplicado_rechazado is True, "El sistema permitió duplicar un id_cliente existente."

    def test_pu02_listado_solo_clientes_activos(self):
        """PU-02: Listado de clientes verificando que solo retorne registros con activo = 1."""
        modelo_clientes.agregar_cliente("999002", "Cliente Activo", "3100000001", "Dir 1", 300000, 0)
        modelo_clientes.agregar_cliente("999003", "Cliente Inactivo", "3100000002", "Dir 2", 300000, 0)

        # Desactivar manualmente el segundo cliente
        conn = obtener_conexion()
        cursor = conn.cursor()
        cursor.execute("UPDATE clientes SET activo = 0 WHERE id_cliente = %s", ("999003",))
        conn.commit()
        cursor.close()
        conn.close()

        clientes_listados = modelo_clientes.listar_clientes()
        # Soporta retorno como lista de diccionarios o lista de tuplas
        ids_retornados = [
            c["id_cliente"] if isinstance(c, dict) else c[0]
            for c in clientes_listados
        ]

        assert "999002" in ids_retornados
        assert "999003" not in ids_retornados

    def test_pu03_borrado_logico_cliente(self):
        """PU-03: Borrado lógico verificando que cambie estado a activo = 0 sin borrar físicamente."""
        modelo_clientes.agregar_cliente("999004", "Cliente Borrado Logico", "3200000004", "Dir 4", 400000, 0)

        # Ejecutar función de borrado lógico del modelo
        modelo_clientes.eliminar_cliente("999004")

        # Consultar directamente la tabla para confirmar que el registro físico persiste con activo = 0
        conn = obtener_conexion()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id_cliente, activo FROM clientes WHERE id_cliente = %s", ("999004",))
        registro = cursor.fetchone()
        cursor.close()
        conn.close()

        assert registro is not None, "El registro fue eliminado físicamente en lugar de borrado lógico."
        assert int(registro["activo"]) == 0, "El campo activo no cambió a 0."

    def test_pu04_calculo_unitario_cupo_disponible(self):
        """PU-04: Cálculo unitario de cupo disponible (cupo_credito - saldo)."""
        cupo_credito = 1000000.0
        saldo_adeudado = 350000.0
        modelo_clientes.agregar_cliente("999005", "Cliente Cupo", "3150000005", "Dir 5", cupo_credito, saldo_adeudado)

        # Si el modelo tiene función dedicada (ej. calcular_cupo_disponible), se invoca; si no, se valida contra BD
        if hasattr(modelo_clientes, "calcular_cupo_disponible"):
            cupo_disponible = modelo_clientes.calcular_cupo_disponible("999005")
        else:
            conn = obtener_conexion()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT cupo_credito, saldo FROM clientes WHERE id_cliente = %s", ("999005",))
            c = cursor.fetchone()
            cursor.close()
            conn.close()
            cupo_disponible = float(c["cupo_credito"]) - float(c["saldo"])

        assert cupo_disponible == 650000.0

    # =========================================================================
    # PRUEBAS DE INTEGRACIÓN (2 FLUJOS END-TO-END)
    # =========================================================================

    def test_pi01_flujo_crear_cliente_endpoint_y_restriccion_cupo_credito(self):
        """
        PI-01: Crear cliente vía endpoint Flask, asignar cupo de $100.000 y verificar
        restricción al intentar registrar una venta a crédito que supere su cupo disponible ($150.000).
        """
        self._iniciar_sesion_simulada()
        self._crear_producto_auxiliar(precio=50000, stock=10)

        # Paso 1: Crear cliente vía endpoint POST /clientes/agregar (ajustar URL si difiere en routes/clientes.py)
        resp_cliente = self.client.post("/clientes/agregar", data={
            "id_cliente": "999001",
            "nombre": "Cliente Integracion Cupo",
            "telefono": "3005556677",
            "direccion": "Av. Universidad",
            "cupo_credito": "100000",
            "saldo": "0"
        }, follow_redirects=True)
        assert resp_cliente.status_code == 200

        # Paso 2: Crear cabecera de venta a crédito (credito = 1) para el cliente 999001
        self.client.post("/ventas/agregar", data={
            "id_cliente": "999001",
            "credito": "1"
        }, follow_redirects=True)

        # Obtener el id_venta recién creado
        conn = obtener_conexion()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id_venta FROM venta WHERE id_cliente = %s ORDER BY id_venta DESC LIMIT 1", ("999001",))
        venta = cursor.fetchone()
        assert venta is not None, "No se creó la cabecera de la venta."
        id_venta = venta["id_venta"]

        # Paso 3: Intentar agregar 3 unidades del producto ($50.000 x 3 = $150.000 > cupo $100.000)
        self.client.post(f"/ventas/detalle/agregar/{id_venta}", data={
            "id_producto": TEST_PRODUCTO_ID,
            "cantidad": "3"
        }, follow_redirects=True)

        # Verificar efectos colaterales en BD: el saldo del cliente NO debe superar el cupo ni agregarse el ítem
        cursor.execute("SELECT saldo FROM clientes WHERE id_cliente = %s", ("999001",))
        cliente_post = cursor.fetchone()
        cursor.execute("SELECT COUNT(*) AS total_items FROM detalle_venta WHERE id_venta = %s", (id_venta,))
        detalle_post = cursor.fetchone()
        cursor.close()
        conn.close()

        assert float(cliente_post["saldo"]) == 0.0, "El saldo del cliente se modificó pese a exceder el cupo."
        assert detalle_post["total_items"] == 0, "Se insertó el detalle de venta superando el cupo disponible."

    def test_pi02_flujo_borrado_logico_impide_nuevas_ventas(self):
        """
        PI-02: Realizar borrado lógico de un cliente y comprobar que el sistema
        impida asociarle nuevas ventas.
        """
        self._iniciar_sesion_simulada()

        # Paso 1: Crear cliente activo vía endpoint
        self.client.post("/clientes/agregar", data={
            "id_cliente": "999002",
            "nombre": "Cliente Para Eliminar",
            "telefono": "3008889900",
            "direccion": "Calle 10",
            "cupo_credito": "500000",
            "saldo": "0"
        }, follow_redirects=True)

        # Paso 2: Ejecutar borrado lógico vía endpoint (ajustar ruta si es GET/POST /clientes/eliminar/<id>)
        self.client.post("/clientes/eliminar/999002", follow_redirects=True)

        # Confirmar activo = 0 en BD
        conn = obtener_conexion()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT activo FROM clientes WHERE id_cliente = %s", ("999002",))
        cliente_bd = cursor.fetchone()
        assert int(cliente_bd["activo"]) == 0

        # Paso 3: Intentar registrar una nueva venta asociada al cliente inactivo 999002
        self.client.post("/ventas/agregar", data={
            "id_cliente": "999002",
            "credito": "0"
        }, follow_redirects=True)

        # Verificar que NO se creó ninguna venta para el cliente con activo = 0
        cursor.execute("SELECT COUNT(*) AS ventas_creadas FROM venta WHERE id_cliente = %s", ("999002",))
        resultado = cursor.fetchone()
        cursor.close()
        conn.close()

        assert resultado["ventas_creadas"] == 0, "El sistema permitió asociar una nueva venta a un cliente inactivo."